"""Zastava Arms USA (zastavaarmsusa.com).

The American arm of the Serbian factory. Nearly everything it sells is new
production, and none of that is read. Its Surplus page is an Elementor page
whose products are filed under WooCommerce category 150: on 2026-12-03 a
factory-refurbished M57 Tokarev and three PAP M70 surplus rifles, alongside
magazines, pouches, a blank-firing adapter and a crate of M67 ammunition,
which the classifier files as what they are. One-off Firearms (category 247)
was measured and left out: its options are new custom ZPAPs, not surplus.

The Store API answers, so the read is one JSON request.
"""

from __future__ import annotations

from .woo_store_api import WooStoreApiScraper

SITE_BASE = "https://zastavaarmsusa.com/"


class ZastavaArmsUsaScraper(WooStoreApiScraper):
    slug = "zastava-arms-usa"
    name = "Zastava Arms USA"
    base_url = SITE_BASE
    description = "The Serbian factory's U.S. importer; only its surplus shelf is read."
    default_interval_minutes = 1440
    newsletter_url = SITE_BASE
    newsletter_note = 'Footer form on the home page ("Sign up for our newsletter")'
    shipping_note = "Firearms ship to an FFL only; no shipping rates published"
    shipping_source = "https://zastavaarmsusa.com/shipping-policy/"

    sources = ({"category": "Surplus", "id": 150},)
