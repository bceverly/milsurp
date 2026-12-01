"""Collectors Firearms: which sections a run reads, and which it skips.

Their catalog is nine sections behind a thirty-second crawl delay, so a full
pass is hours. The scraper reads their category sitemap first and skips any
section whose ``lastmod`` predates our last successful scan.

These tests are about the one decision that saving turns on -- **is it safe to
not read this?** -- because getting it wrong is silent both ways: skip a
section we have never read and its listings never arrive; fail to declare a
skipped section unread and its listings are de-listed as though the shop had
emptied them.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.scrapers.base import ScrapedItem
from app.scrapers.collectors_firearms import CollectorsFirearmsScraper
from app.scrapers.woocommerce import WooCommerceScraper

#: Two sections edited long ago, two edited since. Only the paths matter.
SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset>
  <url>
    <loc>https://collectorsfirearms.com/product-category/rifles/foreign-military-rifles/</loc>
    <lastmod>2026-09-01T10:00:00+00:00</lastmod>
  </url>
  <url>
    <loc>https://collectorsfirearms.com/product-category/antique-long-guns/u-s-military-antique-long-guns/</loc>
    <lastmod>2026-09-01T10:00:00+00:00</lastmod>
  </url>
  <url>
    <loc>https://collectorsfirearms.com/product-category/modern-handguns/lugers/</loc>
    <lastmod>2026-09-09T10:00:00+00:00</lastmod>
  </url>
</urlset>
"""

LAST_SUCCESS = datetime(2026, 9, 8, 8, 33, tzinfo=UTC)


@pytest.fixture
def ctx(ctx_factory):
    """A context that answers the sitemap request and nothing else."""

    def build(*, stored_categories=(), last_success_at=LAST_SUCCESS, sitemap=SITEMAP):
        context = ctx_factory(last_success_at=last_success_at, stored_categories=stored_categories)
        context.get_text = lambda url, **_: sitemap  # type: ignore[method-assign]
        return context

    return build


class TestWhichSectionsAreSkipped:
    def unchanged(self, context):
        """The section URLs the scraper believes have not moved."""
        return CollectorsFirearmsScraper()._changed_since(context)

    def test_a_section_the_shop_edited_after_our_last_scan_is_not_skipped(self, ctx):
        lugers = "https://collectorsfirearms.com/product-category/modern-handguns/lugers/"
        assert lugers not in self.unchanged(ctx())

    def test_a_section_untouched_since_then_is_a_candidate_to_skip(self, ctx):
        rifles = "https://collectorsfirearms.com/product-category/rifles/foreign-military-rifles/"
        assert rifles in self.unchanged(ctx())

    def test_with_no_previous_success_every_section_is_walked(self, ctx):
        """There is no "since" to compare against, so the question cannot be
        asked and the honest answer is to read everything."""
        assert self.unchanged(ctx(last_success_at=None)) is None

    def test_an_unreadable_sitemap_walks_every_section_too(self, ctx, ctx_factory):
        """One failed request must not turn into nine unread sections."""
        context = ctx_factory(last_success_at=LAST_SUCCESS)

        def refuse(_url, **_kwargs):
            raise OSError("connection reset")

        context.get_text = refuse  # type: ignore[method-assign]
        assert self.unchanged(context) is None


