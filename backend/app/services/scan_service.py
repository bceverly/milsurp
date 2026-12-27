"""Runs a site's scraper and reconciles the result into the database.

One public entry point, :func:`run_scan`, which is what the scheduler, the admin
"Scan now" button and the CLI all call. It owns the whole lifecycle of a scan:

1. Open a ``ScanRun`` row in RUNNING state so the UI can show it immediately.
2. Drive the scraper, streaming progress lines into that row.
3. Upsert every returned listing, appending price history only on real changes.
4. Mark anything the scraper did not return as de-listed.
5. Download photos for listings that do not have them yet.
6. Close the run out as SUCCESS, PARTIAL, FAILED or CANCELED.

Only one scan per site runs at a time; a second request for a busy site is
rejected rather than queued, since scans are idempotent and the next tick will
pick it up anyway.
"""

from __future__ import annotations

import os
import secrets
import socket
import threading
import time
import traceback
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta

from sqlalchemy import case, delete, func, select, update
from sqlalchemy.orm import Session

from .. import connectivity
from ..config import Config, get_config
from ..database import session_scope
from ..models import (
    Item,
    ItemPhoto,
    PriceHistory,
    ScanRun,
    ScanStatus,
    Site,
    VendorEmail,
    VendorEmailLink,
    as_utc,
    utcnow,
)
from ..scrapers import (
    HostResting,
    ScrapeCanceled,
    ScrapeContext,
    ScrapedItem,
    ScrapeError,
    get_scraper,
    get_scraper_class,
)
from . import (
    antique,
    armory,
    arsenals,
    blackpowder,
    boilerplate,
    carry,
    classify,
    cooldown,
    curio,
    discovery,
    flyer_alert,
    manufacturers,
    newness,
    overrides,
    platform_rest,
    provenance,
    scanalerts,
    suppressors,
    traits,
    unwanted,
    variants,
)
from .image_store import ImageStore, StoredImage, difference_hash, looks_like

#: Progress lines kept per run. Enough to debug a scrape without unbounded growth.
MAX_LOG_LINES = 500

#: How often to report progress in the scan log. Not how often to commit.
LOG_EVERY = 25

#: How often to say so in the log. Not how often to commit: see below.
LOG_EVERY_PHOTO = 50

#: Stop asking for a photograph after this many failures.
#:
#: A queued photo is a row with no file, so a URL that can never work looks
#: exactly like one not reached yet. Without a ceiling it is retried on every
#: scan for the life of the listing. Three is enough to ride out a bad
#: afternoon — the downloader already retries a 429 within a single attempt —
#: and small enough that a dead URL stops costing anything quickly.
MAX_PHOTO_ATTEMPTS = 3

#: Room for a sentence, not a traceback.
PHOTO_ERROR_CHARS = 500


#: Which sites are being scanned by *this* process, and how to ask them to
#: stop. A separate process — the CLI, say — has its own registry and cannot
#: see this one, which is why reap_stale_runs() treats a RUNNING row it does
#: not recognize as orphaned.
_lock = threading.Lock()

_running: dict[int, int] = {}

_cancel_flags: dict[int, threading.Event] = {}


#: The photo queue, claimed by whoever is draining it.
#:
#: One at a time, whatever the scope. Two drains would be working the same
#: rows and the same host cooldowns, so each would spend its budget being told
#: to wait by pauses the other had just earned -- and the count of photographs
#: fetched would mean nothing, because a row the first had already attempted
#: looks identical to one the second has not reached. A site's own drain and
#: the all-sites drain overlap completely, so the guard does not distinguish
#: them.
_photo_runs: set[int | None] = set()


class ScanBusy(RuntimeError):
    """A scan for this site is already in flight."""


def photos_running() -> bool:
    """Whether anything in this process is draining the photo queue."""
    with _lock:
        return bool(_photo_runs)


def begin_photo_run(site_id: int | None) -> bool:
    """Claim the photo queue. False when somebody already has it.

    Claimed here rather than inside the worker thread so the caller can answer
    the request with a refusal instead of accepting it and failing out of
    sight.
    """
    with _lock:
        if _photo_runs:
            return False
        _photo_runs.add(site_id)
        return True


def end_photo_run(site_id: int | None) -> None:
    with _lock:
        _photo_runs.discard(site_id)


def detail_counts(session: Session) -> dict[int, int]:
    """Per site id, how many listings have had a product page read.

    Which is the same as how many :func:`mark_for_refetch` could re-queue: a
    listing that has never had one is already going to be read on the next
    scan, and clearing a mark it does not carry changes nothing.
    """
    rows = session.execute(
        select(Item.site_id, func.count(Item.id))
        .where(Item.detail_fetched_at.is_not(None))
        .group_by(Item.site_id)
    ).all()
    return {int(site_id): int(count) for site_id, count in rows}


def mark_for_refetch(
    session: Session,
    *,
    site_id: int | None = None,
    limit: int | None = None,
    only_unreadable: bool = False,
    dry_run: bool = False,
) -> tuple[int, dict[int, int]]:
    """Clear the detail mark so product pages are read again on the next scan.

    A scan skips the product page of any listing it has already fetched one
    for, which is what keeps a re-scan cheap -- and what means a fix to how a
    page is *read* never reaches the listings that were read wrongly. Legacy
    Collectibles is the case in point: their descriptions and their galleries
    were both being missed, and correcting the reader fixed only the listings
    it had not seen before.

    ``limit`` takes the stalest first, by when the product page was last read.
    It exists because the whole of a site is not always the right bite: one
    shop here is 976 listings carrying something like twelve photographs each,
    and re-reading all of it at once queues five figures of downloads.

    ``only_unreadable`` keeps the CLI's default -- the listings whose stored
    description is markup rather than prose -- which is a different question
    from "this shop's reader has been fixed" and is why it is not the default
    here.

    Returns ``(how many, {site id: how many})``. A dry run counts and touches
    nothing, not even in memory: the caller asked what *would* happen.
    """
    from ..scrapers.base import is_prose

    query = select(Item).where(Item.detail_fetched_at.is_not(None))
    if site_id is not None:
        query = query.where(Item.site_id == site_id)
    # Staleness order, so a capped run works through the oldest reads first
    # and pressing the button twice makes progress rather than re-marking the
    # same listings. NULLs cannot appear here -- the filter above excludes
    # them -- so no null ordering is needed.
    query = query.order_by(Item.detail_fetched_at.asc(), Item.id.asc())

    items = list(session.execute(query).scalars())
    if only_unreadable:
        # It has to *have* a description that is not prose. is_prose() answers
        # "is this worth keeping", so it says False for an empty one too, and
        # a listing whose product page simply carries no description is not
        # damaged and must not be re-fetched.
        items = [item for item in items if item.description and not is_prose(item.description)]
    if limit is not None and limit > 0:
        items = items[:limit]

    by_site: dict[int, int] = {}
    for item in items:
        if not dry_run:
            item.detail_fetched_at = None
        by_site[item.site_id] = by_site.get(item.site_id, 0) + 1
    if not dry_run:
        session.commit()
    return len(items), by_site


def pending_photo_counts(session: Session) -> dict[int, tuple[int, int]]:
    """Per site id, ``(waiting, given up)`` photographs.

    Waiting means a row with no file that is still under the attempt cap;
    given up means one that has reached it and no scan will try again. They
    are counted apart because they need different buttons pressed: the first
    only wants time, and the second wants somebody to decide the cause has
    been fixed.
    """
    rows = session.execute(
        select(
            Item.site_id,
            func.sum(case((ItemPhoto.attempts < MAX_PHOTO_ATTEMPTS, 1), else_=0)),
            func.sum(case((ItemPhoto.attempts >= MAX_PHOTO_ATTEMPTS, 1), else_=0)),
        )
        .join(Item, Item.id == ItemPhoto.item_id)
        .where(ItemPhoto.filename.is_(None))
        .group_by(Item.site_id)
    ).all()
    return {
        int(site_id): (int(waiting or 0), int(given_up or 0)) for site_id, waiting, given_up in rows
    }


def is_running(site_id: int) -> bool:
    with _lock:
        return site_id in _running


def running_site_ids() -> set[int]:
    with _lock:
        return set(_running)


def request_cancel(site_id: int) -> bool:
    """Ask an in-flight scan to stop at its next checkpoint."""
    with _lock:
        event = _cancel_flags.get(site_id)
    if event is None:
        return False
    event.set()
    return True


