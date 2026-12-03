"""National Armory states a kind only where its title hides one (2026-12-03)."""

from __future__ import annotations

from app.scrapers import get_scraper


def product(name: str, price: str = "49999") -> dict:
    return {
        "id": 1,
        "name": name,
        "permalink": "https://naguns.com/product/x/",
        "description": "<p>Good condition.</p>",
        "prices": {"price": price, "currency_minor_unit": 2},
        "is_in_stock": True,
        "images": [],
    }


def test_a_gun_listed_with_its_holster_is_stated_a_pistol():
    item = get_scraper("national-armory").item_from_product(
        product("1950 Beretta .32 ACP Postwar Italian Police Pistol Leather Holster M1935"),
        "Military Arms",
    )
    assert item is not None
    assert item.stated_kind == "Pistol"


def test_a_title_the_rules_already_read_states_nothing():
    item = get_scraper("national-armory").item_from_product(
        product("1958 Cugir Romanian SKS 7.62×39 Rifle"), "Military Arms"
    )
    assert item is not None
    assert item.stated_kind is None


def test_a_stripped_action_states_nothing():
    item = get_scraper("national-armory").item_from_product(
        product(
            "WWII Japanese Type 99 Arisaka Receiver & Bolt 7.7 Jap Stripped Action C&R", "7499"
        ),
        "Military Arms",
    )
    assert item is not None
    assert item.stated_kind is None


def test_a_typed_pre_owned_section_states_its_type():
    item = get_scraper("national-armory").item_from_product(
        product("Girsan MC 1911 SC Influencer 9mm 3″ Fluted Barrel Hogue Grips Magwell"),
        "Pre-Owned Pistols",
    )
    assert item is not None
    assert item.stated_kind == "Pistol"


def test_the_catch_all_does_not_make_a_suppressor_a_gun():
    item = get_scraper("national-armory").item_from_product(
        product("CGS Group Helios QD Ti 5.56 Titanium Suppressor 1/2×28 & 5/8×24", "124999"),
        "Pre-Owned",
    )
    assert item is not None
    assert item.stated_kind is None