class TestUnchangedIsNotTheSameAsAlreadyRead:
    """The bug this class exists for, in the words of the run that had it:

        [15:28:15] U.S. Military Antique Long Guns: unchanged since the last
                   scan; skipping it.

    It was unchanged. It was also 132 listings that had never been read: the
    section was added as a source *after* the last successful scan, so there
    was nothing stored under it and nothing to compare. Skipping on
    "unchanged" alone closes the trap permanently, because a section nobody
    opens never changes either -- it would have been skipped again on every
    future run, and five more new sections were still ahead of that one.
    """

    def sections_read(self, context, monkeypatch):
        """Which sections a run would actually walk."""
        scraper = CollectorsFirearmsScraper()
        walked = []

        def record(_ctx, source, _seen):
            walked.append(source["category"])
            return iter(())

        monkeypatch.setattr(scraper, "_walk", record)
        list(scraper._stream(context))
        return walked

    def test_an_unchanged_section_we_have_never_read_is_read_anyway(self, ctx, monkeypatch):
        walked = self.sections_read(ctx(stored_categories=()), monkeypatch)
        assert "U.S. Military Antique Long Guns" in walked
        assert "Foreign Military Rifles" in walked

    def test_and_the_reason_is_logged_rather_than_left_to_be_inferred(self, ctx, monkeypatch):
        lines = []
        context = ctx(stored_categories=())
        context._progress = lines.append
        self.sections_read(context, monkeypatch)
        assert any("nothing is stored from it yet; reading it" in line for line in lines)

    def test_once_it_has_been_read_the_saving_applies_as_before(self, ctx, monkeypatch):
        """The optimization is not being thrown away -- it is being made to
        wait until it is true."""
        walked = self.sections_read(
            ctx(stored_categories={"Foreign Military Rifles", "U.S. Military Antique Long Guns"}),
            monkeypatch,
        )
        assert "Foreign Military Rifles" not in walked
        assert "U.S. Military Antique Long Guns" not in walked
        assert "Lugers" in walked

    def test_a_skipped_section_is_still_declared_unread(self, ctx, monkeypatch):
        """Which is what stops the reconcile de-listing everything in it."""
        context = ctx(stored_categories={"Foreign Military Rifles"})
        self.sections_read(context, monkeypatch)
        assert "Foreign Military Rifles" in context.unread_categories

    def test_a_section_that_is_read_is_not_declared_unread(self, ctx, monkeypatch):
        context = ctx(stored_categories=())
        self.sections_read(context, monkeypatch)
        assert context.unread_categories == set()


class TestTheContextAnswersTheQuestion:
    def test_nothing_known_means_nothing_has_been_read(self, ctx_factory):
        """A scraper used standalone reads every section, which is the safe
        direction: reading twice costs time, never reading costs a gap."""
        context = ctx_factory()
        assert context.holds_category("Lugers") is False

    def test_a_stored_section_is_reported_as_read(self, ctx_factory):
        context = ctx_factory(stored_categories={"Lugers"})
        assert context.holds_category("Lugers") is True

    def test_a_listing_with_no_category_cannot_answer_it(self, ctx_factory):
        context = ctx_factory(stored_categories={"Lugers"})
        assert context.holds_category(None) is False
        assert context.holds_category("") is False


class TestTheUsedHandgunsAreReadDaily:
    """Pre-Owned Handguns and Smith & Wesson, added 2026-11-30.

    The rest of this shop is collector stock that sits for months and is read
    in full once a week. A used .44 Magnum revolver is gone in days, so these
    two have their newest pages read on every scan -- and are still read in
    full weekly, because that is the only thing that notices a gun has sold.
    """

    HANDGUNS = ("Pre-Owned Handguns", "Smith & Wesson Handguns")

    def walked(self, context, monkeypatch):
        """Each section the run walked, and how many pages it asked for."""
        scraper = CollectorsFirearmsScraper()
        walked = {}

        def record(_self, _ctx, source, _seen):
            walked[source["category"]] = source.get("max_pages")
            return iter(())

        monkeypatch.setattr(WooCommerceScraper, "_walk", record)
        list(scraper._stream(context))
        return walked

    def every_section(self, when):
        return {source["category"]: when for source in CollectorsFirearmsScraper.sources}

    @pytest.fixture
    def read(self, ctx_factory):
        """A context whose sections were each last read in full at ``when``."""

        def build(sections_read_at):
            context = ctx_factory(
                stored_categories=set(sections_read_at),
                sections_read_at=sections_read_at,
            )
            context.get_text = lambda url, **_: "<urlset/>"  # type: ignore[method-assign]
            return context

        return build

    def test_between_full_reads_only_the_handgun_sections_newest_pages_are_read(
        self, read, monkeypatch
    ):
        yesterday = datetime.now(UTC) - timedelta(days=1)
        context = read(self.every_section(yesterday))
        assert self.walked(context, monkeypatch) == dict.fromkeys(self.HANDGUNS, "5")

    def test_every_section_read_only_in_part_or_not_at_all_is_declared_unread(
        self, read, monkeypatch
    ):
        """Which keeps the listings past page five, and the week's collector
        stock, from being taken as withdrawn."""
        yesterday = datetime.now(UTC) - timedelta(days=1)
        context = read(self.every_section(yesterday))
        self.walked(context, monkeypatch)
        assert context.unread_categories == {
            source["category"] for source in CollectorsFirearmsScraper.sources
        }

    def test_a_week_on_each_section_is_read_in_full(self, read, monkeypatch):
        week_ago = datetime.now(UTC) - timedelta(days=7)
        context = read(self.every_section(week_ago))
        walked = self.walked(context, monkeypatch)
        assert walked["Pre-Owned Handguns"] is None
        assert walked["Foreign Military Rifles"] is None
        assert "Pre-Owned Handguns" not in context.unread_categories

    def test_a_section_never_read_is_read_in_full_at_once(self, read, monkeypatch):
        yesterday = datetime.now(UTC) - timedelta(days=1)
        sections = self.every_section(yesterday)
        del sections["Smith & Wesson Handguns"]
        walked = self.walked(read(sections), monkeypatch)
        assert walked["Smith & Wesson Handguns"] is None
        assert walked["Pre-Owned Handguns"] == "5"

    def test_the_handgun_sections_are_leaves_and_come_last(self):
        """Last, so a military handgun is read from Military Handguns first."""
        tail = [source["category"] for source in CollectorsFirearmsScraper.sources[-2:]]
        assert tail == list(self.HANDGUNS)


