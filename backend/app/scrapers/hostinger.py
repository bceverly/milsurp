"""Shared machinery for shops built on Hostinger's website builder (Zyro).

Hostinger's builder keeps a shop's catalog in its own e-commerce service, and
the storefront's script reads it from a public, read-only JSON endpoint:

    https://api-ecommerce.hostinger.com/store/<store id>/products

One request returns the whole catalog (it reports ``count``, ``offset`` and a
``limit`` of 2000), and each product carries its title, slug, description as
markup, every photograph, and one or more variants, each with
``is_available`` and a price in minor units with an optional ``sale_amount``.
That host's robots.txt allows ``/store/*/products`` and
``/store/*/collections`` explicitly.

The store id is printed in the shop's own pages (``ecommerceStoreId``).
Collections are the shop's own sections ("Rifles", "Pistols", "Ammo"), named
by id on each product, so a subclass names the sections to read and the rest
are left out.

Measured on Panzerfaust Armory, 2026-12-03, the first shop on the platform.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from .base import (
    ScrapeContext,
    ScrapedItem,
    ScrapeError,
    SiteScraper,
    flatten_html,
    normalize_whitespace,
)

API_BASE = "https://api-ecommerce.hostinger.com/store/"


def variant_price(variant: dict[str, Any]) -> float | None:
    """What one variant costs now, in whole currency units.

    Money is in minor units with the scale alongside it, as in the Store API:
    ``{"amount": 46500, "currency": {"decimal_digits": 2}}`` is $465.00. A
    ``sale_amount`` is the marked-down price the storefront shows, the
    ``amount`` struck through beside it. Zero is no price, the rule every
    parser here follows.
    """
    for price in variant.get("prices") or []:
        if not isinstance(price, dict):
            continue
        raw = price.get("sale_amount") or price.get("amount")
        if raw in (None, ""):
            continue
        currency = price.get("currency")
        if not isinstance(currency, dict):
            currency = {}
        try:
            digits = int(currency.get("decimal_digits", 2))
            value = float(raw) / (10**digits)
        except (TypeError, ValueError):
            continue
        return value if value > 0 else None
    return None


class HostingerStoreScraper(SiteScraper):
    """A shop built with Hostinger's website builder, read from its catalog JSON.

    Subclasses supply the slug, the name, the store id from the shop's pages,
    and the collections to read by their names in the shop.
    """

    platform = "Hostinger"

    #: ``store_...`` as the shop's pages print it.
    store_id: str = ""
    #: The shop's own collection names to read; products in no listed
    #: collection are not stored. Empty reads the whole catalog.
    collections: tuple[str, ...] = ()

    min_request_delay: float = 2.0
    requires_browser = False

    def scrape(self, ctx: ScrapeContext) -> Iterable[ScrapedItem]:
        if not self.store_id:
            raise ScrapeError(f"{self.slug}: no store id")
        ctx.keep_at_least(API_BASE, self.min_request_delay)
        wanted = self._collection_ids(ctx) if self.collections else None

        url = f"{API_BASE}{self.store_id}/products"
        document = self._json(ctx, url)
        products = document.get("products") if isinstance(document, dict) else None
        if not isinstance(products, list):
            raise ScrapeError(f"GET {url}: no product list in the response")
        count = document.get("count")
        if isinstance(count, int) and count > len(products):
            # Not seen on a shop of 98, with a limit of 2000; said rather than
            # trusted, so a catalog past one response is not read as smaller.
            ctx.warn(f"The catalog reports {count} products and returned {len(products)}.")
        ctx.log(f"Catalog: {len(products)} product(s).")

        items: list[ScrapedItem] = []
        for product in products:
            if not isinstance(product, dict):
                continue
            label = self._label(product, wanted)
            if wanted is not None and label is None:
                continue
            item = self.item_from_product(product, label)
            if item is not None:
                items.append(item)
        return items

    # -- the shop's sections ------------------------------------------------
    def _collection_ids(self, ctx: ScrapeContext) -> dict[str, str]:
        """Each wanted collection's id, mapped to its name."""
        url = f"{API_BASE}{self.store_id}/collections"
        document = self._json(ctx, url)
        found = document.get("collections") if isinstance(document, dict) else document
        names = {
            str(entry.get("id")): normalize_whitespace(str(entry.get("title") or ""))
            for entry in found or []
            if isinstance(entry, dict) and entry.get("id")
        }
        wanted = {cid: name for cid, name in names.items() if name in self.collections}
        missing = set(self.collections) - set(wanted.values())
        if missing:
            # A renamed section is a section no longer read; say so rather
            # than letting its listings quietly fall away.
            raise ScrapeError(f"Collection(s) not found in the shop: {', '.join(sorted(missing))}")
        return wanted

    @staticmethod
    def _label(product: dict[str, Any], wanted: dict[str, str] | None) -> str | None:
        """The wanted collection a product is filed in, or None."""
        if wanted is None:
            return None
        for entry in product.get("product_collections") or []:
            if isinstance(entry, dict) and str(entry.get("collection_id") or "") in wanted:
                return wanted[str(entry["collection_id"])]
        return None

    @staticmethod
    def _json(ctx: ScrapeContext, url: str) -> Any:
        raw = ctx.get_text(url)
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise ScrapeError(f"GET {url}: expected JSON, got something else ({exc})") from exc

    # -- one product --------------------------------------------------------
    def product_url(self, product: dict[str, Any]) -> str | None:
        """The storefront page: the shop's domain and the product's slug."""
        handle = product.get("url_handle") or product.get("slug")
        return f"{self.base_url.rstrip('/')}/{handle}" if handle else None

    def item_from_product(self, product: dict[str, Any], label: str | None) -> ScrapedItem | None:
        product_id = product.get("id")
        url = self.product_url(product)
        title = normalize_whitespace(flatten_html(str(product.get("title") or "")) or "")
        if not product_id or not url or not title:
            return None

        variants = [v for v in product.get("variants") or [] if isinstance(v, dict)]
        available = [v for v in variants if v.get("is_available")]
        prices = [p for p in (variant_price(v) for v in (available or variants)) if p is not None]
        images = sorted(
            (i for i in product.get("images") or [] if isinstance(i, dict) and i.get("url")),
            key=lambda image: image.get("order") or 0,
        )
        return ScrapedItem(
            # The platform's own id, which survives a rename of the slug.
            external_key=str(product_id),
            url=url,
            title=title,
            price=min(prices) if prices else None,
            description=flatten_html(str(product.get("description") or "")) or None,
            category=label,
            is_sold=not available,
            image_urls=[str(image["url"]) for image in images],
            images_are_complete=True,
        )
