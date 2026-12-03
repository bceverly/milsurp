"""Jim's Firearms (jimsfirearms.net) -- the used guns.

A Baton Rouge and Pensacola dealer, added on 2026-10-28 with the used-gun
shops asked for to catch used carry pistols. Its old address,
jimsfirearms.com, is now a parked domain; the shop is at .net.

A newer template on the ColdFusion storefront Sportsman's Outdoor ran, with
markup of its own: the used section is 40 cards a page (about 80 on
2026-10-28, two thirds pistols and revolvers, every title "Used ..."), paged
by ``/browse/page/N``. A card carries the shop's style id, the maker, the
title, the price and one picture; the product page adds the description and
whether it is still "IN STOCK", read once per listing. robots.txt asks for
ten seconds between requests, which the fetcher honors, and disallows only
cart, account and taxonomy scripts.

Re-done between the scans of 2026-12-01 and 12-02: the section moved to ``firearms-used-guns`` (the
old address redirects), the cards became ``article.cv2-card`` and the product
page became ``pdp2``, and the scans of 12-02 and 12-03 read nothing. Both
markups are read. The product page now shows "In stock" on its similar-items
cards too, so whether the gun itself is for sale comes from the page's own
schema.org offer, or from the stock badge beside its price, never from the
page's text as a whole.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from .base import (
    ScrapeContext,
    ScrapedItem,
    ScrapeError,
    SiteScraper,
    normalize_whitespace,
    parse_price,
)

SITE_BASE = "https://www.jimsfirearms.net/"
USED = f"{SITE_BASE}firearms-used-guns"
MAX_PAGES = 20
_PHOTO = re.compile(r"/prodimages/alt_images/large/[^\"'\s<>]+\.(?:jpe?g|png|webp)", re.I)


def page_url(page: int) -> str:
    return USED if page == 1 else f"{USED}/browse/page/{page}"


#: The December 2026 card first, then the October one.
CARDS = "ul.cv2-grid li.cv2-grid-item, ul.product-list-grid li.product-item"


def item_from_card(card: Tag) -> ScrapedItem | None:
    wrapper = card.select_one("[data-styleid]")
    link = card.select_one("a.product-link[href]")
    name = card.select_one(".cv2-name, h5.product-name")
    if wrapper is None or link is None or name is None:
        return None
    style = str(wrapper.get("data-styleid") or "")
    title = normalize_whitespace(name.get_text(" ", strip=True))
    if not style or not title:
        return None
    brand = card.select_one(".cv2-brand, .brand")
    price = card.select_one(".cv2-price, span.salePrice")
    image = card.select_one("img[src]")
    src = str(image.get("src")) if image is not None else ""
    return ScrapedItem(
        external_key=f"jims-{style}",
        url=urljoin(SITE_BASE, str(link.get("href"))),
        title=title,
        price=parse_price(price.get_text(" ", strip=True)) if price else None,
        category="Used Guns",
        manufacturer=normalize_whitespace(brand.get_text(" ", strip=True)) if brand else None,
        is_new=False,
        image_urls=[re.sub(r"-DEFAULT-m\.", "-DEFAULT-l.", urljoin(SITE_BASE, src))] if src else [],
        images_are_complete=False,
    )


def cards_on(page: str) -> list[ScrapedItem]:
    soup = BeautifulSoup(page, "html.parser")
    found: dict[str, ScrapedItem] = {}
    for card in soup.select(CARDS):
        item = item_from_card(card)
        if item is not None:
            found.setdefault(item.external_key, item)
    return list(found.values())


def detail_from(page: str) -> tuple[str | None, bool, list[str]]:
    """The description, whether it is still for sale, and the alternate photos."""
    soup = BeautifulSoup(page, "html.parser")
    block = soup.select_one(".pdp2-desc, .tab-content")
    description = None
    if block is not None:
        text = normalize_whitespace(block.get_text(" ", strip=True))
        description = re.sub(r"\s*Write a Review\s+SUBMIT\s*$", "", text) or None
    for_sale = _offered(soup)
    if for_sale is None:
        badge = soup.select_one(".pdp2-price-row .cv2-stock")
        if badge is not None:
            for_sale = "is-in" in (badge.get("class") or [])
        else:
            words = soup.get_text(" ", strip=True)
            for_sale = "IN STOCK" in words or "Add to Cart" in words
    photos = []
    for path in _PHOTO.findall(page):
        url = urljoin(SITE_BASE, path)
        if url not in photos:
            photos.append(url)
    return description, for_sale, photos


def _offered(soup: BeautifulSoup) -> bool | None:
    """The product's own schema.org availability, when the page states one."""
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.string or "")
        except ValueError:
            continue
        if not isinstance(data, dict) or data.get("@type") != "Product":
            continue
        offers = data.get("offers")
        if isinstance(offers, list):
            offers = offers[0] if offers else None
        if isinstance(offers, dict) and offers.get("availability"):
            return str(offers["availability"]).rsplit("/", 1)[-1] in ("InStock", "InStoreOnly")
    return None


class JimsFirearmsScraper(SiteScraper):
    slug = "jims-firearms"
    name = "Jim's Firearms"
    base_url = SITE_BASE
    description = "Louisiana and Florida dealer's used guns, mostly pistols and revolvers."
    requires_browser = False
    default_interval_minutes = 1440
    sells = "used"
    #: The maker comes from the card's own brand.
    states_facts = True
    newsletter_url = SITE_BASE
    newsletter_note = '"Sign Up" newsletter form in the footer of every page'
    shipping_note = "Ships once the buyer's dealer's FFL is on file; no firearm rate published"
    shipping_source = f"{SITE_BASE}shipping"

    def scrape(self, ctx: ScrapeContext) -> Iterable[ScrapedItem]:
        return self._stream(ctx)

    def _stream(self, ctx: ScrapeContext) -> Iterator[ScrapedItem]:
        seen: set[str] = set()
        for page in range(1, MAX_PAGES + 1):
            ctx.check_stop()
            try:
                html = ctx.get_text(page_url(page))
            except ScrapeError as exc:
                if page == 1:
                    raise
                ctx.warn(f"Could not read page {page}: {exc}. Stopping the section there.")
                return
            fresh = [item for item in cards_on(html) if item.external_key not in seen]
            if not fresh:
                break
            ctx.log(f"Used page {page}: {len(fresh)} listing(s).")
            for item in fresh:
                seen.add(item.external_key)
                yield self._detailed(ctx, item)
            if f"/browse/page/{page + 1}" not in html:
                break

    def _detailed(self, ctx: ScrapeContext, item: ScrapedItem) -> ScrapedItem:
        if not ctx.needs_detail(item.external_key):
            return item
        try:
            page = ctx.get_text(item.url)
        except ScrapeError as exc:
            ctx.warn(f"Could not read {item.url}: {exc}; keeping the card only.")
            return item
        description, for_sale, photos = detail_from(page)
        item.description = description or item.description
        item.is_sold = not for_sale
        item.image_urls = item.image_urls + [url for url in photos if url not in item.image_urls]
        item.images_are_complete = True
        return item
