"""Hyatt Guns (hyattpolice.com).

A Charlotte, North Carolina gun store, one of the largest in the country, whose
used guns are a section of their own: 357 on 2026-11-30 by the store's own
counts -- 122 handguns, 119 rifles, 81 shotguns, and smaller shelves of
tactical, black powder and hunting guns -- every one in stock and priced, with
some military surplus among them (a 1940 Tula Nagant, a 1964 East German
Makarov). Found by the used gun survey of that day, asked for while hunting a
used .44 Magnum revolver; it had a Ruger Super Blackhawk at $649.99.

An X-Cart store. A section page is thirty product boxes, each with the shop's
product id (``data-productid``), the title and the price, and a pager whose
"next" link is a query string robots.txt allows. The title carries the
condition ("- Used in Good Condition", "- Collectible with Box"). The product
page adds the write-up and the gallery (``images/D/<id>-...``) and is read
once per listing.

robots.txt asks for ten seconds between requests, which is honored, and turns
away a list of AI crawlers by name; this application is none of them and is
not training anything. It was refused by a Cloudflare challenge in October
under the old user agent, and answers now.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import ScrapeContext, ScrapedItem, ScrapeError, normalize_whitespace
from .catalog_pages import CatalogPagesScraper
from .storefront import parse_price

SITE_BASE = "https://www.hyattpolice.com/"

#: A gun's own photographs, named for its product id.
_GALLERY = re.compile(r"https?://www\.hyattpolice\.com/images/D/(\d+)-[^\"'\s)]+")


def parse_page(html_text: str, page_url: str, category: str) -> list[ScrapedItem]:
    """The product boxes on one section page."""
    soup = BeautifulSoup(html_text, "html.parser")
    items: list[ScrapedItem] = []
    for box in soup.select("div.product-box[data-productid]"):
        link = box.select_one("a.product-title[href]")
        price = box.select_one(".price-value")
        if link is None:
            continue
        title = normalize_whitespace(link.get_text(" ", strip=True))
        if not title:
            continue
        image = box.select_one("img[data-src], img[src]")
        thumbnail = image.get("data-src") or image.get("src") if image is not None else None
        items.append(
            ScrapedItem(
                external_key=str(box["data-productid"]),
                # The category and page the box was found on are not part of
                # the gun's address.
                url=urljoin(page_url, str(link["href"])).split("?", 1)[0],
                title=title,
                price=parse_price(price.get_text(" ", strip=True)) if price else None,
                category=category,
                # Only guns in stock are shown; a sold one leaves the section.
                is_sold=box.select_one(".add-to-cart-button") is None,
                image_urls=[urljoin(page_url, str(thumbnail))] if thumbnail else [],
                images_are_complete=False,
            )
        )
    return items


def next_page(html_text: str, page_url: str) -> str | None:
    """The pager's "»" link, or None on the last page."""
    soup = BeautifulSoup(html_text, "html.parser")
    for link in soup.select("ul.pagination a[href]"):
        if link.get_text(strip=True) == "»":
            return urljoin(page_url, str(link["href"]))
    return None


def read_detail(item: ScrapedItem, html_text: str) -> None:
    """The write-up and the gallery, from the product page."""
    soup = BeautifulSoup(html_text, "html.parser")
    description = soup.select_one("[itemprop=description]")
    if description is not None:
        text = normalize_whitespace(description.get_text(" ", strip=True))
        if text:
            item.description = text
    photos = [
        match.group(0)
        for match in _GALLERY.finditer(html_text)
        if match.group(1) == item.external_key
    ]
    if photos:
        item.image_urls = list(dict.fromkeys(sorted(photos)))
        item.images_are_complete = True


class HyattGunsScraper(CatalogPagesScraper):
    slug = "hyatt-guns"
    name = "Hyatt Guns"
    base_url = SITE_BASE
    description = (
        "Charlotte, North Carolina gun store's used section: handguns, rifles, "
        "shotguns and some military surplus."
    )
    default_interval_minutes = 1440
    reads_details = True
    #: Their robots.txt's Crawl-delay; stated here too so the pace does not
    #: depend on that file being read.
    min_request_delay = 10.0
    newsletter_url = SITE_BASE
    newsletter_note = "Newsletter signup in every page's footer"
    shipping_note = "Handguns ship USPS Priority or 2nd Day Air to a dealer, long guns Ground"
    shipping_source = f"{SITE_BASE}retail/faqs"

    #: The used firearms section's six shelves. Air guns are left out.
    sources = (
        {"category": "Used Handguns", "url": f"{SITE_BASE}used-handguns/"},
        {"category": "Used Rifles", "url": f"{SITE_BASE}rifles-for-sale/"},
        {"category": "Used Shotguns", "url": f"{SITE_BASE}Shotgun-Sales/"},
        {"category": "Used Tactical", "url": f"{SITE_BASE}used-firearms/tactical/"},
        {"category": "Used Black Powder", "url": f"{SITE_BASE}black-powder/"},
        {"category": "Used Hunting Guns", "url": f"{SITE_BASE}used-hunting-guns/"},
    )

    #: Pages to walk per section before giving up: a guard against a pager
    #: that points back at itself, not a real limit.
    max_pages_per_source = 40

    def parse_page(self, html_text: str, page_url: str, category: str) -> list[ScrapedItem]:
        return parse_page(html_text, page_url, category)

    def read_detail(self, item: ScrapedItem, html_text: str) -> None:
        read_detail(item, html_text)

    def scrape(self, ctx: ScrapeContext):  # type: ignore[override]
        ctx.keep_at_least(self.base_url, self.min_request_delay)
        return super().scrape(ctx)

    def _walk(self, ctx: ScrapeContext, source: dict[str, str]):  # type: ignore[override]
        """A section, page by page, following the pager."""
        url: str | None = source["url"]
        visited: set[str] = set()
        while url and url not in visited and len(visited) < self.max_pages_per_source:
            ctx.check_stop()
            try:
                html_text = ctx.get_text(url)
            except ScrapeError as exc:
                # The first page is the section: failing it fails the scan.
                # A later one leaves the pages already read worth keeping, and
                # the section unread, so its guns past here are not taken as
                # sold.
                if not visited:
                    raise
                ctx.warn(f"Could not read {url}: {exc}. Stopping {source['category']} there.")
                ctx.not_read(source["category"])
                return
            visited.add(url)
            yield from self.parse_page(html_text, url, source["category"])
            url = next_page(html_text, url)
