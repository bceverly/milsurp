"""Axolotl Arms: the kind from the shop's own categories, and its padded used group.

The category slugs are the shop's, from its Store API on 2026-12-03.
"""

from __future__ import annotations

import pytest

from app.scrapers import get_scraper
from app.scrapers.axolotl_arms import filed_as_a_gun, stated_kind


def product(*slugs: str, name: str = "Colt Trooper MK V") -> dict:
    return {
        "id": 1,
        "name": name,
        "permalink": "https://axolotlarms.com/product/x/",
        "prices": {"price": "239999", "currency_minor_unit": 2},
        "categories": [{"slug": slug, "name": slug} for slug in slugs],
        "is_in_stock": True,
        "is_purchasable": True,
    }


class TestTheKindTheShopStates:
    @pytest.mark.parametrize(
        ("slugs", "kind"),
        [
            (("guns-firearms", "handguns", "revolvers", "used"), "Revolver"),
            (("bolt-action-rifles", "guns-firearms", "used"), "Rifle"),
            (("guns-firearms", "semi-auto-handguns", "used"), "Pistol"),
            (("semi-auto-shotguns", "used-shotguns"), "Shotgun"),
            (("short-barrel-shotguns-sbs", "used-shotguns"), "Shotgun"),
        ],
    )
    def test_a_type_category_states_it(self, slugs, kind):
        assert stated_kind(product(*slugs)) == kind

    def test_a_used_heading_does_not(self):
        """The used headings are where the ammunition is misfiled."""
        assert stated_kind(product("handgun-ammunition", "used-handguns")) is None


class TestTheSecondUsedGroup:
    @pytest.mark.parametrize(
        "slugs",
        [
            ("shotgun-chokes", "used-shotguns"),
            ("used-handguns", "weapon-lights"),
            ("backpacks-and-gearbags", "used-handguns"),
        ],
    )
    def test_keeps_nothing_the_shop_does_not_file_as_a_gun(self, slugs):
        assert filed_as_a_gun(product(*slugs)) is False
        assert get_scraper("axolotl-arms").item_from_product(product(*slugs), "Used") is None

    @pytest.mark.parametrize(
        "slugs",
        [
            ("guns-firearms", "used-rifles"),
            ("single-shot-handguns", "used-handguns"),
            # The shop's own sections are read whole: a mortar and a used
            # suppressor are there.
            ("used",),
            ("nfa", "suppressors", "used"),
            ("military-surplus",),
        ],
    )
    def test_keeps_a_gun_and_everything_in_a_whole_section(self, slugs):
        assert filed_as_a_gun(product(*slugs)) is True

    def test_a_kept_listing_carries_its_kind(self):
        item = get_scraper("axolotl-arms").item_from_product(
            product("guns-firearms", "handguns", "revolvers", "used"), "Used"
        )
        assert item is not None
        assert item.stated_kind == "Revolver"
        assert item.category == "Used"
