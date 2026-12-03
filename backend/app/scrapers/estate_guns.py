"""Estate Guns & Ammo (estategunsandammo.com).

A BigCommerce shop (run by Custos Arms LLC) whose `/collections/` paths are
its own naming, not Shopify's. Its Military Surplus Firearms page held six
guns on 2026-12-03, every one priced: a Chinese and a Tula SKS, a 1900 Carl
Gustafs M/96, an Oviedo 1945 Mauser, a CZ 27 and a Beretta 1935. A plain
request gets the page.
"""

from __future__ import annotations

from .bigcommerce import BigCommerceScraper

SITE_BASE = "https://estategunsandammo.com/"


class EstateGunsScraper(BigCommerceScraper):
    slug = "estate-guns"
    name = "Estate Guns & Ammo"
    base_url = SITE_BASE
    description = "Estate and collection buyer with a small military surplus shelf."
    requires_browser = False
    default_interval_minutes = 1440
    newsletter_url = SITE_BASE
    newsletter_note = 'Footer form on the home page ("Subscribe to our newsletter")'
    shipping_note = "Firearms ship to an FFL only; no shipping rates published"
    shipping_source = "https://estategunsandammo.com/terms-and-conditions/"

    sources = (
        {
            "category": "Military Surplus",
            "url": f"{SITE_BASE}collections/military-surplus-firearms/",
        },
    )
