"""What every scraper gets for free: politeness, retries, and robots.txt."""

from __future__ import annotations

import dataclasses
import socket

import pytest
import requests
import responses

from app.scrapers import Disallowed, ScrapeContext, is_network_failure
from app.scrapers.base import ScrapeError

SITE = "https://shop.test"


@pytest.fixture
def obeying(app_config):
    """A config with robots enforcement on, as production has it."""
    return dataclasses.replace(
        app_config, scraping=dataclasses.replace(app_config.scraping, obey_robots=True)
    )


def robots(body: str, status: int = 200) -> None:
    responses.add(
        responses.GET, f"{SITE}/robots.txt", body=body, status=status, content_type="text/plain"
    )


@pytest.fixture
def no_global_cooldown(monkeypatch):
    """Neutralize the shared "leave this host alone" register.

    These tests drive a host to its refusal ceiling on purpose, to exercise the
    escalation *inside* one context. Reaching that ceiling is also what
    publishes a cooldown every other process obeys — correct behavior, and a
    different subject. Tested separately in test_cooldown.py.
    """
    monkeypatch.setattr("app.scrapers.base.cooldown.paused_for", lambda _url: 0.0)
    monkeypatch.setattr("app.scrapers.base.cooldown.refused", lambda *_a, **_k: 0.0)


class TestRobotsIsEnforced:
    @responses.activate
    def test_an_allowed_page_is_fetched(self, obeying):
        robots("User-agent: *\nDisallow: /wp-admin/")
        responses.add(responses.GET, f"{SITE}/product-category/rifles/", body="<html/>")

        context = ScrapeContext(obeying)
        try:
            assert context.get_text(f"{SITE}/product-category/rifles/") == "<html/>"
        finally:
            context.close()

    @responses.activate
    def test_a_disallowed_page_is_never_requested(self, obeying):
        """Not fetched and discarded — not fetched at all."""
        robots("User-agent: *\nDisallow: /private/")

        context = ScrapeContext(obeying)
        try:
            with pytest.raises(Disallowed, match="disallows"):
                context.get(f"{SITE}/private/thing")
        finally:
            context.close()

        assert [call.request.url for call in responses.calls] == [f"{SITE}/robots.txt"]

    @responses.activate
    def test_the_rules_are_read_once_for_the_whole_scan(self, obeying):
        robots("User-agent: *\nAllow: /")
        for path in ("/a", "/b", "/c"):
            responses.add(responses.GET, f"{SITE}{path}", body="ok")

        context = ScrapeContext(obeying)
        try:
            for path in ("/a", "/b", "/c"):
                context.get(f"{SITE}{path}")
        finally:
            context.close()

        assert [call.request.url for call in responses.calls].count(f"{SITE}/robots.txt") == 1

    @responses.activate
    def test_a_site_that_cannot_serve_its_rules_is_left_alone(self, obeying):
        """A 503 from the robots endpoint is not an invitation."""
        robots("", status=503)

        context = ScrapeContext(obeying)
        try:
            with pytest.raises(Disallowed):
                context.get(f"{SITE}/anything")
        finally:
            context.close()

    @responses.activate
    def test_no_robots_file_means_no_restrictions(self, obeying):
        robots("", status=404)
        responses.add(responses.GET, f"{SITE}/anything", body="ok")

        context = ScrapeContext(obeying)
        try:
            assert context.get(f"{SITE}/anything").status_code == 200
        finally:
            context.close()

    @responses.activate
    def test_allowed_answers_without_fetching_the_page(self, obeying):
        """So a scraper can choose a different route instead of failing."""
        robots("User-agent: *\nDisallow: /*?*")

        context = ScrapeContext(obeying)
        try:
            assert context.allowed(f"{SITE}/wp-json/wc/store/v1/products")
            assert not context.allowed(f"{SITE}/wp-json/wc/store/v1/products?page=2")
        finally:
            context.close()

    @responses.activate
    def test_turning_it_off_turns_it_off(self, app_config):
        """The setting exists for a vendor who has given explicit permission."""
        robots("User-agent: *\nDisallow: /")
        responses.add(responses.GET, f"{SITE}/private/thing", body="ok")

        context = ScrapeContext(app_config)  # obey_robots is false in the tests
        try:
            assert context.get(f"{SITE}/private/thing").status_code == 200
        finally:
            context.close()


