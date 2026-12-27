"""Whether the machine is offline, as opposed to one shop being down.

Every probe here is on the loopback interface or a name that cannot resolve:
the suite never knocks on the real internet (see the conftest fixture that
empties PROBES).
"""

from __future__ import annotations

import socket
import time

import pytest

from app import connectivity


@pytest.fixture
def listening():
    """A loopback port that accepts connections."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()
    yield ("127.0.0.1", server.getsockname()[1])
    server.close()


@pytest.fixture
def closed():
    """A loopback port nothing is listening on."""
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    return ("127.0.0.1", port)


#: RFC 6761 reserves .invalid: it never resolves, anywhere.
NOWHERE = ("milsurp-probe.invalid", 443)


class TestTheAnswer:
    def test_a_probe_that_answers_means_online(self, listening):
        assert connectivity.internet_reachable(probes=(listening,), timeout=2)

    def test_nothing_answering_means_offline(self, closed):
        assert not connectivity.internet_reachable(probes=(closed, NOWHERE), timeout=2)

    def test_one_answering_is_enough(self, listening, closed):
        """The question is whether the internet is there, not whether one
        operator is."""
        assert connectivity.internet_reachable(probes=(closed, NOWHERE, listening), timeout=2)

    def test_with_nothing_to_ask_it_assumes_online(self):
        """No probes configured must never stop scans."""
        assert connectivity.internet_reachable(probes=(), timeout=2)


class TestOneDeadline:
    def test_a_probe_that_hangs_does_not_hold_the_answer(self, monkeypatch):
        """getaddrinfo ignores socket timeouts, so a stuck resolver is cut off
        by the overall deadline rather than waited for."""

        def stuck(_host, _port, _timeout):
            time.sleep(5)
            return True

        monkeypatch.setattr(connectivity, "_knock", stuck)
        started = time.monotonic()
        assert not connectivity.internet_reachable(probes=(("a", 1), ("b", 2)), timeout=0.3)
        assert time.monotonic() - started < 2


class TestRemembered:
    def test_one_probe_answers_for_every_scan_that_minute(self, monkeypatch):
        calls = []
        monkeypatch.setattr(
            connectivity, "_check", lambda probes, timeout: calls.append(probes) or False
        )
        assert not connectivity.internet_reachable()
        assert not connectivity.internet_reachable()
        assert len(calls) == 1

    def test_and_no_longer(self, monkeypatch):
        clock = [1000.0]
        monkeypatch.setattr(connectivity.time, "monotonic", lambda: clock[0])
        answers = [False, True]
        monkeypatch.setattr(connectivity, "_check", lambda probes, timeout: answers.pop(0))
        assert not connectivity.internet_reachable()
        clock[0] += connectivity.CACHE_SECONDS + 1
        assert connectivity.internet_reachable()

    def test_a_test_call_neither_reads_nor_writes_the_cache(self, listening):
        connectivity._cached = (time.monotonic(), False)
        assert connectivity.internet_reachable(probes=(listening,), timeout=2)
        assert connectivity._cached is not None
        assert connectivity._cached[1] is False
