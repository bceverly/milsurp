"""The contract every site scraper implements.

Adding a vendor means writing one subclass of :class:`SiteScraper` in this
package and registering it. Everything else -- scheduling, the admin controls,
upserts, price history, images, digests -- is site-agnostic and needs no change.

The two reference implementations bracket the difficulty range:

* ``empire_arms`` is static hand-authored HTML fetched with ``requests``.
* ``royal_tiger`` is a WooCommerce/Elementor site with infinite scroll and
  "Load More" buttons that needs a real browser.
"""

from __future__ import annotations

import abc
import json
import logging
import os
import re
import socket
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Tag

from .. import connectivity
from ..config import Config, ScrapingConfig
from ..robots import RobotsCache
from ..services import cooldown, platform_rest

log = logging.getLogger("milsurp.scrapers")


#: What Chrome says when a page could not be loaded at all, as opposed to
#: loaded and found wanting: net::ERR_NAME_NOT_RESOLVED,
#: net::ERR_INTERNET_DISCONNECTED, net::ERR_CONNECTION_TIMED_OUT and the rest.
_CHROME_NETWORK_ERROR = "net::ERR_"


def is_network_failure(exc: BaseException | None) -> bool:
    """Whether this failure got no answer from the server at all.

    No DNS, a refused or reset connection, a timeout -- in requests, in a raw
    socket, or in the browser. An HTTP error status is *not* one: a server
    that answered 500 proved the connection works. The cause chain is walked
    because the error a scraper finally raises is often its own wrapper around
    the one that matters.
    """
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, requests.ConnectionError | requests.Timeout):
            return True
        if not isinstance(exc, requests.RequestException) and isinstance(
            exc, socket.gaierror | ConnectionError | TimeoutError
        ):
            return True
        # Selenium's exceptions are matched by name: importing selenium here
        # would load a browser stack into every scan that never uses one.
        if _CHROME_NETWORK_ERROR in str(exc) and any(
            cls.__name__ == "WebDriverException" for cls in type(exc).__mro__
        ):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


@dataclass
class ScrapedItem:
    """One listing as it appears on a vendor site, before it touches the DB."""

    # Stable within a site across scans. Prefer something the vendor controls
    # (product URL slug, image id) over anything derived from the title.
    external_key: str
    url: str
    title: str
    price: float | None = None
    currency: str = "USD"
    description: str | None = None
    category: str | None = None
    caliber: str | None = None
    country: str | None = None
    manufacturer: str | None = None
    condition: str | None = None
    #: The vendor's own word for what this is, where they state one per
    #: listing. See Item.stated_kind: it outranks the classifier's heuristics.
    stated_kind: str | None = None
    #: New (True) or used (False), where the shop files it as one: a "Used
    #: Firearms" section, a maker's new-gun shelf. None leaves it to the
    #: scraper's :attr:`SiteScraper.sells` (app.services.newness).
    is_new: bool | None = None
    #: The catalog cuts this title short ("Korth Mongoose, .357 Magnum, 4\"
    #: Barrel, 6rd Cylind"), so a stored title that begins with it -- the full
    #: one, read from the product page once -- is kept rather than replaced.
    #: 2026-10-20, for the older Coreware storefront.
    title_truncated: bool = False
    is_sold: bool = False
    posted_at: datetime | None = None
    image_urls: list[str] = field(default_factory=list)
    #: True when ``image_urls`` is this listing's *entire* gallery, so anything
    #: already stored and not listed here has genuinely been removed by the
    #: vendor. False when it is only what the catalog grid showed — a single
    #: low-resolution preview, which must never be allowed to displace a
    #: gallery a detail fetch has already collected.
    #:
    #: Defaults to True because most scrapers only ever emit complete records.
    #: A scraper that emits a listing twice — cheap preview first, full record
    #: after its detail page — sets it False on the first pass.
    images_are_complete: bool = True
    #: Images the scraper produced itself, as ``(stable_key, png_bytes)``.
    #:
    #: Most vendors publish photographs at a URL, which ``image_urls`` covers.
    #: Hunter's Lodge publishes one scanned flyer and nothing else, so each
    #: listing's picture is a crop cut out of that scan — bytes that exist only
    #: in memory. The key stands in for a URL when naming the stored file, so
    #: it has to be stable: the same crop of the same flyer must produce the
    #: same key on every scan, or each run would orphan the last one's files.
    generated_images: list[tuple[str, bytes]] = field(default_factory=list, repr=False)
    # Anything site-specific worth keeping; merged into the description view.
    extra: dict[str, Any] = field(default_factory=dict)
    #: Keys this listing may already be stored under from before a scraper
    #: learned a better one. A scan that finds nothing under ``external_key``
    #: adopts the row stored under one of these and renames it, so the price
    #: history, watchlist entries and armory match stay with the listing
    #: rather than being orphaned by a change of key. See
    #: ``BigCommerceScraper.key_from_inner_id`` for the case that needed it.
    replaces_keys: list[str] = field(default_factory=list)
    #: The key of the product page this listing is one choice of, when the
    #: page sells several guns and each became a listing of its own. The scan
    #: retires the combined listing stored under that key: it was never one
    #: gun. See ``app.scrapers.choices``.
    split_from: str | None = None

    def __post_init__(self) -> None:
        self.external_key = (self.external_key or "").strip()[:255]
        self.title = normalize_whitespace(self.title or "")[:512]
        if self.description:
            self.description = normalize_whitespace(self.description)
        # De-duplicate image URLs while preserving discovery order.
        seen: set[str] = set()
        ordered: list[str] = []
        for url in self.image_urls:
            if url and url not in seen:
                seen.add(url)
                ordered.append(url)
        self.image_urls = ordered


class ScrapeError(RuntimeError):
    """A scrape failed outright (as opposed to partially).

    ``status`` is the HTTP status of the last attempt, where there was one. It
    is here so a caller can tell a shop *answering* from a shop *breaking*
    without matching on the text of a message -- see :func:`vendors_answer`.
    """

    def __init__(self, *args: object, status: int | None = None) -> None:
        super().__init__(*args)
        self.status = status


#: Statuses that are the shop stating a policy rather than something going
#: wrong. 401 and 403 mean "not for you", 404 means "not here" -- and a
#: product page that answers one of those will answer it again tomorrow.
VENDOR_ANSWERS = frozenset({401, 403, 404, 410})


def vendors_answer(exc: Exception) -> bool:
    """Whether a failed fetch is the vendor's decision rather than a fault.

    The distinction earns its keep on the *warning*, not on the fetch: both
    kinds keep the catalog entry and both count towards the run-of-failures
    guard, so a shop that refuses everything is still caught. What changes is
    that a single one of these is *logged* rather than warned.

    Bowman Arms is why. One of their parts kits sits in a category restricted
    to signed-in customers, and their own server says so -- "You Do Not Have
    Permission To Access This Page" -- so every scan warned about it and every
    scan came back PARTIAL. That is a standing decision by a shop, not a fault
    to be alerted about, and a site permanently PARTIAL teaches whoever reads
    the scan list that PARTIAL means nothing.
    """
    return getattr(exc, "status", None) in VENDOR_ANSWERS


