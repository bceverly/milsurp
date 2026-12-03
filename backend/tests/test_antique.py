"""Antique status: made in 1898 or earlier, read the way C&R is.

The reader's cases are production wording, measured 2026-12-03: the claims
shops make, and the far commoner uses of the word that are not a claim.

As in test_curio.py, ``status()`` and ``clause()`` are one judgment written
twice, and their agreement is asserted over every combination of evidence.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models import Item, Site
from app.services import antique


def said(title: str, description: str | None = None) -> bool | None:
    return antique.read(title, description).stated


class TestATitleIsALabel:
    @pytest.mark.parametrize(
        "title",
        [
            "Antique Colt 1851 Navy Revolver",
            "COLT 3RD MODEL .41RF DERRINGER SINGLE SHOT PISTOL, ANTIQUE W/ IVORY GRIPS",
            "1895 LOWE MADE CHILEAN MAUSER ALL MATCHING ..NON IMPORT MARKED...PRE98 ANTIQUE",
            "Swiss 1889 Bolt Action Rifle 7.5X53.5 mm Antique *No FFL Required*",
            "SUPERB SPANISH-AMERICAN WAR FIRST CONTRACT PRE 1899 WINCHESTER-LEE",
            "Pre-'99 Smith & Wesson Safety Hammerless",
        ],
    )
    def test_the_word_or_a_pre_date_in_a_title_is_a_claim(self, title):
        assert said(title) is True

    @pytest.mark.parametrize(
        "title",
        [
            "Uberti 1873 Cattleman, Antique Finish",
            "Pietta 1858 Army, Antique Silver",
            "Mosin Nagant M91/30 Rifle",
        ],
    )
    def test_a_finish_is_not_and_nor_is_silence(self, title):
        assert said(title) is None


class TestADescriptionMustMakeAStatement:
    @pytest.mark.parametrize(
        "description",
        [
            "Antique, so no FFL required. An early example.",
            "These are considered Antique and therefore do not require any FFL.",
            "Federal Classification: Pre-1899 Antique",
            "Thank you for your business! ANTIQUE \u2013 NO FFL OR C&R REQUIRED.",
            "The action functions well and the bore is bright. Antique.",
            "Would make a splendid addition to any collection. Antique",
            "Made before 1899.",
        ],
    )
    def test_a_statement_of_status_is_a_claim(self, description):
        assert said("Colt Lightning", description) is True

    @pytest.mark.parametrize(
        "description",
        [
            "In very good antique condition overall.",
            "See Flayderman's Guide to Antique American Firearms, page 104.",
            "With a receipt from a well known antique dealer.",
            "Graded to NRA antique standards.",
            "As with any antique, inspect before firing.",
        ],
    )
    def test_the_word_in_passing_is_not(self, description):
        assert said("Colt Lightning", description) is None


class TestADenial:
    @pytest.mark.parametrize(
        "description",
        ["This is not an antique and ships to your FFL.", "A non-antique example."],
    )
    def test_is_read_first_because_it_contains_the_claim(self, description):
        assert said("Mauser 1893", description) is False


class TestAReproductionSaysNothing:
    def test_a_replica_called_antique_is_silent(self):
        assert said("Antique Reproduction Pietta 1851 Navy", "A replica of the 1851.") is None


class TestWhichWins:
    def test_a_stated_year_outranks_the_shop(self):
        """ "Antique Colt Single Action Army Revolver - 1915 Production"."""
        strong, loose = antique.years(None, 1915, "stated")
        assert antique.status(True, strong, loose) == antique.NOT_ANTIQUE

    def test_so_does_a_serial_table(self):
        strong, loose = antique.years(None, 1880, "table")
        assert antique.status(False, strong, loose) == antique.ANTIQUE

    def test_the_shop_outranks_a_loose_year(self):
        """ "Finnish M39 Mosin-Nagant on Antique 1895 Receiver, 1942 Sako
        Barrel": the reader took 1942, and the receiver is what counts."""
        strong, loose = antique.years(1942, None, None)
        assert antique.status(True, strong, loose) == antique.ANTIQUE

    def test_and_a_serial_placed_year(self):
        strong, loose = antique.years(None, 1910, "serial")
        assert antique.status(True, strong, loose) == antique.ANTIQUE

    def test_with_the_shop_silent_any_year_answers(self):
        assert antique.status(None, *antique.years(1898, None, None)) == antique.ANTIQUE
        assert antique.status(None, *antique.years(1899, None, None)) == antique.NOT_ANTIQUE
        assert antique.status(None, *antique.years(None, 1890, "serial")) == antique.ANTIQUE

    def test_and_nothing_at_all_is_unknown(self):
        assert antique.status(None, None, None) == antique.UNKNOWN

    def test_an_invented_state_is_refused(self):
        with pytest.raises(ValueError, match="unknown antique state"):
            antique.clause("probably")