class TestCrawlDelay:
    @responses.activate
    def test_the_site_s_own_delay_is_used_when_it_is_longer(self, obeying, monkeypatch):
        """Collectors Firearms asks for ten seconds. That is their call."""
        robots("User-agent: *\nCrawl-delay: 10\nAllow: /")
        responses.add(responses.GET, f"{SITE}/a", body="ok")
        slept: list[float] = []
        monkeypatch.setattr("app.scrapers.base.time.sleep", slept.append)

        context = ScrapeContext(obeying)
        try:
            context.get(f"{SITE}/a")
            context.get(f"{SITE}/a")
        finally:
            context.close()

        assert slept and sum(slept) > 9

    @responses.activate
    def test_our_own_delay_wins_when_it_is_longer(self, app_config, monkeypatch):
        config = dataclasses.replace(
            app_config,
            scraping=dataclasses.replace(app_config.scraping, obey_robots=True, request_delay=30.0),
        )
        robots("User-agent: *\nCrawl-delay: 1\nAllow: /")
        responses.add(responses.GET, f"{SITE}/a", body="ok")
        slept: list[float] = []
        monkeypatch.setattr("app.scrapers.base.time.sleep", slept.append)

        context = ScrapeContext(config)
        try:
            context.get(f"{SITE}/a")
            context.get(f"{SITE}/a")
        finally:
            context.close()

        assert sum(slept) > 29


class TestBeingRateLimited:
    """A 429 is an instruction about the rest of the scan, not one request.

    Collectors Firearms publishes ``Crawl-delay: 10``, was crawled at exactly
    that pace, and returned 429 after sixteen minutes and ninety listings —
    their limiter counts over a window that ten seconds a request eventually
    fills. The old retry treated it like a flaky 500 and waited a second or
    two, which is asking too often again.
    """

    @pytest.fixture
    def slept(self, monkeypatch):
        """Every nap the context took, in order.

        **Assert on the sum, not on any one entry.** A wait is served in short
        slices so that Stop is noticed during it — see ScrapeContext.sleep —
        so a thirty-second pause arrives here as a long run of 0.25s naps
        rather than as a single 30.0. What these tests care about is how long
        the context waited in total, which is what the sum says.
        """
        recorded: list[float] = []
        monkeypatch.setattr("app.scrapers.base.time.sleep", recorded.append)
        return recorded

    def context(self, config):
        robots("User-agent: *\nAllow: /")
        return ScrapeContext(config)

    @responses.activate
    def test_the_pace_slows_for_everything_after_it(self, obeying, slept):
        responses.add(responses.GET, f"{SITE}/a", status=429)
        responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            assert context.get(f"{SITE}/a").status_code == 200
            assert context._delay_for(f"{SITE}/b") >= 30
        finally:
            context.close()

    @responses.activate
    def test_it_waits_at_least_that_long_before_retrying(self, obeying, slept):
        responses.add(responses.GET, f"{SITE}/a", status=429)
        responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            context.get(f"{SITE}/a")
        finally:
            context.close()

        assert sum(slept) >= 30

    @responses.activate
    def test_retry_after_in_seconds_is_honored(self, obeying, slept):
        responses.add(responses.GET, f"{SITE}/a", status=429, headers={"Retry-After": "90"})
        responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            context.get(f"{SITE}/a")
        finally:
            context.close()

        assert sum(slept) >= 90

    @responses.activate
    def test_retry_after_as_a_date_is_honored(self, obeying, slept):
        from datetime import UTC, datetime, timedelta
        from email.utils import format_datetime

        when = format_datetime(datetime.now(UTC) + timedelta(seconds=120))
        responses.add(responses.GET, f"{SITE}/a", status=429, headers={"Retry-After": when})
        responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            context.get(f"{SITE}/a")
        finally:
            context.close()

        assert sum(slept) >= 100

    @responses.activate
    def test_a_second_refusal_slows_it_further(self, obeying, slept):
        for _ in range(2):
            responses.add(responses.GET, f"{SITE}/a", status=429)
            responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            context.get(f"{SITE}/a")
            first = context._delay_for(f"{SITE}/a")
            context.get(f"{SITE}/a")
            assert context._delay_for(f"{SITE}/a") > first
        finally:
            context.close()

    @responses.activate
    def test_the_scan_says_it_was_told_to_slow_down(self, obeying, slept):
        """A run that quietly takes six times as long is a mystery to whoever
        reads it later."""
        responses.add(responses.GET, f"{SITE}/a", status=429)
        responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            context.get(f"{SITE}/a")
        finally:
            context.close()

        assert any("429" in warning for warning in context.warnings)

    def refused_until_capped(self, context) -> int:
        """Ask until the pace stops getting slower. Returns how many it took."""
        for asked in range(1, 20):
            context.get(f"{SITE}/a")
            if context._delay_for(f"{SITE}/a") >= 300:
                return asked
        raise AssertionError("the pace never reached its ceiling")

    @responses.activate
    def test_however_insistent_the_site_the_pace_is_capped(self, obeying, slept):
        """Doubling without a ceiling reaches an hour a request, which is not
        politeness any more — it is a scan that will never finish."""
        for _ in range(40):
            responses.add(responses.GET, f"{SITE}/a", status=429)
            responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            self.refused_until_capped(context)
            assert context._delay_for(f"{SITE}/a") == 300
        finally:
            context.close()

    @responses.activate
    def test_a_refusal_at_the_ceiling_is_a_refusal_not_a_speed_limit(self, obeying, slept):
        """Once there is no slower left to go, "slow down" cannot be what the
        site means. Checkpoint Charlie's is the real case: their /product/
        pages answer 429 to any pace at all, and the old code answered by
        sleeping five minutes and asking again, three more times, per listing.

        Failing here is what lets the scrapers fall back to the catalog."""
        for _ in range(40):
            responses.add(responses.GET, f"{SITE}/a", status=429)
            responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            self.refused_until_capped(context)
            before = len(responses.calls)
            with pytest.raises(ScrapeError, match="refusing this request"):
                context.get(f"{SITE}/a")
            # And it gave up on the first one, rather than retrying into it.
            assert len(responses.calls) - before == 1
        finally:
            context.close()

    @responses.activate
    def test_a_site_that_answers_again_is_no_longer_refusing(
        self, obeying, slept, no_global_cooldown
    ):
        """The flag has to outlive nothing but the condition. A genuine rate
        limit arriving after an hour of successful requests deserves the same
        chance to be slowed down as the first one did."""
        for _ in range(40):
            responses.add(responses.GET, f"{SITE}/a", status=429)
            responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            self.refused_until_capped(context)
            # One more refusal at the ceiling, which fails fast and leaves the
            # host marked as refusing.
            with pytest.raises(ScrapeError, match="refusing this request"):
                context.get(f"{SITE}/a")
            assert context._refusing

            # Then it answers, and the mark comes off.
            responses.add(responses.GET, f"{SITE}/a", body="ok")
            assert context.get(f"{SITE}/a").status_code == 200
            assert not context._refusing
        finally:
            context.close()

    @responses.activate
    def test_a_flaky_server_still_gets_a_short_retry(self, obeying, slept):
        """A 500 usually clears on the next request; it is not a rate limit."""
        responses.add(responses.GET, f"{SITE}/a", status=500)
        responses.add(responses.GET, f"{SITE}/a", body="ok")

        context = self.context(obeying)
        try:
            context.get(f"{SITE}/a")
            assert context._delay_for(f"{SITE}/a") < 30
        finally:
            context.close()

        assert max(slept) < 30