class _RunLog:
    """Accumulates progress lines and flushes them to the ScanRun row.

    Flushing is time-based rather than per-line: a scrape emits a line every few
    seconds and each flush is a database write that competes with the API for
    SQLite's write lock.
    """

    def __init__(self, session: Session, run: ScanRun, flush_seconds: float = 3.0) -> None:
        self.session = session
        self.run = run
        self.lines: list[str] = []
        self.flush_seconds = flush_seconds
        self._last_flush = 0.0

    def __call__(self, message: str) -> None:
        stamp = datetime.now(UTC).strftime("%H:%M:%S")
        self.lines.append(f"[{stamp}] {message}")
        if len(self.lines) > MAX_LOG_LINES:
            # Keep the beginning (setup) and the end (where failures show up).
            head = self.lines[: MAX_LOG_LINES // 4]
            tail = self.lines[-(MAX_LOG_LINES - MAX_LOG_LINES // 4 - 1) :]
            self.lines = [*head, "… (older lines trimmed) …", *tail]
        if time.monotonic() - self._last_flush >= self.flush_seconds:
            self.flush()

    def flush(self) -> None:
        self.run.log = "\n".join(self.lines)
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
        self._last_flush = time.monotonic()


def states_facts(site_slug: str) -> bool:
    """Whether this vendor's scraper ever hands over caliber, country or maker.

    For one that never does, any such value stored on its rows came from the
    rules or the armory, so a matching re-derivation may record that. See
    ``provenance.fill(adopt=...)``. An unregistered scraper answers True: with
    nothing to ask, the cautious answer is that the vendor might have.
    """
    scraper = get_scraper_class(site_slug)
    return True if scraper is None else bool(getattr(scraper, "states_facts", True))


def descriptions_are_reliable(site_slug: str) -> bool:
    """Whether this vendor's prose is about the listing it is attached to.

    Answered from the scraper class, which is the only thing that knows. A site
    whose scraper has been removed keeps whatever its rows already hold, so the
    default is the ordinary one.
    """
    scraper = get_scraper_class(site_slug)
    return bool(getattr(scraper, "descriptions_are_reliable", True))


# ---------------------------------------------------------------------------
# Holding the write lock
# ---------------------------------------------------------------------------
# SQLite has one writer, and this application writes inside loops that go to
# the network between rows. A transaction left open across one of those waits
# holds the write lock for as long as the *vendor* takes to answer, and every
# write the web application attempts meanwhile — signing in updates a last-seen
# timestamp — waits out its busy timeout and fails.
#
# So both loops commit at the end of every iteration, before control goes back
# to the thing that will spend twenty seconds on the network. Not every N rows,
# and not "every N seconds, checked when a row arrives": the second of those
# was tried and does not work, because the dead time is precisely when no row
# is arriving. Ten listings would land in milliseconds, sit below the batch
# size, and then the lock would be held across the twenty-second fetch of the
# next page — with the clock never checked, because checking it happens when a
# row arrives.
#
# Committing per row is affordable here in a way it would not be elsewhere:
# WAL with synchronous=NORMAL makes a commit an append with no fsync, and these
# loops are bounded by the network by orders of magnitude.


def _price_changed(previous: float | None, current: float | None) -> bool:
    if current is None:
        return False
    if previous is None:
        return True
    # Compare in cents: vendors round inconsistently and float equality on
    # parsed decimals is not reliable.
    return round(previous * 100) != round(current * 100)


def _fill_from_vendor(item: Item, scraped: ScrapedItem) -> None:
    """Copy the values the vendor stated, without clearing what we hold.

    Pulled out of _upsert_item so the "only if stated" rule lives in one place
    and reads as one decision. The comment above the call explains why the
    direction is this way round; this is the list it applies to.

    **And each one is stamped ``vendor``**, which is the whole of what makes a
    later rebuild able to leave it alone. See app/services/provenance.py.
    """
    for field, value in (
        ("caliber", scraped.caliber),
        ("country", scraped.country),
        ("manufacturer", scraped.manufacturer),
        ("condition", scraped.condition),
    ):
        # A vendor who states a value on a re-scrape is restating their own, so
        # the stamp is applied whether or not the field was empty -- otherwise
        # a row first filled by the rules would never learn that the shop has
        # since published the answer itself.
        if value:
            setattr(item, field, value)
            setattr(item, provenance.SOURCE_COLUMNS[field], provenance.VENDOR)
    # Stored so `reclassify` can still see it: a type applied during a scan and
    # not written down is thrown away by the next rebuild. See
    # Item.stated_kind.
    item.stated_kind = scraped.stated_kind or item.stated_kind


def _title(stored: str | None, scraped: ScrapedItem) -> str:
    """The listing's title: the scraped one, unless the catalog cut it short
    and the stored one is the whole of it (``ScrapedItem.title_truncated``)."""
    if (
        scraped.title_truncated
        and stored
        and stored.lower().startswith(scraped.title.lower())
        and len(stored) > len(scraped.title)
    ):
        return stored
    return scraped.title


def _file(item: Item, scraped: ScrapedItem, site: Site) -> None:
    """Where the shop files the listing: its section, and new or used
    (app.services.newness, 2026-10-20)."""
    item.category = scraped.category
    item.is_new = newness.decide(
        scraped.is_new, newness.sells_for(site.slug), scraped.title, scraped.category
    )


def _stored_item(session: Session, site: Site, scraped: ScrapedItem) -> Item | None:
    """The row this listing is stored under, adopting one under a replaced key.

    A row under a key the scraper no longer builds -- see
    ``ScrapedItem.replaces_keys`` -- is renamed rather than left to be
    de-listed beside a new one, which would cut its price history and watchers
    loose. Only reached when nothing holds the new key, so the rename cannot
    collide.
    """
    item = session.execute(
        select(Item).where(Item.site_id == site.id, Item.external_key == scraped.external_key)
    ).scalar_one_or_none()
    if item is not None or not scraped.replaces_keys:
        return item
    item = session.execute(
        select(Item)
        .where(Item.site_id == site.id, Item.external_key.in_(scraped.replaces_keys))
        .order_by(Item.id)
        .limit(1)
    ).scalar_one_or_none()
    if item is not None:
        item.external_key = scraped.external_key
    return item


def _fill_derived(
    session: Session, site: Site, item: Item, derived: classify.EnrichedFields, trusted: bool
) -> bool:
    """Fill caliber, country, condition and maker from the rules, where empty.

    Returns ``adopt`` -- whether this vendor states none of these itself, and
    so whether a matching stored value of unknown origin may be attributed to
    the rules or the armory. The catalog step that follows needs the same
    answer.
    """
    # And the descriptive fields, where the vendor gave none. Some catalogs
    # publish the caliber as its own field and some write it into the title;
    # a WooCommerce shop has nowhere structured to put it at all, so the first
    # of them read every rifle in as "7.62x54R" in the title and blank in the
    # column. Only the gaps are filled — a value the vendor stated is theirs.
    #
    # ``adopt`` for a vendor that never states these: a stored value of
    # unknown origin that the rules reproduce is the rules', and saying so is
    # what lets a later rule fix reach it. See provenance.fill.
    adopt = not states_facts(site.slug)
    provenance.fill(item, "caliber", derived["caliber"], provenance.DERIVED, adopt=adopt)
    provenance.fill(item, "country", derived["country"], provenance.DERIVED, adopt=adopt)
    provenance.fill(item, "condition", derived["condition"], provenance.DERIVED, adopt=adopt)

    # The maker last, because the caliber is one of the things that names it —
    # a great many surplus cartridges are called after the firm that designed
    # them — and the caliber is only settled on the line above. Derived first,
    # this read a caliber that was not there yet.
    if not item.manufacturer or (adopt and provenance.source_of(item, "manufacturer") is None):
        provenance.fill(
            item,
            "manufacturer",
            manufacturers.extract(
                session,
                item.title,
                item.description if trusted else None,
                item.caliber,
            ),
            provenance.DERIVED,
            adopt=adopt,
        )
    # Whichever way it arrived, written the way the table writes it. A vendor
    # who states "S&W" is not being argued with -- they are being spelled --
    # and without this the Manufacturer filter offered "S&W" and
    # "Smith & Wesson" as two firms, 25 listings under one and 53 under the
    # other, with no way to ask for both.
    #
    # Through respell, so it stays a spelling: the field still says whoever
    # actually had the opinion.
    provenance.respell(item, "manufacturer", manufacturers.canonical(session, item.manufacturer))

    return adopt


def _first_seen(session: Session, site: Site, scraped: ScrapedItem) -> datetime | None:
    """When the page a split listing came from was first seen, if it was.

    The first scan that reads a page's choices makes a listing of each -- 297
    of them at Moka's alone -- and none of those guns is new: they were on the
    page all along. Dated now, every one would arrive in the digest, the
    saved-search emails and What changed as a new listing. Dated as the page
    was, they arrive as what they are. A choice added to a page later is new,
    and is dated when it was seen.
    """
    if not scraped.split_from:
        return None
    return session.execute(
        select(Item.first_seen_at).where(
            Item.site_id == site.id, Item.external_key == scraped.split_from
        )
    ).scalar_one_or_none()


def _upsert_item(
    session: Session,
    site: Site,
    scraped: ScrapedItem,
    run: ScanRun,
    seen_at: datetime,
) -> tuple[Item, bool, bool]:
    """Insert or update one listing. Returns ``(item, created, price_dropped)``."""
    item = _stored_item(session, site, scraped)
    created = item is None
    if item is None:
        item = Item(
            site_id=site.id,
            external_key=scraped.external_key,
            first_seen_at=_first_seen(session, site, scraped) or seen_at,
        )
        session.add(item)

    item.url = scraped.url
    item.title = _title(item.title, scraped)
    if scraped.description:
        # The shop's standing notices come off the end here rather than at
        # display time, so every reader of the column -- the detail page, the
        # digest, the classifier reading prose for facts -- sees the same text.
        # Conservative by construction: see app/services/boilerplate.
        item.description = boilerplate.strip_boilerplate(scraped.description)
    _file(item, scraped, site)
    # Only what the scraper actually stated, exactly like the description above.
    #
    # These four can come from a *product page*, and a scraper skips the
    # product page of a listing it has already fetched one for — so on every
    # re-scan the same listing arrives with all four empty, meaning "I did not
    # ask" and not "the vendor no longer says". Assigning that unconditionally
    # wiped them and let the heuristics fill the hole: Legacy Collectibles
    # publish "Maker: IMI" in a field of their own, and one scan later their
    # Uzi's manufacturer was **Luger**, read back out of "9mm Luger" in the
    # title. Every bore grade they publish was gone the same way.
    #
    # The cost of this direction is that a vendor who *removes* a value does
    # not clear ours. That is the same trade the description has always made,
    # and `reclassify --recompute` is the way to force a rebuild.
    _fill_from_vendor(item, scraped)
    trusted = descriptions_are_reliable(site.slug)
    # When it sold, not only whether: the Market page's time-to-sell figures
    # are built from this. Stamped on the scan that first sees it sold, and
    # cleared if the shop restocks, so a sale is never dated by a later scan.
    if scraped.is_sold and not item.is_sold:
        item.sold_at = seen_at
    elif not scraped.is_sold:
        if item.is_sold:
            # Back after being sold out: what a "tell me when it is back"
            # watch is waiting for. See WatchedItem.alert_restock.
            item.restocked_at = seen_at
        item.sold_at = None
    item.is_sold = scraped.is_sold
    item.currency = scraped.currency
    if scraped.posted_at:
        item.posted_at = scraped.posted_at
    item.last_seen_at = seen_at

    # A listing that reappears after being de-listed comes back as active, but
    # keeps its original first_seen_at so "new" stays honest.
    if not item.is_active:
        item.is_active = True
        item.delisted_at = None

    price_dropped = False
    if scraped.price is not None and _price_changed(item.current_price, scraped.price):
        item.previous_price = item.current_price
        item.current_price = scraped.price
        item.price_changed_at = seen_at
        item.lowest_price = (
            scraped.price if item.lowest_price is None else min(item.lowest_price, scraped.price)
        )
        item.highest_price = (
            scraped.price if item.highest_price is None else max(item.highest_price, scraped.price)
        )
        session.flush()  # need item.id for the history row
        session.add(
            PriceHistory(
                item_id=item.id,
                scan_run_id=run.id,
                price=scraped.price,
                currency=scraped.currency,
                observed_at=seen_at,
            )
        )
        price_dropped = item.previous_price is not None and scraped.price < item.previous_price

    # Firearm classification happens here, not in the scrapers.
    #
    # It is the same judgment for every vendor, and putting it in the scrapers
    # meant each one had to remember — none did. classify.enrich() returned
    # is_rifle/is_pistol from the very first commit and nothing ever read them
    # onto the row, so every listing on every site sat at the column default of
    # False and the "Rifles" filter matched nothing at all.
    #
    # Doing it here also means it runs against the *merged* record: Royal Tiger
    # yields a listing from the grid with no description and again once the
    # detail page has supplied one, and the second pass reclassifies with the
    # better text.
    derived = classify.enrich(
        item.title,
        item.description,
        item.current_price,
        caliber=item.caliber,
        category=item.category,
        stated_kind=item.stated_kind,
        trust_description=trusted,
    )
    item.is_rifle = derived["is_rifle"]
    item.is_pistol = derived["is_pistol"]
    item.is_bayonet = derived["is_bayonet"]
    item.is_parts_kit = derived["is_parts_kit"]
    item.is_police_surplus = derived["is_police_surplus"]

    adopt = _fill_derived(session, site, item, derived, trusted)
    _apply_catalog(session, item, trusted, adopt=adopt)

    _settle_last(session, item)

    session.flush()

    # Record photo URLs now; the bytes are fetched in a later pass so a slow
    # image host cannot stall the reconcile.
    _reconcile_photos(session, item, scraped, site.slug)

    if scraped.images_are_complete:
        # The record is complete: description and full gallery. This is the
        # fact ScrapeContext.needs_detail() reads, so it must be set only here.
        item.detail_fetched_at = seen_at

    return item, created, price_dropped


def modern_country(session: Session, item: Item) -> bool:
    """The armory's country over one the rules read that is the shop talking.

    For a surplus rifle the listing's own word on where *this* gun is from
    rightly outranks the pattern's (see :func:`_apply_catalog`). Two cases
    where the word read is not about the gun at all, found 2026-10-12:

    * **A gun still being made.** Its listing's country is nearly always the
      shop's terms -- a Taurus PT111 was "United States" from "must ship to a
      licensed dealer". For a modern-production model the model's country wins.
    * **"United States" read only from the description**, of a gun whose model
      or maker is from somewhere else: "links to US Govt. Sites", "has
      recently arrived to the US". A shop in the United States mentions the
      United States; that says where the shop is. The title is where a vendor
      says where a gun is from, and a title saying so still wins.

    Never over a country the vendor stated or a person set. Returns whether it
    changed anything.
    """
    from ..models import FirearmModel

    if (
        item.country
        and provenance.source_of(item, "country") not in provenance.RECOMPUTABLE_SOURCES
    ):
        return False
    model = session.get(FirearmModel, item.firearm_model_id) if item.firearm_model_id else None
    better = None
    if model is not None and model.modern_production and model.country:
        better = model.country
    elif (
        item.country == "United States" and classify.extract_country(item.title) != "United States"
    ):
        better = (model.country if model is not None else None) or manufacturers.country_for(
            session, item.manufacturer
        )
    if not better or item.country == better:
        return False
    item.country = better
    setattr(item, provenance.SOURCE_COLUMNS["country"], provenance.CATALOG)
    return True


def _settle_last(session: Session, item: Item) -> None:
    """The two steps that must come after everything else, in this order.

    A person's correction is the last word, after the vendor's fields, the
    heuristics and the armory: whoever corrected this listing did so knowing
    what the rules said, so anything the rules conclude is what was corrected.
    And concealed carry, black powder and suppressors are decided from what the
    listing finally says --
    including a corrected caliber -- by the same call ``reclassify`` makes. See
    app/services/carry.py.
    """
    modern_country(session, item)
    overrides.apply_to(session, item)
    # First, so the gun Types after it see a can as a can.
    item.is_suppressor = suppressors.settle(item)
    item.is_concealed_carry = carry.decide(session, item)
    item.is_black_powder = blackpowder.decide(session, item)
    # The barrel, the finish and the variant they narrow the model to, from
    # the model and caliber now settled. See app/services/variants.py.
    variants.settle(session, item)


def _apply_catalog(session: Session, item: Item, trusted: bool, *, adopt: bool = False) -> None:
    """Let the armory correct and complete what the guesses said.

    It outranks them because it is not a guess: somebody who knows the trade
    stated it. Three things happen and a fourth deliberately does not.

    The caliber is *normalized*, so ".32 ACP" and "7.65mm Browning" stop being
    two answers to one question. A caliber and a maker the listing never stated
    are *filled in* from the model it names -- "RUSSIAN M44 CARBINES" says
    neither and is a Mosin-Nagant in 7.62x54R. And the model's kind settles
    rifle-or-handgun, which it does better than the words in the title: a
    flintlock pistol and a percussion revolver are both handguns and neither
    has to spell that out.

    What it will not do is argue with a caliber a dealer stated. Sixty years of
    surplus is full of rebarreled and rechambered guns, and the vendor has the
    thing in their hand.

    Only rows an admin has promoted take part. A pending row is a question
    nobody has answered yet, and a question must not rewrite the armory.
    """
    found = armory.fill_in(
        session,
        item.title,
        item.description if trusted else None,
        item.caliber,
        stated_kind=item.stated_kind,
        # Nothing a model says is offered to a listing that is not a gun --
        # see fill_in. The classification above has already settled that. A
        # parts kit is linked to the model it builds, and takes nothing else.
        is_firearm=item.is_rifle or item.is_pistol,
        is_parts_kit=item.is_parts_kit,
    )
    # Which model, recorded rather than merely used. Without it the armory
    # shaped a listing and left nothing to say it had: no way to browse the
    # M91/30s, no link to what is known about the gun, and no way to look at a
    # questionable caliber and see where it came from.
    item.firearm_model_id = found.model_id
    # The finer kind, for the browse filter's second question -- "show me the
    # revolvers" -- which the five buckets cannot answer: a flintlock pistol
    # and a percussion revolver are both "handgun" there. Only ever set on a
    # firearm, because a bayonet has no form. See Item.kind.
    item.kind = (
        classify.finer_kind(
            found.kind,
            item.stated_kind,
            classify.form_in_title(item.title, is_rifle=item.is_rifle, is_pistol=item.is_pistol),
            classify.form_in_section(
                item.category, item.title, is_rifle=item.is_rifle, is_pistol=item.is_pistol
            ),
        )
        if (item.is_rifle or item.is_pistol)
        else None
    )
    if found.caliber:
        # fill_in hands back the listing's own caliber *normalized* when it had
        # one, and the model's only when it did not -- so this is a spelling in
        # the first case and a catalog fill in the second, and they must not be
        # recorded alike. Stamping both `catalog` would hand a later recompute
        # permission over the vendor's own field, which is the original bug.
        if item.caliber:
            provenance.respell(item, "caliber", found.caliber)
            # Still unattributed after the rules had their turn means the
            # armory is where it came from -- for a vendor that states none.
            provenance.fill(item, "caliber", found.caliber, provenance.CATALOG, adopt=adopt)
        else:
            provenance.fill(item, "caliber", found.caliber, provenance.CATALOG)
    provenance.fill(item, "manufacturer", found.manufacturer, provenance.CATALOG, adopt=adopt)
    # And then the arsenal, which outranks both guesses: once the model is
    # known, a factory it names -- "Izhevsk", "SA", "bcd" -- is the maker of
    # this gun, where the rules could only say whose pattern it is. Never over
    # the vendor's word or a person's. See app/services/arsenals.py.
    arsenals.apply(session, item, item.description if trusted else None)
    # Same one-directional fill, and for a sharper reason than the maker. The
    # model's country is where the *pattern* comes from; a listing's is where
    # this particular gun is said to be from, and those genuinely differ -- a
    # K98k assembled in Brno after the war is a German pattern made in
    # Czechoslovakia. Whoever wrote the listing was looking at the gun.
    #
    # Three answers, weakest last, and the listing's own always wins. The
    # model states the pattern's origin and is right. The *maker's* country is
    # only a proxy for it -- a Yugoslav-built M24/47 is a German pattern, an
    # Egyptian Hakim a Swedish one -- so it is asked last and only of a listing
    # that still has nothing. It is worth asking at all because it is where the
    # blanks are: of 1,407 active listings with no country, 1,247 already
    # carried a maker.
    provenance.fill(
        item,
        "country",
        found.country or manufacturers.country_for(session, item.manufacturer),
        provenance.CATALOG,
        adopt=adopt,
    )
    # The kind *refines*, it never promotes. The armory knows what a model is;
    # it does not know whether this listing is selling one. "Early style band
    # bolt handle Berthier 1907/15 and M16 bolt assembly" names a rifle and is
    # a bag of bolt parts, and "W+F Bern K31 Pioneer Sawback Bayonet" names a
    # carbine and is a bayonet. The accessory rules in classify.py decide that
    # question and are heavily tested on it; all this does is say which of the
    # two buckets a thing already known to be a firearm belongs in, which it
    # does better than the words can -- a flintlock pistol and a percussion
    # revolver are both handguns and neither has to spell that out.
    if found.kind is not None and (item.is_rifle or item.is_pistol):
        item.is_rifle = found.kind.is_long_gun
        item.is_pistol = found.kind.is_handgun

    # Curio and relic eligibility, read last because it wants the model.
    #
    # `found.model` is the armory's curated name for this pattern, and handing
    # it over is what keeps the reading honest: a four-digit number in a
    # milsurp title is usually a designation rather than a date, and the only
    # reliable way to tell "1891" the pattern from "1943" the year is to know
    # what the pattern is called. See app.services.curio.
    #
    # Evidence is stored, never a verdict -- the fifty-year boundary rolls, so
    # an answer written now would be wrong within the year. Overwritten on each
    # scan rather than filled only when blank: unlike a caliber, none of this
    # is a value a vendor supplied and we are protecting, and a listing whose
    # description grows a date on its second pass should pick it up.
    reading = curio.read(item.title, item.description if trusted else None, found.model)
    item.cr_stated = reading.stated
    item.manufacture_year = reading.year
    item.cr_evidence = reading.evidence
    # The shop's word on antique status, re-read every scan on the same terms.
    # The verdict comes from this and the year evidence; see app.services.antique.
    item.antique_stated = antique.read(item.title, item.description if trusted else None).stated

    # Import marks, matching numbers, the finish and the condition grade, on
    # the same terms: evidence re-read every scan, the vendor's words kept
    # beside each. See app.services.traits.
    traits.apply(item, trusted)


def _reconcile_photos(session: Session, item: Item, scraped: ScrapedItem, slug: str) -> None:
    """Bring an item's photo rows in line with what the scraper just saw.

    Bytes are not fetched here: a row without a filename is a job for
    :func:`_download_photos`, so a slow image host cannot stall the reconcile.
    """
    if scraped.generated_images:
        _store_generated_images(session, item, scraped)
        return

    if not scraped.image_urls:
        return

    # A gallery that lists one picture twice -- Simpson Ltd.'s did, on
    # 2026-11-09, and every scan of the shop died on uq_photo_item_source
    # until 2026-11-18 -- is one photo. The first place it appears is its
    # position; the repeat is dropped before anything is compared or inserted.
    urls = list(dict.fromkeys(scraped.image_urls))
    preview_only = not scraped.images_are_complete
    stored = sorted(item.photos, key=lambda photo: photo.position)

    # Same URLs in the same order means nothing about this gallery has changed:
    # no row to insert, none to prune, and every file already downloaded is
    # still the right one. Returning early keeps a re-scan of an unchanged
    # catalog from generating any image work at all.
    if urls == [photo.source_url for photo in stored]:
        return

    # A catalog-grid preview knows one photo and nothing about the rest, so it
    # has nothing to say about a gallery that has already been collected.
    if preview_only and stored:
        return

    by_url = {photo.source_url: photo for photo in stored}
    added = False
    for position, url in enumerate(urls):
        existing_photo = by_url.pop(url, None)
        if existing_photo is None:
            session.add(ItemPhoto(item_id=item.id, source_url=url, position=position))
            added = True
        else:
            # Keep display order in sync with the gallery.
            existing_photo.position = position

    # Anything left over is a photo the vendor has removed. Drop the row; the
    # file is reclaimed by 'milsurp prune-images'.
    #
    # Only ever from a *complete* record. Letting a preview prune would delete
    # a seven-photo gallery down to the grid thumbnail — which is precisely
    # what happened to 207 Royal Tiger listings.
    if not preview_only:
        for stale_photo in by_url.values():
            session.delete(stale_photo)

    # The gallery was just put back in the shop's order, stock picture first.
    # With every photo already on disk it can be moved again now; a new one
    # is handled when it is downloaded, since there is no file to look at yet.
    if not added and _demoted_fingerprints(slug):
        _demote_placeholders(item, ImageStore(get_config()), slug)


#: Below this many active listings the shrink guard does not apply. On a shelf
#: of twelve, selling four is a third of it and entirely ordinary.
MIN_ACTIVE_FOR_SHRINK_GUARD = 20


#: How far back a scan looks for pages the shop's email linked to. A "New Stuff"
#: page is current for a day or two; the scraper decides which still are.
EMAIL_PAGE_DAYS = 3


def email_pages(session: Session, site: Site, *, now: datetime | None = None) -> list[str]:
    """The pages on this shop's site its email linked to lately, oldest first.

    Handed to the scraper as ``ctx.email_pages``; only a scraper that reads
    such pages (:meth:`SiteScraper.is_email_page`) looks at them.
    """
    since = (now or utcnow()) - timedelta(days=EMAIL_PAGE_DAYS)
    rows = session.execute(
        select(VendorEmailLink.url)
        .join(VendorEmail, VendorEmail.id == VendorEmailLink.email_id)
        .where(
            VendorEmail.site_id == site.id,
            VendorEmail.received_at >= since.replace(tzinfo=None),
            VendorEmailLink.url.is_not(None),
        )
        .order_by(VendorEmail.received_at, VendorEmailLink.id)
    ).all()
    return list(dict.fromkeys(url for (url,) in rows if url))


def _stale_items(
    session: Session,
    site: Site,
    seen_keys: set[str],
    unread_categories: set[str] | None = None,
) -> tuple[int, list[Item]]:
    """How many listings are active, and which of them this run did not see.

    ``unread_categories`` names sections the scraper says it never opened --
    refused by robots.txt, skipped as unchanged, cut short by an error. A
    listing filed under one of those was not *omitted* from the inventory; it
    simply was not looked at, and reading the two the same way is how a partly
    refused scan quietly empties half a catalog.
    """
    skip = unread_categories or set()
    active = (
        session.execute(select(Item).where(Item.site_id == site.id, Item.is_active.is_(True)))
        .scalars()
        .all()
    )
    going = [
        item for item in active if item.external_key not in seen_keys and item.category not in skip
    ]
    return len(active), going


#: The words every :func:`_shrink_warning` carries, for :func:`held_back_delisting`.
_HELD_BACK = "so nothing was de-listed"


def held_back_delisting(message: str | None) -> bool:
    """Whether a run's warnings include the shrink guard's: it read the shop
    but de-listed nothing, because too much had gone."""
    return _HELD_BACK in (message or "")


def _shrink_warning(
    active: int, going: int, share: float | None, *, slug: str, accepted: bool
) -> str | None:
    """Why this run must not de-list what it did not see, or None if it may.

    A run that would remove more than ``share`` of a catalog of any size has,
    far more often than not, stopped reading it rather than watched it sell.
    Holding back costs one scan of stale listings; letting it through costs
    their price history, their watchers and their armory matches.
    """
    if accepted or share is None or active < MIN_ACTIVE_FOR_SHRINK_GUARD:
        return None
    if going <= share * active:
        return None
    return (
        f"This scan would de-list {going} of {active} active listings "
        f"({going / active:.0%}), more than the {share:.0%} a normal scan does, "
        f"{_HELD_BACK}. If the shop really did remove them, use "
        f'"Scan and accept de-listing" on the Sites page, or run '
        f"`cli.py scan --site {slug} --accept-delist`."
    )


def _retire_split_parents(
    session: Session, site: Site, keys: set[str], seen_keys: set[str], config: Config
) -> int:
    """Remove the combined listings whose choices now stand as listings of their own.

    A product page that sells several guns was one listing until the scraper
    learned to read its choices (``app.scrapers.choices``); now each choice is
    a listing, carrying ``split_from`` with the page's key, and the old row is
    a listing of nobody's gun at nobody's price -- Classic's "$10" grab bag.

    **Deleted, not de-listed.** A de-listed listing is one that left the shelf,
    and the market reads those as departures: the grab bag would be counted as
    a gun that went for $10. Only once the scraper ran to completion, as for
    any de-listing, and never a key this run yielded itself.

    **Its photographs' files go only where nothing else uses them.** The store
    names a file by its contents, so the choice showing "hg3_1.png" and the
    grab bag showing the same picture share one file. This said each choice
    had "its own copy" and deleted them all: on 2026-10-11 at 14:15 it took
    the files of 662 Classic Firearms listings with their parents, leaving the
    rows pointing at nothing -- the Springfield XD-M Elite among them.
    """
    retiring = keys - seen_keys
    if not retiring:
        return 0
    # Columns, not rows: loading the listings into the session and deleting
    # underneath them would leave stale objects in its identity map, and the
    # scan goes on using that session.
    ids = list(
        session.execute(
            select(Item.id).where(Item.site_id == site.id, Item.external_key.in_(retiring))
        ).scalars()
    )
    return delete_items(session, ids, config)


def delete_items(session: Session, ids: list[int], config: Config) -> int:
    """Delete listings outright, and their photographs' files where nothing
    else uses them. Commits. Returns how many were deleted.

    By id, not by row: loading the listings into the session and deleting
    underneath them would leave stale objects in its identity map, and a scan
    goes on using that session.
    """
    if not ids:
        return 0
    store = ImageStore(config)
    files = {
        name
        for row in session.execute(
            select(ItemPhoto.filename, ItemPhoto.thumb_filename).where(ItemPhoto.item_id.in_(ids))
        ).all()
        for name in row
        if name
    }
    for name in files - _files_in_use(session, files, ids):
        store.delete(name)
    session.execute(
        delete(Item).where(Item.id.in_(ids)), execution_options={"synchronize_session": False}
    )
    session.commit()
    return len(ids)


def _files_in_use(session: Session, files: set[str], leaving: list[int]) -> set[str]:
    """Which of *files* a photograph of some other listing still points at."""
    if not files:
        return set()
    used: set[str] = set()
    for column in (ItemPhoto.filename, ItemPhoto.thumb_filename):
        used.update(
            name
            for name in session.execute(
                select(column).where(column.in_(files), ItemPhoto.item_id.not_in(leaving))
            ).scalars()
            if name
        )
    return used


def _mark_delisted(going: list[Item], seen_at: datetime) -> int:
    """De-list the listings :func:`_stale_items` found missing."""
    for item in going:
        item.is_active = False
        item.delisted_at = seen_at
    return len(going)


def _store_generated_images(session: Session, item: Item, scraped: ScrapedItem) -> None:
    """Persist images a scraper made itself, rather than queueing a download.

    There is no URL to fetch later, so the bytes go to disk now and the row is
    written already complete — which also means _download_photos never sees it.
    The key doubles as the photo's source_url so a re-scan of the same flyer
    recognizes the same crop instead of storing it again — but "the same crop"
    has to mean the same *pixels*, not merely the same key. These images are
    derived by our own code from a page that has not changed, so the thing that
    changes them is a change to the reader: when it learned to include the
    heading above the picture, every crop moved, and skipping on the key alone
    left every listing showing the picture it had been cut before. So the bytes
    are compared, and only an unchanged crop is left alone.
    """
    config = get_config()
    if not config.scraping.download_images:
        return
    store = ImageStore(config)
    existing = {photo.source_url: photo for photo in item.photos}
    for position, (key, data) in enumerate(scraped.generated_images):
        photo = existing.get(key)
        if photo is not None and _same_bytes_on_disk(store, photo, data):
            photo.position = position
            continue
        stored = store.store_bytes(item.site.slug, key, data)
        if stored is None:
            continue
        if photo is None:
            photo = ItemPhoto(item_id=item.id, source_url=key)
            session.add(photo)
        photo.position = position
        photo.filename = stored.filename
        photo.thumb_filename = stored.thumb_filename
        photo.content_type = stored.content_type
        photo.bytes = stored.bytes
        photo.thumb_bytes = stored.thumb_bytes
        photo.width = stored.width
        photo.height = stored.height
        photo.downloaded_at = utcnow()


def _same_bytes_on_disk(store: ImageStore, photo: ItemPhoto, data: bytes) -> bool:
    """Whether the stored file is already exactly these bytes.

    Compared rather than hashed: the file name is derived from the crop's key,
    not from its content, so it says nothing about what is inside. There are a
    few dozen of these per flyer and the scraper runs weekly.
    """
    if not photo.filename or photo.bytes != len(data):
        return False
    try:
        return store.absolute_path(photo.filename).read_bytes() == data
    except OSError:
        return False


def _demoted_fingerprints(slug: str) -> list[int]:
    """The pictures this site's scraper says belong at the end of a gallery."""
    scraper_class = get_scraper_class(slug)
    return [int(value, 16) for value in getattr(scraper_class, "demoted_images", ())]


def _demote_placeholders(item: Item, store: ImageStore, slug: str) -> bool:
    """Move a shop's stock picture to the end of this listing's gallery.

    For a scraper that names one in ``demoted_images`` -- Madison Guns' "you
    must be 21+" stop sign, which leads their galleries and would otherwise be
    the thumbnail for every listing it is on. The other photographs keep their
    order and move up. Returns whether anything moved.

    Needs the files, so it runs after a download and after a gallery is
    re-ordered, both of which can put the sign back in front.
    """
    fingerprints = _demoted_fingerprints(slug)
    photos = sorted(item.photos, key=lambda photo: photo.position)
    if not fingerprints or len(photos) < 2:
        return False

    def is_stock(photo: ItemPhoto) -> bool:
        if not photo.filename:
            return False
        seen = difference_hash(store.absolute_path(photo.filename))
        return any(looks_like(seen, known) for known in fingerprints)

    stock = [photo for photo in photos if is_stock(photo)]
    ordered = [photo for photo in photos if photo not in stock] + stock
    if not stock or ordered == photos:
        return False
    for position, photo in enumerate(ordered):
        photo.position = position
    return True


def _record_stored_photo(photo: ItemPhoto, stored: StoredImage) -> None:
    """Copy a fetched image's facts onto its row."""
    photo.attempts += 1
    photo.last_error = None
    photo.filename = stored.filename
    photo.thumb_filename = stored.thumb_filename
    photo.content_type = stored.content_type
    photo.bytes = stored.bytes
    photo.thumb_bytes = stored.thumb_bytes
    photo.width = stored.width
    photo.height = stored.height
    photo.downloaded_at = utcnow()


def _report_photo_run(
    ctx: ScrapeContext, attempted: int, downloaded: int, failed: int, discarded: int, exhausted: int
) -> None:
    """Say what happened, and warn only about what changed.

    Two things are said rather than warned. A dropped URL is not a missing
    photograph -- it was never one -- and a run that fetched fewer than it
    tried is already reported by ``failed``. What warns is a failure this run,
    and a photograph that has just run out of retries: both are new, and both
    are things somebody could act on.
    """
    # "Stored 1 photo" out of twenty-three read as success for as long as the
    # failures were silent, so the counts go in the log either way.
    ctx.log(
        f"Stored {downloaded} photo(s)."
        + (f" {failed} could not be fetched; see the log for each." if failed else "")
        # A row disappearing with no line explaining it is how a real bug hides.
        + (f" Dropped {discarded} URL(s) that do not serve a picture." if discarded else "")
    )
    if failed:
        ctx.warn(f"{failed} of {attempted} photo(s) could not be fetched.")
    if exhausted:
        ctx.warn(
            f"{exhausted} photo(s) reached {MAX_PHOTO_ATTEMPTS} failed attempts in this scan "
            f"and will not be retried. Run 'make photos-retry' once the cause is fixed."
        )


def _download_photos(
    session: Session,
    site: Site,
    ctx: ScrapeContext,
    config: Config,
    limit: int | None = None,
) -> int:
    """Fetch bytes for photo rows that have no file yet.

    Only rows with no file, so a photo is downloaded exactly once however many
    times its listing is re-scanned. What is left over after the per-scan
    budget is picked up by the next run.

    Rows that have already failed :data:`MAX_PHOTO_ATTEMPTS` times are left
    alone, and the rest are taken fewest-failures-first. Both matter for the
    same reason: the budget is finite, and without this a few hundred dead URLs
    — a 404, a removed image — sit at the front of an unordered queue and are
    retried on every scan forever, while photographs that would have worked are
    never reached.
    """
    if not config.scraping.download_images:
        return 0
    limit = limit if limit is not None else config.scraping.max_photo_downloads_per_scan
    # Stop is heard during a host's pacing wait, not only between
    # photographs. A host that has asked for a minute between images
    # means this loop is asleep almost all of the time.
    store = ImageStore(config, should_stop=lambda: ctx.stopped)
    waiting = (Item.site_id == site.id, ItemPhoto.filename.is_(None))
    live = (*waiting, ItemPhoto.attempts < MAX_PHOTO_ATTEMPTS)

    outstanding = session.execute(
        select(func.count(ItemPhoto.id)).join(Item, Item.id == ItemPhoto.item_id).where(*live)
    ).scalar_one()
    given_up = session.execute(
        select(func.count(ItemPhoto.id))
        .join(Item, Item.id == ItemPhoto.item_id)
        .where(*waiting, ItemPhoto.attempts >= MAX_PHOTO_ATTEMPTS)
    ).scalar_one()
    if given_up:
        # Said, not warned. **A warning is for something that changed.**
        #
        # This used to warn every scan for as long as the rows existed, and the
        # effect was a site permanently PARTIAL over a condition nobody could
        # act on: Classic Firearms' four recorded scans are four PARTIALs, all
        # of them one photograph of a BM-59 whose file their own CDN has 404'd
        # since 7 September, while their product page still links it. Eleven of
        # its twelve photographs are here. Repeating that every scan does not
        # make it more fixable; it teaches whoever reads the scan list that
        # PARTIAL means nothing.
        #
        # A photo that gives up *during this run* is new information and still
        # warns -- see below. The standing total stays visible here, and on the
        # item, for anyone looking.
        ctx.log(
            f"{given_up} photo(s) previously failed {MAX_PHOTO_ATTEMPTS} times and are no "
            f"longer retried. Run 'make photos-retry' if the cause has been fixed."
        )
    if not outstanding:
        return 0
    pending = (
        session.execute(
            select(ItemPhoto)
            .join(Item, Item.id == ItemPhoto.item_id)
            .where(*live)
            # Fewest failures first, so a row that keeps failing drifts to the
            # back of the queue instead of consuming the budget ahead of one
            # that would succeed.
            .order_by(ItemPhoto.attempts.asc(), ItemPhoto.id.asc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    if not pending:
        return 0

    backlog = outstanding - len(pending)
    ctx.log(
        f"Downloading {len(pending)} new photo(s)…"
        + (
            f" ({backlog} more queued; raise scraping.max_photo_downloads_per_scan,"
            f" or run 'make photos' to drain the rest without re-scraping)"
            if backlog
            else ""
        )
    )
    downloaded = 0
    failed = 0
    #: Rows dropped because their URL does not serve a picture at all.
    discarded = 0
    #: Photos that ran out of retries *during this run*, which is the only
    #: state change worth a warning. See the note above `given_up`.
    exhausted = 0
    for index, photo in enumerate(pending):
        if ctx.stopped:
            break
        result = store.fetch(ctx.session, site.slug, photo.source_url)
        if result.resting:
            # Nothing was asked, so nothing failed. Every photo left in this
            # batch is on the same host, so there is no point walking the rest
            # of them to be told the same thing four hundred times.
            ctx.warn(f"{result.reason}. Leaving the remaining photo(s) queued.")
            break
        photo.last_attempt_at = utcnow()
        stored = result.image
        if stored is None:
            # A URL that does not serve a picture is not a photograph waiting
            # to be fetched, so the row goes rather than joining the queue for
            # good. Not counted as a failure either: nothing is missing from
            # the listing, because there was never a photograph there. See
            # FetchResult.discard.
            if result.discard:
                session.delete(photo)
                session.commit()
                discarded += 1
                continue
            failed += 1
            photo.last_error = (result.reason or "unknown error")[:PHOTO_ERROR_CHARS]
            # Only a failure that will still be true tomorrow counts against
            # the budget. A 429 or a timeout is the shop having a bad
            # afternoon, and letting those accumulate would strand every
            # photograph the afternoon touched — which is precisely what a host
            # cooldown exists to prevent rather than cause.
            if result.permanent:
                photo.attempts += 1
                if photo.attempts >= MAX_PHOTO_ATTEMPTS:
                    exhausted += 1
            session.commit()
            continue
        _record_stored_photo(photo, stored)
        downloaded += 1
        _demote_placeholders(photo.item, store, site.slug)
        # Same rule: each iteration above went to the network for an image.
        session.commit()
        if (index + 1) % LOG_EVERY_PHOTO == 0:
            ctx.log(f"  …{index + 1}/{len(pending)} photos processed.")
    session.commit()
    _report_photo_run(ctx, len(pending), downloaded, failed, discarded, exhausted)
    return downloaded


def download_pending_photos(
    site_slug: str | None = None,
    limit: int | None = None,
    progress: Callable[[str], None] | None = None,
    retry_failed: bool = False,
) -> int:
    """Fetch the bytes for photo rows that are still waiting for a file.

    A scan caps how many photos it downloads so a first pass over a large
    catalog cannot run for hours, and carries the rest to the next run. That is
    the right default, but it means a backlog drains a scan at a time — and a
    Royal Tiger scan is fifteen minutes of scraping to reach a download step
    whose URLs are already known.

    This is that download step on its own: no browser, no detail pages, no
    re-scrape. Nothing is inserted or de-listed, so it is safe to run at any
    time and safe to interrupt.

    ``retry_failed`` clears the attempt counts first, so photographs that have
    been given up on are tried again. That is the right thing after fixing
    whatever was wrong — a vendor's rate limit, a scraper reading the wrong
    URL — and the wrong thing to do on a schedule, which is why it is a flag
    rather than the default.
    """
    config = get_config()
    log = progress or (lambda _message: None)
    total = 0
    with session_scope() as session:
        sites = session.execute(select(Site).order_by(Site.name)).scalars().all()
        if site_slug:
            sites = [site for site in sites if site.slug == site_slug]
            if not sites:
                raise ScanBusy(f"no site with slug {site_slug!r}")

        if retry_failed:
            result = session.execute(
                update(ItemPhoto)
                .where(
                    ItemPhoto.filename.is_(None),
                    ItemPhoto.attempts > 0,
                    ItemPhoto.item_id.in_(
                        select(Item.id).where(Item.site_id.in_([site.id for site in sites]))
                    ),
                )
                .values(attempts=0, last_error=None)
            )
            # CursorResult in practice; the Result protocol does not promise a
            # row count, and an UPDATE always has one.
            reset = getattr(result, "rowcount", 0)
            session.commit()
            log(f"Retrying {reset} photo(s) that had been given up on.")

        ctx = ScrapeContext(config, progress=log)
        try:
            for site in sites:
                downloaded = _download_photos(session, site, ctx, config, limit=limit)
                if downloaded:
                    log(f"{site.name}: stored {downloaded} photo(s).")
                total += downloaded
        finally:
            ctx.close()
    return total


def _owner_is_alive(host: str | None, pid: int | None) -> bool:
    """Whether the process that claimed a run still exists.

    Only answerable for a run claimed on this machine: a pid means nothing on
    somebody else's. A run from another host is left to the timeout, which is
    the only evidence available about it.
    """
    if not pid or host != socket.gethostname():
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # Alive, and owned by another user.
        return True
    return True


def _claim_site(site_id: int) -> None:
    """Refuse to start when another *process* is already scanning this site.

    A RUNNING row whose owner has gone — a crash, a kill, a restart — is not a
    claim, and is failed here rather than blocking the site until its timeout.
    """
    config = get_config()
    cutoff = utcnow() - timedelta(minutes=config.scheduler.scan_timeout_minutes)
    with session_scope() as session:
        for run in (
            session.execute(
                select(ScanRun).where(
                    ScanRun.site_id == site_id, ScanRun.status == ScanStatus.RUNNING
                )
            )
            .scalars()
            .all()
        ):
            started = as_utc(run.started_at) or cutoff
            if _owner_is_alive(run.owner_host, run.owner_pid) and started > cutoff:
                with _lock:
                    _running.pop(site_id, None)
                    _cancel_flags.pop(site_id, None)
                raise ScanBusy(
                    f"a scan for site {site_id} is already running "
                    f"(process {run.owner_pid} on {run.owner_host})"
                )
            run.status = ScanStatus.FAILED
            run.finished_at = utcnow()
            run.error_message = (
                "Scan did not finish: the process running it is gone. Anything "
                "already reconciled was saved; the next scan resumes from there."
            )
        session.commit()


def reap_stale_runs(session: Session, config: Config | None = None) -> int:
    """Fail runs left RUNNING by a crash or restart.

    A run is only in ``_running`` for the process that owns it, so on startup any
    RUNNING row is by definition orphaned.
    """
    config = config or get_config()
    cutoff = utcnow() - timedelta(minutes=config.scheduler.scan_timeout_minutes)
    orphans = (
        session.execute(select(ScanRun).where(ScanRun.status == ScanStatus.RUNNING)).scalars().all()
    )
    live = running_site_ids()
    timeout = config.scheduler.scan_timeout_minutes
    count = 0
    for run in orphans:
        # started_at is NOT NULL, so as_utc never returns None here; the
        # fallback keeps the type checker honest without inventing a time.
        started = as_utc(run.started_at) or cutoff
        if run.site_id in live and started > cutoff:
            continue
        # Another process's live scan is not an orphan. Without this the CLI
        # marked the web application's running scan as failed the moment it
        # started, because a RUNNING row it did not own looked abandoned.
        if _owner_is_alive(run.owner_host, run.owner_pid) and started > cutoff:
            continue
        now = utcnow()
        run.status = ScanStatus.FAILED
        run.finished_at = now
        # Say which of the two it was. The old message named both causes and
        # left the reader to guess, which made a 16-minute scan killed by a
        # restart look like a scraper that had hung for two hours.
        minutes = max(0, int((now - started).total_seconds() // 60))
        if started > cutoff:
            run.error_message = (
                f"Scan did not finish: the application stopped or restarted "
                f"{minutes} minute(s) into the run. Anything already reconciled "
                f"was saved; the next scan resumes from there."
            )
        else:
            run.error_message = (
                f"Scan did not finish: it ran for {minutes} minute(s), past the "
                f"{timeout} minute limit (scheduler.scan_timeout_minutes), and "
                f"was abandoned."
            )
        count += 1
    if count:
        session.commit()
    return count


#: The soonest a run that asked the vendor nothing may be tried again.
#:
#: A floor, so a host that goes on refusing cannot turn a daily scan into a
#: retry loop. The cooldown register doubles its own pause from a minute
#: towards an hour, and a retry follows that pause rather than racing it.
MIN_RETRY_MINUTES = 5

#: Added to a cooldown's remaining seconds so the retry lands just after it
#: expires rather than exactly on it, and finds the host free.
RETRY_MARGIN_SECONDS = 30


#: How long a scan that found the connection down waits before trying again.
#:
#: An hour: long enough that a house whose connection is out is not retrying
#: ninety shops every few minutes, short enough that a router reboot at two in
#: the morning costs an hour of listings rather than the day an ordinary
#: failure waits.
OFFLINE_RETRY_SECONDS = 3600.0

#: Up to this much more, chosen at random per scan. Every scan in flight loses
#: the connection together, and without a spread they would all come back in
#: the same minute -- the bunching that staggered schedules exist to avoid.
OFFLINE_RETRY_SPREAD_SECONDS = 600.0


def _found_offline(
    ctx: ScrapeContext, log: Callable[[str], None], exc: BaseException | None = None
) -> bool:
    """Whether what went wrong in this run was the connection, not the shop.

    Asked only when something in the run got no answer at all -- a robots.txt,
    a page, a browser load, or the exception that ended the run (see
    :func:`~app.scrapers.is_network_failure`). An HTTP error status never
    counts: a server that answered proves the internet is there. Then the run
    is offline if :mod:`app.connectivity` found nothing reachable either at the
    moment of a failure (``ctx.went_offline``) or now.
    """
    if exc is not None:
        ctx.note_network_failure(
            getattr(exc, "url", None) or "the request that ended the scan", exc
        )
    failures = ctx.network_failures
    if not failures:
        return False
    if not ctx.went_offline and connectivity.internet_reachable():
        return False
    more = f" and {len(failures) - 1} more" if len(failures) > 1 else ""
    log(
        f"Could not reach {failures[0]}{more}, and none of several unrelated sites "
        "answered either: this machine lost its connection, not the shop. Nothing is "
        "being de-listed, and the scan tries again in about an hour."
    )
    return True


def _offline_retry_seconds() -> float:
    # secrets rather than random, which this codebase does not import at all
    # (tests/test_lucky13.py); whole seconds are plenty for a schedule.
    return OFFLINE_RETRY_SECONDS + secrets.randbelow(int(OFFLINE_RETRY_SPREAD_SECONDS) + 1)


OFFLINE_MESSAGE = (
    "Offline: requests got no answer and no other site answered either, so the "
    "connection was down rather than the shop. Retried in about an hour."
)


def schedule_next(
    site: Site, from_time: datetime | None = None, *, retry_in_seconds: float | None = None
) -> None:
    """Set ``next_scan_at`` from the site's interval.

    ``retry_in_seconds`` is for a run that finished without asking the vendor
    for anything, because the cooldown register said not to. Such a run takes
    seconds and learns nothing, and scheduling the next one a full interval out
    spends a day of a shop's listings on a pause that was at most an hour --
    which is exactly what Checkpoint Charlie's did: thirteen sections skipped
    in under a second, every morning, and the next attempt set for tomorrow.
    A run that found the connection down (OFFLINE_RETRY_SECONDS) uses it too.

    Never later than the ordinary interval, and never sooner than
    MIN_RETRY_MINUTES.
    """
    base = from_time or utcnow()
    interval = max(5, site.scan_interval_minutes)
    due = base + timedelta(minutes=interval)
    if retry_in_seconds is not None:
        retry = base + max(
            timedelta(seconds=retry_in_seconds + RETRY_MARGIN_SECONDS),
            timedelta(minutes=MIN_RETRY_MINUTES),
        )
        due = min(due, retry)
    site.next_scan_at = due


def run_scan(  # noqa: PLR0912,PLR0915 - one linear scan lifecycle; see ROADMAP
    site_id: int, trigger: str = "scheduled", *, accept_delist: bool = False
) -> int:
    """Scan one site start to finish. Returns the ``ScanRun`` id.

    ``accept_delist`` lets this one run de-list more than the site's
    ``max_delist_share`` -- the operator saying "yes, they really did remove
    those". Nothing unattended passes it.

    Raises :class:`ScanBusy` when a scan for the site is already in flight.
    """
    cancel = threading.Event()
    with _lock:
        if site_id in _running:
            raise ScanBusy(f"a scan for site {site_id} is already running")
        _running[site_id] = -1
        _cancel_flags[site_id] = cancel

    # ...and again in the database, which is the only thing the CLI and the web
    # application share. The dictionary above is per-process, so without this
    # both would scan the same vendor at once, at twice the request rate its
    # robots.txt asks for. Collectors Firearms answered that with 429s.
    try:
        _claim_site(site_id)
    except BaseException:
        # Released here, because the try below that always releases it has not
        # started yet. A claim that failed for want of a database connection
        # -- 72 scans started by hand at once on 2026-11-27 -- otherwise left
        # the shop "already running" in this process until it restarted, and
        # the scheduler was refused it every minute without a word.
        with _lock:
            _running.pop(site_id, None)
            _cancel_flags.pop(site_id, None)
        raise

    config = get_config()
    started = time.monotonic()

    try:
        with session_scope() as session:
            site = session.get(Site, site_id)
            if site is None:
                raise ScanBusy(f"site {site_id} does not exist")

            scraper = get_scraper(site.slug)
            run = ScanRun(
                site_id=site.id,
                trigger=trigger,
                status=ScanStatus.RUNNING,
                owner_host=socket.gethostname(),
                owner_pid=os.getpid(),
            )
            session.add(run)
            session.commit()
            with _lock:
                _running[site_id] = run.id

            log = _RunLog(session, run)

            if scraper is None:
                site.is_available = False
                run.status = ScanStatus.FAILED
                run.finished_at = utcnow()
                run.error_message = (
                    f"No scraper is registered for '{site.slug}'. The site row is "
                    f"kept for its history but cannot be scanned."
                )
                log(run.error_message)
                log.flush()
                return run.id

            def needs_detail(external_key: str) -> bool:
                """Has this listing already had its detail page fetched?

                Answered from Item.detail_fetched_at, which a scraper sets by
                handing over a complete record. It used to be inferred from
                "has a description and at least one photo row", which is a
                different question and got Royal Tiger badly wrong — see the
                note on the column.
                """
                fetched = session.execute(
                    select(Item.detail_fetched_at).where(
                        Item.site_id == site.id, Item.external_key == external_key
                    )
                ).scalar_one_or_none()
                return fetched is None

            def holds_key_prefix(key_prefix: str) -> bool:
                """Whether anything from this source is stored under this prefix.

                ilike rather than like so the answer does not change with the
                engine: SQLite's LIKE ignores ASCII case and PostgreSQL's does
                not. Both sides of the comparison are built by the same
                scraper, so case never actually differs -- this is about the
                two databases agreeing, not about matching more.
                """
                pattern = key_prefix.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
                return (
                    session.execute(
                        select(Item.id)
                        .where(
                            Item.site_id == site.id, Item.external_key.ilike(pattern, escape="!")
                        )
                        .limit(1)
                    ).scalar_one_or_none()
                    is not None
                )

            # The sections this site already holds listings under, read once
            # before the scan writes anything. A scraper that skips a section
            # on the vendor's word that it has not changed needs to know
            # whether it has ever actually read it -- see
            # ScrapeContext.holds_category().
            stored_categories = {
                category
                for (category,) in session.execute(
                    select(Item.category)
                    .where(Item.site_id == site.id, Item.category.is_not(None))
                    .distinct()
                ).all()
                if category
            }

            # When each section was last read in full: the oldest sighting
            # among its listings still up. See ScrapeContext.section_read_at().
            sections_read_at = {
                category: stamp
                for category, oldest in session.execute(
                    select(Item.category, func.min(Item.last_seen_at))
                    .where(
                        Item.site_id == site.id,
                        Item.is_active.is_(True),
                        Item.category.is_not(None),
                    )
                    .group_by(Item.category)
                ).all()
                if category and (stamp := as_utc(oldest)) is not None
            }

            def stored_category(external_key: str) -> str | None:
                """The section this listing is filed under, if it is stored at all."""
                return session.execute(
                    select(Item.category).where(
                        Item.site_id == site.id, Item.external_key == external_key
                    )
                ).scalar_one_or_none()

            ctx = ScrapeContext(
                config,
                progress=log,
                should_stop=cancel.is_set,
                needs_detail=needs_detail,
                already_seen=holds_key_prefix,
                last_success_at=as_utc(site.last_success_at),
                stored_categories=stored_categories,
                email_pages=email_pages(session, site),
                sections_read_at=sections_read_at,
                stored_category=stored_category,
            )
            seen_at = utcnow()
            #: Set only when the run ended because a host was resting; read in
            #: the finally to bring the next attempt forward. See schedule_next.
            retry_in_seconds: float | None = None

            try:
                log(f"Starting {site.name} scan ({trigger}).")

                # Consumed as a stream, not collected into a list first.
                #
                # A Royal Tiger scan spends roughly sixteen minutes in the
                # scraper — nine walking seven sections in a browser, seven
                # fetching detail pages. Materializing the whole result before
                # the first INSERT meant that a restart at minute fifteen threw
                # all of it away and the next run started from nothing.
                #
                # Committing in batches as listings arrive means an interrupted
                # scan keeps everything it had reached. The next run then skips
                # what it already has: ScrapeContext.needs_detail() suppresses
                # the detail fetch for any listing that already has a
                # description and a photo, and _download_photos() picks up any
                # photo row still missing its file. Interrupted work is resumed
                # rather than repeated.
                scraped: Iterable[ScrapedItem] = scraper.scrape(ctx)

                # A scraper may yield the same key more than once — Royal Tiger
                # yields each listing from the grid, then again once its detail
                # page has filled in the description and gallery. Later wins,
                # which is what _upsert_item does anyway; the set is only here
                # so the counters and the de-list set stay honest.
                seen_keys: set[str] = set()
                dropped_keys: set[str] = set()
                #: Product pages whose choices arrived as listings of their own.
                split_parents: set[str] = set()
                created = updated = changes = 0
                duplicates = 0
                processed = 0
                left_out: dict[str, int] = {}

                for entry in scraped:
                    ctx.check_stop()
                    if not entry.external_key:
                        continue
                    already_seen = entry.external_key in seen_keys
                    _item, was_created, dropped = _upsert_item(session, site, entry, run, seen_at)
                    # A gun the catalog does not carry, by the owner's choice
                    # (app/services/unwanted.py): filed like any other so the
                    # rule reads settled facts, then deleted before it is kept
                    # -- and never counted as seen, so it cannot be de-listed,
                    # alerted on or proposed to the armory.
                    why = unwanted.reason(_item)
                    if why:
                        session.flush()
                        doomed = _item.id
                        session.expunge(_item)
                        delete_items(session, [doomed], config)
                        left_out[why] = left_out.get(why, 0) + 1
                        continue
                    if already_seen:
                        duplicates += 1
                    elif was_created:
                        created += 1
                    else:
                        updated += 1
                    if dropped:
                        dropped_keys.add(entry.external_key)
                    if entry.split_from:
                        split_parents.add(entry.split_from)
                    seen_keys.add(entry.external_key)
                    processed += 1

                    # Before going back to the scraper, which is about to
                    # spend twenty seconds on the network.
                    session.commit()
                    if processed % LOG_EVERY == 0:
                        log(f"  …{len(seen_keys)} listing(s) saved.")

                session.commit()
                log(f"Scraper returned {len(seen_keys)} listing(s).")
                if split_parents:
                    retired = _retire_split_parents(session, site, split_parents, seen_keys, config)
                    if retired:
                        log(
                            f"Replaced {retired} listing(s) that sold several guns on one page "
                            "with a listing for each gun."
                        )
                if duplicates:
                    log(f"Collapsed {duplicates} repeated key(s).")
                if left_out:
                    log(
                        "Left out, as the catalog does not carry them: "
                        + ", ".join(f"{count} {why}" for why, count in sorted(left_out.items()))
                        + "."
                    )

                changes = (
                    session.query(PriceHistory).filter(PriceHistory.scan_run_id == run.id).count()
                )

                # Only reached when the scraper ran to completion. An
                # interrupted stream raises out of the loop above, so a partial
                # result can never de-list the listings it did not get to.
                #
                # A scraper that reported "nothing has changed" deliberately
                # returned no listings, which is not the same as saying the
                # catalog is empty. De-listing on that would wipe the site.
                #
                # Nor is "I could not read any of it". A run that returned
                # *nothing* and warned while doing so has not observed an empty
                # catalog; it has failed to observe one. J&G Sales lost all 64
                # of their listings to that: one Cloudflare 403 on robots.txt
                # denied every section, the stream ended politely with nothing
                # in it, and this read the silence as "the shop is empty".
                #
                # Deliberately narrow. A run that read *some* of the catalog
                # still de-lists what it did not see, which is wrong in the
                # same way and in smaller print -- five sections refused out of
                # nine would de-list those five. Fixing that properly needs a
                # scraper to distinguish "this section was refused" from "this
                # product page was refused", which it cannot yet say.
                # Before anything is de-listed: an offline run read nothing
                # because nothing could be reached, and that is not the shop
                # having emptied its shelves.
                offline = _found_offline(ctx, log)
                held_back = offline or (bool(ctx.warnings) and not seen_keys)
                if held_back and not offline:
                    log(
                        "Nothing was read and the run warned, so no listing is "
                        "being de-listed: an unreadable catalog is not an empty one."
                    )
                if ctx.unread_categories:
                    log(
                        "Not de-listing anything filed under "
                        + ", ".join(sorted(ctx.unread_categories))
                        + ": those sections were not read this run."
                    )
                delisted = 0
                if not (ctx.unchanged or held_back):
                    active, going = _stale_items(session, site, seen_keys, ctx.unread_categories)
                    # A listing from a page only the shop's email led to goes
                    # when the page does: that is the page working, not a scan
                    # that stopped reading the shop.
                    expected = sum(1 for item in going if scraper.is_email_page(item.url))
                    shrunk = _shrink_warning(
                        active,
                        len(going) - expected,
                        scraper.max_delist_share,
                        slug=site.slug,
                        accepted=accept_delist,
                    )
                    if shrunk:
                        # A warning, so the run finishes PARTIAL and the Sites
                        # page shows it -- not a failure, because everything
                        # it did read is good and has been stored.
                        ctx.warn(shrunk)
                    else:
                        delisted = _mark_delisted(going, seen_at)
                session.commit()
                log(
                    f"Reconciled: {created} new, {updated} updated, "
                    f"{delisted} de-listed, {changes} price change(s)."
                )

                _propose_armory_rows(session, site, seen_keys, log)

                # Skipped offline: every photograph would wait out a timeout.
                images = 0 if offline else _download_photos(session, site, ctx, config)

                run.items_found = len(seen_keys)
                run.items_new = created
                run.items_updated = updated
                run.items_delisted = delisted
                run.price_changes = changes
                run.price_drops = len(dropped_keys)
                run.images_downloaded = images
                if offline:
                    run.status = ScanStatus.OFFLINE
                    run.error_message = OFFLINE_MESSAGE
                    retry_in_seconds = _offline_retry_seconds()
                else:
                    run.status = ScanStatus.PARTIAL if ctx.warnings else ScanStatus.SUCCESS
                    if ctx.warnings:
                        run.error_message = "; ".join(ctx.warnings[:10])
                    site.last_success_at = utcnow()
                session.commit()
                # A shop that publishes its stock as one advertisement at a time
                # has news the day a new one is read, so it is mailed now rather
                # than left for the digest. Only after listings were stored, and
                # never allowed to fail the scan that found them: the catalog is
                # already committed and is the part that matters.
                if getattr(scraper, "announces_new_catalog", False) and created and not offline:
                    try:
                        mailed = flyer_alert.announce(session, site, partial=bool(ctx.warnings))
                        if mailed:
                            log(f"New catalog mailed to {mailed} reader(s).")
                    except Exception as exc:  # deliberate: see above
                        session.rollback()
                        log(f"Could not mail the new catalog: {type(exc).__name__}: {exc}")
                log(f"Scan finished: {run.status.value}.")

            except ScrapeCanceled:
                run.status = ScanStatus.CANCELED
                run.error_message = "Canceled by an administrator."
                log("Scan canceled.")
            except HostResting as exc:
                # Our own register, not the vendor's answer. A run that never
                # got to ask is a failure in the sense that it produced
                # nothing, and it is emphatically not a reason to wait another
                # whole interval -- the pause it ran into is an hour at the
                # very most. So it comes back when the pause lifts.
                run.status = ScanStatus.FAILED
                run.error_message = f"{type(exc).__name__}: {exc}"
                retry_in_seconds = exc.seconds
                log(f"Scan did not ask: {run.error_message}")
                log(f"Trying again in about {max(exc.seconds, 0) / 60:.0f} minute(s).")
            except (ScrapeError, Exception) as exc:
                # A database error leaves the session unusable until it is
                # rolled back, and without this the commit in ``finally``
                # raised again: the FAILED verdict was never stored, and the
                # run sat at "running" for hours until the reaper abandoned it.
                # Every listing reconciled before the error is already
                # committed -- the loop commits as it goes -- so nothing kept
                # is lost here.
                session.rollback()
                if _found_offline(ctx, log, exc):
                    # Any request that got no answer, the browser's included,
                    # or an unguarded Disallowed: the first request of the
                    # scan, refused because its robots.txt never arrived.
                    run.status = ScanStatus.OFFLINE
                    run.error_message = OFFLINE_MESSAGE
                    retry_in_seconds = _offline_retry_seconds()
                    log(f"Scan stopped: {type(exc).__name__}: {exc}")
                else:
                    run.status = ScanStatus.FAILED
                    run.error_message = f"{type(exc).__name__}: {exc}"
                    log(f"Scan failed: {run.error_message}")
                    log(traceback.format_exc(limit=6))
            finally:
                ctx.close()
                run.finished_at = utcnow()
                run.duration_seconds = round(time.monotonic() - started, 2)
                site.last_scan_at = run.finished_at
                schedule_next(site, run.finished_at, retry_in_seconds=retry_in_seconds)
                log.flush()
                session.commit()

            # After the commit, deliberately: a message describing a scan that
            # was then rolled back would be worse than no message. Only a
            # *change* of verdict is reported -- see services/scanalerts.py --
            # so a shop broken for a fortnight does not mail every night for a
            # fortnight and teach somebody to filter it away.
            told = scanalerts.consider(session, site, run)
            if told:
                log(f"Administrators told: {site.slug} {told}.")
                log.flush()

            return run.id
    finally:
        with _lock:
            _running.pop(site_id, None)
            _cancel_flags.pop(site_id, None)


#: Keys per SELECT when gathering a scan's listings back. Under SQLite's
#: default 999-variable ceiling with room for the other bound parameters.
_KEYS_PER_QUERY = 500


def _propose_armory_rows(session: Session, site: Site, keys: set[str], log: "_RunLog") -> None:
    """Write down what this scan met and the armory cannot explain.

    At the end, over the listings this run actually touched, rather than per
    listing during the reconcile loop. Two reasons: the loop commits between
    listings to keep the write lock free, and a proposal is worth making from
    the *stored* record -- caliber filled in, rifle-or-handgun settled -- not
    from the raw scrape.

    Everything it writes is pending, so nothing here can change what a scan
    decides about a listing. A failure is a warning rather than a scan failure,
    because the catalog is already saved by this point and losing a run over a
    housekeeping pass would be a poor trade.
    """
    if not keys:
        return
    try:
        # Chunked, because SQLite caps a statement at 999 bound variables by
        # default and a first scan of a large catalog carries more keys than
        # that. Centerfire's 495 fit; SARCO's 429 fit; the next shop need not.
        keys_list = list(keys)
        items: list[Item] = []
        for start in range(0, len(keys_list), _KEYS_PER_QUERY):
            batch = keys_list[start : start + _KEYS_PER_QUERY]
            items.extend(
                session.execute(
                    select(Item).where(Item.site_id == site.id, Item.external_key.in_(batch))
                )
                .scalars()
                .all()
            )
        found = discovery.discover(session, items)
        session.commit()
    except Exception as exc:  # pragma: no cover - defensive; see the docstring
        session.rollback()
        log(f"Could not update the armory queue: {type(exc).__name__}: {exc}")
        return
    if found.total_added:
        log(f"Armory: proposed {found.summary()}, awaiting approval.")


def due_site_ids(session: Session) -> list[int]:
    """Enabled, available sites whose next scan time has arrived.

    Not a shop whose platform is resting (:mod:`.platform_rest`). A scan
    started into a week-long rest asks nothing, fails, and does it again every
    interval for the week, which would report a shop that is being left alone
    on purpose as broken. Left out instead, it is due the moment the rest ends.
    """
    now = utcnow()
    sites = (
        session.execute(select(Site).where(Site.enabled.is_(True), Site.is_available.is_(True)))
        .scalars()
        .all()
    )
    resting = platform_rest.resting_hosts(session)
    sites = [site for site in sites if cooldown.host_of(site.base_url) not in resting]
    # as_utc, because next_scan_at comes back from SQLite naive while now is
    # aware. Comparing them directly raises TypeError, and the scheduler
    # isolates each tick, so the whole schedule stopped with nothing in the log
    # and a healthy-looking scheduler thread. A NULL means "never scanned",
    # which is why the first scan of each site worked and no later one did.
    return [site.id for site in sites if (due := as_utc(site.next_scan_at)) is None or due <= now]