NOT_FIREARMS = (
    {"is_bayonet": True},
    {},
    {"is_rifle": True, "is_parts_kit": True},
    {"is_pistol": True, "is_parts_kit": True},
)


class TestTheTwoReadingsAgree:
    @pytest.fixture
    def stocked(self, clean_db):
        session = clean_db
        site = Site(slug="antique-test", name="Antique", base_url="https://a.test/")
        session.add(site)
        session.flush()
        made = (
            (None, None),
            ("stated", 1898),
            ("stated", 1899),
            ("table", 1880),
            ("table", 1920),
            ("serial", 1890),
            ("serial", 1943),
        )
        combinations = [
            (stated, year, made_source, made_to)
            for stated in (True, False, None)
            for year in (1870, 1898, 1899, 1943, None)
            for made_source, made_to in made
        ]
        for n, (stated, year, made_source, made_to) in enumerate(combinations):
            session.add(
                Item(
                    site_id=site.id,
                    external_key=f"a{n}",
                    url=f"https://a.test/{n}",
                    title=f"Listing {n}",
                    antique_stated=stated,
                    manufacture_year=year,
                    made_source=made_source,
                    made_from=made_to,
                    made_to=made_to,
                    is_rifle=True,
                )
            )
        for n, flags in enumerate(NOT_FIREARMS):
            session.add(
                Item(
                    site_id=site.id,
                    external_key=f"x{n}",
                    url=f"https://a.test/x{n}",
                    title=f"Not a firearm {n}",
                    antique_stated=True,
                    manufacture_year=1870,
                    **flags,
                )
            )
        session.flush()
        return session, combinations

    @pytest.mark.parametrize("state", antique.STATES)
    def test_the_filter_returns_exactly_what_status_says(self, stocked, state):
        session, combinations = stocked
        by_clause = set(
            session.execute(select(Item.external_key).where(antique.clause(state))).scalars()
        )
        by_status = {
            f"a{n}"
            for n, (stated, year, made_source, made_to) in enumerate(combinations)
            if antique.status(stated, *antique.years(year, made_to, made_source)) == state
        }
        assert by_clause == by_status

    def test_and_between_them_they_cover_every_firearm_once(self, stocked):
        session, combinations = stocked
        seen: list[str] = []
        for state in antique.STATES:
            seen += list(
                session.execute(select(Item.external_key).where(antique.clause(state))).scalars()
            )
        assert sorted(seen) == sorted(f"a{n}" for n in range(len(combinations)))


