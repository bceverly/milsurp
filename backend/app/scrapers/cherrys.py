"""Cherry's Fine Guns (cherrys.com).

A Greensboro, North Carolina dealer in collector and fine guns: antiques,
curios and relics and used collector guns, about 60 at a time.

**The catalog is GoCombine's JSON.** In December 2026 the shop replaced its
hand-made pages -- tables exported from a spreadsheet, ``longguns.htm`` and
``handguns.htm`` -- with a site built on GoCombine, and the old pages now
answer 404. The new storefront's script pages the whole catalog out of a
public, read-only endpoint:

    https://api.gocombine.com/api/stores/322/catalog?limit=100&offset=0

which answers ``{"products": [...], "total": 65, "limit": 100, ...}``. Each
product carries a title (the shop now writes one), a plain-text description,
the shop's own section as ``category``, the price in cents, and its
photographs in order. ``api.gocombine.com`` has no robots.txt (404), and the
shop's own allows everything.

**The key is still the stock number.** The shop puts it among the product's
tags -- ``"Stock 99333BON"`` -- and it is the same number the old tables
printed, so the listings stored before the move carry on as the same
listings (all 59 guns matched, checked 2026-12-27). The platform's own id is
the fallback for a product with no stock tag, and is what the storefront's
own links use: ``/commemoratives?gun=<id>``, the page every product opens on.

**Sections:** Long Guns, Handguns and "Kevin's Collection" (Civil War
carbines) are read; Accessories (display cases, holsters, a trigger lock) is
not, as the old scraper never read the shop's non-gun pages either.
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
    normalize_whitespace,
)

SITE_BASE = "https://www.cherrys.com/"
STORE_ID = 322
API_URL = f"https://api.gocombine.com/api/stores/{STORE_ID}/catalog"
PAGE_SIZE = 100
#: A runaway guard: the shop holds about 65 products, one page.
MAX_PAGES = 20

#: The shop's sections that are not guns.
SKIPPED_CATEGORIES = frozenset({"accessories"})

_STOCK_TAG = "stock "


def stock_number(product: dict[str, Any]) -> str | None:
    """The shop's stock number from its ``"Stock 99333BON"`` tag, if any."""
    for tag in product.get("tags") or []:
        text = normalize_whitespace(str(tag))
        if text.lower().startswith(_STOCK_TAG):
            number = text[len(_STOCK_TAG) :].strip().upper()
            if number:
                return number
    return None


def item_from_product(product: dict[str, Any]) -> ScrapedItem | None:
    """One product as a listing, or None for one that is not for sale here."""
    product_id = product.get("id")
    title = normalize_whitespace(str(product.get("title") or ""))
    if not product_id or not title:
        return None
    if product.get("status") not in (None, "PUBLISHED") or product.get("listed") is False:
        return None
    category = normalize_whitespace(str(product.get("category") or "")) or None
    if category and category.lower() in SKIPPED_CATEGORIES:
        return None

    try:
        cents = int(product.get("price_cents") or 0)
    except (TypeError, ValueError):
        cents = 0
    images = sorted(
        (i for i in product.get("images") or [] if isinstance(i, dict) and i.get("storage_key")),
        key=lambda image: image.get("display_order") or 0,
    )
    description = normalize_whitespace(str(product.get("description") or "")) or None
    return ScrapedItem(
        external_key=stock_number(product) or f"GC{product_id}",
        url=f"{SITE_BASE}commemoratives?gun={product_id}",
        title=title,
        # Zero is no price, the rule every parser here follows.
        price=cents / 100 if cents > 0 else None,
        description=description,
        category=category,
        image_urls=[str(image["storage_key"]) for image in images],
        images_are_complete=True,
    )


class CherrysScraper(SiteScraper):
    slug = "cherrys"
    name = "Cherry's Fine Guns"
    base_url = SITE_BASE
    description = "North Carolina dealer in antique, curio and collector long guns and handguns."
    default_interval_minutes = 1440
    newsletter_url = SITE_BASE
    newsletter_note = "New-arrivals signup form at the foot of the home page; found 2026-12-27"
    shipping_note = "Long guns and antiques by UPS Ground; no firearm charge stated"
    shipping_source = f"{SITE_BASE}ordering-shipping"
    requires_browser = False
    min_request_delay: float = 2.0

    def scrape(self, ctx: ScrapeContext) -> Iterable[ScrapedItem]:
        ctx.keep_at_least(API_URL, self.min_request_delay)
        products: list[dict[str, Any]] = []
        total: int | None = None
        for page in range(MAX_PAGES):
            ctx.check_stop()
            url = f"{API_URL}?limit={PAGE_SIZE}&offset={page * PAGE_SIZE}"
            document = self._json(ctx, url)
            batch = document.get("products") if isinstance(document, dict) else None
            if not isinstance(batch, list):
                raise ScrapeError(f"GET {url}: no product list in the response")
            if isinstance(document.get("total"), int):
                total = document["total"]
            products.extend(p for p in batch if isinstance(p, dict))
            if not batch or (total is not None and len(products) >= total):
                break
        ctx.log(f"Catalog: {len(products)} product(s).")
        if total is not None and len(products) < total:
            # Said rather than trusted, so a catalog cut short is not read as
            # a smaller one.
            ctx.warn(f"The catalog reports {total} products and returned {len(products)}.")

        items = [item for item in map(item_from_product, products) if item is not None]
        ctx.log(f"{len(items)} gun(s) in the sections read.")
        if not items:
            raise ScrapeError("no listings were found in the catalog")
        return items

    @staticmethod
    def _json(ctx: ScrapeContext, url: str) -> Any:
        raw = ctx.get_text(url)
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise ScrapeError(f"GET {url}: expected JSON, got something else ({exc})") from exc
