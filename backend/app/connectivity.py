"""Whether this machine can reach the internet at all.

A robots.txt that could not be fetched means one of two very different things:
that shop's server is not answering, or nothing is. The first is the shop's
problem and the scan's verdict should say so. The second is ours, and on
2026-12-24 it cost 89 scans at once: the production VM booted before its
network was up, every scan's first request -- always a robots.txt -- failed to
resolve, and each shop was marked failing, mailed about, and not tried again
for a day. Nothing was wrong with any of them.

So when any request in a scan fails at the network level -- a robots.txt, a
page, a browser load -- the scan asks this module before believing it. If
none of a handful of large, independent sites can be reached either, the
fault is the connection, and the scan says "offline" and comes back in an
hour instead.

The decisions worth stating.

**Names, not addresses.** Each probe resolves a hostname and opens a TCP
connection to port 443, which is exactly what a scan does first. A machine
whose DNS is broken but whose routing works cannot scan anything either, and
that was the failure that actually happened.

**Any one answering is enough.** The question is "is the internet there", not
"is Google there". Four unrelated operators all failing together is the
connection, not them.

**In parallel, with one deadline.** ``getaddrinfo`` does not honor a socket
timeout: a resolver that is not answering can hold each lookup for many
seconds. Asked one after another, four of those would stall a scan for most of
a minute; asked together, the whole check takes as long as the slowest
permitted probe.

**Remembered for a minute.** Up to six scans run at once and all of them lose
the network together. One probe answers for all of them, and a minute is short
enough that a connection that comes back is believed promptly.

Standard library only, like :mod:`app.robots`, which calls this.
"""

from __future__ import annotations

import logging
import socket
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

log = logging.getLogger("milsurp.connectivity")

#: Where to knock. Four unrelated operators, each with a large anycast
#: presence, so one having a bad day cannot make the house look offline.
PROBES: tuple[tuple[str, int], ...] = (
    ("www.google.com", 443),
    ("www.cloudflare.com", 443),
    ("www.microsoft.com", 443),
    ("www.amazon.com", 443),
)

#: How long the whole check may take. Long enough for a slow but working
#: connection to complete a TCP handshake; a connection that cannot manage one
#: in this long is not going to manage a scan.
TIMEOUT_SECONDS = 8.0

#: How long an answer is trusted.
CACHE_SECONDS = 60.0

_lock = threading.Lock()
#: (monotonic time the answer was reached, the answer)
_cached: tuple[float, bool] | None = None


def _knock(host: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        # socket.gaierror (no DNS), ConnectionRefusedError, TimeoutError and
        # the unreachable-network errors are all OSError.
        return False


def _check(probes: tuple[tuple[str, int], ...], timeout: float) -> bool:
    if not probes:
        return True
    pool = ThreadPoolExecutor(max_workers=len(probes), thread_name_prefix="connectivity")
    try:
        pending = {pool.submit(_knock, host, port, timeout) for host, port in probes}
        deadline = time.monotonic() + timeout
        while pending:
            left = deadline - time.monotonic()
            if left <= 0:
                return False
            done, pending = wait(pending, timeout=left, return_when=FIRST_COMPLETED)
            if any(future.result() for future in done):
                return True
        return False
    finally:
        # Not waiting: a probe stuck in getaddrinfo cannot be interrupted, and
        # the answer is already known. Its thread ends when the lookup does.
        pool.shutdown(wait=False, cancel_futures=True)


def internet_reachable(
    *, probes: tuple[tuple[str, int], ...] | None = None, timeout: float | None = None
) -> bool:
    """True when at least one probe can be reached.

    Cached for CACHE_SECONDS. ``probes`` and ``timeout`` are for tests; a call
    that passes either is neither answered from the cache nor stored in it.
    """
    global _cached
    custom = probes is not None or timeout is not None
    now = time.monotonic()
    if not custom:
        with _lock:
            if _cached is not None and now - _cached[0] < CACHE_SECONDS:
                return _cached[1]

    reachable = _check(
        PROBES if probes is None else probes,
        TIMEOUT_SECONDS if timeout is None else timeout,
    )
    if not custom:
        with _lock:
            _cached = (time.monotonic(), reachable)
        if not reachable:
            log.warning(
                "None of %s could be reached; this machine appears to be offline.",
                ", ".join(host for host, _port in PROBES),
            )
    return reachable


def forget() -> None:
    """Drop the cached answer. For tests, and for anything that knows better."""
    global _cached
    with _lock:
        _cached = None