#: Intermediates that some vendors' servers fail to send. See the file itself.
EXTRA_INTERMEDIATES = Path(__file__).resolve().parent / "certs" / "extra-intermediates.pem"

_ca_bundle_path: str | None = None


def ca_bundle() -> str:
    """A CA bundle: certifi's trusted roots plus :data:`EXTRA_INTERMEDIATES`.

    A browser fetches a missing intermediate itself, from the address printed
    in the site's certificate, so a shop that sends only its own certificate
    looks fine in one and fails here with "unable to verify the first
    certificate". Clyde Armory is that shop. Adding the same public
    intermediate the browser would download completes the chain to a root
    certifi already trusts -- nothing about verification is relaxed.

    requests wants a file, so the two are written together once per process,
    under a name derived from their content so an upgrade of either gets a new
    file rather than a stale one.
    """
    global _ca_bundle_path
    if _ca_bundle_path and Path(_ca_bundle_path).exists():
        return _ca_bundle_path
    import hashlib
    import tempfile

    import certifi

    roots = Path(certifi.where()).read_bytes()
    extra = EXTRA_INTERMEDIATES.read_bytes() if EXTRA_INTERMEDIATES.exists() else b""
    if not extra:
        _ca_bundle_path = certifi.where()
        return _ca_bundle_path
    digest = hashlib.sha256(roots + extra).hexdigest()[:16]
    target = Path(tempfile.gettempdir()) / f"milsurp-ca-{digest}.pem"
    if not target.exists():
        partial = target.with_suffix(f".{os.getpid()}.tmp")
        partial.write_bytes(roots + b"\n" + extra)
        partial.replace(target)
    _ca_bundle_path = str(target)
    return _ca_bundle_path