class TestTheBackfill:
    @pytest.fixture
    def stored(self, clean_db):
        session = clean_db
        site = Site(slug="antique-backfill", name="Antique", base_url="https://b.test/")
        session.add(site)
        session.flush()
        for key, title, description in (
            ("says", "Colt Lightning", "Bore is bright. Antique."),
            ("denies", "Mauser 1893", "Not an antique; ships to your FFL."),
            ("quiet", "Colt M1911A1", "In antique condition."),
        ):
            session.add(
                Item(
                    site_id=site.id,
                    external_key=key,
                    url=f"https://b.test/{key}",
                    title=title,
                    description=description,
                )
            )
        session.flush()
        return session

    def _by_key(self, session):
        return {i.external_key: i for i in session.execute(select(Item)).scalars()}

    def test_it_reads_the_shops_word(self, stored):
        counts = antique.backfill(stored)
        rows = self._by_key(stored)
        assert rows["says"].antique_stated is True
        assert rows["denies"].antique_stated is False
        assert rows["quiet"].antique_stated is None
        assert counts == {"examined": 3, "antique": 1, "not_antique": 1}

    def test_recomputing_clears_a_reading_the_rules_no_longer_give(self, stored):
        rows = self._by_key(stored)
        rows["quiet"].antique_stated = True
        stored.flush()
        antique.backfill(stored, only_missing=False)
        assert self._by_key(stored)["quiet"].antique_stated is None


class TestFilteringTheCatalog:
    @pytest.fixture
    def stocked(self, seeded):
        site = seeded.query(Site).order_by(Site.id).first()
        for key, stated, year in (
            ("old", None, 1875),
            ("new", None, 1943),
            ("said", True, None),
            ("quiet", None, None),
        ):
            seeded.add(
                Item(
                    site_id=site.id,
                    external_key=key,
                    url=f"https://f.test/{key}",
                    title=f"Listing {key}",
                    antique_stated=stated,
                    manufacture_year=year,
                    is_rifle=True,
                )
            )
        seeded.add(
            Item(
                site_id=site.id,
                external_key="bayonet",
                url="https://f.test/bayonet",
                title="Listing bayonet",
                antique_stated=True,
                is_bayonet=True,
            )
        )
        seeded.commit()
        return seeded

    def _keys(self, client, headers, query):
        body = client.get(f"/api/items?{query}", headers=headers).json()
        return {row["title"].removeprefix("Listing ") for row in body["items"]}

    def test_each_state_takes_its_listings(self, client, admin_headers, stocked):
        assert self._keys(client, admin_headers, "antique=antique&availability=all") == {
            "old",
            "said",
        }
        assert self._keys(client, admin_headers, "antique=not_antique&availability=all") == {"new"}
        assert self._keys(client, admin_headers, "antique=unknown&availability=all") == {"quiet"}

    def test_an_invented_state_is_refused(self, client, admin_headers, stocked):
        response = client.get("/api/items?antique=probably", headers=admin_headers)
        assert response.status_code == 400
        assert "probably" in response.json()["detail"]

    def test_a_listing_carries_its_verdict_and_a_bayonet_none(self, client, admin_headers, stocked):
        body = client.get("/api/items?availability=all", headers=admin_headers).json()
        rows = {r["title"].removeprefix("Listing "): r for r in body["items"]}
        assert rows["said"]["antique"] == antique.ANTIQUE
        assert rows["said"]["antique_evidence"] == antique.BY_VENDOR
        assert rows["said"]["antique_label"] == "Antique (pre-1899)"
        assert rows["bayonet"]["antique"] is None

    def test_the_facet_is_not_narrowed_by_its_own_choice(self, client, admin_headers, stocked):
        body = client.get(
            "/api/items?include_facets=true&availability=all&antique=antique",
            headers=admin_headers,
        ).json()
        counts = {row["value"]: row["count"] for row in body["facets"]["antique"]}
        assert counts == {antique.ANTIQUE: 2, antique.NOT_ANTIQUE: 1, antique.UNKNOWN: 1}

    def test_a_saved_search_accepts_it(self):
        from app.services import search

        parsed = search.parse_query("antique=antique&antique=unknown")
        assert parsed.filters["antique_states"] == ["antique", "unknown"]
        with pytest.raises(search.BadQuery):
            search.parse_query("antique=probably")
