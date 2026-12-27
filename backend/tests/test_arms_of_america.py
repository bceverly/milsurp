"""Arms of America, read from the storefront it moved to in December 2026."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

from app.scrapers import arms_of_america
from app.scrapers.base import ScrapedItem

PAGE = "https://armsofamerica.com/all-products/parts-kits/"


def card(slug, title, price_html, stock="Out of stock", maker="POLISH"):
    image = (
        "/_next/image/?url=https%3A%2F%2Faoabackend.projecturls.com%2Fuploads%2F"
        f"{slug}.jpg&amp;w=3840&amp;q=75"
    )
    stock_line = f'<p class="mt-1 text-xs"><span></span>{stock}</p>' if stock else ""
    return f"""<article class="group"><a href="/{slug}/"><img alt="" src="{image}"/></a>
      <div class="flex flex-1 flex-col p-3.5">
        <p class="mb-1 truncate uppercase">{maker}</p>
        <h3><a href="/{slug}/">{title}</a></h3>
        <p class="mt-1 text-xs"><span aria-label="Rated 4.8 out of 5"></span>12 reviews</p>
        <p class="mt-2 flex">{price_html}</p>
        {stock_line}
      </div></article>"""


class TestTheCards:
    def test_a_card_is_a_listing_keyed_by_its_path(self):
        page = card("swiss-k11-rifle", "Swiss K11 Rifle", '<span class="font-bold">$510.00</span>')
        [item] = arms_of_america.parse_page(page, PAGE, "Military Surplus")
        assert item.external_key == "path-swiss-k11-rifle"
        assert item.url == "https://armsofamerica.com/swiss-k11-rifle/"
        assert (item.title, item.price, item.is_sold) == ("Swiss K11 Rifle", 510.0, True)
        assert item.manufacturer is None  # the line above the title is often a country
        # The original photograph, not Next.js's resized copy of it.
        assert item.image_urls == ["https://aoabackend.projecturls.com/uploads/swiss-k11-rifle.jpg"]

    def test_a_sale_reads_the_price_that_is_not_struck_through(self):
        price = (
            '<span class="font-bold text-rust-600">$299.95</span>'
            '<span class="text-xs line-through">$499.00</span>'
        )
        [item] = arms_of_america.parse_page(
            card("yugo-kit", "Yugo Kit", price, "In stock"), PAGE, "Parts Kits"
        )
        assert (item.price, item.is_sold) == (299.95, False)

    def test_a_range_reads_as_its_low_end(self):
        price = '<span class="font-bold">$1,099.00\u2013$1,499.00</span>'
        [item] = arms_of_america.parse_page(
            card("rpk", "RPK Kit", price, "In stock"), PAGE, "Parts Kits"
        )
        assert item.price == 1099.0

    @pytest.mark.parametrize(("stock", "sold"), [("Not available to buy", True), (None, False)])
    def test_the_stock_line_decides_sold(self, stock, sold):
        page = card("kit", "Kit", '<span class="font-bold">$10.00</span>', stock)
        [item] = arms_of_america.parse_page(page, PAGE, "Parts Kits")
        assert item.is_sold is sold

    def test_the_product_page_gives_the_description_and_every_photo(self):
        data = {
            "@type": "Product",
            "image": ["https://x/1.jpg", "https://x/2.jpg"],
            "description": "Cut…",
        }
        page = (
            f'<script type="application/ld+json">{json.dumps(data)}</script>'
            '<section><div class="rich-text mt-3"><p>Swiss K11 (Karabiner Model 1911).</p></div></section>'
        )
        item = ScrapedItem(
            external_key="path-k11", url="https://armsofamerica.com/k11/", title="K11"
        )
        arms_of_america.read_detail(item, page)
        assert item.description == "Swiss K11 (Karabiner Model 1911)."
        assert item.image_urls == ["https://x/1.jpg", "https://x/2.jpg"]
        assert item.images_are_complete


class TestTheMigrationKeepsEachListing:
    """0090 renames the stored rows to the keys the new scraper builds."""

    @pytest.fixture
    def migration(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "alembic"
            / "versions"
            / "0090_arms_of_america_path_keys.py"
        )
        spec = importlib.util.spec_from_file_location("migration_0090", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    @pytest.fixture
    def connection(self, migration, monkeypatch):
        engine = sa.create_engine("sqlite://")
        with engine.begin() as conn:
            conn.execute(sa.text("CREATE TABLE sites (id INTEGER PRIMARY KEY, slug TEXT)"))
            conn.execute(
                sa.text(
                    "CREATE TABLE items (id INTEGER PRIMARY KEY, site_id INTEGER, external_key TEXT,"
                    " url TEXT, is_active BOOLEAN, UNIQUE (site_id, external_key))"
                )
            )
            conn.execute(sa.text("INSERT INTO sites VALUES (1, 'arms-of-america'), (2, 'other')"))
            monkeypatch.setattr(migration, "op", SimpleNamespace(get_bind=lambda: conn))
            yield conn
        engine.dispose()

    def add(self, conn, row_id, key, url, active=True, site=1):
        conn.execute(
            sa.text("INSERT INTO items VALUES (:id, :site, :key, :url, :active)"),
            {"id": row_id, "site": site, "key": key, "url": url, "active": active},
        )

    def keys(self, conn):
        return dict(conn.execute(sa.text("SELECT id, external_key FROM items")).fetchall())

    @pytest.mark.parametrize(
        ("url", "key"),
        [
            ("https://armsofamerica.com/swiss-k11-rifle/", "path-swiss-k11-rifle"),
            ("https://armsofamerica.com/5.45-WBP-Kit/", "path-5-45-wbp-kit"),
            ("https://armsofamerica.com/radom-kit-headspaced-/", "path-radom-kit-headspaced"),
        ],
    )
    def test_the_key_is_the_path_the_new_site_serves(self, migration, url, key):
        assert migration.path_key(url) == key

    def test_bigcommerce_ids_become_path_keys_and_nothing_else_moves(self, migration, connection):
        self.add(connection, 1, "bc-4428", "https://armsofamerica.com/swiss-k11-rifle/")
        self.add(
            connection, 2, "path-ppsh-41-parts-kit", "https://armsofamerica.com/ppsh-41-parts-kit/"
        )
        self.add(connection, 3, "bc-1", "https://elsewhere.com/x/", site=2)
        migration.upgrade()
        migration.upgrade()  # and again, changing nothing
        assert self.keys(connection) == {
            1: "path-swiss-k11-rifle",
            2: "path-ppsh-41-parts-kit",
            3: "bc-1",
        }

    def test_a_product_stored_twice_keeps_the_active_row(self, migration, connection):
        url = "https://armsofamerica.com/vz61-kit/"
        self.add(connection, 1, "bc-4490", url, active=True)
        self.add(connection, 2, "path-vz61-kit", url, active=False)
        self.add(connection, 3, "bc-4549", "https://armsofamerica.com/bundle/", active=False)
        self.add(connection, 4, "path-bundle", "https://armsofamerica.com/bundle/", active=True)
        migration.upgrade()
        assert self.keys(connection) == {
            1: "path-vz61-kit",
            2: "path-vz61-kit~2",
            3: "bc-4549",
            4: "path-bundle",
        }