class ScrapeContext:
    """Services a scraper is handed for one run.

    Carries the HTTP session, the politeness delay, the progress callback and a
    cancellation flag, so an individual scraper never reaches for global state.
    """

    def __init__(
        self,
        config: Config,
        progress: Callable[[str], None] | None = None,
        should_stop: Callable[[], bool] | None = None,
        needs_detail: Callable[[str], bool] | None = None,
        already_seen: Callable[[str], bool] | None = None,
        last_success_at: datetime | None = None,
        stored_categories: Iterable[str] | None = None,
        email_pages: Iterable[str] | None = None,
        sections_read_at: Mapping[str, datetime] | None = None,
        stored_category: Callable[[str], str | None] | None = None,
    ) -> None:
        self.config = config
        #: Per section, when its listings still up were all last seen together:
        #: the oldest sighting among them, which is when the section was last
        #: read in full. Empty by default; see section_read_at().
        self._sections_read_at: dict[str, datetime] = dict(sections_read_at or {})
        # Answers "which section is this listing stored under?". None by
        # default, so a scraper used standalone treats every listing as new.
        self._stored_category = stored_category or (lambda _key: None)
        #: Pages on this shop's site that its recent marketing email linked to,
        #: for a scraper whose listings only an email can lead to. Empty by
        #: default; see SiteScraper.is_email_page().
        self.email_pages: list[str] = list(email_pages or ())
        self.scraping: ScrapingConfig = config.scraping
        self._progress = progress or (lambda _message: None)
        self._should_stop = should_stop or (lambda: False)
        # Supplied by the scan service; answers "have we already got the full
        # record for this key?" so a scraper can skip detail pages it has
        # already fetched. Defaults to True so a scraper used standalone (in a
        # test, say) still does the full job.
        self._needs_detail = needs_detail or (lambda _key: True)
        #: One robots.txt per site per scan, fetched through this context's own
        #: session so it is asked for under the same identity the rules are
        #: then applied to.
        self.robots = RobotsCache(self._fetch_robots, on_network_failure=self._network_failed)
        #: Every URL whose request got no answer at all, in order, once each.
        #: See note_network_failure().
        self._network_failures: dict[str, None] = {}
        #: Whether app.connectivity found this machine offline at the moment
        #: one of those failures happened. Asked then rather than only when
        #: the scan ends, because a connection that drops for ten minutes in
        #: the middle of a sixteen-minute scan is back by the end of it, and
        #: the sections it cost are just as unread.
        self.went_offline = False
        #: Per host, a pace slower than the one we started with, because the
        #: host asked for it with a 429. See _slow_down().
        self._slowed: dict[str, float] = {}
        #: Hosts that went on refusing after the pace hit its ceiling. Past
        #: that point a 429 is not "you are too fast", because there is no
        #: slower left to go — so retrying it only wastes the run's time.
        self._refusing: set[str] = set()
        # Answers "do we hold any listing whose key starts with this?", for a
        # scraper whose keys are not predictable one at a time. Defaults to
        # False, so a scraper used standalone does the full job.
        self._already_seen = already_seen or (lambda _prefix: False)
        #: When this site last finished a scan successfully, or None if it
        #: never has. A scraper that can ask a vendor "what changed since?"
        #: needs a since; nothing else does.
        self.last_success_at = last_success_at
        #: The section names this site already holds listings under. Empty by
        #: default, so a scraper used standalone reads everything. See
        #: holds_category().
        self.stored_categories: set[str] = set(stored_categories or ())
        #: Sections this run did not read, by the category name they would
        #: have been filed under. See not_read().
        self.unread_categories: set[str] = set()
        #: Exceptions already announced this scan, so the notice appears once
        #: per exception rather than once per photograph.
        self._announced_exceptions: set[tuple[str, tuple[str, ...]]] = set()
        self.warnings: list[str] = []
        #: Set by report_unchanged(); read by the scan service.
        self.unchanged = False
        self._last_request_at = 0.0
        self.session = requests.Session()
        # The standard roots plus the intermediates some vendors forget to
        # send. Verification stays fully on; see ca_bundle().
        self.session.verify = ca_bundle()
        self.session.headers.update(
            {
                "User-Agent": self.scraping.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            }
        )

    # -- progress / control -------------------------------------------------
    def log(self, message: str) -> None:
        """Record a line of progress; surfaced in the scan detail view."""
        self._progress(message)

    def warn(self, message: str) -> None:
        """Record a non-fatal problem; marks the run PARTIAL rather than FAILED."""
        self.warnings.append(message)
        self._progress(f"WARNING: {message}")

    def not_read(self, category: str | None) -> None:
        """Declare that a section was not read this run, and why it matters.

        A scraper must return the *complete* current inventory, because
        anything it omits is treated as de-listed. A section it never opened is
        not an omission in that sense -- it is a gap -- and the difference is
        the whole of what this says.

        J&G Sales is why it exists. One refused robots.txt denied every section
        of their catalog; the stream ended politely with nothing in it, and 64
        listings were de-listed as though the shop had emptied. The reconcile
        now skips a run that read nothing at all, and this covers the smaller
        and sneakier version: five sections refused out of nine, where the run
        looks successful and quietly de-lists the five.

        Passing None does nothing, because a listing with no category cannot be
        protected by naming one.
        """
        if category:
            self.unread_categories.add(category)

    def report_unchanged(self, reason: str) -> None:
        """Declare that the vendor has published nothing new since last time.

        A scraper normally has to return the *complete* current inventory,
        because anything it omits is treated as de-listed. That is the wrong
        contract for a vendor whose catalog is a single scanned flyer replaced
        every month or two: re-deriving forty listings from an unchanged image
        would be minutes of OCR to arrive back exactly where we started, and
        returning nothing instead would de-list the whole catalog.

        Calling this says "I have checked, and there is nothing new" — the run
        finishes successfully having changed nothing, and de-listing is skipped
        for that run.
        """
        self.unchanged = True
        self.log(reason)

    def needs_detail(self, external_key: str) -> bool:
        """True when this listing still needs its detail page fetched.

        Detail pages are one extra request each, so on a catalog of a thousand
        listings this is the difference between a scan that takes minutes and
        one that takes hours.
        """
        return self._needs_detail(external_key)

    def already_seen(self, key_prefix: str) -> bool:
        """True when some listing already stored has a key starting with this.

        For a source whose listings cannot be enumerated without doing the
        expensive work first. Hunter's Lodge derives its whole catalog from one
        scanned page, so the question worth asking before reading it is not
        "have we got listing 37" but "have we read this flyer at all" — and
        since a listing's key is derived from its own text, there is no
        particular key to ask about.
        """
        return self._already_seen(key_prefix)

    def holds_category(self, category: str | None) -> bool:
        """True when this site already has listings filed under this section.

        The question to ask before *skipping* a section on the vendor's word
        that it has not changed. "Unchanged" and "already read" are different
        claims, and a scraper that treats them as the same one will skip a
        section it has never opened -- forever, because a section nobody reads
        never changes either.

        That is not hypothetical. Collectors Firearms grew from two sections to
        nine, and the run after the new ones were added skipped U.S. Military
        Antique Long Guns as "unchanged since the last scan". It was unchanged.
        It was also 132 listings we had never read, and the last successful
        scan predated the section existing as a source at all.

        Empty when nothing is known, which means a scraper used standalone --
        in a test, or on its very first run -- reads every section. That is the
        safe direction: the cost of reading a section twice is time, and the
        cost of never reading one is a gap nobody sees.
        """
        return bool(category) and category in self.stored_categories

    def section_read_at(self, category: str | None) -> datetime | None:
        """When this section was last read in full, or None if never.

        Answered from the *oldest* sighting among the section's listings still
        up, not the newest: a scraper that reads only a section's first few
        pages on most runs keeps the newest sighting fresh every day, and only a
        full read brings the oldest one forward. None for a section with
        nothing stored, which a scraper should take as "read it all now".
        """
        if not category:
            return None
        return self._sections_read_at.get(category)

    def stored_category(self, external_key: str) -> str | None:
        """The section this listing is stored under, or None if it is new here."""
        return self._stored_category(external_key)

    @property
    def stopped(self) -> bool:
        return self._should_stop()

    def check_stop(self) -> None:
        if self.stopped:
            raise ScrapeCanceled("Scan canceled")

    #: How often a wait looks up to see whether it has been canceled. Short
    #: enough that Stop feels immediate, long enough that a five-minute wait is
    #: not a thousand pointless checks.
    STOP_CHECK_SECONDS = 0.25

    def sleep(self, seconds: float) -> None:
        """Wait, but notice being told to stop.

        **Every wait in a scrape goes through here**, because the waits are
        where a scan spends most of its life and a plain ``time.sleep`` is deaf.
        Checkpoint Charlie's is why: they answer 429, the context slows to as
        much as five minutes between requests, and each failed request sleeps
        again between retries. Pressing Stop then did nothing visible for
        several minutes -- the flag was set, the run was simply not looking at
        it until the sleep ended, and by then it had started another request.

        Raises :class:`ScrapeCanceled` as soon as the flag is seen, which is
        the same thing every other cancellation point does, so the scan service
        keeps the work already done and marks the run canceled rather than
        failed.
        """
        # Counted down rather than measured against the clock. Both work in
        # production; only this one works when `time.sleep` is replaced, which
        # is how seven test modules keep retry backoffs instant. Reading the
        # clock instead made those spin until the real wall time caught up --
        # a suite that looked hung, and a core at 100%.
        self.check_stop()
        remaining = seconds
        while remaining > 0:
            nap = min(remaining, self.STOP_CHECK_SECONDS)
            time.sleep(nap)
            remaining -= nap
            self.check_stop()

    # -- HTTP ---------------------------------------------------------------
    def _throttle(self, url: str) -> None:
        """Wait out the politeness delay, or the site's own, whichever is longer.

        A Crawl-delay in robots.txt is the site telling us what it can take.
        Collectors Firearms asks for ten seconds, which turns a pass over their
        catalog from minutes into half an hour — and that is the site's call to
        make, not ours.
        """
        delay = self._delay_for(url)
        if delay <= 0:
            return
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < delay:
            # Interruptible: this is the long one. A host that has asked us to
            # slow to five minutes a request means a scan is asleep almost all
            # of the time, and Stop has to work during it. See sleep().
            self.sleep(delay - elapsed)

    def _delay_for(self, url: str) -> float:
        """The pace to keep with this host: ours, theirs, or the one a 429 set.

        ``cooldown.pace_for`` is the same answer from a previous *process*.
        Without it a scraper that starts after a cooldown expires knows nothing
        about the eight refusals that produced it and opens at full speed,
        which is how checkpointcharlies.com stayed refused for three days.
        """
        return max(
            self.scraping.request_delay,
            self._crawl_delay_for(url),
            self._slowed.get(_host_of(url), 0.0),
            cooldown.pace_for(url),
        )

    def _crawl_delay_for(self, url: str) -> float:
        if not self.scraping.obey_robots:
            return 0.0
        agent = self.scraping.user_agent_for(_host_of(url))
        return self.robots.for_url(url).crawl_delay(agent) or 0.0

    def keep_at_least(self, url: str, seconds: float) -> None:
        """Hold this host to a pace no faster than ``seconds`` for this scan.

        For a site measured to refuse traffic that its own robots.txt says is
        acceptable. Never lowers a pace already set, so it cannot undo a 429.
        """
        host = _host_of(url)
        self._slowed[host] = min(max(self._slowed.get(host, 0.0), seconds), MAX_REQUEST_DELAY)

    def allowed(self, url: str) -> bool:
        """Whether robots.txt permits fetching this URL.

        Public because a scraper often knows a cheaper thing to do than fetch
        and fail — falling back from a query-string API to path pagination,
        say.
        """
        if not self.scraping.obey_robots:
            return True
        if self.robots.for_url(url).allows(url, self.scraping.user_agent_for(_host_of(url))):
            return True
        return self._excepted(url)

    def why_not(self, url: str) -> str:
        """Why :meth:`allowed` said no, in words a scan log can carry.

        Two different answers that used to read the same: robots.txt saying
        no, and robots.txt not being readable at all -- a 429 or a 5xx on the
        file -- which this application also treats as no. Old Steel Arsenal's
        first scans logged "robots.txt disallows" for three catalog pages its
        robots.txt allows; the file itself had been refused.
        """
        if not self.robots.for_url(url).reachable:
            return f"could not read robots.txt for {url}, so it was not fetched"
        return f"robots.txt disallows {url}"

    def _excepted(self, url: str) -> bool:
        """Whether a configured exception covers a URL robots.txt refuses.

        Announced the first time each exception is used in a scan, through the
        progress log as well as the server log, so it appears in the scan the
        operator is actually reading rather than only in a file nobody opens.
        It is deliberately not a warning: a warning makes the site PARTIAL, and
        this is a decision somebody made on purpose, not a fault.
        """
        for exception in self.scraping.robots_exceptions:
            if not exception.covers(url):
                continue
            token = (exception.host, exception.prefixes)
            if token not in self._announced_exceptions:
                self._announced_exceptions.add(token)
                message = (
                    f"robots.txt disallows {'/'.join(exception.prefixes)} on "
                    f"{exception.host}; a configured exception overrides it. "
                    f"Reason: {exception.reason}"
                )
                log.info(message)
                self._progress(message)
            return True
        return False

    def _agent_header(self, url: str) -> dict[str, str]:
        """The User-Agent for this host, when it is not the session's default.

        Empty for every host without an override, so the session's own header
        stands. See ScrapingConfig.user_agent_overrides.
        """
        agent = self.scraping.user_agent_for(_host_of(url))
        return {} if agent == self.scraping.user_agent else {"User-Agent": agent}

    @property
    def network_failures(self) -> list[str]:
        """The URLs this scan could not reach at all, robots.txt included."""
        return list(self._network_failures)

    def note_network_failure(self, url: str, exc: BaseException | None) -> bool:
        """Record ``exc`` against ``url`` if it got no answer; say whether it did.

        Called by the HTTP layer on every failed attempt, and by a scraper
        that catches a browser error it means to survive -- so a scan that
        carries on past an outage still knows it happened.
        """
        if not is_network_failure(exc):
            return False
        self._network_failed(url)
        return True

    def _network_failed(self, url: str) -> None:
        self._network_failures.setdefault(url, None)
        # Cached for a minute, so a long outage costs one probe a minute, and
        # a healthy connection answers in the time of one TCP handshake.
        if not self.went_offline and not connectivity.internet_reachable():
            self.went_offline = True

    def _fetch_robots(self, url: str) -> requests.Response:
        """Fetch a robots.txt, without consulting robots.txt about it."""
        return self.session.get(
            url, timeout=self.scraping.request_timeout, headers=self._agent_header(url)
        )

    def get(self, url: str, **kwargs: Any) -> requests.Response:
        """GET with politeness delay and retries on transient failures."""
        return self._request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> requests.Response:
        """POST, under every rule a GET is: robots.txt, the cooldown register,
        the request delay, the retries and the 429 handling.

        For the one kind of read a shop answers only to a POST: BigCommerce's
        ``/remote/v1/product-attributes/<id>``, which is how its own product
        page learns what a chosen option costs and whether it is in stock --
        a question asked, not an order placed. Nothing here posts anything
        that changes a shop's state.
        """
        return self._request("POST", url, **kwargs)

    def _request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        if not self.allowed(url):
            raise Disallowed(url, reachable=self.robots.for_url(url).reachable)

        # Somebody — possibly another process — was told to go away by this
        # host recently. Waiting it out inside a scan would stall the run for
        # up to an hour, so this fails and lets the caller decide: a catalog
        # page ends the section, a product page costs that listing its gallery.
        resting = cooldown.paused_for(url)
        if resting > 0:
            raise HostResting(url, resting)
        timeout = kwargs.pop("timeout", self.scraping.request_timeout)
        # Fewer tries for a request whose caller would rather move on: a
        # product page a shop has started refusing (added for DeLeon RX's
        # storefront, 2026-10-21; the shop was removed on 2026-11-16).
        attempts = int(kwargs.pop("retries", None) or self.scraping.max_retries)
        # Taken once, outside the retry loop, so a retry sends the same thing.
        headers = {**self._agent_header(url), **(kwargs.pop("headers", None) or {})}
        last_error: Exception | None = None
        for attempt in range(attempts):
            self.check_stop()
            self._throttle(url)
            try:
                response = self.session.request(
                    method, url, timeout=timeout, headers=headers, **kwargs
                )
                self._last_request_at = time.monotonic()
                if response.status_code == TOO_MANY_REQUESTS:
                    self._slow_down(url, response)
                    if _host_of(url) in self._refusing:
                        # Only *now* is it worth telling the other processes.
                        #
                        # A single 429 means "slow down", and this context
                        # already knows how to do that on its own. Publishing a
                        # cooldown on the first one would have a scan abandon a
                        # whole vendor over a hiccup. Being refused at the
                        # slowest pace available is a different statement, and
                        # it is the one worth sharing — it is what a scheduler
                        # starting in a minute, or a `make photos` run, needs
                        # to know before it walks into the same wall.
                        cooldown.refused(
                            url,
                            f"{TOO_MANY_REQUESTS} at the slowest pace available",
                            _retry_after(response),
                        )
                        # Already as slow as this context goes, and still
                        # refused. Fail now rather than sleeping through three
                        # more attempts at a pace that has been shown not to
                        # help.
                        raise ScrapeError(
                            f"{method} {url}: {TOO_MANY_REQUESTS} at the slowest pace available "
                            f"({self._delay_for(url):.0f}s between requests). The site is "
                            f"refusing this request rather than asking us to slow down."
                        )
                response.raise_for_status()
            except requests.RequestException as exc:
                last_error = exc
                self._last_request_at = time.monotonic()
                self.note_network_failure(url, exc)
                if attempt < attempts - 1:
                    self.sleep(self._backoff(url, exc, attempt))
            else:
                # It answered, so whatever it was refusing before, it is not
                # refusing now. Without this the flag outlives the condition
                # and a much later 429 — a real rate limit, arriving after an
                # hour of successful requests — would fail on the first ask
                # instead of being given the chance to slow down.
                self._refusing.discard(_host_of(url))
                cooldown.succeeded(url)
                return response
        raise ScrapeError(
            f"{method} {url} failed after {attempts} attempts: {last_error}",
            status=getattr(getattr(last_error, "response", None), "status_code", None),
        )

    def _backoff(self, url: str, error: Exception, attempt: int) -> float:
        """How long to wait before trying again.

        A rate limit and a flaky server want opposite things. A 500 usually
        clears on the next request, so a second or two is right. A 429 is the
        site saying we are asking too often, and retrying it in a second or two
        is asking too often again — so it waits at least the new, slower pace
        this context has just adopted, and honors Retry-After when the site
        gives one.
        """
        response = getattr(error, "response", None)
        if response is not None and response.status_code == TOO_MANY_REQUESTS:
            stated = _retry_after(response)
            return max(stated or 0.0, self._delay_for(url)) * (attempt + 1)
        return self.scraping.request_delay * (attempt + 1) + 1.0

    def _slow_down(self, url: str, response: requests.Response) -> None:
        """Take a 429 as a standing instruction, not a one-off.

        Collectors Firearms publishes ``Crawl-delay: 10`` and still returned
        429 after sixteen minutes at exactly that pace — their limiter counts
        over a window that ten seconds a request eventually fills. Retrying the
        one request and carrying on at the same rate walks straight back into
        it, so the pace for the rest of the scan slows instead, doubling with
        each further refusal.

        It is never reset. A scan that has been told to slow down twice has no
        business speeding up again before it ends.
        """
        host = _host_of(url)
        current = self._slowed.get(host) or max(
            self.scraping.request_delay, self._crawl_delay_for(url)
        )
        stated = _retry_after(response)
        if current >= MAX_REQUEST_DELAY:
            # It was already at the ceiling before this refusal, so slowing
            # down is no longer an available response.
            self._refusing.add(host)
        slower = min(max(current * 2, stated or 0.0, MIN_BACKOFF_AFTER_429), MAX_REQUEST_DELAY)
        self._slowed[host] = slower
        # Every 429, not only the last straw: a shop on a hosted platform
        # refusing at all is the evidence platform_rest counts, and when the
        # platform is the one limiting this address, the first request of a
        # scan is already refused (Shopify, 2026-11-03).
        if platform_rest.saw_429(url):
            self.warn(f"{host} is on a platform now resting for a week; see the Sites page")
        self.warn(
            f"{host} returned 429; slowing to one request every {slower:.0f}s"
            + (f" (it asked for {stated:.0f}s)" if stated else "")
        )

    def get_text(self, url: str, *, encoding: str | None = None, **kwargs: Any) -> str:
        """The response as text, in ``encoding`` when the caller knows it.

        Otherwise the encoding is guessed from the bytes, which is right for
        the shops that mislabel their pages and slow on a large document:
        the guess reads all of it. Locked & Loaded's 42 MB price feed, which
        declares UTF-8, says so (2026-11-18).
        """
        response = self.get(url, **kwargs)
        response.encoding = encoding or response.apparent_encoding or response.encoding or "utf-8"
        return response.text

    def close(self) -> None:
        self.session.close()