class TestARefusalSaysWhichKindItWas:
    """ "robots.txt disallows this" and "we never managed to read robots.txt"
    both refuse the fetch and read completely differently in a scan log. The
    second one worded as the first sends whoever is debugging looking for a
    rule that does not exist.
    """

    def test_a_real_rule_says_disallows(self, obeying):
        ctx = ScrapeContext(obeying)
        # RobotsCache captures the bound fetcher when the context is built, so
        # the cache's own hook is what a test has to replace.
        ctx.robots._fetch = lambda _url: _Response(200, "User-agent: *\nDisallow: /x")
        with pytest.raises(Disallowed) as caught:
            ctx.get("https://shop.test/x")
        assert "disallows" in str(caught.value)
        assert caught.value.reachable is True
        ctx.close()

    def test_an_unreadable_file_says_so(self, obeying):
        ctx = ScrapeContext(obeying)

        def boom(_url):
            raise OSError("connection reset")

        ctx.robots._fetch = boom
        with pytest.raises(Disallowed) as caught:
            ctx.get("https://shop.test/x")
        assert "could not read robots.txt" in str(caught.value)
        assert caught.value.reachable is False
        ctx.close()

    def test_and_so_does_the_warning_a_section_walk_logs(self, obeying):
        """The platform base classes check before they fetch and log the
        refusal themselves, and they all said "robots.txt disallows" either
        way -- Old Steel Arsenal's first scans blamed three catalog pages its
        robots.txt allows, when the file itself had been refused with a 429."""
        ctx = ScrapeContext(obeying)
        ctx.robots._fetch = lambda _url: _Response(429, "")
        assert not ctx.allowed("https://shop.test/x")
        assert ctx.why_not("https://shop.test/x").startswith("could not read robots.txt")
        ctx.close()

        ctx = ScrapeContext(obeying)
        ctx.robots._fetch = lambda _url: _Response(200, "User-agent: *\nDisallow: /x")
        assert ctx.why_not("https://shop.test/x") == "robots.txt disallows https://shop.test/x"
        ctx.close()


