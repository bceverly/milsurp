"""Axolotl Arms (axolotlarms.com), Louisville, Kentucky.

**A shop that refuses old browsers.** Its server answers Cloudflare's 520 ("the
web server returned an unknown error") to any client that does not claim a
current Chrome: our own agent, curl's, and Chrome/131 all get it, while
Chrome/135 and later -- and production's configured Chrome/156 -- get the page
(measured 2026-12-03). The roadmap first filed the shop as down, on the
strength of 520s to a Chrome/131 agent and a browser engine that sent one too;
the owner could browse it, which is what sent it back for a second look. No
browser is needed. If the shop starts refusing again, the first thing to check
is how old the configured agent's Chrome version has become.

**What is read.** The store is mostly a distributor's catalog of new guns,
about 21,800 of them, and none of that is read. What is: Military Surplus
(category 13721: eleven listings on 2026-12-03, a Sig M17 overrun among inert
RPG-7s and an MRE case) and the shop's used guns. Those are filed twice --
"Used" (13353, 239 listings) and a "Used DS" group whose three children are
read here (handguns 235434, rifles 234689, shotguns 235464; 513 together, 225
of them also under Used). The second group is padded with ammunition, chokes
and lights filed under its used headings by mistake; see below. Read in this
order, so a gun in both is filed under the plainer label.

**The type comes from the shop's own categories.** "Used" says nothing about
what a listing is, and a first dry run left a Browning A-Bolt, a Colt Trooper
and a Steyr AUG as "other". Each product is also filed under a type --
"revolvers", "bolt-action-rifles", "semi-auto-shotguns" -- and that is taken as
the stated kind. Only the type categories count: never the "used-*" headings,
which are the ones the ammunition is misfiled under.

**The second used group keeps only what the shop files as a gun.** Its 162
products that are in neither "guns-firearms" nor a type category, out of 527
used products on 2026-12-03, were all new distributor stock: shotgun shells,
handgun ammunition, chokes, weapon lights, red dots, reloading bullets, a
backpack. The classifier promoted some of them from their own words -- a
"Handgunner Backpack", a "12 Gauge" choke tube, a light that "fits Glock" --
and nothing from the shop said otherwise. Anything in the shop's plain "Used"
or "Military Surplus" section is kept whatever it is filed under: that is
where a Russian RM38 mortar and a used suppressor are.
"""

from __future__ import annotations

from typing import Any

from .base import ScrapedItem
from .woo_store_api import WooStoreApiScraper

SITE_BASE = "https://axolotlarms.com/"

#: The shop's type categories, by slug, and the kind each states. Revolvers
#: first: a revolver is also filed under "handguns".
KIND_BY_CATEGORY: tuple[tuple[str, frozenset[str]], ...] = (
    ("Revolver", frozenset({"revolvers"})),
    (
        "Shotgun",
        frozenset(
            {
                "shotguns",
                "semi-auto-shotguns",
                "over-under-shotguns",
                "pump-action-shotguns",
                "side-by-side-shotguns",
                "single-shot-shotguns",
                "lever-action-shotguns",
                "bolt-action-shotguns",
                "other-shotguns",
                "short-barrel-shotguns-sbs",
            }
        ),
    ),
    (
        "Pistol",
        frozenset(
            {
                "handguns",
                "semi-auto-handguns",
                "semi-auto-handguns-handguns",
                "single-shot-handguns",
                "lever-action-handguns",
                "other-handguns",
                "ak-pistols",
                "ar-pistols",
                "black-powder-pistols-muzzleloader-pistols",
            }
        ),
    ),
    (
        "Rifle",
        frozenset(
            {
                "rifles",
                "bolt-action-rifles",
                "semi-auto-rifles",
                "lever-action-rifles",
                "pump-action-rifles",
                "single-shot-rifles",
                "ak-rifles",
                "ar-rifles",
                "other-rifles",
                "short-barrel-rifles-sbr",
                "black-powder-rifles-muzzleloader-rifles",
            }
        ),
    ),
)


#: The sections read whole. Everything else read here is the second used group.
WHOLE_SECTIONS = frozenset({"used", "military-surplus"})


def _slugs(product: dict[str, Any]) -> set[str]:
    return {
        str(category.get("slug"))
        for category in product.get("categories") or []
        if isinstance(category, dict)
    }


def filed_as_a_gun(product: dict[str, Any]) -> bool:
    """Whether the shop files this product as a gun, or in a section read whole."""
    slugs = _slugs(product)
    return (
        bool(slugs & WHOLE_SECTIONS) or "guns-firearms" in slugs or stated_kind(product) is not None
    )


def stated_kind(product: dict[str, Any]) -> str | None:
    """The kind the shop's type categories give this product, or None."""
    slugs = _slugs(product)
    for kind, wanted in KIND_BY_CATEGORY:
        if slugs & wanted:
            return kind
    return None


class AxolotlArmsScraper(WooStoreApiScraper):
    slug = "axolotl-arms"
    name = "Axolotl Arms"
    base_url = SITE_BASE
    description = "Louisville, Kentucky; its military surplus and used guns are read."
    default_interval_minutes = 1440
    # Its robots.txt asks five seconds of the crawlers it names.
    min_request_delay = 5.0
    newsletter_url = "https://axolotlarms.com/newsletter/"
    newsletter_note = 'The "Newsletter" link in the footer; a Klaviyo form'
    shipping_note = "Firearms ship to an FFL only, to any state but Hawaii; no rates published"
    shipping_source = "https://axolotlarms.com/faq/"

    sources = (
        {"category": "Military Surplus", "id": 13721},
        {"category": "Used", "id": 13353},
        # Labeled "Used" like the section above, not by their headings: the
        # classifier takes "Used Handguns" as a stated type, and the ear muffs,
        # targets and suppressor pistons misfiled under it became handguns.
        {"category": "Used", "id": 235434},
        {"category": "Used", "id": 234689},
        {"category": "Used", "id": 235464},
    )

    def item_from_product(self, product: dict[str, Any], label: str) -> ScrapedItem | None:
        if not filed_as_a_gun(product):
            return None
        item = super().item_from_product(product, label)
        if item is not None:
            item.stated_kind = stated_kind(product)
        return item