#: The status that means "you are asking too often".
TOO_MANY_REQUESTS = 429

#: Where a 429 puts the pace when the site does not say. Ten seconds was not
#: enough for the shop this was written for, and it is the slowest Crawl-delay
#: any of them publish.
MIN_BACKOFF_AFTER_429 = 30.0

#: However insistent a site is, a scan that would take days is not a scan. Past
#: this the run should fail and say so rather than crawl on invisibly.
MAX_REQUEST_DELAY = 300.0


def _host_of(url: str) -> str:
    return urlparse(url).netloc.lower()


def _retry_after(response: requests.Response) -> float | None:
    """The Retry-After header in seconds, if the site sent a usable one."""
    raw = (response.headers.get("Retry-After") or "").strip()
    if not raw:
        return None
    try:
        return max(float(raw), 0.0)
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max((when - datetime.now(UTC)).total_seconds(), 0.0)


class HostResting(ScrapeError):
    """This host asked to be left alone and the time is not up yet.

    A subclass of ScrapeError so every existing handler already does something
    sensible with it — the storefront walks fall back to the catalog, and a
    scan reports PARTIAL rather than pretending it read everything.

    **The type is load-bearing and not only the message.** The canary reports a
    resting host as RESTING rather than BROKE, and the scan service reads
    ``seconds`` to decide when to come back — so a scraper that has given up
    because of the register must raise *this*, not a plain ScrapeError carrying
    a sentence about it. Checkpoint Charlie's is why that is written down: the
    WooCommerce walk raised ScrapeError when every one of its thirteen sections
    was skipped, and a shop nobody had asked anything was reported broken every
    night for a week.

    ``detail`` replaces the generic sentence where the caller knows more about
    what was given up -- how many sections, and that nothing was de-listed.
    """

    def __init__(self, url: str, seconds: float, detail: str | None = None) -> None:
        self.seconds = seconds
        super().__init__(
            detail
            or (
                f"{_host_of(url)} asked to be left alone; {seconds:.0f}s still to wait "
                f"before anything asks it for {url}"
            )
        )