class TestAGunInTwoSectionsStaysInOne:
    """A used Smith & Wesson is in both handgun sections; a Victory in Military
    Handguns as well. Filed under whichever was read that day, it would move
    section every few days."""

    def run(self, ctx_factory, monkeypatch, *, stored, unread, category="Smith & Wesson Handguns"):
        context = ctx_factory(stored_category=stored.get)
        for name in unread:
            context.not_read(name)
        cards = [ScrapedItem(external_key=key, url=f"u/{key}", title=key) for key in ("a", "b")]
        monkeypatch.setattr(WooCommerceScraper, "_walk", lambda *_args: iter(cards))
        source = {"category": category, "url": "x"}
        return [
            item.external_key for item in CollectorsFirearmsScraper()._walk(context, source, set())
        ]

    def test_a_gun_filed_under_a_section_not_read_in_full_today_is_passed_over(
        self, ctx_factory, monkeypatch
    ):
        keys = self.run(
            ctx_factory,
            monkeypatch,
            stored={"a": "Pre-Owned Handguns"},
            unread={"Pre-Owned Handguns", "Smith & Wesson Handguns"},
        )
        assert keys == ["b"]

    def test_its_own_section_still_reads_it_even_in_part(self, ctx_factory, monkeypatch):
        """Its price and its being there are worth having from the newest pages."""
        keys = self.run(
            ctx_factory,
            monkeypatch,
            stored={"a": "Smith & Wesson Handguns"},
            unread={"Smith & Wesson Handguns"},
        )
        assert keys == ["a", "b"]

    def test_once_its_section_is_read_in_full_the_order_of_sources_decides(
        self, ctx_factory, monkeypatch
    ):
        keys = self.run(ctx_factory, monkeypatch, stored={"a": "Military Handguns"}, unread=set())
        assert keys == ["a", "b"]


class TestProductPagesArePaced:
    """About 1,150 product pages arrived with the handgun sections: ten hours at
    thirty seconds each if fetched at once."""

    def test_past_the_limit_a_listing_keeps_its_catalog_card(self, ctx_factory, monkeypatch):
        fetched = []

        def detail(_self, _ctx, item):
            fetched.append(item.external_key)
            return item

        monkeypatch.setattr(WooCommerceScraper, "with_detail", detail)
        scraper = CollectorsFirearmsScraper()
        monkeypatch.setattr(scraper, "MAX_DETAILS_PER_SCAN", 2)
        lines = []
        context = ctx_factory(progress=lines.append)
        items = [ScrapedItem(external_key=k, url=f"u/{k}", title=k) for k in "abcd"]
        assert [scraper.with_detail(context, item).external_key for item in items] == list("abcd")
        assert fetched == ["a", "b"]
        assert sum("product pages read" in line for line in lines) == 1

    def test_a_listing_already_complete_costs_nothing(self, ctx_factory, monkeypatch):
        monkeypatch.setattr(
            WooCommerceScraper, "with_detail", lambda *_: pytest.fail("fetched a page")
        )
        scraper = CollectorsFirearmsScraper()
        context = ctx_factory(needs_detail=lambda _key: False)
        item = ScrapedItem(external_key="a", url="u/a", title="a")
        assert scraper.with_detail(context, item) is item
        assert scraper._details_fetched == 0


class TestTheNewQuestionsStandalone:
    def test_with_nothing_known_every_section_is_unread_and_every_gun_new(self, ctx_factory):
        context = ctx_factory()
        assert context.section_read_at("Pre-Owned Handguns") is None
        assert context.section_read_at(None) is None
        assert context.stored_category("a") is None