class _Response:
    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text


class TestZeroIsNotAPrice:
    """Two shops in the recorded fixtures publish `$0.00` for a listing nobody
    has priced -- a restricted item sold on enquiry, a frame listed
    unavailable -- and both marked those listings out of stock.

    Storing the zero is worse than storing nothing. `None` is understood
    everywhere in this application as "no price"; zero is a number, and it
    reaches the "is this a good deal?" comparison and the watchlist alerts as
    the best offer anybody has ever made.
    """

    def test_a_zero_amount_reads_as_no_price(self):
        from app.scrapers.base import parse_price

        assert parse_price("$0.00") is None
        assert parse_price("0") is None

    def test_a_real_amount_still_does(self):
        from app.scrapers.base import parse_price

        assert parse_price("$1,295.00") == 1295.0

    def test_the_storefront_copy_agrees(self):
        """There are two parse_price functions and they match different
        patterns. The rule was added to one first, and BigCommerce kept
        returning zero because it reaches for the other."""
        from app.scrapers.base import parse_price as base_price
        from app.scrapers.storefront import parse_price as storefront_price

        assert storefront_price("$0.00") is None
        assert base_price("$0.00") is None
        assert storefront_price("$425.00") == base_price("$425.00") == 425.0

    def test_shopify_skips_an_unpriced_variant(self):
        """Zero would otherwise always win, because price_now takes the
        cheapest variant a product offers."""
        from app.scrapers.shopify import price_now

        product = {"variants": [{"price": "0.00"}, {"price": "129995"}]}
        assert price_now(product) == 129995.0

    def test_shopify_with_nothing_priced_says_nothing(self):
        from app.scrapers.shopify import price_now

        assert price_now({"variants": [{"price": "0.00"}]}) is None


class TestWhichFailuresGotNoAnswer:
    """is_network_failure: the line between "the server said no" and "nothing
    said anything", which decides whether a scan asks about the connection."""

    class WebDriverException(Exception):
        pass

    @pytest.mark.parametrize(
        "exc",
        [
            requests.ConnectionError("Temporary failure in name resolution"),
            requests.Timeout("read timed out"),
            requests.exceptions.ConnectTimeout("connect timed out"),
            socket.gaierror(-3, "Temporary failure in name resolution"),
            ConnectionResetError("reset by peer"),
            TimeoutError("timed out"),
        ],
        ids=[
            "requests-connection",
            "requests-timeout",
            "connect-timeout",
            "dns",
            "reset",
            "timeout",
        ],
    )
    def test_no_answer(self, exc):
        assert is_network_failure(exc)

    def test_chrome_could_not_load_the_page(self):
        assert is_network_failure(
            self.WebDriverException("unknown error: net::ERR_INTERNET_DISCONNECTED")
        )

    def test_but_another_browser_error_is_not(self):
        assert not is_network_failure(self.WebDriverException("no such element: .product"))

    def test_an_http_error_status_is_an_answer(self):
        response = requests.Response()
        response.status_code = 503
        assert not is_network_failure(requests.HTTPError("503", response=response))

    def test_a_wrapper_is_seen_through(self):
        outer = ScrapeError("section failed")
        outer.__cause__ = requests.ConnectionError("no route to host")
        assert is_network_failure(outer)

    def test_an_ordinary_bug_is_not(self):
        assert not is_network_failure(ValueError("could not parse price"))
        assert not is_network_failure(None)

    @responses.activate
    def test_the_http_layer_records_it(self, app_config):
        responses.add(
            responses.GET,
            "https://shop.test/rifles/",
            body=requests.ConnectionError("Temporary failure in name resolution"),
        )
        ctx = ScrapeContext(app_config)
        ctx.sleep = lambda _seconds: None
        try:
            with pytest.raises(ScrapeError):
                ctx.get("https://shop.test/rifles/", retries=2)
        finally:
            ctx.close()
        assert ctx.network_failures == ["https://shop.test/rifles/"]
        assert not ctx.went_offline

    @responses.activate
    def test_but_not_a_server_that_answered(self, app_config):
        responses.add(responses.GET, "https://shop.test/rifles/", status=500)
        ctx = ScrapeContext(app_config)
        ctx.sleep = lambda _seconds: None
        try:
            with pytest.raises(ScrapeError):
                ctx.get("https://shop.test/rifles/", retries=1)
        finally:
            ctx.close()
        assert ctx.network_failures == []