class Disallowed(ScrapeError):
    """robots.txt forbids this URL, or could not be read to find out.

    A subclass of ScrapeError so an unguarded fetch fails the scan loudly
    rather than being mistaken for an empty catalog, and a type of its own so a
    scraper with an alternative route can catch just this.

    The two cases behave identically -- both refuse the request, because a rule
    we could not read is not a rule we may ignore -- and read very differently
    in a warning. Saying "robots.txt disallows" when the file was never fetched
    sends whoever reads the scan log looking for a rule that does not exist,
    which is exactly what one dropped connection did to a SARCO run.
    """

    def __init__(self, url: str, *, reachable: bool = True) -> None:
        super().__init__(
            f"robots.txt disallows {url}"
            if reachable
            else f"could not read robots.txt for {url}, so it was not fetched"
        )
        self.url = url
        #: Whether the rules were actually read. False means we never found out.
        self.reachable = reachable


class ScrapeCanceled(ScrapeError):
    """Raised when an operator stops a run mid-flight."""


@dataclass(frozen=True)
class PriceCheck:
    """What a single-listing re-read found. See SiteScraper.check_price."""

    price: float
    #: Whether the shop's own structured data says it cannot be bought. Read
    #: from the same node as the price, so it costs nothing extra -- and a
    #: watched rifle selling is the thing its watcher most needs to know.
    sold_out: bool = False


