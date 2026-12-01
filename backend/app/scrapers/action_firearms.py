"""Action Firearms Florida (actionfirearmsflorida.com).

A Fort Lauderdale shop that sells only used guns online: 131 on 2026-11-30,
86 of them handguns, every one in stock, priced and buyable, shipped to the
buyer's dealer for a flat $30 a handgun and $55 a long gun. Found by the used
gun survey of that day, asked for while hunting a used .44 Magnum revolver
(it had a Ruger Super Blackhawk at $698).

WooCommerce with the Store API answering, so a scan is a few JSON requests and
no product pages. robots.txt turns away only WooCommerce's own working files
and add-to-cart links. Read: the used handguns' two leaves and the used long
guns, by category id, then the curio-and-relic shelf (13 that day), which is
filed apart from the used inventory. Not read: the shop's one uncategorized
product and its accessories.

**Every title and description carries the gun's serial number** -- "Ruger
New Model Super Blackhawk .44 Magnum (83-73518)", and "Serial #:83-73518" in
the description. Both are taken out, as at Double Shotguns and Greentop: a
serial number has no business being republished here.
"""

from __future__ import annotations

import re
from typing import Any

from .base import ScrapedItem
from .double_shotguns import without_serial
from .woo_store_api import WooStoreApiScraper

SITE_BASE = "https://actionfirearmsflorida.com/"

#: "Serial #:83-73518" in the description, which names the serial exactly.
_SERIAL_IN_TEXT = re.compile(r"\bSerial\s*#?\s*:?\s*([A-Za-z0-9-]+)", re.I)

#: A serial in brackets at the end of a title, for a product whose description
#: does not name it: letters and digits only, with at least three digits, so
#: "(used)" and "(9MM)" are left alone.
_TRAILING_SERIAL = re.compile(r"\s*\((?=(?:[A-Z-]*\d){3})[A-Z0-9-]+\)\s*$")


def without_title_serial(title: str, description: str | None) -> str:
    """The title with the serial its description names, or a trailing one, taken out."""
    named = _SERIAL_IN_TEXT.search(description or "")
    if named:
        stripped = title.replace(f"({named.group(1)})", "")
        if stripped != title:
            return " ".join(stripped.split())
    return _TRAILING_SERIAL.sub("", title).strip()


class ActionFirearmsScraper(WooStoreApiScraper):
    slug = "action-firearms"
    name = "Action Firearms Florida"
    base_url = SITE_BASE
    description = (
        "Fort Lauderdale shop selling used handguns and long guns online, "
        "with a shelf of curios and relics."
    )
    default_interval_minutes = 1440
    newsletter_url = None
    newsletter_note = "No signup found on the site; checked 2026-11-30"
    shipping_handgun = 30.0
    shipping_long_gun = 55.0
    shipping_note = "Flat $30 a handgun, $55 a long gun, to a dealer, $500 insurance included"
    shipping_source = f"{SITE_BASE}shipping-policy/"

    #: Category ids, from ``/wp-json/wc/store/v1/products/categories``.
    sources = (
        {"category": "Used Revolvers", "id": 249},
        {"category": "Used Pistols", "id": 250},
        # The parent of the long gun leaves: .22 target rifles, AR-15s, .50
        # caliber rifles and shotguns, a handful each.
        {"category": "Used Long Guns", "id": 229},
        {"category": "Curios & Relics", "id": 260},
    )

    def item_from_product(self, product: dict[str, Any], label: str) -> ScrapedItem | None:
        item = super().item_from_product(product, label)
        if item is None:
            return None
        item.title = without_title_serial(item.title, item.description)
        item.description = without_serial(item.description)
        return item
