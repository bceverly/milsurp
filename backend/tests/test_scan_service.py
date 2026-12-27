"""The scan engine: upserts, price history, de-listing and run bookkeeping.

Driven by a fake scraper registered into the registry, so the whole reconcile
path runs without touching a vendor site or a browser.
"""

from __future__ import annotations

import dataclasses
from datetime import timedelta

import pytest
import requests
from sqlalchemy import func, select, update

from app.models import (
    ArmoryStatus,
    FirearmKind,
    FirearmModel,
    Item,
    ItemPhoto,
    PriceHistory,
    ScanRun,
    ScanStatus,
    Site,
    as_utc,
    utcnow,
)
from app.scrapers import HostResting, ScrapedItem, ScrapeError, SiteScraper
from app.services import armory, scan_service
from app.services.image_store import FetchResult, ImageStore, StoredImage


class FakeScraper(SiteScraper):
    """Returns whatever the test hands it."""

    slug = "fake-vendor"
    name = "Fake Vendor"
    base_url = "https://fake.test/"
    description = "Test double."
    requires_browser = False
    default_interval_minutes = 60

    #: Set by the fixture before each run.
    payload: list[ScrapedItem] = []
    #: Categories to declare unread, as a scraper does for a section it never
    #: opened.
    unread: list[str] = []
    raise_error: str | None = None
    #: Seconds of cooldown to report, standing in for a run that found every
    #: one of its sections resting and so asked the vendor for nothing.
    raise_resting: float | None = None
    warn_with: str | None = None
    #: Yield this many listings, then raise, to model a scan that is cut off
    #: part way through — a restart, a killed process, a network collapse.
    fail_after: int | None = None
    #: Called after each listing is yielded, standing in for the network wait
    #: a real scraper takes before producing the next one.
    between_items = None
    #: Filled in by scrape() with what the context said this site already
    #: holds, so a test can check the wiring rather than the scraper.
    saw_stored_categories: set[str] = set()
    #: Likewise for the pages the shop's recent email linked to.
    saw_email_pages: list[str] = []
    #: Likewise for when each section was last read in full.
    saw_sections_read_at: dict = {}
    #: Keys to ask the context about, and the sections it said they are under.
    ask_stored: list[str] = []
    saw_stored: dict = {}
    #: Make this run's robots.txt fetch fail with no answer at all -- what a
    #: machine without DNS sees. "warn" handles it the way most scrapers do
    #: (skip the section, warn, carry on); "raise" lets the Disallowed escape.
    robots_unreachable: str | None = None
    #: Make an ordinary page request get no answer. "warn" catches it the way
    #: a scraper skipping one section does; "raise" lets it end the run;
    #: "browser" raises what Chrome raises for a name that will not resolve.
    network_down: str | None = None

    def scrape(self, ctx):
        type(self).saw_stored_categories = set(ctx.stored_categories)
        type(self).saw_email_pages = list(ctx.email_pages)
        type(self).saw_sections_read_at = {
            category: ctx.section_read_at(category) for category in ctx.stored_categories
        }
        type(self).saw_stored = {key: ctx.stored_category(key) for key in self.ask_stored}
        if self.raise_resting is not None:
            raise HostResting(self.base_url, self.raise_resting)
        if self.network_down == "browser":
            raise WebDriverException("unknown error: net::ERR_NAME_NOT_RESOLVED")
        if self.network_down:

            def no_answer(*_args, **_kwargs):
                raise requests.ConnectionError("Temporary failure in name resolution")

            ctx.session.request = no_answer
            ctx.sleep = lambda _seconds: None
            section = f"{self.base_url}rifles/"
            if self.network_down == "raise":
                ctx.get(section, retries=1)
            try:
                ctx.get(section, retries=1)
            except ScrapeError as exc:
                ctx.warn(f"section failed: {exc}")
        if self.robots_unreachable:

            def no_dns(_url):
                raise OSError("Temporary failure in name resolution")

            ctx.robots._fetch = no_dns
            # The suite's config turns robots.txt off; this run is about it.
            ctx.scraping = dataclasses.replace(ctx.scraping, obey_robots=True)
            section = f"{self.base_url}rifles/"
            if self.robots_unreachable == "raise":
                ctx.get(section)
            if not ctx.allowed(section):
                ctx.warn(ctx.why_not(section))
        if self.raise_error:
            raise ScrapeError(self.raise_error)
        if self.warn_with:
            ctx.warn(self.warn_with)
        for category in self.unread:
            ctx.not_read(category)
        ctx.log(f"Returning {len(self.payload)} listing(s).")
        return self._stream(ctx)

    def _stream(self, ctx):
        for index, item in enumerate(self.payload):
            if self.fail_after is not None and index >= self.fail_after:
                raise ScrapeError("connection lost part way through")
            yield item
            # Where a real scraper spends twenty seconds fetching the next
            # page. Anything the scan is holding, it holds across this.
            #
            # Read off the class, not off self: a plain function stored on the
            # class becomes a bound method through an instance, and the hook
            # would be handed the scraper as its first argument.
            hook = FakeScraper.between_items
            if hook is not None:
                hook(index)


@pytest.fixture
def fake_site(clean_db, monkeypatch):
    """Register FakeScraper and give it a site row."""
    from app import scrapers

    monkeypatch.setitem(scrapers._REGISTRY, FakeScraper.slug, FakeScraper)
    site = Site(
        slug=FakeScraper.slug,
        name=FakeScraper.name,
        base_url=FakeScraper.base_url,
        enabled=True,
        scan_interval_minutes=60,
    )
    FakeScraper.between_items = None
    clean_db.add(site)
    clean_db.commit()
    yield site
    FakeScraper.payload = []
    FakeScraper.raise_error = None
    FakeScraper.raise_resting = None
    FakeScraper.warn_with = None
    FakeScraper.fail_after = None
    FakeScraper.robots_unreachable = None
    FakeScraper.network_down = None


def listing(key: str, price: float | None = 500.0, **overrides) -> ScrapedItem:
    defaults = dict(
        external_key=key,
        url=f"https://fake.test/{key}",
        title=f"Test rifle {key}",
        price=price,
        description="A rifle.",
        category="Rifle",
    )
    defaults.update(overrides)
    return ScrapedItem(**defaults)