class SiteScraper(abc.ABC):
    """Base class for a vendor scraper."""

    #: Stable identifier; binds the ``sites`` row to this class. Never rename.
    slug: str = ""
    #: Display name shown in the UI.
    name: str = ""
    #: Vendor home page.
    base_url: str = ""
    #: One-line description for the admin site list.
    description: str = ""
    #: True when a headless browser is required (Selenium + Chrome).
    requires_browser: bool = False
    #: The hosted platform that answers for this shop ("Shopify"), or None for
    #: a shop on its own server. Two shops on one platform refused inside a
    #: day rest the whole platform for a week; see
    #: :mod:`app.services.platform_rest`. Set on the platform's base class.
    platform: str | None = None
    #: Seconds the canary (:mod:`app.services.canary`) gives this shop before
    #: calling it a timeout, for a shop whose first listing cannot arrive
    #: inside the default. None takes the default. A shop that is merely slow
    #: today does not need this; one that is slow by construction does.
    canary_budget: float | None = None
    #: Pictures this shop puts on its listings that are not of the gun, as
    #: 16-hex-digit difference hashes (:func:`app.services.image_store.
    #: difference_hash`). A photo that looks like one of these is moved to the
    #: end of its listing's gallery, so the first picture a reader sees is the
    #: gun. Kept, not deleted: it is still what the shop published.
    demoted_images: tuple[str, ...] = ()
    #: What the shop sells: "used" (the default: the surplus, antique and
    #: trade-in dealers this application was built for), "new", or "mixed".
    #: How a listing is filed new or used where it says nothing itself; see
    #: app.services.newness. 2026-10-20.
    sells: str = "used"
    #: Where a person signs up for this vendor's marketing email, for the Sites
    #: card's mailing-list link. The notification account is subscribed to
    #: these so the inbox reader (ROADMAP, "Vendor mailing lists") hears about
    #: sales before a scan would.
    #:
    #: **Every scraper declares it, even as None**, and a test enforces that: it
    #: is part of adding a vendor, the same as ``base_url``. Found by reading
    #: the shop's own page, never guessed. Often that is the home page, whose
    #: footer carries the form or whose button opens a popup.
    newsletter_url: str | None = None
    #: How to sign up at ``newsletter_url``, or, when it is None, why there is
    #: none. Required whenever the URL alone does not say it: "Footer form on
    #: the home page", "Popup (Klaviyo)", "No signup found on the site".
    newsletter_note: str = ""
    #: Domains this vendor's marketing email comes from besides its own, for
    #: the inbox reader. Rarely needed: a shop sending through a shared
    #: mailing service still names itself in Reply-To or in the address (see
    #: :mod:`app.services.inbox`). For one whose mail says neither.
    newsletter_sender_domains: tuple[str, ...] = ()
    #: What this shop charges to ship one firearm to the buyer's dealer, as
    #: its own policy page states it -- a long gun and a handgun, which often
    #: differ. None where the page says "calculated at checkout" or says
    #: nothing: a guessed shipping charge added to a price would be a number
    #: nobody quoted. Read from the page named in ``shipping_source``; an
    #: administrator can override either figure on the site without a
    #: release. See app.services.delivered.
    shipping_long_gun: float | None = None
    shipping_handgun: float | None = None
    #: The policy in a line -- "Flat $35 per firearm; free over $1,500" -- and
    #: where it was read, so a reader can check it.
    shipping_note: str = ""
    shipping_source: str | None = None
    #: What a listing of this shop's with no price says in place of "Call for
    #: price". For a shop that publishes no prices to this application at all
    #: -- Military Heritage loads them from an API its robots.txt rules out --
    #: "call" is the wrong advice: the price is on their site.
    unpriced_label: str | None = None
    #: Whether this vendor's descriptions are prose about the listing they
    #: belong to. Nearly always true, and false for a source where the text
    #: bleeds: Hunter's Lodge derives its whole catalog from one scanned page,
    #: so a listing's "description" carries whatever was printed beside it.
    #: That is fine to read and useless to derive facts from — it filed hand-
    #: woven blankets under 8mm Mauser and put a Japanese Arisaka in Sweden.
    #:
    #: Only the *derived* fields honor this. The description is still stored,
    #: still shown and still read by the rifle/handgun rules; it is only barred
    #: from being treated as evidence about this listing's caliber, country,
    #: maker and condition.
    descriptions_are_reliable: bool = True
    #: The largest share of this site's active listings one scan may de-list
    #: before the scan stops and asks. A normal scan de-lists a few percent --
    #: measured across 42 dev scans, nothing above 13% that was not a failure
    #: or a scraper being rewritten -- so a scan that would remove a third of a
    #: catalog has far more likely stopped *reading* it: a changed page layout,
    #: a refused section, a selector that matches half the cards. None switches
    #: the guard off, for a source that replaces its whole catalog at once --
    #: Hunter's Lodge, whose every new flyer is a new set of listings.
    max_delist_share: float | None = 0.3
    #: Whether this scraper ever hands over caliber, country or maker as the
    #: vendor's own. Most never do -- the values on their rows come from the
    #: rules and the armory -- and saying so lets a scan attribute a stored
    #: value of unknown origin to whichever of those reproduces it, which is
    #: what a later rule fix needs before it may touch it. **Set it True on any
    #: scraper that fills one of those three fields**, or the vendor's word
    #: could be mistaken for ours. ``test_states_facts`` checks the source.
    states_facts: bool = False
    #: Default cadence for a freshly seeded site row, in minutes.
    default_interval_minutes: int = 1440

    def is_email_page(self, url: str) -> bool:  # noqa: ARG002 - a hook; see Empire Arms
        """Whether this is a page of listings that only the shop's email leads to.

        For a shop that publishes listings on a page nothing on its site links
        to, and says where in an email: Empire Arms' dated "New Stuff" lists.
        The inbox reader asks this of each link, to scan the shop at once
        rather than at its next turn; the scan service hands a scan the pages
        recent email linked (as ``ctx.email_pages``), and the scraper decides
        which of them are still current enough to read.

        Listings stored from such a page are expected to go when the page
        does, so they are not counted against :attr:`max_delist_share`.
        """
        return False

    @abc.abstractmethod
    def scrape(self, ctx: ScrapeContext) -> Iterable[ScrapedItem]:
        """Yield or return every listing currently on the vendor's site.

        Anything omitted from the result is treated as de-listed, so a scraper
        must return the *complete* current inventory, not a delta. Raise
        :class:`ScrapeError` to fail the run; call ``ctx.warn()`` for problems
        that should downgrade it to PARTIAL instead.

        **Prefer a generator for anything slow.** The scan service consumes
        this lazily and commits in batches, so a scraper that yields keeps
        whatever it has already produced when a scan is interrupted, while one
        that builds a list and returns it at the end loses the lot. On a
        sixteen-minute catalog that is the whole difference between resuming
        and starting over.

        A key may be yielded **more than once**; the last version wins, exactly
        as a re-scrape would. That is what lets a scraper emit a cheap listing
        from the catalog grid straight away and then emit it again once an
        expensive detail fetch has filled in the description and gallery.

        De-listing only happens when this iterable is exhausted normally, so an
        interrupted scrape can never mark the listings it never reached as
        gone.
        """

    def check_price(
        self,
        ctx: ScrapeContext,
        url: str,
        *,
        key: str | None = None,  # noqa: ARG002 - the generic layers read the URL; see the docstring
    ) -> PriceCheck | None:
        """This one listing's price and availability, without scanning the shop.

        ``key`` is the listing's ``external_key``, and the generic layers below
        ignore it: a shop that gives every listing its own page has already
        said which one it means by the URL. It is here for the shops that do
        not. Two of them put their whole catalog on one page -- the URL is
        ``rifles.htm`` for every rifle -- so the key is the only thing that
        says *which* rifle, and a check that could not tell would happily mail
        somebody another listing's price.

        For the watchlist poller: a watched listing is re-read every couple of
        hours, where its site's catalog is scanned daily. Twenty listings is
        forty requests an hour against shops that take thousands during a
        scan, so the cost is negligible -- but only because it is *one page*,
        which is what this method is for.

        **Two generic layers, in order of how much they say.** schema.org
        first: twelve of the twenty-eight shops publish a Product/Offer node,
        and measured against a live page from each, every price matched what
        the scan had stored, exactly. Then the Open Graph and microdata meta
        tags, which five more publish -- less, because they carry no
        availability, and enough, because a price is what an alert is waiting
        on.

        WooCommerce's own price markup last, which reaches two shops neither of
        the others does -- including Royal Tiger, whose catalog needs a
        headless browser while its product pages are ordinary server-rendered
        WooCommerce.

        Whether a shop publishes any of them turns out to depend on the *theme*
        rather than the platform: six BigCommerce shops publish schema.org and
        a seventh publishes only the meta tag; Royal Tiger is not registered as
        a WooCommerce shop at all and serves WooCommerce product pages. That is
        why all three layers live on the base class rather than on each
        platform, and a platform with something better (Shopify's per-product
        JSON) overrides them.

        Returns None when the page says nothing this can read, which is the
        honest answer for the shops that publish no structured price. The
        poller skips those and they keep the freshness their scan gives them;
        it does not guess from the markup, because a wrong price here mails
        somebody about a rifle that is not on offer.
        """
        soup = BeautifulSoup(ctx.get_text(url), "html.parser")
        node = product_json_ld(soup)
        if node is not None:
            offer = offer_of(node)
            stated = offer.get("price")
            price = parse_price(str(stated)) if stated is not None else None
            if price is not None:
                return PriceCheck(price=price, sold_out=is_sold_out(node))
        return meta_price(soup) or woocommerce_price(soup)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<{type(self).__name__} slug={self.slug!r}>"


