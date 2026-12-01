"""The used gun shops added on 2026-11-30, while hunting a used .44 Magnum.

Action Firearms Florida, Hyatt Guns and SafeSide Tactical, and Griffin &
Howe's used revolvers. Pages are trimmed from what each shop served that day.
"""

from __future__ import annotations

import pytest

from app.scrapers import get_scraper
from app.scrapers import hyatt_guns as hyatt
from app.scrapers import safeside_tactical as safeside
from app.scrapers.action_firearms import ActionFirearmsScraper, without_title_serial
from app.scrapers.base import ScrapeError
from app.scrapers.griffin_howe import GriffinHoweScraper
from app.scrapers.hyatt_guns import HyattGunsScraper
from app.scrapers.safeside_tactical import SafeSideTacticalScraper


class TestTheyAreRegistered:
    @pytest.mark.parametrize(
        ("slug", "cls"),
        [
            ("action-firearms", ActionFirearmsScraper),
            ("hyatt-guns", HyattGunsScraper),
            ("safeside-tactical", SafeSideTacticalScraper),
        ],
    )
    def test_by_slug(self, slug, cls):
        assert isinstance(get_scraper(slug), cls)


class TestGriffinHoweUsedRevolvers:
    def test_the_used_revolvers_are_read_beside_the_shotguns(self):
        names = {source["category"] for source in GriffinHoweScraper.sources}
        assert names == {"Shotguns", "Used Revolvers"}

    def test_from_the_product_group_robots_txt_allows(self):
        """robots.txt turns away ``/shop/category-`` (a dash); this is neither."""
        urls = [source["url"] for source in GriffinHoweScraper.sources]
        assert any("/shop/product-group/gun-room/used-revolvers/" in url for url in urls)
        assert not any("/shop/category-" in url for url in urls)


# -- Action Firearms Florida --------------------------------------------------


def product(name, description, **extra):
    return {
        "id": 38891,
        "name": name,
        "permalink": "https://actionfirearmsflorida.com/product/s-w-17-2/",
        "description": description,
        "prices": {"price": "69800", "currency_minor_unit": 2},
        "is_in_stock": True,
        "images": [{"src": "https://actionfirearmsflorida.com/wp-content/uploads/a.jpg"}],
        **extra,
    }


class TestActionFirearmsSerials:
    """Every title and description names the gun's serial number."""

    def test_the_serial_the_description_names_leaves_both(self):
        item = ActionFirearmsScraper().item_from_product(
            product(
                "Ruger New Model Super Blackhawk .44 Magnum (83-73518)",
                "<p>Ruger New Model Super Blackhawk</p><p>Serial #:83-73518</p><p>Blued.</p>",
            ),
            "Used Revolvers",
        )
        assert item is not None
        assert item.title == "Ruger New Model Super Blackhawk .44 Magnum"
        assert "83-73518" not in (item.description or "")
        assert "Blued." in (item.description or "")
        assert (item.price, item.category, item.external_key) == (
            698.0,
            "Used Revolvers",
            "woo-38891",
        )

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("Glock 17 Gen 3 9mm (ABNC998)", "Glock 17 Gen 3 9mm"),
            ("Kel-Tec P-32 .32 ACP (CCQ48)", "Kel-Tec P-32 .32 ACP (CCQ48)"),
            ("Glock 23 Gen. 4 w/ CTC Lasergrip (used)", "Glock 23 Gen. 4 w/ CTC Lasergrip (used)"),
            ("Ruger LCP .380 ACP (9MM)", "Ruger LCP .380 ACP (9MM)"),
        ],
    )
    def test_with_no_serial_named_only_a_trailing_one_with_three_digits_goes(self, title, expected):
        assert without_title_serial(title, None) == expected

    def test_a_serial_named_in_the_description_goes_however_short(self):
        assert without_title_serial("Kel-Tec P-32 (CCQ48)", "Serial #:CCQ48") == "Kel-Tec P-32"

    def test_it_reads_used_stock_and_the_curio_shelf_by_category_id(self):
        assert [source["id"] for source in ActionFirearmsScraper.sources] == [249, 250, 229, 260]
        assert ActionFirearmsScraper.shipping_handgun == 30.0


# -- Hyatt Guns ----------------------------------------------------------------