class TestFirstScan:
    def test_creates_items_and_prices(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a", 500.0), listing("b", 900.0)]
        run_id = scan_service.run_scan(fake_site.id, trigger="cli")

        run = clean_db.get(ScanRun, run_id)
        assert run.status == ScanStatus.SUCCESS
        assert run.items_found == 2
        assert run.items_new == 2
        assert run.items_updated == 0

        items = clean_db.execute(select(Item)).scalars().all()
        assert {i.external_key for i in items} == {"a", "b"}
        assert {i.current_price for i in items} == {500.0, 900.0}
        # A first observation is a price change, so history starts populated.
        assert clean_db.execute(select(PriceHistory)).scalars().all()

    def test_records_the_progress_log(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a")]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert "Returning 1 listing" in run.log

    def test_schedules_the_next_run(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(fake_site.id)
        clean_db.refresh(fake_site)
        assert fake_site.next_scan_at is not None
        assert fake_site.last_success_at is not None


class TestRescan:
    def test_updates_in_place_rather_than_duplicating(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a", 500.0)]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("a", 500.0, title="Renamed rifle")]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))

        assert run.items_new == 0
        assert run.items_updated == 1
        items = clean_db.execute(select(Item)).scalars().all()
        assert len(items) == 1
        assert items[0].title == "Renamed rifle"

    def test_unchanged_price_writes_no_history_row(self, fake_site, clean_db):
        """History tracks changes, not scans."""
        FakeScraper.payload = [listing("a", 500.0)]
        scan_service.run_scan(fake_site.id)
        before = len(clean_db.execute(select(PriceHistory)).scalars().all())

        scan_service.run_scan(fake_site.id)
        after = len(clean_db.execute(select(PriceHistory)).scalars().all())
        assert after == before

    def test_price_drop_is_recorded(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a", 900.0)]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("a", 700.0)]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))

        assert run.price_changes == 1
        assert run.price_drops == 1
        item = clean_db.execute(select(Item)).scalars().one()
        assert item.current_price == 700.0
        assert item.previous_price == 900.0
        assert item.lowest_price == 700.0
        assert item.highest_price == 900.0
        assert item.price_drop_amount == 200.0

    def test_price_rise_is_not_a_drop(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a", 500.0)]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("a", 800.0)]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.price_changes == 1
        assert run.price_drops == 0

    def test_sub_cent_differences_are_not_changes(self, fake_site, clean_db):
        """Float noise must not manufacture a price change on every scan."""
        FakeScraper.payload = [listing("a", 500.0)]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("a", 500.001)]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.price_changes == 0


class TestDelisting:
    def test_missing_items_are_delisted(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a"), listing("b")]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("a")]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))

        assert run.items_delisted == 1
        gone = clean_db.execute(select(Item).where(Item.external_key == "b")).scalars().one()
        assert gone.is_active is False
        assert gone.delisted_at is not None

    def test_returning_item_is_reactivated_but_keeps_its_age(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(fake_site.id)
        original = clean_db.execute(select(Item)).scalars().one().first_seen_at

        FakeScraper.payload = []
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(fake_site.id)

        item = clean_db.execute(select(Item)).scalars().one()
        assert item.is_active is True
        assert item.delisted_at is None
        # "New" must stay honest across a de-list/re-list cycle.
        assert item.first_seen_at == original


class TestAChangedKeyIsAdopted:
    """A scraper that learns a better key names the one it replaces.

    Four BigCommerce shops were stored under URL-path keys and now read the
    shop's product id. Without adoption the switch would de-list every one of
    their listings and import an identical catalog beside it, cutting the
    price history and watchers loose.
    """

    def test_the_stored_row_is_renamed_not_replaced(self, fake_site, clean_db):
        FakeScraper.payload = [listing("path-m1-garand", 900.0)]
        scan_service.run_scan(fake_site.id)
        original = clean_db.execute(select(Item)).scalars().one()
        original_id = original.id

        FakeScraper.payload = [
            listing("bc-5948", 700.0, replaces_keys=["path-m1-garand"]),
        ]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        clean_db.expire_all()

        items = clean_db.execute(select(Item)).scalars().all()
        assert [(i.id, i.external_key) for i in items] == [(original_id, "bc-5948")]
        assert run.items_new == 0
        assert run.items_delisted == 0
        # The history carried across: this is a drop from 900, not a first price.
        assert items[0].previous_price == 900.0
        assert items[0].is_active is True

    def test_once_renamed_the_old_key_is_no_longer_needed(self, fake_site, clean_db):
        FakeScraper.payload = [listing("path-a")]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("bc-1", replaces_keys=["path-a"])]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("bc-1", replaces_keys=["path-a"])]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.items_updated == 1
        assert len(clean_db.execute(select(Item)).scalars().all()) == 1

    def test_a_row_already_under_the_new_key_wins(self, fake_site, clean_db):
        """Both present means the new key arrived another way first. Renaming
        the old row onto it would collide, so the old one is left to de-list."""
        FakeScraper.payload = [listing("path-a"), listing("bc-1")]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("bc-1", replaces_keys=["path-a"])]
        scan_service.run_scan(fake_site.id)
        clean_db.expire_all()

        keys = {i.external_key: i.is_active for i in clean_db.execute(select(Item)).scalars()}
        assert keys == {"bc-1": True, "path-a": False}


class TestWhenAListingSoldIsRecorded:
    def test_the_scan_that_sees_it_sold_dates_the_sale(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("a", is_sold=True)]
        scan_service.run_scan(fake_site.id)
        clean_db.expire_all()
        item = clean_db.execute(select(Item)).scalars().one()
        assert item.sold_at is not None
        first = item.sold_at

        # A later scan that still sees it sold does not move the date.
        scan_service.run_scan(fake_site.id)
        clean_db.expire_all()
        assert clean_db.execute(select(Item)).scalars().one().sold_at == first

    def test_a_restock_clears_it(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a", is_sold=True)]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(fake_site.id)
        clean_db.expire_all()
        assert clean_db.execute(select(Item)).scalars().one().sold_at is None

    def test_a_restock_is_dated_for_back_in_stock_alerts(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a", is_sold=True)]
        scan_service.run_scan(fake_site.id)
        clean_db.expire_all()
        assert clean_db.execute(select(Item)).scalars().one().restocked_at is None
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(fake_site.id)
        clean_db.expire_all()
        assert clean_db.execute(select(Item)).scalars().one().restocked_at is not None

    def test_one_that_was_never_sold_is_not_a_restock(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(fake_site.id)
        scan_service.run_scan(fake_site.id)
        clean_db.expire_all()
        assert clean_db.execute(select(Item)).scalars().one().restocked_at is None


class TestAScanThatSuddenlyReadsFarLessDeListsNothing:
    """A normal scan de-lists a few percent. One that would remove a third of a
    catalog has far more likely stopped reading it -- a changed layout, a
    refused section -- and de-listing on that throws away price history and
    watchers for listings that are still for sale."""

    def _stock(self, fake_site, count=30):
        FakeScraper.payload = [listing(f"k{n}") for n in range(count)]
        scan_service.run_scan(fake_site.id)

    def _active(self, clean_db):
        clean_db.expire_all()
        return clean_db.execute(select(Item).where(Item.is_active.is_(True))).scalars().all()

    def test_losing_most_of_the_catalog_is_held_back(self, fake_site, clean_db):
        self._stock(fake_site)
        FakeScraper.payload = [listing(f"k{n}") for n in range(10)]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))

        assert run.items_delisted == 0
        assert len(self._active(clean_db)) == 30
        assert run.status == ScanStatus.PARTIAL
        assert "20 of 30" in run.error_message
        assert "--accept-delist" in run.error_message

    def test_an_ordinary_sell_through_still_de_lists(self, fake_site, clean_db):
        self._stock(fake_site)
        FakeScraper.payload = [listing(f"k{n}") for n in range(25)]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.items_delisted == 5
        assert run.status == ScanStatus.SUCCESS

    def test_the_operator_can_accept_it(self, fake_site, clean_db):
        self._stock(fake_site)
        FakeScraper.payload = [listing(f"k{n}") for n in range(10)]
        run = clean_db.get(
            ScanRun, scan_service.run_scan(fake_site.id, trigger="cli", accept_delist=True)
        )
        assert run.items_delisted == 20
        assert run.status == ScanStatus.SUCCESS

    def test_a_small_shelf_is_not_guarded(self, fake_site, clean_db):
        """Selling four of twelve is a third of the shelf and entirely normal."""
        self._stock(fake_site, count=12)
        FakeScraper.payload = [listing(f"k{n}") for n in range(4)]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.items_delisted == 8

    def test_a_source_that_replaces_its_catalog_is_exempt(self, fake_site, clean_db, monkeypatch):
        monkeypatch.setattr(FakeScraper, "max_delist_share", None)
        self._stock(fake_site)
        FakeScraper.payload = [listing("new-flyer-1")]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.items_delisted == 30

    def test_hunters_lodge_is_that_source(self):
        from app.scrapers.hunters_lodge import HuntersLodgeScraper

        assert HuntersLodgeScraper.max_delist_share is None


class TestWhatTheScanKnowsOfEachSection:
    """Collectors Firearms reads two sections a few pages deep each day and in
    full each week, and it decides which from these two answers."""

    def test_a_section_was_read_in_full_when_its_oldest_listing_was_seen(self, fake_site, clean_db):
        """A partial read of the newest pages keeps the newest sighting fresh
        every day; only a full read brings the oldest forward."""
        FakeScraper.payload = [listing("old", category="Used"), listing("new", category="Used")]
        scan_service.run_scan(fake_site.id)
        week_ago = utcnow() - timedelta(days=6)
        clean_db.execute(
            update(Item).where(Item.external_key == "old").values(last_seen_at=week_ago)
        )
        clean_db.commit()
        scan_service.run_scan(fake_site.id)  # whatever this scan reads, it starts with these
        read_at = FakeScraper.saw_sections_read_at["Used"]
        assert abs((read_at - as_utc(week_ago)).total_seconds()) < 1

    def test_a_listing_taken_down_no_longer_holds_its_section_back(self, fake_site, clean_db):
        FakeScraper.payload = [listing("gone", category="Used"), listing("here", category="Used")]
        scan_service.run_scan(fake_site.id)
        clean_db.execute(
            update(Item)
            .where(Item.external_key == "gone")
            .values(is_active=False, last_seen_at=utcnow() - timedelta(days=30))
        )
        clean_db.commit()
        scan_service.run_scan(fake_site.id)
        read_at = FakeScraper.saw_sections_read_at["Used"]
        assert as_utc(utcnow()) - read_at < timedelta(hours=1)

    def test_the_section_a_listing_is_stored_under(self, fake_site):
        FakeScraper.payload = [listing("a", category="Military Handguns")]
        scan_service.run_scan(fake_site.id)
        FakeScraper.ask_stored = ["a", "never-seen"]
        try:
            scan_service.run_scan(fake_site.id)
        finally:
            FakeScraper.ask_stored = []
        assert FakeScraper.saw_stored == {"a": "Military Handguns", "never-seen": None}


class TestPagesOnlyTheShopsEmailLeadsTo:
    """Empire Arms' dated "New Stuff" lists: read while current, gone after."""

    @pytest.fixture
    def emailed(self, fake_site, clean_db, monkeypatch):
        from app.models import VendorEmail, VendorEmailLink

        monkeypatch.setattr(
            FakeScraper,
            "is_email_page",
            lambda _self, url: url.startswith("https://fake.test/new/"),
        )

        def send(url, *, days_ago=0.0, message="m1"):
            mail = VendorEmail(
                message_id=message,
                site_id=fake_site.id,
                from_address="news@fake.test",
                received_at=utcnow() - timedelta(days=days_ago),
            )
            clean_db.add(mail)
            clean_db.add(VendorEmailLink(email=mail, link=url, url=url, how="direct"))
            clean_db.commit()

        return send

    def test_the_scan_is_handed_what_recent_email_linked(self, fake_site, emailed):
        emailed("https://fake.test/new/1.htm")
        emailed("https://fake.test/new/old.htm", days_ago=10, message="m0")
        scan_service.run_scan(fake_site.id)
        assert FakeScraper.saw_email_pages == ["https://fake.test/new/1.htm"]

    def test_its_listings_going_with_the_page_do_not_trip_the_guard(
        self, fake_site, clean_db, emailed
    ):
        """Fifteen of forty-five is a third: more than a normal scan de-lists,
        and exactly what a sold-out list going to the archive looks like."""
        FakeScraper.payload = [listing(f"k{n}") for n in range(30)] + [
            listing(f"new{n}", url=f"https://fake.test/new/1.htm#{n}") for n in range(15)
        ]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing(f"k{n}") for n in range(30)]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.items_delisted == 15
        assert run.status == ScanStatus.SUCCESS

    def test_the_rest_of_the_catalog_is_still_guarded(self, fake_site, clean_db, emailed):
        FakeScraper.payload = [listing(f"k{n}") for n in range(30)] + [
            listing(f"new{n}", url=f"https://fake.test/new/1.htm#{n}") for n in range(5)
        ]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [listing(f"k{n}") for n in range(15)]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.items_delisted == 0
        assert run.status == ScanStatus.PARTIAL


class TestAnUnreadableCatalogIsNotAnEmptyOne:
    """A run that read nothing and warned must not de-list the site.

    J&G Sales lost all 64 of their listings to this. One Cloudflare 403 on
    robots.txt denied every section for the cache's hour, each section warned
    and yielded nothing, the stream ended politely with an empty result, and
    the reconcile read that silence as "the shop is empty".
    """

    def active(self, session):
        return session.execute(
            select(func.count(Item.id)).where(Item.is_active.is_(True))
        ).scalar_one()

    def test_nothing_read_and_a_warning_de_lists_nothing(self, clean_db, fake_site):
        FakeScraper.payload = [listing("a"), listing("b")]
        scan_service.run_scan(fake_site.id, trigger="test")
        assert self.active(clean_db) == 2

        FakeScraper.payload = []
        FakeScraper.warn_with = "robots.txt disallows everything; stopping there."
        try:
            scan_service.run_scan(fake_site.id, trigger="test")
        finally:
            FakeScraper.warn_with = None

        assert self.active(clean_db) == 2

    def test_but_a_clean_empty_read_still_de_lists(self, clean_db, fake_site):
        """A vendor really can sell out. Without a warning, nothing went wrong
        and an empty catalog is the honest reading."""
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(fake_site.id, trigger="test")
        assert self.active(clean_db) == 1

        FakeScraper.payload = []
        scan_service.run_scan(fake_site.id, trigger="test")
        assert self.active(clean_db) == 0

    def test_and_a_partial_read_still_de_lists_what_it_did_not_see(self, clean_db, fake_site):
        """Deliberately narrow, and worth pinning so the narrowness is a choice
        rather than an oversight: a run that read *some* of the catalog goes on
        trusting what it read."""
        FakeScraper.payload = [listing("a"), listing("b")]
        scan_service.run_scan(fake_site.id, trigger="test")

        FakeScraper.payload = [listing("a")]
        FakeScraper.warn_with = "one section could not be read"
        try:
            scan_service.run_scan(fake_site.id, trigger="test")
        finally:
            FakeScraper.warn_with = None

        assert self.active(clean_db) == 1


class TestASectionThatWasNotReadIsNotDeListed:
    """The smaller, sneakier half of the J&G failure.

    A run that reads *some* of a catalog looks successful, and quietly de-lists
    every listing in the sections it never opened. `ctx.not_read(category)` is
    a scraper saying "this was a gap, not an omission".
    """

    def active(self, session):
        return session.execute(
            select(func.count(Item.id)).where(Item.is_active.is_(True))
        ).scalar_one()

    def test_its_listings_survive(self, clean_db, fake_site):
        FakeScraper.payload = [
            listing("a", category="Rifles"),
            listing("b", category="Handguns"),
        ]
        scan_service.run_scan(fake_site.id, trigger="test")
        assert self.active(clean_db) == 2

        # Next run reads the rifles and never opens the handguns.
        FakeScraper.payload = [listing("a", category="Rifles")]
        FakeScraper.unread = ["Handguns"]
        try:
            scan_service.run_scan(fake_site.id, trigger="test")
        finally:
            FakeScraper.unread = []

        assert self.active(clean_db) == 2

    def test_but_a_section_that_was_read_still_de_lists(self, clean_db, fake_site):
        FakeScraper.payload = [
            listing("a", category="Rifles"),
            listing("b", category="Handguns"),
        ]
        scan_service.run_scan(fake_site.id, trigger="test")

        # Both opened; the handgun is genuinely gone.
        FakeScraper.payload = [listing("a", category="Rifles")]
        scan_service.run_scan(fake_site.id, trigger="test")

        assert self.active(clean_db) == 1


class TestAScraperIsToldWhichSectionsItHasAlreadyRead:
    """So that "the vendor says this section has not changed" can be told
    apart from "we already have this section".

    Collectors Firearms conflated the two and skipped 132 listings it had
    never read — permanently, because a section nobody opens never changes
    either. The scraper decides; this is only about it being given the fact.
    """

    def test_a_first_scan_is_told_that_nothing_has_been_read(self, clean_db, fake_site):
        FakeScraper.payload = [listing("a", category="Rifles")]
        scan_service.run_scan(fake_site.id, trigger="test")
        # Read at the *start* of that run, when the table was still empty.
        assert FakeScraper.saw_stored_categories == set()

    def test_the_next_scan_is_told_what_the_first_one_stored(self, clean_db, fake_site):
        FakeScraper.payload = [
            listing("a", category="Rifles"),
            listing("b", category="Handguns"),
        ]
        scan_service.run_scan(fake_site.id, trigger="test")
        scan_service.run_scan(fake_site.id, trigger="test")
        assert FakeScraper.saw_stored_categories == {"Rifles", "Handguns"}

    def test_a_de_listed_section_still_counts_as_read(self, clean_db, fake_site):
        """It was opened once and found empty; that is a fact about us, not
        about whether the vendor currently stocks anything."""
        FakeScraper.payload = [listing("a", category="Rifles")]
        scan_service.run_scan(fake_site.id, trigger="test")

        FakeScraper.payload = []
        scan_service.run_scan(fake_site.id, trigger="test")  # de-lists it
        scan_service.run_scan(fake_site.id, trigger="test")
        assert FakeScraper.saw_stored_categories == {"Rifles"}

    def test_a_listing_with_no_category_contributes_nothing(self, clean_db, fake_site):
        FakeScraper.payload = [listing("a", category="Rifles"), listing("b", category=None)]
        scan_service.run_scan(fake_site.id, trigger="test")
        scan_service.run_scan(fake_site.id, trigger="test")
        assert FakeScraper.saw_stored_categories == {"Rifles"}


class TestPhotos:
    def test_photo_rows_are_recorded(self, fake_site, clean_db):
        FakeScraper.payload = [
            listing("a", image_urls=["https://fake.test/1.jpg", "https://fake.test/2.jpg"])
        ]
        scan_service.run_scan(fake_site.id)
        photos = clean_db.execute(select(ItemPhoto)).scalars().all()
        assert len(photos) == 2
        assert [p.position for p in sorted(photos, key=lambda x: x.position)] == [0, 1]

    def test_a_richer_gallery_replaces_the_grid_thumbnail(self, fake_site, clean_db):
        """The detail pass supersedes the single listing-grid image."""
        FakeScraper.payload = [listing("a", image_urls=["https://fake.test/thumb.jpg"])]
        scan_service.run_scan(fake_site.id)

        FakeScraper.payload = [
            listing("a", image_urls=["https://fake.test/1.jpg", "https://fake.test/2.jpg"])
        ]
        scan_service.run_scan(fake_site.id)

        urls = {p.source_url for p in clean_db.execute(select(ItemPhoto)).scalars().all()}
        assert urls == {"https://fake.test/1.jpg", "https://fake.test/2.jpg"}

    def test_a_gallery_that_lists_a_photo_twice_keeps_one(self, fake_site, clean_db):
        """Simpson Ltd., 2026-11-09 to 11-18: one listing's gallery named the
        same picture twice, and the second insert broke uq_photo_item_source
        on every scan of the shop.

        ScrapedItem drops repeats when it is built, but a scraper that sets
        the gallery afterward -- Simpson's detail pass, and a dozen others --
        never passes through that, so it is assigned afterward here too.
        """
        one, two = "https://fake.test/1.jpg", "https://fake.test/2.jpg"
        item = listing("a")
        item.image_urls = [one, two, one]
        FakeScraper.payload = [item]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.SUCCESS
        photos = sorted(
            clean_db.execute(select(ItemPhoto)).scalars().all(), key=lambda p: p.position
        )
        assert [(p.position, p.source_url) for p in photos] == [(0, one), (1, two)]

        # And again on the next scan, with both rows already stored.
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.SUCCESS
        assert len(clean_db.execute(select(ItemPhoto)).scalars().all()) == 2


class TestFailures:
    def test_scraper_error_fails_the_run(self, fake_site, clean_db):
        FakeScraper.raise_error = "vendor returned 503"
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.FAILED
        assert "vendor returned 503" in run.error_message

    def test_a_claim_that_fails_does_not_leave_the_shop_running(self, fake_site, monkeypatch):
        """72 scans started at once used up the connection pool, and the one
        whose database claim failed stayed "already running" in the process
        -- refused by the scheduler every minute until a restart."""
        from sqlalchemy.exc import TimeoutError as PoolTimeout

        def no_connection(_site_id):
            raise PoolTimeout("QueuePool limit of size 5 overflow 10 reached")

        monkeypatch.setattr(scan_service, "_claim_site", no_connection)
        with pytest.raises(PoolTimeout):
            scan_service.run_scan(fake_site.id)
        assert not scan_service.is_running(fake_site.id)

        monkeypatch.undo()
        FakeScraper.payload = [listing("a")]
        run = scan_service.run_scan(fake_site.id)  # not ScanBusy
        assert run

    def test_a_database_error_still_records_the_failure(self, fake_site, clean_db, monkeypatch):
        """An error that breaks the session must not leave the run "running".

        It did, for Simpson Ltd.: the commit in the scan's ``finally`` raised
        again on the dead transaction, the FAILED verdict was never stored,
        and each run sat for hours until the reaper abandoned it.
        """

        def breaks_the_session(session, item, scraped, slug):
            for _ in range(2):
                session.add(ItemPhoto(item_id=item.id, source_url="https://fake.test/x.jpg"))
            session.flush()

        monkeypatch.setattr(scan_service, "_reconcile_photos", breaks_the_session)
        FakeScraper.payload = [listing("a", image_urls=["https://fake.test/x.jpg"])]
        run_id = scan_service.run_scan(fake_site.id)

        clean_db.expire_all()
        run = clean_db.get(ScanRun, run_id)
        assert run.status == ScanStatus.FAILED
        assert "IntegrityError" in run.error_message
        assert run.finished_at is not None

    def test_a_warning_downgrades_to_partial(self, fake_site, clean_db):
        FakeScraper.payload = [listing("a")]
        FakeScraper.warn_with = "one page could not be fetched"
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.PARTIAL
        assert "one page" in run.error_message

    def test_duplicate_keys_are_collapsed(self, fake_site, clean_db):
        """Two listings sharing a key would violate the unique index."""
        FakeScraper.payload = [listing("a", 100.0), listing("a", 200.0)]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.SUCCESS
        assert run.items_found == 1
        assert clean_db.execute(select(Item)).scalars().one().current_price == 200.0

    def test_missing_scraper_marks_the_site_unavailable(self, clean_db):
        orphan = Site(slug="no-such-scraper", name="Orphan", base_url="https://x.test/")
        clean_db.add(orphan)
        clean_db.commit()
        run = clean_db.get(ScanRun, scan_service.run_scan(orphan.id))
        assert run.status == ScanStatus.FAILED
        clean_db.refresh(orphan)
        assert orphan.is_available is False

    def test_concurrent_scan_is_refused(self, fake_site, monkeypatch):
        """One scan per site; a second request is rejected, not queued."""
        monkeypatch.setitem(scan_service._running, fake_site.id, 1)
        try:
            with pytest.raises(scan_service.ScanBusy):
                scan_service.run_scan(fake_site.id)
        finally:
            scan_service._running.pop(fake_site.id, None)


class TestScheduling:
    def test_due_sites(self, fake_site, clean_db):
        # next_scan_at is NULL on a fresh site, which means "due now".
        assert fake_site.id in scan_service.due_site_ids(clean_db)

    def test_disabled_sites_are_never_due(self, fake_site, clean_db):
        fake_site.enabled = False
        clean_db.commit()
        assert fake_site.id not in scan_service.due_site_ids(clean_db)

    def test_unavailable_sites_are_never_due(self, fake_site, clean_db):
        fake_site.is_available = False
        clean_db.commit()
        assert fake_site.id not in scan_service.due_site_ids(clean_db)

    def test_reaping_orphaned_runs(self, fake_site, clean_db, app_config):
        stale = ScanRun(site_id=fake_site.id, status=ScanStatus.RUNNING)
        clean_db.add(stale)
        clean_db.commit()

        assert scan_service.reap_stale_runs(clean_db, app_config) == 1
        clean_db.refresh(stale)
        assert stale.status == ScanStatus.FAILED
        assert "did not finish" in stale.error_message


class TestARunThatFoundTheConnectionDown:
    """A robots.txt that would not come, and then nothing else would either.

    On 2026-12-24 the production VM booted before its network was up. Every
    scan's first request is a robots.txt, every one failed to resolve, and 89
    shops were marked failing, mailed about and not tried again for a day --
    with nothing wrong at any of them.
    """

    @pytest.fixture
    def offline(self, monkeypatch, fake_site, clean_db):
        from app import connectivity

        monkeypatch.setattr(connectivity, "internet_reachable", lambda: False)
        fake_site.scan_interval_minutes = 1440
        clean_db.commit()
        FakeScraper.robots_unreachable = "warn"
        return fake_site

    def test_the_run_says_offline_not_failed(self, offline, clean_db):
        run = clean_db.get(ScanRun, scan_service.run_scan(offline.id))
        assert run.status == ScanStatus.OFFLINE
        assert run.error_message.startswith("Offline:")

    def test_and_comes_back_in_about_an_hour(self, offline, clean_db):
        scan_service.run_scan(offline.id)
        clean_db.refresh(offline)
        wait = as_utc(offline.next_scan_at) - as_utc(offline.last_scan_at)
        assert timedelta(hours=1) <= wait <= timedelta(minutes=71)

    def test_not_every_scan_in_the_same_minute(self, monkeypatch):
        """Every scan in flight loses the connection together; the spread keeps
        their retries from landing together too."""
        draws = iter([0, int(scan_service.OFFLINE_RETRY_SPREAD_SECONDS)])
        monkeypatch.setattr(scan_service.secrets, "randbelow", lambda _n: next(draws))
        first = scan_service._offline_retry_seconds()
        second = scan_service._offline_retry_seconds()
        assert first == scan_service.OFFLINE_RETRY_SECONDS
        assert second - first == scan_service.OFFLINE_RETRY_SPREAD_SECONDS

    def test_nothing_is_delisted(self, offline, clean_db):
        FakeScraper.robots_unreachable = None
        FakeScraper.payload = [listing("a"), listing("b")]
        scan_service.run_scan(offline.id)

        FakeScraper.robots_unreachable = "warn"
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(offline.id)

        active = clean_db.scalars(
            select(Item.external_key).where(Item.site_id == offline.id, Item.is_active.is_(True))
        ).all()
        assert sorted(active) == ["a", "b"]

    def test_it_is_not_a_success_either(self, offline, clean_db):
        scan_service.run_scan(offline.id)
        clean_db.refresh(offline)
        assert offline.last_success_at is None

    def test_and_starts_no_failure_alert(self, offline, clean_db):
        scan_service.run_scan(offline.id)
        clean_db.refresh(offline)
        assert offline.scan_failing_since is None

    def test_a_robots_txt_that_escapes_the_scraper_is_offline_too(self, offline, clean_db):
        """The first request of a scan, refused because its rules never came,
        and nothing in the scraper catching it."""
        FakeScraper.robots_unreachable = "raise"
        run = clean_db.get(ScanRun, scan_service.run_scan(offline.id))
        assert run.status == ScanStatus.OFFLINE
        clean_db.refresh(offline)
        wait = as_utc(offline.next_scan_at) - as_utc(offline.last_scan_at)
        assert wait <= timedelta(minutes=71)

    def test_with_the_internet_there_it_is_the_shops_problem(self, offline, clean_db, monkeypatch):
        """Only the connection being down earns the early retry. A shop whose
        robots.txt will not come while everything else answers is that shop's
        verdict, on its ordinary schedule."""
        from app import connectivity

        monkeypatch.setattr(connectivity, "internet_reachable", lambda: True)
        run = clean_db.get(ScanRun, scan_service.run_scan(offline.id))
        assert run.status == ScanStatus.PARTIAL
        assert "could not read robots.txt" in run.error_message
        clean_db.refresh(offline)
        wait = as_utc(offline.next_scan_at) - as_utc(offline.last_scan_at)
        assert wait == timedelta(minutes=1440)

    def test_a_run_with_no_robots_failure_never_asks(self, fake_site, clean_db, monkeypatch):
        """The probe costs nothing on a healthy scan, because it is not made."""
        from app import connectivity

        def must_not_ask():
            raise AssertionError("asked about connectivity with no robots.txt failure")

        monkeypatch.setattr(connectivity, "internet_reachable", must_not_ask)
        FakeScraper.payload = [listing("a")]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.SUCCESS


class WebDriverException(Exception):
    """Stands in for selenium's, which is matched by name rather than imported."""


class TestAnyRequestThatGetsNoAnswer:
    """Not only robots.txt: a page, a browser load, or the error that ends the
    run. The connection does not care which request it drops."""

    @pytest.fixture
    def offline(self, monkeypatch, fake_site, clean_db):
        from app import connectivity

        monkeypatch.setattr(connectivity, "internet_reachable", lambda: False)
        fake_site.scan_interval_minutes = 1440
        clean_db.commit()
        return fake_site

    @pytest.mark.parametrize("mode", ["warn", "raise", "browser"])
    def test_a_page_the_browser_or_the_last_error_offline_is_offline(self, offline, clean_db, mode):
        FakeScraper.network_down = mode
        run = clean_db.get(ScanRun, scan_service.run_scan(offline.id))
        assert run.status == ScanStatus.OFFLINE
        clean_db.refresh(offline)
        wait = as_utc(offline.next_scan_at) - as_utc(offline.last_scan_at)
        assert timedelta(hours=1) <= wait <= timedelta(minutes=71)
        assert offline.scan_failing_since is None

    def test_a_drop_in_the_middle_counts_though_it_is_back_by_the_end(
        self, monkeypatch, fake_site, clean_db
    ):
        """Asked when the request fails, not only when the scan ends: the
        sections a ten-minute outage cost are unread either way."""
        from app import connectivity

        answers = iter([False, True, True])
        monkeypatch.setattr(connectivity, "internet_reachable", lambda: next(answers))
        fake_site.scan_interval_minutes = 1440
        clean_db.commit()
        FakeScraper.network_down = "warn"
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.OFFLINE

    def test_with_the_internet_there_a_dead_page_is_the_shops(self, fake_site, clean_db):
        FakeScraper.network_down = "warn"
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.PARTIAL

    def test_an_error_that_is_not_the_network_never_asks(self, fake_site, clean_db, monkeypatch):
        from app import connectivity

        def must_not_ask():
            raise AssertionError("asked about connectivity for a non-network failure")

        monkeypatch.setattr(connectivity, "internet_reachable", must_not_ask)
        FakeScraper.raise_error = "vendor returned 503"
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.FAILED


class TestARunThatNeverAskedComesBackSoon:
    """A scan that skipped every section because the host was resting.

    It took a second, it learned nothing, and the pause it ran into is an hour
    at the very most -- the register's own ceiling. Scheduling the next attempt
    a full interval out spends a whole day of a shop's listings on it, which is
    what Checkpoint Charlie's did: thirteen sections skipped in under a second,
    every morning, and the next attempt set for tomorrow.
    """

    def test_the_run_fails_and_says_which_kind_of_failure(self, fake_site, clean_db):
        FakeScraper.raise_resting = 600.0
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        assert run.status == ScanStatus.FAILED
        assert "HostResting" in run.error_message

    def test_and_the_next_attempt_follows_the_cooldown(self, fake_site, clean_db):
        FakeScraper.raise_resting = 600.0
        scan_service.run_scan(fake_site.id)
        clean_db.refresh(fake_site)

        wait = as_utc(fake_site.next_scan_at) - as_utc(fake_site.last_scan_at)
        assert timedelta(minutes=10) <= wait <= timedelta(minutes=11)

    def test_a_pause_shorter_than_the_floor_still_waits_the_floor(self, fake_site, clean_db):
        """A host that goes on refusing must not turn a daily scan into a
        retry loop. The register doubles its own pause from a minute towards an
        hour, and the retry follows it rather than racing it."""
        FakeScraper.raise_resting = 60.0
        scan_service.run_scan(fake_site.id)
        clean_db.refresh(fake_site)

        wait = as_utc(fake_site.next_scan_at) - as_utc(fake_site.last_scan_at)
        assert wait == timedelta(minutes=scan_service.MIN_RETRY_MINUTES)

    def test_and_it_never_lands_later_than_the_ordinary_interval(self, fake_site, clean_db):
        """MAX_COOLDOWN is an hour; this site's interval is an hour too. A
        retry is a way to come back *sooner*, never a way to defer."""
        FakeScraper.raise_resting = 3600.0
        scan_service.run_scan(fake_site.id)
        clean_db.refresh(fake_site)

        wait = as_utc(fake_site.next_scan_at) - as_utc(fake_site.last_scan_at)
        assert wait == timedelta(minutes=fake_site.scan_interval_minutes)

    def test_an_ordinary_failure_waits_its_full_interval(self, fake_site, clean_db):
        """The vendor answered and something broke. That is worth a day: it
        will not be fixed by asking again in five minutes."""
        FakeScraper.raise_error = "vendor returned 503"
        scan_service.run_scan(fake_site.id)
        clean_db.refresh(fake_site)

        wait = as_utc(fake_site.next_scan_at) - as_utc(fake_site.last_scan_at)
        assert wait == timedelta(minutes=fake_site.scan_interval_minutes)


class TestInterruptedScanKeepsItsWork:
    """A scan cut off part way must not throw away what it already had.

    This is the Royal Tiger case: sixteen minutes of browser work, a restart at
    minute fifteen, and — before the scan service consumed the scraper lazily —
    nothing at all to show for it.
    """

    def test_listings_scraped_before_the_failure_are_saved(self, fake_site, clean_db):
        FakeScraper.payload = [listing(f"k{n}") for n in range(10)]
        FakeScraper.fail_after = 6

        run_id = scan_service.run_scan(fake_site.id, trigger="manual")

        run = clean_db.get(ScanRun, run_id)
        assert run.status == ScanStatus.FAILED

        # The six that were yielded are on disk; the four that were not are not.
        keys = set(
            clean_db.execute(select(Item.external_key).where(Item.site_id == fake_site.id))
            .scalars()
            .all()
        )
        assert keys == {f"k{n}" for n in range(6)}

    def test_a_partial_scan_does_not_de_list_what_it_never_reached(self, fake_site, clean_db):
        # A complete scan first, so there is existing inventory to lose.
        FakeScraper.payload = [listing(f"k{n}") for n in range(10)]
        scan_service.run_scan(fake_site.id, trigger="manual")
        assert (
            clean_db.execute(
                select(Item).where(Item.site_id == fake_site.id, Item.is_active.is_(True))
            )
            .scalars()
            .all()
            .__len__()
            == 10
        )

        # Now a scan that dies after two listings. The other eight were never
        # reported missing — they were never looked at — so they must stay.
        FakeScraper.fail_after = 2
        scan_service.run_scan(fake_site.id, trigger="manual")

        still_active = (
            clean_db.execute(
                select(Item).where(Item.site_id == fake_site.id, Item.is_active.is_(True))
            )
            .scalars()
            .all()
        )
        assert len(still_active) == 10

    def test_the_next_scan_completes_the_job(self, fake_site, clean_db):
        FakeScraper.payload = [listing(f"k{n}") for n in range(10)]
        FakeScraper.fail_after = 6
        scan_service.run_scan(fake_site.id, trigger="manual")

        FakeScraper.fail_after = None
        run_id = scan_service.run_scan(fake_site.id, trigger="manual")

        run = clean_db.get(ScanRun, run_id)
        assert run.status == ScanStatus.SUCCESS
        assert run.items_found == 10
        # The six already stored are updates, not new listings.
        assert run.items_new == 4
        assert run.items_updated == 6


class TestRepeatedKeysInOneRun:
    """A scraper may yield a key twice: cheap version first, detailed second."""

    def test_the_later_version_wins_and_is_counted_once(self, fake_site, clean_db):
        FakeScraper.payload = [
            listing("k1", price=500.0, description=None),
            listing("k1", price=450.0, description="Now with the detail page text."),
        ]

        run_id = scan_service.run_scan(fake_site.id, trigger="manual")
        run = clean_db.get(ScanRun, run_id)

        item = clean_db.execute(select(Item).where(Item.external_key == "k1")).scalars().one()
        assert item.current_price == 450.0
        assert item.description == "Now with the detail page text."

        # One listing, not two, and it must not be double-counted as new.
        assert run.items_found == 1
        assert run.items_new == 1
        assert run.items_updated == 0

    def test_a_repeat_does_not_de_list_anything(self, fake_site, clean_db):
        FakeScraper.payload = [listing("k1"), listing("k2"), listing("k1")]
        run_id = scan_service.run_scan(fake_site.id, trigger="manual")
        run = clean_db.get(ScanRun, run_id)
        assert run.items_delisted == 0
        assert run.items_found == 2


class TestAPreviewNeverDestroysAGallery:
    """The catalog grid knows one photo. It must not speak for the rest.

    Royal Tiger yields each listing twice: once from the grid with its single
    low-resolution thumbnail, then again once the detail page has supplied the
    real gallery. Before ScrapedItem.images_are_complete existed, the grid pass
    was treated as authoritative and pruned everything it did not mention —
    which cut 207 live listings down from six and seven photos to one.
    """

    def _detailed(self, key, urls):
        item = listing(key)
        item.image_urls = list(urls)
        item.images_are_complete = True
        return item

    def _preview(self, key, url):
        item = listing(key)
        item.image_urls = [url]
        item.images_are_complete = False
        return item

    def _photo_urls(self, session, key):
        item = session.execute(select(Item).where(Item.external_key == key)).scalars().one()
        return [p.source_url for p in sorted(item.photos, key=lambda p: p.position)]

    def test_a_later_preview_leaves_the_gallery_alone(self, fake_site, clean_db):
        gallery = [f"https://fake.test/{n}.jpg" for n in range(6)]
        FakeScraper.payload = [self._detailed("k1", gallery)]
        scan_service.run_scan(fake_site.id, trigger="manual")
        assert self._photo_urls(clean_db, "k1") == gallery

        # A later scan that only got as far as the grid.
        FakeScraper.payload = [self._preview("k1", "https://fake.test/thumb.jpg")]
        scan_service.run_scan(fake_site.id, trigger="manual")
        assert self._photo_urls(clean_db, "k1") == gallery

    def test_a_preview_still_seeds_a_listing_that_has_no_photos_yet(self, fake_site, clean_db):
        FakeScraper.payload = [self._preview("k1", "https://fake.test/thumb.jpg")]
        scan_service.run_scan(fake_site.id, trigger="manual")
        # Something to show in the grid straight away, rather than a blank card.
        assert self._photo_urls(clean_db, "k1") == ["https://fake.test/thumb.jpg"]

    def test_a_complete_record_still_prunes_what_the_vendor_removed(self, fake_site, clean_db):
        FakeScraper.payload = [self._detailed("k1", ["a.jpg", "b.jpg", "c.jpg"])]
        scan_service.run_scan(fake_site.id, trigger="manual")

        FakeScraper.payload = [self._detailed("k1", ["a.jpg", "c.jpg"])]
        scan_service.run_scan(fake_site.id, trigger="manual")
        assert self._photo_urls(clean_db, "k1") == ["a.jpg", "c.jpg"]

    def test_a_preview_replaces_a_previous_preview(self, fake_site, clean_db):
        """Two grid passes in a row: the newer thumbnail wins, nothing is lost."""
        FakeScraper.payload = [self._preview("k1", "old-thumb.jpg")]
        scan_service.run_scan(fake_site.id, trigger="manual")
        FakeScraper.payload = [self._preview("k1", "new-thumb.jpg")]
        scan_service.run_scan(fake_site.id, trigger="manual")
        # Still exactly one photo; a preview must not accumulate junk either.
        assert len(self._photo_urls(clean_db, "k1")) == 1


class TestNeedsDetailIsRecordedNotGuessed:
    def test_a_preview_does_not_mark_the_listing_as_fetched(self, fake_site, clean_db):
        item = listing("k1")
        item.image_urls = ["thumb.jpg"]
        item.images_are_complete = False
        FakeScraper.payload = [item]
        scan_service.run_scan(fake_site.id, trigger="manual")

        stored = clean_db.execute(select(Item).where(Item.external_key == "k1")).scalars().one()
        # Photo rows and a description are not evidence of a detail fetch —
        # that inference is what destroyed the Royal Tiger galleries.
        assert stored.photos
        assert stored.description
        assert stored.detail_fetched_at is None

    def test_a_complete_record_marks_it(self, fake_site, clean_db):
        item = listing("k1")
        item.image_urls = ["a.jpg", "b.jpg"]
        FakeScraper.payload = [item]
        scan_service.run_scan(fake_site.id, trigger="manual")

        stored = clean_db.execute(select(Item).where(Item.external_key == "k1")).scalars().one()
        assert stored.detail_fetched_at is not None


class TestDueSiteIds:
    """The scheduler's one question: which sites should be scanned now?

    Answering it wrongly is invisible. `Scheduler._loop` isolates each tick so
    one bad tick cannot kill the thread, which means a tick that raises every
    time looks exactly like a tick with nothing to do — a scheduler thread
    alive, ticking, and never scanning anything.
    """

    def _read_back(self, session, site, next_scan_at):
        """Set next_scan_at and force it to be re-read from the database.

        The expire is the whole point. Held in memory the value is whatever
        Python assigned, timezone and all; read back from SQLite — which has no
        timezone type — it is naive. Only the second one is what the scheduler
        actually sees, and comparing it with the aware utcnow() raised
        TypeError. Without the expire this test passes against the bug.
        """
        site.next_scan_at = next_scan_at
        session.commit()
        session.expire_all()

    def test_a_site_whose_time_has_passed_is_due(self, fake_site, clean_db):
        self._read_back(clean_db, fake_site, utcnow() - timedelta(hours=1))
        assert scan_service.due_site_ids(clean_db) == [fake_site.id]

    def test_a_site_scheduled_for_later_is_not_due(self, fake_site, clean_db):
        self._read_back(clean_db, fake_site, utcnow() + timedelta(hours=1))
        assert scan_service.due_site_ids(clean_db) == []

    def test_a_site_that_has_never_been_scanned_is_due(self, fake_site, clean_db):
        # This is the one case that worked before: a NULL never reaches the
        # comparison, which is why every site scanned exactly once and then
        # never again.
        self._read_back(clean_db, fake_site, None)
        assert scan_service.due_site_ids(clean_db) == [fake_site.id]

    def test_a_completed_scan_leaves_the_site_due_again_later(self, fake_site, clean_db):
        FakeScraper.payload = [listing("k1")]
        scan_service.run_scan(fake_site.id, trigger="scheduled")
        clean_db.expire_all()

        site = clean_db.get(Site, fake_site.id)
        assert site.next_scan_at is not None
        assert scan_service.due_site_ids(clean_db) == []

        # Wind the clock past the interval; the site must come round again.
        self._read_back(clean_db, site, utcnow() - timedelta(minutes=1))
        assert scan_service.due_site_ids(clean_db) == [fake_site.id]

    def test_a_disabled_site_is_never_due(self, fake_site, clean_db):
        fake_site.enabled = False
        self._read_back(clean_db, fake_site, utcnow() - timedelta(hours=1))
        assert scan_service.due_site_ids(clean_db) == []


class TestDownloadPendingPhotos:
    """Draining the photo queue without re-scraping.

    A scan caps its own image downloads so a first pass over a large catalog
    cannot run for hours, and carries the rest forward. Left to scans alone
    that backlog drained one batch a day; the scheduler now works through it in
    the background, and this is the function it calls.
    """

    @pytest.fixture
    def images_enabled(self, monkeypatch, app_config):
        """Turn image downloading on for this class.

        The suite's config has `download_images: false`, which makes
        _download_photos return 0 before it looks at anything — so without this
        every test here would pass for the wrong reason.
        """
        enabled = dataclasses.replace(
            app_config, scraping=dataclasses.replace(app_config.scraping, download_images=True)
        )
        monkeypatch.setattr(scan_service, "get_config", lambda: enabled)
        return enabled

    def _seed_photos(self, session, site, count):
        item = Item(
            site_id=site.id,
            external_key="k1",
            url="https://fake.test/k1",
            title="Test rifle",
            first_seen_at=utcnow(),
            last_seen_at=utcnow(),
        )
        session.add(item)
        session.flush()
        for position in range(count):
            session.add(
                ItemPhoto(
                    item_id=item.id,
                    source_url=f"https://fake.test/{position}.jpg",
                    position=position,
                )
            )
        session.commit()
        return item

    def test_nothing_queued_is_not_an_error(self, fake_site, clean_db, images_enabled):
        assert scan_service.download_pending_photos() == 0

    def _always_fails(self, monkeypatch, reason="404 Not Found", permanent=True):
        """A store where every photograph refuses to arrive."""
        calls: list[str] = []

        class FailingStore:
            def __init__(self, _config, should_stop=None):
                pass

            def fetch(self, _session, _slug, url):
                calls.append(url)
                return FetchResult(None, reason, permanent=permanent)

        monkeypatch.setattr(scan_service, "ImageStore", FailingStore)
        return calls

    def test_a_url_that_is_not_a_picture_is_dropped_rather_than_queued(
        self, fake_site, clean_db, monkeypatch, images_enabled
    ):
        """DuPage Trading is why.

        Their theme lazy-loads behind a BigCommerce Stencil placeholder,
        `…/img/loading.svg`, and 23 listings each carried a row pointing at that
        one URL. Every scan re-counted them into "23 photo(s) have failed 3
        times ... run 'make photos-retry'" — advice that cannot work, because
        retrying re-queues the same dead URL for the same answer. A row that can
        never become a photograph is not a queue entry, it is litter.
        """
        self._seed_photos(clean_db, fake_site, 2)
        self._always_fails(monkeypatch, reason="unsupported content type image/svg+xml")

        class Discarding:
            def __init__(self, _config, should_stop=None):
                pass

            def fetch(self, _session, _slug, _url):
                return FetchResult(
                    None, "unsupported content type image/svg+xml", permanent=True, discard=True
                )

        monkeypatch.setattr(scan_service, "ImageStore", Discarding)
        assert scan_service.download_pending_photos() == 0

        assert clean_db.execute(select(ItemPhoto)).scalars().all() == []

    def test_and_it_is_not_reported_as_a_failure(
        self, fake_site, clean_db, monkeypatch, images_enabled
    ):
        """Nothing is missing from the listing: there was never a photograph
        there. Counting it would keep the scan PARTIAL forever over a URL the
        shop never meant as a picture."""
        item = self._seed_photos(clean_db, fake_site, 1)

        class Discarding:
            def __init__(self, _config, should_stop=None):
                pass

            def fetch(self, _session, _slug, _url):
                return FetchResult(None, "unsupported content type", permanent=True, discard=True)

        monkeypatch.setattr(scan_service, "ImageStore", Discarding)
        lines: list[str] = []
        scan_service.download_pending_photos(progress=lines.append)

        assert not any("could not be fetched" in line for line in lines)
        # Said rather than warned — a row vanishing with no line explaining it
        # is how a real bug hides.
        assert any("do not serve a picture" in line for line in lines)
        assert item.id is not None

    def test_a_real_failure_still_counts(self, fake_site, clean_db, monkeypatch, images_enabled):
        """The distinction is the point: a 404 may come back and an over-sized
        image really is a photograph the shop published. Only "this is not a
        picture" is dropped."""
        self._seed_photos(clean_db, fake_site, 1)
        self._always_fails(monkeypatch, reason="404 Not Found")

        scan_service.download_pending_photos()

        photos = clean_db.execute(select(ItemPhoto)).scalars().all()
        assert len(photos) == 1
        assert photos[0].attempts == 1
        assert photos[0].last_error == "404 Not Found"

    def test_a_failure_is_counted_and_its_reason_kept(
        self, fake_site, clean_db, monkeypatch, images_enabled
    ):
        """Without this a queued photo that can never arrive is indistinguishable
        from one not reached yet."""
        self._seed_photos(clean_db, fake_site, 2)
        self._always_fails(monkeypatch)

        assert scan_service.download_pending_photos() == 0

        photos = clean_db.execute(select(ItemPhoto)).scalars().all()
        assert [photo.attempts for photo in photos] == [1, 1]
        assert all(photo.last_error == "404 Not Found" for photo in photos)
        assert all(photo.last_attempt_at is not None for photo in photos)
        assert all(photo.filename is None for photo in photos)

    def test_it_gives_up_after_enough_failures(
        self, fake_site, clean_db, monkeypatch, images_enabled
    ):
        """A dead URL used to be retried on every scan for the life of the
        listing, silently."""
        self._seed_photos(clean_db, fake_site, 1)
        calls = self._always_fails(monkeypatch)

        for _ in range(scan_service.MAX_PHOTO_ATTEMPTS + 3):
            scan_service.download_pending_photos()

        assert len(calls) == scan_service.MAX_PHOTO_ATTEMPTS

    def test_a_passing_failure_does_not_count_against_the_budget(
        self, fake_site, clean_db, monkeypatch, images_enabled
    ):
        """A 429 is the shop having a bad afternoon, not a broken URL.

        Counting those would strand every photograph the afternoon touched —
        which is what the host cooldown exists to prevent, not to cause.
        """
        self._seed_photos(clean_db, fake_site, 1)
        calls = self._always_fails(monkeypatch, "429 after 3 attempts", permanent=False)

        for _ in range(scan_service.MAX_PHOTO_ATTEMPTS + 2):
            scan_service.download_pending_photos()

        assert len(calls) == scan_service.MAX_PHOTO_ATTEMPTS + 2, "still being tried"
        photo = clean_db.execute(select(ItemPhoto)).scalars().one()
        assert photo.attempts == 0
        # The error is still recorded, so it is visible rather than silent.
        assert photo.last_error == "429 after 3 attempts"
        assert photo.last_attempt_at is not None

    def test_the_queue_puts_the_failures_last(
        self, fake_site, clean_db, monkeypatch, images_enabled
    ):
        """The budget is finite, so a handful of dead rows at the front of an
        unordered queue starve every photograph behind them."""
        self._seed_photos(clean_db, fake_site, 4)
        photos = clean_db.execute(select(ItemPhoto).order_by(ItemPhoto.id)).scalars().all()
        # The first two have already failed once; the last two are untouched.
        for photo in photos[:2]:
            photo.attempts = 1
        clean_db.commit()
        fresh = [photo.source_url for photo in photos[2:]]

        calls = self._always_fails(monkeypatch)
        scan_service.download_pending_photos(limit=2)

        assert calls == fresh

    def test_retrying_clears_the_count_so_they_are_tried_again(
        self, fake_site, clean_db, monkeypatch, images_enabled
    ):
        """The right thing after fixing whatever was wrong, and the wrong thing
        to do on a schedule — hence a flag rather than the default."""
        self._seed_photos(clean_db, fake_site, 1)
        calls = self._always_fails(monkeypatch)

        for _ in range(scan_service.MAX_PHOTO_ATTEMPTS):
            scan_service.download_pending_photos()
        assert len(calls) == scan_service.MAX_PHOTO_ATTEMPTS

        scan_service.download_pending_photos()
        assert len(calls) == scan_service.MAX_PHOTO_ATTEMPTS, "given up on, so not asked again"

        scan_service.download_pending_photos(retry_failed=True)
        assert len(calls) == scan_service.MAX_PHOTO_ATTEMPTS + 1

    def test_a_success_clears_a_previous_error(
        self, fake_site, clean_db, monkeypatch, images_enabled
    ):
        self._seed_photos(clean_db, fake_site, 1)
        photo = clean_db.execute(select(ItemPhoto)).scalars().one()
        photo.attempts, photo.last_error = 1, "429 Too Many Requests"
        clean_db.commit()

        class WorkingStore:
            def __init__(self, _config, should_stop=None):
                pass

            def fetch(self, _session, _slug, _url):
                return FetchResult(
                    StoredImage(filename="s/a.jpg", content_type="image/jpeg", bytes=10), None
                )

        monkeypatch.setattr(scan_service, "ImageStore", WorkingStore)
        assert scan_service.download_pending_photos() == 1

        clean_db.expire_all()
        photo = clean_db.execute(select(ItemPhoto)).scalars().one()
        assert photo.filename == "s/a.jpg"
        assert photo.last_error is None

    def test_it_stops_at_the_limit_and_leaves_the_rest_queued(
        self, fake_site, clean_db, monkeypatch, images_enabled
    ):
        self._seed_photos(clean_db, fake_site, 5)

        calls: list[str] = []

        class FakeStore:
            def __init__(self, _config, should_stop=None):
                pass

            def fetch(self, _session, _slug, url):
                calls.append(url)
                return FetchResult(
                    StoredImage(
                        filename=f"f/{len(calls)}.jpg",
                        content_type="image/jpeg",
                        bytes=10,
                        thumb_filename=f"f/{len(calls)}_t.jpg",
                        thumb_bytes=5,
                        width=10,
                        height=10,
                    ),
                    None,
                )

        monkeypatch.setattr(scan_service, "ImageStore", FakeStore)

        assert scan_service.download_pending_photos(limit=2) == 2
        assert len(calls) == 2

        # The remainder is still waiting, not lost.
        remaining = (
            clean_db.execute(select(ItemPhoto).where(ItemPhoto.filename.is_(None))).scalars().all()
        )
        assert len(remaining) == 3

        # A second pass picks up where the first stopped.
        assert scan_service.download_pending_photos(limit=10) == 3
        assert len(calls) == 5

    def test_an_unknown_site_is_rejected(self, fake_site, clean_db, images_enabled):
        with pytest.raises(scan_service.ScanBusy):
            scan_service.download_pending_photos(site_slug="no-such-vendor")


class TestGeneratedCropsFollowTheReader:
    """A crop this application cuts is only as good as the code that cut it.

    Photographs come from a URL and do not change unless the vendor changes
    them, so recognizing one by its key is right. A crop out of a flyer is
    different: the page has not changed, but the reader has, and when it
    learned to include the heading above the picture every crop moved. Skipping
    on the key alone left every listing showing the picture it had been cut
    before, under its new and correct title.
    """

    @pytest.fixture(autouse=True)
    def storing_images(self, app_config, monkeypatch, tmp_path):
        """The suite runs with image storage off; these tests are about it."""
        config = dataclasses.replace(
            app_config,
            images_path=tmp_path / "images",
            scraping=dataclasses.replace(app_config.scraping, download_images=True),
        )
        config.images_path.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr("app.services.scan_service.get_config", lambda: config)
        return config

    @staticmethod
    def png(shade: int, size: tuple[int, int] = (40, 30)) -> bytes:
        import io

        from PIL import Image

        buffer = io.BytesIO()
        Image.new("L", size, shade).save(buffer, format="PNG")
        return buffer.getvalue()

    def photos_of(self, session, key="a"):
        item = session.execute(select(Item).where(Item.external_key == key)).scalar_one()
        return (
            session.execute(select(ItemPhoto).where(ItemPhoto.item_id == item.id)).scalars().all()
        )

    def test_an_unchanged_crop_is_left_alone(self, clean_db, fake_site):
        image = self.png(120)
        FakeScraper.payload = [listing("a", generated_images=[("a-001", image)])]
        scan_service.run_scan(fake_site.id, trigger="test")
        first = self.photos_of(clean_db)[0].downloaded_at

        scan_service.run_scan(fake_site.id, trigger="test")
        clean_db.expire_all()
        again = self.photos_of(clean_db)

        assert len(again) == 1
        assert again[0].downloaded_at == first

    def test_a_changed_crop_replaces_the_stored_one(self, clean_db, fake_site):
        FakeScraper.payload = [listing("a", generated_images=[("a-001", self.png(120))])]
        scan_service.run_scan(fake_site.id, trigger="test")

        taller = self.png(120, size=(40, 90))
        FakeScraper.payload = [listing("a", generated_images=[("a-001", taller)])]
        scan_service.run_scan(fake_site.id, trigger="test")
        clean_db.expire_all()
        photos = self.photos_of(clean_db)

        # Replaced in place, not added beside: the key is still the same crop.
        assert len(photos) == 1
        assert photos[0].height == 90
        assert photos[0].bytes == len(taller)

    def test_the_same_size_but_different_pixels_still_counts(
        self, clean_db, fake_site, storing_images
    ):
        """Comparing lengths alone would call these two the same picture."""
        FakeScraper.payload = [listing("a", generated_images=[("a-001", self.png(0))])]
        scan_service.run_scan(fake_site.id, trigger="test")

        other = self.png(255)
        FakeScraper.payload = [listing("a", generated_images=[("a-001", other)])]
        scan_service.run_scan(fake_site.id, trigger="test")
        clean_db.expire_all()

        store = ImageStore(storing_images)
        stored = store.absolute_path(self.photos_of(clean_db)[0].filename).read_bytes()
        assert stored == other


class TestDescriptiveFieldsAreDerivedWhereTheVendorGivesNone:
    """A catalog with no field for the caliber still names it in the title.

    Royal Tiger publishes the caliber, the country and the condition as their
    own fields; a WooCommerce shop has nowhere structured to put them. The
    first one read in came back with "7.62x54R" in every title and nothing in
    the column.
    """

    def stored(self, session, key="a"):
        return session.execute(select(Item).where(Item.external_key == key)).scalar_one()

    def test_they_are_read_out_of_the_text(self, clean_db, fake_site):
        FakeScraper.payload = [
            listing(
                "a",
                title="WWII Russian Izhevsk M91/30 Mosin-Nagant 7.62x54R",
                description="Bore is excellent with strong rifling.",
                caliber=None,
                country=None,
                condition=None,
            )
        ]
        scan_service.run_scan(fake_site.id, trigger="test")

        item = self.stored(clean_db)
        assert item.caliber == "7.62x54R"
        assert item.country == "Russia"
        assert item.condition == "Excellent"

    def test_what_the_vendor_states_is_never_overwritten(self, clean_db, fake_site):
        """Their field beats our reading of their prose."""
        FakeScraper.payload = [
            listing(
                "a",
                title="Mosin-Nagant 7.62x54R",
                description="Bore is excellent.",
                caliber="7.62x54mmR",
                country="Soviet Union",
                condition="Fair",
            )
        ]
        scan_service.run_scan(fake_site.id, trigger="test")

        item = self.stored(clean_db)
        assert (item.caliber, item.country, item.condition) == (
            "7.62x54mmR",
            "Soviet Union",
            "Fair",
        )


class TestAStatedValueSurvivesTheNextScan:
    """The scan that does not re-read the product page must not undo the one
    that did.

    A scraper skips the product page of a listing it has already fetched one
    for — that is what keeps a re-scan cheap — so a caliber, maker, country or
    grade that only the product page carries arrives empty on every scan after
    the first. Empty means "I did not ask", not "the vendor no longer says".

    Reading it the second way cost the whole of the Legacy Collectibles spec
    table one scan after it landed: they publish "Maker: IMI" in a field of
    their own, and their Uzi came back a **Luger** — read out of "9mm Luger" in
    the title — with every bore grade they publish gone the same way.
    """

    def stored(self, session, key="a"):
        return session.execute(select(Item).where(Item.external_key == key)).scalar_one()

    def test_the_second_scan_keeps_what_the_first_was_told(self, clean_db, fake_site):
        FakeScraper.payload = [
            listing(
                "a",
                title="IMI Model 45 Uzi - 9mm Luger",
                caliber="9mm Luger",
                country="Israel",
                manufacturer="IMI",
                condition="9/10",
            )
        ]
        scan_service.run_scan(fake_site.id, trigger="test")

        # The same listing as a re-scan sees it: catalog only, no product page.
        FakeScraper.payload = [listing("a", title="IMI Model 45 Uzi - 9mm Luger")]
        scan_service.run_scan(fake_site.id, trigger="test")

        item = self.stored(clean_db)
        assert item.manufacturer == "IMI"
        assert item.country == "Israel"
        assert item.condition == "9/10"

    def test_and_a_value_the_vendor_changes_still_wins(self, clean_db, fake_site):
        """Keeping what we were told is not refusing to be told again."""
        FakeScraper.payload = [listing("a", title="Mosin", caliber="7.62x54mmR")]
        scan_service.run_scan(fake_site.id, trigger="test")

        FakeScraper.payload = [listing("a", title="Mosin", caliber="7.62x53R")]
        scan_service.run_scan(fake_site.id, trigger="test")

        assert self.stored(clean_db).caliber == "7.62x53R"


class TestTheArmorySuppliesACountryNobodyStated:
    """The case the model's country exists for.

    "M1 Garand, EXC, all matching" names no country and there is nothing in it
    to read one out of, so the listing had none -- and the browse page's
    country filter had no opinion about it. The armory knows the pattern is
    American whoever built the rifle.
    """

    def stored(self, session, key="a"):
        return session.execute(select(Item).where(Item.external_key == key)).scalar_one()

    @pytest.fixture
    def garand(self, clean_db):
        row = FirearmModel(
            name="M1 Garand",
            kind=FirearmKind.RIFLE,
            country="United States",
            status=ArmoryStatus.APPROVED,
        )
        clean_db.add(row)
        clean_db.commit()
        armory.invalidate()
        yield row
        armory.invalidate()

    def test_a_title_that_names_no_country_gets_the_models(self, clean_db, fake_site, garand):
        FakeScraper.payload = [
            listing("a", title="M1 Garand, EXC, all matching", description=None, country=None)
        ]
        scan_service.run_scan(fake_site.id, trigger="test")
        assert self.stored(clean_db).country == "United States"

    def test_a_title_that_names_one_keeps_what_it_says(self, clean_db, fake_site, garand):
        """A K98k assembled in Brno after the war is a German pattern made in
        Czechoslovakia, and whoever wrote the listing was looking at the gun."""
        FakeScraper.payload = [
            listing("a", title="Italian M1 Garand, Beretta rebuild", country=None)
        ]
        scan_service.run_scan(fake_site.id, trigger="test")
        assert self.stored(clean_db).country == "Italy"

    def test_and_so_does_a_vendor_who_states_one(self, clean_db, fake_site, garand):
        FakeScraper.payload = [
            listing("a", title="M1 Garand, EXC, all matching", country="Denmark")
        ]
        scan_service.run_scan(fake_site.id, trigger="test")
        assert self.stored(clean_db).country == "Denmark"

    def test_a_pending_model_supplies_nothing(self, clean_db, fake_site, garand):
        garand.status = ArmoryStatus.PENDING
        clean_db.commit()
        armory.invalidate()
        FakeScraper.payload = [
            listing("a", title="M1 Garand, EXC, all matching", description=None, country=None)
        ]
        scan_service.run_scan(fake_site.id, trigger="test")
        assert self.stored(clean_db).country is None


class TestAScanFillsTheArmoryQueue:
    """The half that was missing: the armory was read by every scan and never
    written to, so meeting a gun the table had never heard of recorded nothing.
    """

    def test_an_unknown_designation_is_proposed(self, clean_db, fake_site):
        FakeScraper.payload = [
            listing("a", title="Winchester Model 1873 Lever Action Rifle", caliber=None)
        ]
        scan_service.run_scan(fake_site.id, trigger="test")
        row = clean_db.query(FirearmModel).filter_by(name="Winchester Model 1873").one()
        assert row.status is ArmoryStatus.PENDING
        assert "Winchester" in (row.first_seen_in or "")

    def test_it_is_reported_in_the_scan_log(self, clean_db, fake_site):
        FakeScraper.payload = [
            listing("a", title="Winchester Model 1873 Lever Action Rifle", caliber=None)
        ]
        run_id = scan_service.run_scan(fake_site.id, trigger="test")
        run = clean_db.get(ScanRun, run_id)
        assert "Armory: proposed" in (run.log or "")

    def test_it_does_not_make_the_scan_partial(self, clean_db, fake_site):
        """Proposals are housekeeping. They must not change what a scan reports
        about the catalog it just saved."""
        FakeScraper.payload = [
            listing("a", title="Winchester Model 1873 Lever Action Rifle", caliber=None)
        ]
        run_id = scan_service.run_scan(fake_site.id, trigger="test")
        assert clean_db.get(ScanRun, run_id).status is ScanStatus.SUCCESS

    def test_a_second_scan_proposes_nothing_new(self, clean_db, fake_site):
        FakeScraper.payload = [
            listing("a", title="Winchester Model 1873 Lever Action Rifle", caliber=None)
        ]
        scan_service.run_scan(fake_site.id, trigger="test")
        run_id = scan_service.run_scan(fake_site.id, trigger="test")
        assert "Armory: proposed" not in (clean_db.get(ScanRun, run_id).log or "")
        assert clean_db.query(FirearmModel).filter_by(name="Winchester Model 1873").count() == 1

    def test_a_catalog_larger_than_sqlites_variable_limit(self, clean_db, fake_site):
        """The keys are gathered back in one SELECT, and SQLite caps a
        statement at 999 bound variables. A first scan of a large shop carries
        more listings than that."""
        FakeScraper.payload = [
            listing(f"k{n}", title=f"Winchester Model 18{n:02d} Rifle", caliber=None)
            for n in range(scan_service._KEYS_PER_QUERY + 120)
        ]
        run_id = scan_service.run_scan(fake_site.id, trigger="test")
        assert clean_db.get(ScanRun, run_id).status is ScanStatus.SUCCESS
        assert clean_db.query(FirearmModel).count() > 0

    def test_nothing_proposed_decides_anything(self, clean_db, fake_site):
        """A pending row is inert, which is what makes proposing from a guess
        safe. The listing must not take a kind or a caliber from one."""
        FakeScraper.payload = [
            listing("a", title="Winchester Model 1873 Lever Action Rifle", caliber=None)
        ]
        scan_service.run_scan(fake_site.id, trigger="test")
        item = clean_db.execute(select(Item).where(Item.external_key == "a")).scalar_one()
        assert item.firearm_model_id is None


class TestTheWriteLockIsNotHeldAcrossTheNetwork:
    """Why a scan must commit on a clock, not only on a count.

    SQLite has one writer. A scan takes the write lock the moment it saves a
    listing and holds it until it commits, so batching by count alone means
    holding it for however long the vendor takes to hand over the next
    twenty-five listings. Against a shop that wants twenty seconds between
    requests that is eight minutes, and every write the web application
    attempts in that window waits out its busy timeout and fails — signing in
    updates a last-seen timestamp, so signing in returned a 500.
    """

    @pytest.fixture
    def commits(self):
        """Count commits on any session, via SQLAlchemy's own event."""
        from sqlalchemy import event
        from sqlalchemy.orm import Session as SessionClass

        counted: list[int] = [0]

        def bump(_session):
            counted[0] += 1

        event.listen(SessionClass, "after_commit", bump)
        yield counted
        event.remove(SessionClass, "after_commit", bump)

    def clock(self, monkeypatch, step: float):
        """A monotonic clock that advances by `step` every time it is read."""
        now = [1000.0]

        def read():
            now[0] += step
            return now[0]

        monkeypatch.setattr("app.services.scan_service.time.monotonic", read)

    def test_a_slow_vendor_gets_a_commit_between_listings(
        self, clean_db, fake_site, monkeypatch, commits
    ):
        FakeScraper.payload = [listing(str(index)) for index in range(5)]
        self.clock(monkeypatch, step=5.0)

        scan_service.run_scan(fake_site.id, trigger="test")

        # Five listings, five commits at least: one each, rather than one for
        # the batch of twenty-five that never arrives.
        assert commits[0] >= 5

    def test_a_fast_vendor_still_gets_the_cheap_batch(
        self, clean_db, fake_site, monkeypatch, commits
    ):
        """The batching is what makes a fast scan cheap; it must survive.

        Compared against a slow run rather than against a fixed number: a scan
        commits a few times whatever happens — opening the run, finishing it —
        and what is under test is the commits the *listings* cause.
        """
        FakeScraper.payload = [listing(str(index)) for index in range(5)]

        self.clock(monkeypatch, step=0.0)
        scan_service.run_scan(fake_site.id, trigger="test")
        fast = commits[0]

        commits[0] = 0
        self.clock(monkeypatch, step=5.0)
        scan_service.run_scan(fake_site.id, trigger="test")
        slow = commits[0]

        assert fast < slow

    def test_and_everything_still_lands(self, clean_db, fake_site, monkeypatch):
        FakeScraper.payload = [listing(str(index)) for index in range(5)]
        self.clock(monkeypatch, step=5.0)

        scan_service.run_scan(fake_site.id, trigger="test")

        assert clean_db.execute(select(func.count(Item.id))).scalar_one() == 5


class TestTheWriteLockIsFreeBetweenListings:
    """The property the whole thing exists for, checked the way it is felt.

    SQLite has one writer. A scan that keeps a transaction open while it waits
    on the network holds the write lock for as long as the *vendor* takes, and
    every write the web application attempts meanwhile fails — signing in
    updates a last-seen timestamp, so signing in returned a 500.

    Checked from a separate connection, because that is what the web
    application is. An earlier fix committed "every N listings, or every N
    seconds checked when a listing arrives", passed its own tests, and failed
    this one: ten listings arrive in milliseconds, sit below the batch size,
    and the lock is then held across the twenty-second fetch of the next page
    — with the clock never checked, because checking it happens when a listing
    arrives.
    """

    def another_connection(self):
        """A connection like the web application's: separate, and impatient."""
        import sqlite3

        from app.config import get_config

        connection = sqlite3.connect(str(get_config().database_path), timeout=0.5)
        connection.execute("PRAGMA busy_timeout=500")
        return connection

    def can_write(self) -> bool:
        import sqlite3

        connection = self.another_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.rollback()
        except sqlite3.OperationalError:
            return False
        else:
            return True
        finally:
            connection.close()

    def test_another_connection_can_write_between_listings(self, clean_db, fake_site):
        free: list[bool] = []
        FakeScraper.between_items = lambda _index: free.append(self.can_write())
        FakeScraper.payload = [listing(str(index)) for index in range(4)]

        scan_service.run_scan(fake_site.id, trigger="test")

        assert free == [True, True, True, True]

    def test_and_the_work_is_visible_there_too(self, clean_db, fake_site):
        """Not merely unlocked but committed, so an interrupted scan keeps what
        it had reached."""
        counts: list[int] = []

        def count(_index):
            connection = self.another_connection()
            try:
                counts.append(connection.execute("SELECT count(*) FROM items").fetchone()[0])
            finally:
                connection.close()

        FakeScraper.between_items = count
        FakeScraper.payload = [listing(str(index)) for index in range(4)]

        scan_service.run_scan(fake_site.id, trigger="test")

        assert counts == [1, 2, 3, 4]


class TestPhotoDownloadsDoNotHoldTheLockEither:
    """The second loop with the same bug, found after the first was fixed.

    Each iteration downloads an image over the network, and it committed every
    fifty — so the write lock was held across up to fifty downloads. It runs at
    the *end* of a scan, which is where a person trying to sign in would meet
    it.
    """

    @pytest.fixture
    def storing_images(self, app_config, monkeypatch, tmp_path):
        config = dataclasses.replace(
            app_config,
            images_path=tmp_path / "images",
            scraping=dataclasses.replace(app_config.scraping, download_images=True),
        )
        config.images_path.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr("app.services.scan_service.get_config", lambda: config)
        return config

    @pytest.fixture
    def commits(self):
        from sqlalchemy import event
        from sqlalchemy.orm import Session as SessionClass

        counted = [0]

        def bump(_session):
            counted[0] += 1

        event.listen(SessionClass, "after_commit", bump)
        yield counted
        event.remove(SessionClass, "after_commit", bump)

    def test_a_slow_image_host_gets_a_commit_between_photos(
        self, clean_db, fake_site, monkeypatch, storing_images, commits
    ):
        monkeypatch.setattr(
            "app.services.image_store.ImageStore.fetch",
            lambda *_args, **_kwargs: FetchResult(
                StoredImage(
                    filename="s/a.jpg",
                    thumb_filename="s/a_t.jpg",
                    content_type="image/jpeg",
                    bytes=10,
                    thumb_bytes=5,
                    width=10,
                    height=10,
                ),
                None,
            ),
        )
        FakeScraper.payload = [
            listing("a", image_urls=[f"https://fake.test/{n}.jpg" for n in range(6)])
        ]
        now = [1000.0]

        def slow():
            now[0] += 5.0
            return now[0]

        monkeypatch.setattr("app.services.scan_service.time.monotonic", slow)

        scan_service.run_scan(fake_site.id, trigger="test")

        # Six photos, and the loop used to commit once for all of them.
        assert commits[0] >= 6


class TestOnlyOneProcessScansASite:
    """A scan claimed its site in a process-local dictionary.

    So the CLI and the web application could not see each other's runs. Both
    scanned Collectors Firearms at once, at twice the request rate their
    robots.txt asks for, and the vendor answered with 429s. Worse, each
    process's stale-run reaper marked the other's *live* scan as failed,
    because a RUNNING row it did not own looked orphaned.

    The database is the only thing the two processes share, so the claim lives
    there.
    """

    def running_row(self, session, site, *, pid, host=None, minutes_ago=0):
        import socket

        run = ScanRun(
            site_id=site.id,
            trigger="manual",
            status=ScanStatus.RUNNING,
            started_at=utcnow() - timedelta(minutes=minutes_ago),
            owner_host=host if host is not None else socket.gethostname(),
            owner_pid=pid,
        )
        session.add(run)
        session.commit()
        return run

    def test_a_live_scan_in_another_process_blocks_a_second(self, clean_db, fake_site):
        import os

        self.running_row(clean_db, fake_site, pid=os.getpid())
        FakeScraper.payload = [listing("a")]

        with pytest.raises(scan_service.ScanBusy, match="already running"):
            scan_service.run_scan(fake_site.id, trigger="test")

    def test_and_says_which_process(self, clean_db, fake_site):
        import os

        self.running_row(clean_db, fake_site, pid=os.getpid())
        with pytest.raises(scan_service.ScanBusy, match=str(os.getpid())):
            scan_service.run_scan(fake_site.id, trigger="test")

    def test_a_row_whose_process_is_gone_does_not_block(self, clean_db, fake_site):
        """A crash should not lock a site out until its timeout."""
        stale = self.running_row(clean_db, fake_site, pid=999_999)
        FakeScraper.payload = [listing("a")]

        scan_service.run_scan(fake_site.id, trigger="test")

        clean_db.expire_all()
        assert clean_db.get(ScanRun, stale.id).status == ScanStatus.FAILED

    def test_nor_does_one_from_before_this_column_existed(self, clean_db, fake_site):
        """Rows written by an older version have no owner recorded."""
        self.running_row(clean_db, fake_site, pid=None, host=None)
        FakeScraper.payload = [listing("a")]
        scan_service.run_scan(fake_site.id, trigger="test")

    def test_another_machine_is_left_to_the_timeout(self, clean_db, fake_site):
        """A pid means nothing on somebody else's host, so it is not evidence
        either way — but a recent run there is still a claim."""
        self.running_row(clean_db, fake_site, pid=1, host="some-other-host")
        FakeScraper.payload = [listing("a")]

        scan_service.run_scan(fake_site.id, trigger="test")

    def test_the_new_run_records_who_owns_it(self, clean_db, fake_site):
        import os
        import socket

        FakeScraper.payload = [listing("a")]
        run_id = scan_service.run_scan(fake_site.id, trigger="test")

        run = clean_db.get(ScanRun, run_id)
        assert run.owner_pid == os.getpid()
        assert run.owner_host == socket.gethostname()

    def test_the_reaper_leaves_another_process_s_live_scan_alone(self, clean_db, fake_site):
        import os

        live = self.running_row(clean_db, fake_site, pid=os.getpid())

        assert scan_service.reap_stale_runs(clean_db) == 0
        clean_db.expire_all()
        assert clean_db.get(ScanRun, live.id).status == ScanStatus.RUNNING

    def test_but_still_reaps_one_that_has_timed_out(self, clean_db, fake_site):
        import os

        old = self.running_row(clean_db, fake_site, pid=os.getpid(), minutes_ago=600)

        assert scan_service.reap_stale_runs(clean_db) == 1
        clean_db.expire_all()
        assert clean_db.get(ScanRun, old.id).status == ScanStatus.FAILED


class TestOnePageSplitIntoListings:
    """A product page that sells several guns, read first as one listing and
    then as a listing per gun (app.scrapers.choices): the combined row goes,
    and is neither de-listed -- the market would read it as a departure -- nor
    counted toward the guard against a scan that suddenly reads less."""

    def test_the_combined_listing_is_replaced_by_its_choices(self, fake_site, clean_db):
        FakeScraper.payload = [listing("bag", price=10.0), listing("other")]
        scan_service.run_scan(fake_site.id)
        bag_id = clean_db.query(Item).filter_by(external_key="bag").one().id

        FakeScraper.payload = [
            listing("bag#1", price=119.99, split_from="bag"),
            listing("bag#2", price=269.99, split_from="bag", is_sold=True),
            listing("other"),
        ]
        run = clean_db.get(ScanRun, scan_service.run_scan(fake_site.id))
        clean_db.expire_all()
        assert clean_db.get(Item, bag_id) is None
        keys = {
            row.external_key: (row.current_price, row.is_sold, row.is_active)
            for row in clean_db.query(Item).filter_by(site_id=fake_site.id)
        }
        assert keys == {
            "bag#1": (119.99, False, True),
            "bag#2": (269.99, True, True),
            "other": (500.0, False, True),
        }
        assert run.status == ScanStatus.SUCCESS
        assert "Replaced 1 listing(s)" in (run.log or "")

    def test_a_photo_file_its_choices_share_is_kept(self, fake_site, clean_db, app_config):
        """The store names a file by its contents, so the grab bag and the gun
        it shows share one file. Deleting the bag deleted it: 662 Classic
        Firearms listings lost their photographs on 2026-10-11."""
        store = ImageStore(app_config)
        shared, only_bags = f"{fake_site.slug}/aa/shared.jpg", f"{fake_site.slug}/bb/only.jpg"
        for name in (shared, only_bags):
            path = store.absolute_path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"jpeg")
        bag = Item(site_id=fake_site.id, external_key="bag", url="https://x.test/bag", title="Bag")
        gun = Item(
            site_id=fake_site.id, external_key="bag#3", url="https://x.test/bag", title="XD-M"
        )
        clean_db.add_all([bag, gun])
        clean_db.flush()
        clean_db.add_all(
            [
                ItemPhoto(item_id=bag.id, source_url="https://x.test/hg3.png", filename=shared),
                ItemPhoto(item_id=bag.id, source_url="https://x.test/all.png", filename=only_bags),
                ItemPhoto(item_id=gun.id, source_url="https://x.test/hg3.png", filename=shared),
            ]
        )
        clean_db.commit()
        site = clean_db.get(Site, fake_site.id)
        assert scan_service._retire_split_parents(clean_db, site, {"bag"}, set(), app_config) == 1
        assert store.absolute_path(shared).exists()
        assert not store.absolute_path(only_bags).exists()

    def test_the_guns_are_dated_as_the_page_was_not_as_new(self, fake_site, clean_db):
        FakeScraper.payload = [listing("bag", price=10.0)]
        scan_service.run_scan(fake_site.id)
        page_seen = clean_db.query(Item).filter_by(external_key="bag").one().first_seen_at

        FakeScraper.payload = [listing("bag#1", split_from="bag")]
        scan_service.run_scan(fake_site.id)
        clean_db.expire_all()
        child = clean_db.query(Item).filter_by(external_key="bag#1").one()
        assert child.first_seen_at == page_seen

    def test_an_interrupted_scan_removes_nothing(self, fake_site, clean_db):
        FakeScraper.payload = [listing("bag", price=10.0)]
        scan_service.run_scan(fake_site.id)
        FakeScraper.payload = [
            listing("bag#1", split_from="bag"),
            listing("bag#2", split_from="bag"),
        ]
        FakeScraper.fail_after = 1
        scan_service.run_scan(fake_site.id)
        clean_db.expire_all()
        assert clean_db.query(Item).filter_by(external_key="bag").one().is_active