# ---------------------------------------------------------------------------
# Parsing helpers shared by scrapers
# ---------------------------------------------------------------------------
_WS_RE = re.compile(r"\s+")
#: Characters with no width that are not whitespace to Python: a byte-order
#: mark Antique Weapon Store's titles begin with (2026-10-24), and the
#: zero-width space and word joiner a pasted title can carry.
_ZERO_WIDTH = re.compile("[\ufeff\u200b\u2060]")
_PRICE_RE = re.compile(r"[\d][\d,]*(?:\.\d{1,2})?")


def normalize_whitespace(text: str) -> str:
    return _WS_RE.sub(" ", _ZERO_WIDTH.sub("", (text or "").replace("\xa0", " "))).strip()


#: Elements whose text is code, not prose. ``get_text()`` returns their
#: contents like any other node, which is how 47 Apex Gun Parts listings came to
#: have a Magento Page Builder stylesheet where their description should be:
#: ``#html-body [data-pb-style=TWCLXS0]{justify-content:flex-start;…``. Every
#: platform here flattens a description the same way, so every one of them had
#: the same hole.
_NOT_PROSE = ("style", "script", "noscript", "template")

#: The schema.org states that mean "you cannot buy this today".
#:
#: ``SoldOut`` is the one that matters most here and the one a plain
#: ``OutOfStock`` check misses. ``Discontinued`` is included because a vendor
#: who marks a collectible that way is saying the same thing.
_UNAVAILABLE = ("OutOfStock", "SoldOut", "Discontinued")

#: The words a shop writes on a card or a banner to say the same thing.
#:
#: Here rather than in one platform's module because two of them need it and a
#: second copy is a second chance to disagree: BigCommerce reads it out of a
#: card's stock label, Magento out of its stock flag. Both scope it to that
#: element and never search a whole card -- a title is free to contain "sold"
#: in a sentence about something else.
SOLD_OUT_TEXT = re.compile(r"\bsold\b|out of stock|no longer available", re.I)


def product_json_ld(soup: BeautifulSoup) -> dict[str, Any] | None:
    """The schema.org Product node on a product page, if the shop publishes one.

    Not a platform's idea: any storefront may emit it, and three of the four
    here do. It is preferred over reading markup because it is the shop's own
    description of the product rather than the theme's arrangement of it -- and
    a theme is exactly the thing that differs between two shops on the same
    platform.
    """
    for tag in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(tag.string or "")
        except (ValueError, TypeError):
            # Someone else's malformed block is not this scraper's problem.
            continue
        for node in data if isinstance(data, list) else [data]:
            if isinstance(node, dict) and node.get("@type") == "Product":
                return node
    return None


def offer_of(node: dict[str, Any] | None) -> dict[str, Any]:
    """The Offer inside a Product node, whether it is one or a list of them."""
    offers = (node or {}).get("offers") or {}
    if isinstance(offers, list):
        offers = next((o for o in offers if isinstance(o, dict)), {})
    return offers if isinstance(offers, dict) else {}


#: Where a shop states its price outside schema.org, most specific first.
#:
#: Open Graph's ``product:price:amount`` is what four of these publish and is
#: unambiguous. ``og:price:amount`` is the older spelling of the same thing.
#: The microdata ``itemprop="price"`` is last because it is the loosest -- a
#: page may carry several, and the first is not reliably the product's -- but
#: gunprime publishes nothing else, so it earns a place at the end.
_META_PRICE_SOURCES = (
    ('meta[property="product:price:amount"]', "content"),
    ('meta[property="og:price:amount"]', "content"),
    ('meta[itemprop="price"]', "content"),
)


def meta_price(soup: BeautifulSoup) -> PriceCheck | None:
    """A price from the page's meta tags, when there is no schema.org node.

    No availability comes with it -- these tags carry a number and nothing
    else -- so ``sold_out`` is False rather than unknown. That is the safe way
    round: a watched listing wrongly marked sold is retired from the poller and
    from its watcher's attention, where a missed sale is caught by the next
    catalog scan.
    """
    for selector, attribute in _META_PRICE_SOURCES:
        tag = soup.select_one(selector)
        if tag is None:
            continue
        price = parse_price(str(tag.get(attribute) or ""))
        if price is not None:
            return PriceCheck(price=price, sold_out=False)
    return None


#: WooCommerce renders every price in a span of this class, whatever the theme
#: puts around it. Distinctive enough to be a reliable signal on its own: a
#: page carrying it is a WooCommerce product page.
_WOO_PRICE = "span.woocommerce-Price-amount"

#: Where the product's own price is, most specific first. WooCommerce's
#: standard product template puts it in ``.summary``/``.entry-summary``, and
#: ``p.price`` is the element itself.
_WOO_PRODUCT_SCOPES = (
    "div.summary.entry-summary",
    "div.entry-summary",
    "div.summary",
    "p.price",
)

#: WooCommerce's own words for "out of stock", as the theme prints them.
_WOO_SOLD = re.compile(r"\bout of stock\b|\bsold\s*out\b", re.I)


