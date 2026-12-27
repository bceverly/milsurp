"""Arms of America (armsofamerica.com).

A Pennsylvania importer and builder, and the first vendor here added for its
**parts kits** rather than its firearms: a PPSh-41 with drum, IWI UZI, Yugo
M72B1 RPK, Polish Radom DPM and RPD light machine guns, a VZ61 Skorpion,
G3/HK91. Their few **Military Surplus** rifles are Swiss and C&R -- an 1889, a
K11, an 1896/11 and an 1911 -- so that section is read too, small as it is.

**Their other firearm sections are deliberately left out.** ``/firearms/rifles/``
and the pistols are modern builds: WBP Fox and Jack AKs, FB Radom Beryls, Mini
Jack AK pistols and the shop's own custom AKM builds. Good guns, and no more
surplus than the Colt M4s that got Arms Unlimited backed out.

**The site moved off BigCommerce in December 2026** to a storefront of its own
(Next.js, its catalog on ``aoabackend.projecturls.com``), and the Stencil cards
the old scraper read were gone: from Dec 25 every scan found nothing, and the
de-listing guard kept the 49 stored listings. The new pages render their
cards on the server -- an ``<article>`` each, with a title link, the price and
a stock line -- and page with ``?page=2``. The line above the title is not
read: as often as not it is a country ("POLISH") rather than a maker. Every
product links to the same path it had on BigCommerce, lowercased
(``/5.45-WBP-Kit/`` is now ``/5-45-wbp-kit/``) and with one stray trailing
hyphen gone.

**The key is the product's path** (``path-<slug>``), the key the BigCommerce
base class already fell back to. The new site carries no trace of the old
BigCommerce product id the other listings were keyed by (``bc-4428``), so
migration 0090 renames those rows to their path keys from the URLs already
stored, and the price history stays with each listing.

**Prices are shown on sold-out products now**, where BigCommerce hid them, so
an out-of-stock kit keeps a price and is marked sold. A range of
two prices (a product sold with or without a barrel) reads as
its low end, and a sale shows the marked-down price before the struck one.

Each product page is read once, for the full description (``div.rich-text``)
and every photograph, from the page's schema.org Product data.
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from .base import ScrapeContext, ScrapedItem, normalize_whitespace
from .bigcommerce import path_key
from .catalog_pages import CatalogPagesScraper
from .storefront import parse_price

SITE_BASE = "https://armsofamerica.com/"

#: Pages read per section; Parts Kits is two.
MAX_PAGES = 10

#: The card's stock line. Anything but "In stock" -- "Out of stock", "Not
#: available to buy" -- is a product that cannot be bought now.
_STOCK_LINE = re.compile(r"\b(in stock|out of stock|sold out|not available|unavailable)\b", re.I)


def image_url(src: str, page_url: str) -> str:
    """The original behind Next.js's resizer: ``/_next/image/?url=<it>&w=...``."""
    absolute = urljoin(page_url, src)
    parsed = urlparse(absolute)
    if parsed.path.rstrip("/").endswith("/_next/image"):
        wrapped = parse_qs(parsed.query).get("url")
        if wrapped:
            return urljoin(page_url, wrapped[0])
    return absolute


def _price(card: Tag) -> float | None:
    """The price a buyer pays now: the first price that is not struck through."""
    for box in card.select("p"):
        spans = [s for s in box.select("span") if "line-through" not in (s.get("class") or [])]
        for span in spans:
            text = span.get_text(" ", strip=True)
            if "$" in text:
                # A range reads as its low end.
                return parse_price(re.split("[\u2013-]\\s*\\$", text)[0])
    return None


def _sold(card: Tag) -> bool:
    """Whether the stock line says it cannot be bought. No stock line: not sold."""
    for box in card.select("p"):
        found = _STOCK_LINE.search(box.get_text(" ", strip=True))
        if found:
            return found.group(1).lower() != "in stock"
    return False


def parse_page(html_text: str, page_url: str, category: str) -> list[ScrapedItem]:
    """The products on one page of a section."""
    soup = BeautifulSoup(html_text, "html.parser")
    items: list[ScrapedItem] = []
    for card in soup.select("article"):
        link = card.select_one("h3 a[href]")
        if link is None:
            continue
        url = urljoin(page_url, str(link["href"]))
        title = normalize_whitespace(link.get_text(" ", strip=True))
        if not title:
            continue
        image = card.select_one("img[src]")
        items.append(
            ScrapedItem(
                external_key=path_key(url),
                url=url,
                title=title,
                price=_price(card),
                category=category,
                is_sold=_sold(card),
                image_urls=[image_url(str(image["src"]), page_url)] if image else [],
                images_are_complete=False,
            )
        )
    return items


def _product_data(soup: BeautifulSoup) -> dict[str, Any]:
    """The page's schema.org Product object, or an empty one."""
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.string or "")
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("@type") == "Product":
            return data
    return {}


def read_detail(item: ScrapedItem, html_text: str) -> None:
    """The full description and every photograph, from the product page."""
    soup = BeautifulSoup(html_text, "html.parser")
    body = soup.select_one("div.rich-text")
    if body is not None:
        item.description = normalize_whitespace(body.get_text(" ", strip=True)) or None
    data = _product_data(soup)
    images = data.get("image")
    if isinstance(images, str):
        images = [images]
    if isinstance(images, list):
        photos = [str(url) for url in images if isinstance(url, str) and url]
        if photos:
            item.image_urls = photos
            item.images_are_complete = True
    if not item.description and isinstance(data.get("description"), str):
        # Cut short with an ellipsis, so only when the page has nothing better.
        item.description = normalize_whitespace(data["description"]) or None


class ArmsOfAmericaScraper(CatalogPagesScraper):
    slug = "arms-of-america"
    shipping_note = "Weight-based shipping rates; no firearm shipping cost stated"
    shipping_source = "https://armsofamerica.com/faq/"
    name = "Arms of America"
    base_url = SITE_BASE
    newsletter_url = "https://armsofamerica.com/"
    newsletter_note = "Newsletter footer form on the home page"
    description = (
        "Importer and builder. Their parts kits and four Swiss C&R rifles are "
        "read; their modern AK builds are not."
    )
    requires_browser = False
    default_interval_minutes = 1440
    reads_details = True
    #: The pace the BigCommerce base class kept here, kept.
    min_request_delay: float = 5.0

    sources = (
        {"category": "Parts Kits", "url": f"{SITE_BASE}all-products/parts-kits/"},
        {"category": "Military Surplus", "url": f"{SITE_BASE}firearms/military-surplus/"},
    )

    def scrape(self, ctx: ScrapeContext):
        ctx.keep_at_least(self.base_url, self.min_request_delay)
        yield from super().scrape(ctx)

    def parse_page(self, html_text: str, page_url: str, category: str) -> list[ScrapedItem]:
        return parse_page(html_text, page_url, category)

    def read_detail(self, item: ScrapedItem, html_text: str) -> None:
        read_detail(item, html_text)

    def _walk(self, ctx: ScrapeContext, source: dict[str, str]):
        """Page with ``?page=N`` until a page adds nothing new."""
        seen: set[str] = set()
        for page in range(1, MAX_PAGES + 1):
            ctx.check_stop()
            url = source["url"] if page == 1 else f"{source['url']}?page={page}"
            found = [
                item
                for item in parse_page(ctx.get_text(url), url, source["category"])
                if item.external_key not in seen
            ]
            if not found:
                return
            seen.update(item.external_key for item in found)
            yield from found
