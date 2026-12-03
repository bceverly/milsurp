"""Panzerfaust Armory (panzerfaustarmory.com).

A Missouri dealer run by one man, whose shop is almost entirely military
surplus guns: on 2026-12-03, 98 products and 78 available, among them
Mausers from six countries, Mosins and Finnish M39s, Carcanos, Garands, M1
carbines, P38s and Lugers. It sells only within the U.S., and firearms only
to an FFL or a C&R holder.

Built with Hostinger's website builder; see :mod:`.hostinger`. Its Rifles and
Pistols collections are read and its Ammo collection is not.
"""

from __future__ import annotations

from .hostinger import HostingerStoreScraper

SITE_BASE = "https://panzerfaustarmory.com/"


class PanzerfaustArmoryScraper(HostingerStoreScraper):
    slug = "panzerfaust-armory"
    name = "Panzerfaust Armory"
    base_url = SITE_BASE
    description = "Missouri dealer in military surplus rifles and pistols."
    default_interval_minutes = 1440
    newsletter_url = SITE_BASE
    newsletter_note = 'Subscribe form on the home page ("Your Email")'
    shipping_note = "No shipping rates published; firearms ship to an FFL or C&R holder, U.S. only"
    shipping_source = "https://panzerfaustarmory.com/about"

    store_id = "store_01KQDB5R29KT28P3QFQJ44NHNR"
    collections = ("Rifles", "Pistols")