def woocommerce_price(soup: BeautifulSoup) -> PriceCheck | None:
    """A price from WooCommerce's own markup, for shops that publish nothing.

    The last generic layer, and it covers two shops neither of the others
    reaches -- including Royal Tiger, whose *catalog* needs a headless browser
    while its product pages are ordinary server-rendered WooCommerce. A poll
    that can read those without starting Chrome is the difference between
    polling that shop and not.

    **The sale case is the whole of the care here.** A discounted product
    renders the old price in ``<del>`` and the new one in ``<ins>``, both in
    spans of the same class -- so taking the first match reports the price the
    shop is *not* charging, which for a watcher waiting on a number is the one
    mistake that matters. ``<ins>`` wins where there is one, and anything
    inside ``<del>`` is passed over.
    """
    # Scoped to the product summary, never the whole page. A WooCommerce theme
    # renders a mini-cart in its header using the very same class, and an empty
    # one reads "$0.00" -- which is what Royal Tiger returned the first time
    # this ran against it. A zero would have looked like the largest price drop
    # in the catalog and mailed every watcher of that rifle.
    scope = None
    for selector in _WOO_PRODUCT_SCOPES:
        scope = soup.select_one(selector)
        if scope is not None:
            break
    tags = (scope or soup).select(_WOO_PRICE)
    if not tags:
        return None
    # The new price, where the shop is showing both.
    for tag in tags:
        if tag.find_parent("ins") is not None:
            price = _woo_amount(tag)
            if price is not None:
                return PriceCheck(price=price, sold_out=_woo_sold_out(soup))
    for tag in tags:
        if tag.find_parent("del") is not None:
            continue
        price = _woo_amount(tag)
        if price is not None:
            return PriceCheck(price=price, sold_out=_woo_sold_out(soup))
    return None


def _woo_amount(tag: Tag) -> float | None:
    """A price from one span, refusing zero.

    Nothing here is free, so a zero is a cart total, a placeholder, or a theme
    rendering a variable product before a variant is chosen. Reporting one
    would be the largest price drop this application has ever seen, and it
    would be mailed to whoever asked to be told.
    """
    price = parse_price(tag.get_text(" ", strip=True))
    return price if price else None


def _woo_sold_out(soup: BeautifulSoup) -> bool:
    """Whether the theme is printing a stock notice that says so.

    Read from the stock element only, not the whole page: "out of stock" occurs
    in a shop's own prose often enough -- a shipping notice, a related-products
    heading -- that searching the document would retire live listings.
    """
    stock = soup.select_one("p.stock, .stock")
    return bool(stock and _WOO_SOLD.search(stock.get_text(" ", strip=True)))


def is_sold_out(node: dict[str, Any] | None) -> bool:
    """Whether the shop's own structured data says this cannot be bought.

    False when the shop says nothing, which is the honest answer: "no
    availability published" is not "in stock", but marking a listing sold on
    silence would de-list a whole catalog the first time a theme dropped the
    field.
    """
    availability = str(offer_of(node).get("availability") or "")
    return any(state in availability for state in _UNAVAILABLE)


#: Text that is code rather than prose: a stylesheet, a script, or tags that
#: survived. Used to decide whether a description a shop handed over is worth
#: keeping -- see is_prose() -- and by ``milsurp refetch-details`` to find the
#: listings already stored with one.
NOT_PROSE_TEXT = re.compile(
    r"#html-body|data-pb-style"
    r"|\{[^{}]{0,200}:[^{}]{0,200};"
    r"|</[a-zA-Z][a-zA-Z0-9]*\s*>"
    r"|\bfunction\s*\(|\bvar\s+\w+\s*=|\bdocument\.getElement",
)


def is_prose(text: str | None) -> bool:
    """Whether a description reads as words rather than as code.

    Apex Gun Parts publish a schema.org ``description`` that is Magento's
    *meta* description: auto-generated from a Page Builder layout, truncated at
    120 characters, and so always the opening of its stylesheet --
    ``#html-body [data-pb-style=I4K3LY4]{justify-content:flex-start;…`` -- with
    the real description only in the markup. There is no ``<style>`` element to
    drop; the field simply is not prose, and something else has to answer.
    """
    if not text or not text.strip():
        return False
    return NOT_PROSE_TEXT.search(text) is None


#: Something that still looks like markup after one flattening pass. That
#: happens when a shop escapes its own HTML twice -- Classic Firearms have one
#: description ending ``&amp;nbsp;&lt;/span&gt;&lt;/p&gt;``, which decodes to
#: literal ``</span></p>`` *text* rather than to tags.
_STILL_MARKUP = re.compile(r"</[a-zA-Z][a-zA-Z0-9]*\s*>|<[a-zA-Z][a-zA-Z0-9]*(?:\s[^<>]*)?/?>")


def text_of(node: Tag | BeautifulSoup) -> str:
    """The readable text of one element, without the code inside it.

    Works on a copy: a scraper may read the same node twice (a price, then a
    description), and a helper that quietly empties the tree it was handed is
    a trap for whatever runs next.
    """
    clone = BeautifulSoup(str(node), "html.parser")
    for tag in clone.find_all(_NOT_PROSE):
        tag.decompose()
    return normalize_whitespace(clone.get_text(" ", strip=True))


def flatten_html(markup: str | None) -> str:
    """A block of description HTML as the plain text a reader wants.

    Used by every platform that receives a description as markup -- Shopify's
    ``body_html``, WooCommerce's Store API ``description``, Searchanise's
    ``description``, Magento's JSON-LD -- so that they all get the same answer
    to the same question.

    Flattens twice at most. The second pass is for a shop that escaped its own
    markup twice, where decoding the entities leaves tags behind as text; it is
    guarded on the text still looking like markup, so ordinary prose containing
    a ``<`` is not put through it.
    """
    if not markup or not markup.strip():
        return ""
    text = text_of(BeautifulSoup(markup, "html.parser"))
    if _STILL_MARKUP.search(text):
        text = text_of(BeautifulSoup(text, "html.parser"))
    return text


def parse_price(text: str | None) -> float | None:
    """Pull a dollar amount out of noisy markup text.

    Returns ``None`` for "Call for price", empty strings and anything that does
    not contain a number.

    **Zero is absence, not a price.** Shops publish ``$0.00`` for a listing
    nobody has priced yet -- a restricted item sold on enquiry, a frame listed
    unavailable -- and the two shops caught doing it here also marked those
    listings out of stock. Storing zero would be worse than storing nothing:
    nothing is understood everywhere as "no price", while zero is a number, and
    it flows into the deal comparison and the watchlist as the best offer
    anyone has ever made.
    """
    if not text:
        return None
    match = _PRICE_RE.search(text.replace("\xa0", " "))
    if not match:
        return None
    try:
        price = float(match.group(0).replace(",", ""))
    except ValueError:
        return None
    return price if price > 0 else None
