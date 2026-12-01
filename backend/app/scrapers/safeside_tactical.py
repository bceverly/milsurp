"""SafeSide Tactical (safesidetactical.com).

A Roanoke, Virginia gun store and range whose used and consigned guns have a
section of their own. Found by the used gun survey of 2026-11-30, which counted
184 listings over eight pages -- **but most of those are past sales**: a card
the shop has sold stays up, marked "Sold Out" and with no price, and the
section lists what is in stock first. Ten were in stock that day, all on the
first page, among them an S&W 37 Airweight at $399.99. Asked for anyway, as a
small shelf that turns over.

A storefront of the shop's own (ColdFusion). A section page is 24 cards, each
a link whose address ends in the shop's item id (``.../shop/37-3-airweight-
38spl-consignment-109479``), the brand and the name, and an "Add to Cart" or
"Sold Out" button. **The card has no price**: that, the specs (caliber, type,
model) and the photograph are on the product page, so every gun in stock has
its product page read on every scan -- about ten requests at the three seconds
robots.txt asks for. A sold card is passed over: with no price it says nothing
about the market, and a gun that sells simply leaves the listings.

robots.txt asks for three seconds between requests and turns away the cart,
the account pages and the site's own working files.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import (
    ScrapeContext,
    ScrapedItem,
    ScrapeError,
    SiteScraper,
    normalize_whitespace,
)
from .storefront import parse_price

SITE_BASE = "https://www.safesidetactical.com/"
SECTION = f"{SITE_BASE}usedguns"
CATEGORY = "Used Guns"

#: The item id that ends every product address.
_ITEM_ID = re.compile(r"-(\d{3,9})/?$")

#: The shop's own words for where a gun came from, which say nothing about it.
_HOW_ACQUIRED = re.compile(r"^\s*pre-?owned\s+|\s+consignment\s*$", re.I)

#: Pages to read at most: a guard against a pager that never ends.
MAX_PAGES = 40


def page_url(number: int) -> str:
    return SECTION if number == 1 else f"{SECTION}/browse/page/{number}"


def tidy_name(name: str) -> str:
    """The name without "PreOwned" in front or "Consignment" behind."""
    return normalize_whitespace(_HOW_ACQUIRED.sub(" ", name))


def parse_page(html_text: str, url: str) -> list[ScrapedItem]:
    """The cards in stock on one page of the section."""
    soup = BeautifulSoup(html_text, "html.parser")
    items: list[ScrapedItem] = []
    for card in soup.select("div.productListing"):
        link = card.select_one("a.product[href]")
        button = card.select_one("a.viewCart")
        if link is None or button is None:
            continue
        if "add to cart" not in button.get_text(" ", strip=True).lower():
            continue  # sold, and unpriced
        href = urljoin(url, str(link["href"]))
        key = _ITEM_ID.search(href)
        name = card.select_one(".name")
        brand = card.select_one(".brand")
        if key is None or name is None:
            continue
        title = tidy_name(name.get_text(" ", strip=True))
        if brand is not None:
            title = f"{normalize_whitespace(brand.get_text(' ', strip=True))} {title}"
        image = card.select_one("img[src]")
        items.append(
            ScrapedItem(
                external_key=key.group(1),
                url=href,
                title=title,
                price=None,
                category=CATEGORY,
                image_urls=[urljoin(url, str(image["src"]))] if image is not None else [],
                images_are_complete=False,
            )
        )
    return items


def has_page(html_text: str, number: int) -> bool:
    """Whether the pager links to this page."""
    return f"/usedguns/browse/page/{number}" in html_text


def read_detail(item: ScrapedItem, html_text: str) -> None:
    """The price, the specs and the photograph, from the product page."""
    soup = BeautifulSoup(html_text, "html.parser")
    price = soup.select_one("#salePrice")
    if price is not None:
        item.price = parse_price(price.get_text(" ", strip=True))
    specs = []
    for spec in soup.select(".product-spec-container span.desc"):
        label = spec.find("p")
        value = spec.find("strong")
        if label is None or value is None:
            continue
        label_text = normalize_whitespace(label.get_text(" ", strip=True)).strip("•: ")
        value_text = normalize_whitespace(value.get_text(" ", strip=True))
        if label_text and value_text:
            specs.append(f"{label_text}: {value_text}")
    if specs:
        item.description = ". ".join(specs) + "."
    if not soup.select_one("#purchasing") or "In Stock" not in html_text:
        item.is_sold = True
    main = soup.select_one("#zoomer[href]")
    if main is not None:
        item.image_urls = [urljoin(SITE_BASE, str(main["href"]))]
        item.images_are_complete = True


class SafeSideTacticalScraper(SiteScraper):
    slug = "safeside-tactical"
    name = "SafeSide Tactical"
    base_url = SITE_BASE
    description = "Roanoke, Virginia gun store's used and consigned guns, the ones in stock."
    default_interval_minutes = 1440
    requires_browser = False
    newsletter_url = SITE_BASE
    newsletter_note = '"Subscribe to our newsletter" form in every page\'s footer'
    shipping_note = "Ships to a dealer; handguns 2nd Day, for which the shop lists a flat $12.95"
    shipping_source = f"{SITE_BASE}info/shipping-and-delivery"

    def scrape(self, ctx: ScrapeContext) -> Iterator[ScrapedItem]:
        seen: set[str] = set()
        number = 1
        while number <= MAX_PAGES:
            ctx.check_stop()
            url = page_url(number)
            try:
                html_text = ctx.get_text(url)
            except ScrapeError as exc:
                if number == 1:
                    raise
                ctx.warn(f"Could not read {url}: {exc}. Stopping at page {number - 1}.")
                ctx.not_read(CATEGORY)
                return
            cards = parse_page(html_text, url)
            ctx.log(f"Page {number}: {len(cards)} in stock.")
            for item in cards:
                if item.external_key in seen:
                    continue
                seen.add(item.external_key)
                detailed = self._detailed(ctx, item)
                if detailed is not None:
                    yield detailed
            if not has_page(html_text, number + 1):
                return
            number += 1

    def _detailed(self, ctx: ScrapeContext, item: ScrapedItem) -> ScrapedItem | None:
        """The card with its product page read, every scan: the price is only there.

        A product page that cannot be read costs this scan its gun -- a card
        with no price would wipe the price stored -- and leaves the section
        declared unread, so the gun is not taken as sold either.
        """
        try:
            read_detail(item, ctx.get_text(item.url))
        except ScrapeError as exc:
            ctx.warn(f"Could not read {item.url}: {exc}. Keeping what is stored for it.")
            ctx.not_read(CATEGORY)
            return None
        if item.price is None:
            ctx.warn(f"No price on {item.url}; keeping what is stored for it.")
            ctx.not_read(CATEGORY)
            return None
        return item
