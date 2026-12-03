"""National Armory (naguns.com).

Refused in the October 2026 collector survey as "a 51,000-item distributor
catalog with no used section". By December it had one: a Mil-Surp category
whose Military Arms child held about 280 guns on 2026-12-03, every one priced
and 160 in stock -- SKSs, Ishapore No. 1 Mk IIIs, Chilean 1895 Mausers, M1
carbines, a pre-ban Colt AR-15 A2. WooCommerce with the Store API answering,
so the read is three JSON requests.

Military Arms is read, and since the same day, at the owner's request, the
Pre-Owned tree: about 1,200 used guns, mostly modern, in Pistols, Revolvers,
Rifles, Shotguns and Tactical. The siblings of Military Arms under Mil-Surp
are ammunition (113) and accessories (74), and are not read.

**Its titles name the gun and then what comes in the box** -- "1950 Beretta
.32 ACP Postwar Italian Police Pistol Leather Holster M1935" -- which the
classifier's head-noun rule reads as a holster. About 22 of 311 were filed as
accessories or bayonets that way. Because the section holds guns alone, a
listing the rules call no firearm is classified again on the title up to its
first accessory word, and the answer is stated as its kind
(:func:`~app.services.classify.kind_before_extras`). Stripped actions, an
inert rocket tube and the demilled kit stay what they are.

The pre-owned shelves are named for a type, and their titles run the same
way ("... Fluted Barrel Hogue Grips Magwell" on a 1911), so there the
section's type is stated instead, and again only for a listing the rules call
no firearm. Tactical and the Pre-Owned catch-all name no type -- the
catch-all holds two suppressors -- and get the title reading.
"""

from __future__ import annotations

from typing import Any

from ..services.classify import classify_firearm, extract_caliber, kind_before_extras
from .base import ScrapedItem
from .woo_store_api import WooStoreApiScraper

SITE_BASE = "https://naguns.com/"


#: The kind each typed section states for a listing the rules call no firearm.
SECTION_KIND = {
    "Pre-Owned Pistols": "Pistol",
    "Pre-Owned Revolvers": "Revolver",
    "Pre-Owned Rifles": "Rifle",
    "Pre-Owned Shotguns": "Shotgun",
}


class NationalArmoryScraper(WooStoreApiScraper):
    slug = "national-armory"
    name = "National Armory"
    base_url = SITE_BASE
    description = "Dealer in military surplus and pre-owned rifles, handguns and shotguns."
    default_interval_minutes = 1440
    newsletter_url = SITE_BASE
    newsletter_note = 'Footer form on every page ("Never miss a deal")'
    shipping_note = "Ships by USPS; no firearm shipping rates published"
    shipping_source = "https://naguns.com/legal-pages/shipping-and-returns-policies/"

    # Military Arms first, so a surplus gun the shop also files as pre-owned
    # keeps that label: the walk keeps the first section a product is met in.
    # The Pre-Owned parent comes last and catches what no child holds -- its
    # Heavy Hitters and Oversized shelves, among them.
    sources = (
        {"category": "Military Arms", "id": 148051},
        {"category": "Pre-Owned Pistols", "id": 148054},
        {"category": "Pre-Owned Revolvers", "id": 148055},
        {"category": "Pre-Owned Rifles", "id": 148056},
        {"category": "Pre-Owned Shotguns", "id": 148057},
        {"category": "Pre-Owned Tactical", "id": 148718},
        {"category": "Pre-Owned", "id": 97567},
    )

    def item_from_product(self, product: dict[str, Any], label: str) -> ScrapedItem | None:
        item = super().item_from_product(product, label)
        if item is None:
            return None
        # The rules' own reading, as enrich() will make it. Only a caliber to
        # reason with; the listing's own is left for enrich() to fill.
        bore = extract_caliber(item.title, item.description)
        if not any(classify_firearm(item.title, item.description, bore, item.price, item.category)):
            item.stated_kind = SECTION_KIND.get(label) or kind_before_extras(
                item.title, item.description, item.price
            )
        return item