HYATT_PAGE = """
<ul class="products-grid"><li><div class="product-box text-center details" data-productid="1370805">
<div class="image"><a href="https://www.hyattpolice.com/ruger-super-blackhawk-p-1370805.html?cat=805&amp;page=1">
<img data-src="https://www.hyattpolice.com/images/T/abc.png" /></a></div>
<a href="https://www.hyattpolice.com/ruger-super-blackhawk-p-1370805.html?cat=805&amp;page=1" class="product-title">
<strong>Ruger New Model Super Blackhawk 44 Mag Revolver - Used in Good Condition</strong></a>
<div class="price-row">Our price: <span class="price-value"><span class="currency">$649.99</span></span></div>
<div class="buy-now"><button class="button add-to-cart-button" type="submit">Buy now</button></div>
</div></li></ul>
<ul class="pagination"><li><a href="">1</a></li>
<li><a href="https://www.hyattpolice.com/used-handguns/?sort=quantity&amp;sort_direction=0&amp;page=2">2</a></li>
<li><a href="https://www.hyattpolice.com/used-handguns/?sort=quantity&amp;sort_direction=0&amp;page=2">»</a></li></ul>
"""

HYATT_PRODUCT = """
<div itemprop="description">This is a used Ruger New Model Super Blackhawk revolver
chambered in 44 Magnum. It features a 7.5-inch barrel.</div>
<img src="https://www.hyattpolice.com/images/D/1370805-IMG_5710_1.jpg">
<img src="https://www.hyattpolice.com/images/D/1370805-IMG_5707_1.jpg">
<img src="https://www.hyattpolice.com/images/D/1369999-IMG_1_1.jpg">
<img src="https://www.hyattpolice.com/images/M/ruger.jpg">
"""


class TestHyattGuns:
    URL = "https://www.hyattpolice.com/used-handguns/"

    def test_a_box_is_a_listing_keyed_by_the_shops_product_id(self):
        (item,) = hyatt.parse_page(HYATT_PAGE, self.URL, "Used Handguns")
        assert item.external_key == "1370805"
        assert item.url == "https://www.hyattpolice.com/ruger-super-blackhawk-p-1370805.html"
        assert (item.price, item.is_sold, item.category) == (649.99, False, "Used Handguns")
        assert item.image_urls == ["https://www.hyattpolice.com/images/T/abc.png"]

    def test_a_box_with_no_buy_button_is_sold(self):
        page = HYATT_PAGE.replace("add-to-cart-button", "notify-button")
        (item,) = hyatt.parse_page(page, self.URL, "Used Handguns")
        assert item.is_sold

    def test_the_pager_is_followed_and_ends(self):
        assert hyatt.next_page(HYATT_PAGE, self.URL).endswith("&page=2")
        assert hyatt.next_page("<ul class='pagination'><li><a>1</a></li></ul>", self.URL) is None

    def test_the_product_page_gives_the_write_up_and_only_this_guns_photos(self):
        (item,) = hyatt.parse_page(HYATT_PAGE, self.URL, "Used Handguns")
        hyatt.read_detail(item, HYATT_PRODUCT)
        assert (item.description or "").startswith("This is a used Ruger")
        assert item.image_urls == [
            "https://www.hyattpolice.com/images/D/1370805-IMG_5707_1.jpg",
            "https://www.hyattpolice.com/images/D/1370805-IMG_5710_1.jpg",
        ]
        assert item.images_are_complete

    def test_a_later_page_refused_keeps_the_first_and_leaves_the_section_unread(self, ctx_factory):
        context = ctx_factory()

        def get_text(url, **_):
            if url == self.URL:
                return HYATT_PAGE
            raise ScrapeError("GET page 2: 503")

        context.get_text = get_text  # type: ignore[method-assign]
        source = {"category": "Used Handguns", "url": self.URL}
        items = list(HyattGunsScraper()._walk(context, source))
        assert [item.external_key for item in items] == ["1370805"]
        assert "Used Handguns" in context.unread_categories

    def test_it_keeps_the_crawl_delay_robots_txt_asks_for(self):
        assert HyattGunsScraper.min_request_delay >= 10


# -- SafeSide Tactical -----------------------------------------------------------


