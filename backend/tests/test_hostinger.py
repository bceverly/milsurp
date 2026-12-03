"""The Hostinger website-builder base class, and Panzerfaust Armory on it.

The shop publishes JSON, so these describe the documents Hostinger's
e-commerce service actually returns. The field shapes are from live responses
on 3 December 2026.
"""

from __future__ import annotations

import json

import pytest
import responses

from app.scrapers import ScrapeContext, get_scraper
from app.scrapers.base import ScrapeError
from app.scrapers.hostinger import API_BASE, HostingerStoreScraper, variant_price

STORE = "store_TEST"
RIFLES = "pcol_RIFLES"
PISTOLS = "pcol_PISTOLS"
AMMO = "pcol_AMMO"


def product(
    product_id: str,
    title: str = "Yugo M48A Rifle",
    *,
    amount: int | None = 46500,
    sale: int | None = None,
    available: bool = True,
    collection: str = RIFLES,
    images: int = 2,
) -> dict:
    return {
        "id": product_id,
        "title": title,
        "slug": title.lower().replace(" ", "-"),
        "url_handle": title.lower().replace(" ", "-"),
        "description": "<p>Good <strong>solid</strong> rifle.&nbsp;</p>",
        "images": [
            {"url": f"https://cdn.test/{product_id}/{n}.jpg", "order": n, "type": "image"}
            for n in reversed(range(images))
        ],
        "product_collections": [
            {"product_id": product_id, "collection_id": collection, "order": 1}
        ],
        "variants": [
            {
                "id": f"variant_{product_id}",
                "is_available": available,
                "manage_inventory": True,
                "prices": [
                    {
                        "amount": amount,
                        "sale_amount": sale,
                        "currency": {"code": "usd", "decimal_digits": 2},
                    }
                ],
            }
        ],
    }


COLLECTIONS = {
    "collections": [
        {"id": RIFLES, "title": "Rifles"},
        {"id": PISTOLS, "title": "Pistols"},
        {"id": AMMO, "title": "Ammo"},
        {"id": "pcol_SUPP", "title": "Suppressor "},
    ],
    "count": 4,
}


class Shop(HostingerStoreScraper):
    slug = "hostinger-test"
    name = "Shop"
    base_url = "https://shop.test/"
    description = "A test double."
    store_id = STORE
    collections = ("Rifles", "Pistols")


@pytest.fixture(autouse=True)
def _no_real_waiting(monkeypatch):
    monkeypatch.setattr("app.scrapers.base.time.sleep", lambda _seconds: None)


@pytest.fixture
def ctx(app_config):
    context = ScrapeContext(app_config)
    yield context
    context.close()


def serve(products: list[dict], collections: dict = COLLECTIONS, count: int | None = None):
    responses.add(responses.GET, f"{API_BASE}{STORE}/collections", body=json.dumps(collections))
    responses.add(
        responses.GET,
        f"{API_BASE}{STORE}/products",
        body=json.dumps({"products": products, "count": len(products) if count is None else count}),
    )


class TestPrice:
    def test_minor_units_are_scaled(self):
        assert variant_price(product("a")["variants"][0]) == 465.0

    def test_a_sale_price_is_the_price(self):
        """The storefront shows the marked-down figure, the other struck out."""
        assert variant_price(product("a", amount=89500, sale=79500)["variants"][0]) == 795.0

    @pytest.mark.parametrize("amount", [None, 0])
    def test_no_price_is_none(self, amount):
        assert variant_price(product("a", amount=amount)["variants"][0]) is None


class TestTheScan:
    @responses.activate
    def test_only_the_named_collections_are_read(self, ctx):
        serve(
            [
                product("r1"),
                product("p1", "Cz52 Pistol", collection=PISTOLS),
                product("a1", "Spam Can 8mm Mauser", collection=AMMO),
            ]
        )
        items = list(Shop().scrape(ctx))
        assert [i.external_key for i in items] == ["r1", "p1"]
        assert [i.category for i in items] == ["Rifles", "Pistols"]

    @responses.activate
    def test_one_listing_complete(self, ctx):
        serve([product("r1", images=3)])
        (item,) = Shop().scrape(ctx)
        assert item.url == "https://shop.test/yugo-m48a-rifle"
        assert item.price == 465.0
        assert item.description == "Good solid rifle."
        assert item.is_sold is False
        # In the shop's own order, whatever order the feed lists them in.
        assert item.image_urls == [f"https://cdn.test/r1/{n}.jpg" for n in range(3)]
        assert item.images_are_complete is True

    @responses.activate
    def test_unavailable_is_sold_and_keeps_its_price(self, ctx):
        serve([product("r1", available=False)])
        (item,) = Shop().scrape(ctx)
        assert item.is_sold is True
        assert item.price == 465.0

    @responses.activate
    def test_a_renamed_collection_fails_the_scan(self, ctx):
        """A section that can no longer be found is a section no longer read,
        and its listings must not quietly de-list."""
        renamed = {"collections": [{"id": RIFLES, "title": "Long Guns"}]}
        serve([product("r1")], collections=renamed)
        with pytest.raises(ScrapeError, match="Pistols, Rifles"):
            list(Shop().scrape(ctx))

    @responses.activate
    def test_a_short_catalog_is_said(self, ctx):
        serve([product("r1")], count=5000)
        context_warnings: list[str] = []
        ctx.warn = context_warnings.append  # type: ignore[method-assign]
        list(Shop().scrape(ctx))
        assert any("5000" in w for w in context_warnings)

    @responses.activate
    def test_json_that_is_not_json_fails(self, ctx):
        responses.add(responses.GET, f"{API_BASE}{STORE}/collections", body="<html>")
        with pytest.raises(ScrapeError, match="expected JSON"):
            list(Shop().scrape(ctx))


class TestPanzerfaustArmory:
    def test_it_reads_its_guns_and_not_its_ammunition(self):
        scraper = get_scraper("panzerfaust-armory")
        assert isinstance(scraper, HostingerStoreScraper)
        assert scraper.collections == ("Rifles", "Pistols")
        assert scraper.store_id.startswith("store_")