def safeside_card(name, item_id, button="Add to Cart", brand="SMITH & WESSON"):
    return f"""
<div class="productContainer"><div class="productListing">
<a href="https://www.safesidetactical.com/shop/{name.lower().replace(' ', '-')}-{item_id}" class="product col-12">
<span class="image"><img src="https://www.safesidetactical.com/prodimages/1-DEFAULT-m.jpg" /></span>
<span class="text"><span class="brand">{brand}</span><span class="name">{name}</span></span></a>
<a href="javascript:void();" class="viewCart btn mybtn">{button}</a>
</div></div>"""


SAFESIDE_PRODUCT = """
<div id="prod-main-image"><a id="zoomer" href="https://www.safesidetactical.com/prodimages/159449-DEFAULT-l.jpg"></a></div>
<div id="purchasing"><h1 id="name">37-3 Airweight 38spl Consignment</h1>
<p id="pricing"><span id="salePrice">Our Price: $399.99</span></p>
<table><tr><td>Roanoke</td><td><span>In Stock</span></td></tr></table>
<div class="product-spec-container">
<span class="desc"><p>&bull; Caliber:</p><strong>.38 S+W SPL</strong></span>
<span class="desc"><p>&bull; Firearm Type: </p><strong>REVOLVER</strong></span>
</div></div>"""


class TestSafeSideTactical:
    URL = "https://www.safesidetactical.com/usedguns"

    def test_only_the_cards_in_stock_are_read(self):
        page = safeside_card("37-3 Airweight 38Spl Consignment", 109479) + safeside_card(
            "PreOwned G48 9mm", 109319, button="Sold Out", brand="GLOCK"
        )
        (item,) = safeside.parse_page(page, self.URL)
        assert item.external_key == "109479"
        assert item.title == "SMITH & WESSON 37-3 Airweight 38Spl"
        assert item.price is None

    def test_how_the_shop_came_by_it_is_not_part_of_the_name(self):
        assert safeside.tidy_name("PreOwned Model 60 22LR") == "Model 60 22LR"
        assert safeside.tidy_name("Model 75 22LR Consignment") == "Model 75 22LR"

    def test_the_product_page_gives_the_price_the_specs_and_the_photograph(self):
        (item,) = safeside.parse_page(safeside_card("37-3 Airweight", 109479), self.URL)
        safeside.read_detail(item, SAFESIDE_PRODUCT)
        assert item.price == 399.99
        assert item.description == "Caliber: .38 S+W SPL. Firearm Type: REVOLVER."
        assert item.image_urls == [
            "https://www.safesidetactical.com/prodimages/159449-DEFAULT-l.jpg"
        ]
        assert not item.is_sold

    def scan(self, ctx_factory, pages, products):
        context = ctx_factory()
        asked = []

        def get_text(url, **_):
            asked.append(url)
            if url in pages:
                return pages[url]
            if url in products:
                answer = products[url]
                if isinstance(answer, Exception):
                    raise answer
                return answer
            raise ScrapeError(f"GET {url}: 404")

        context.get_text = get_text  # type: ignore[method-assign]
        return context, list(SafeSideTacticalScraper().scrape(context)), asked

    def test_every_page_the_pager_names_is_read_and_no_more(self, ctx_factory):
        first = safeside_card("Gun A", 1001) + '<a href="/usedguns/browse/page/2">2</a>'
        second = safeside_card("Gun B", 1002)
        product = "https://www.safesidetactical.com/shop/gun-{}-{}"
        _context, items, asked = self.scan(
            ctx_factory,
            {self.URL: first, f"{self.URL}/browse/page/2": second},
            {
                product.format("a", 1001): SAFESIDE_PRODUCT,
                product.format("b", 1002): SAFESIDE_PRODUCT,
            },
        )
        assert [item.external_key for item in items] == ["1001", "1002"]
        assert f"{self.URL}/browse/page/3" not in asked

    def test_a_product_page_refused_keeps_whats_stored(self, ctx_factory):
        """A card with no price would wipe the stored one, and leaving the gun
        out of a section read in full would take it as sold."""
        page = safeside_card("Gun A", 1001) + safeside_card("Gun B", 1002)
        context, items, _asked = self.scan(
            ctx_factory,
            {self.URL: page},
            {
                "https://www.safesidetactical.com/shop/gun-a-1001": ScrapeError("503"),
                "https://www.safesidetactical.com/shop/gun-b-1002": SAFESIDE_PRODUCT,
            },
        )
        assert [item.external_key for item in items] == ["1002"]
        assert safeside.CATEGORY in context.unread_categories
