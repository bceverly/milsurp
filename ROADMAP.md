# Milsurp Monitor — Roadmap

Planned work, roughly in the order it is likely to be tackled. Nothing here is
committed to a date; the sections are a place to capture intent so it does not
live only in a chat log.

Status key: **Planned** · **In progress** · **Shipped** · **Parked**

---

## 1. Vendor coverage

The whole point of the application is breadth. Each new vendor is one subclass
of `SiteScraper` in `backend/app/scrapers/` plus one line in `SCRAPER_CLASSES`;
scheduling, admin controls, price history, images and digests all come for free.

**Where this stands: thirty-nine vendors read, one queued, and it is blocked
at the door:** WIS Transfers' firewall challenges any client that says it is
not a browser, and this one says so honestly. Nothing buildable is waiting;
the September 2026 military-surplus survey's three shops all shipped.

**Clyde Armory shipped once its certificate problem was understood.** Their
server sends its own certificate without the intermediate; browsers fetch the
missing one themselves, Python does not. The same public intermediate now
ships in `backend/app/scrapers/certs/extra-intermediates.pem`, added to the
trusted roots, so the chain verifies end to end and nothing is switched off.
What A Country joined it on 2026-10-07. Its certificate, renewed the day
before, came without *GeoTrust TLS RSA CA G1*, and the next scan could not
read robots.txt. That intermediate is in the same file now, checked against
the DigiCert root certifi already trusts before it was added.

**The two most recent came out of the queue:** DBG Firearms, a second Wix
shop, and Botach, whose catalog is drawn by Algolia and is now read through
`algolia.py`. See **Planned** below for what each was measured at.

**Three sites left the queue without a browser being written.** J&G Sales,
SARCO and Botach were all filed under "needs a browser" on the same evidence — a
catalog page with no products in it — and all three turned out to be publishing
the whole catalog as JSON to the widget that draws the grid. See
`woo_store_api.py`, `searchanise.py` and `algolia.py`.

### Shipped

| Site | Slug | Technique |
| --- | --- | --- |
| [Royal Tiger Imports](https://royaltigerimports.com/) | `royal-tiger` | Headless Chrome — infinite scroll, "Load More", classic pagination, Elementor gallery |
| [Empire Arms](https://www.empirearms.com/) | `empire-arms` | Static HTML, thumbnail-delimited block parsing; the dated "New Stuff" lists its email links, while current |
| [Hunter's Lodge](https://www.hunterslodge.com/) | `hunters-lodge` | OCR of a scanned magazine flyer |
| [Collectors Firearms](https://collectorsfirearms.com/) | `collectors-firearms` | WooCommerce base class — category pages, path pagination; since 2026-11-06 the eleven shotgun leaves too, a trailing "NEW" marking a new gun; since 2026-11-30 the used and Smith & Wesson handguns, newest five pages daily and every section in full weekly |
| [Ancestry Guns](https://www.ancestryguns.com/) | `ancestry-guns` | WooCommerce — one selector (their `h2` is a share widget) |
| [Axis Arms](https://axisarmsonline.com/) | `axis-arms` | WooCommerce behind an Elementor loop; two sections |
| [CO Gun Sales](https://cogunsales.com/) | `co-gun-sales` | WooCommerce for text; their photographs are a CSS background and a JSON attribute, with no `<img>` anywhere |
| [Checkpoint Charlie's](https://checkpointcharlies.com/) | `checkpoint-charlies` | WooCommerce, a product *tag* rather than a category. Detail comes from the **Store API**, a page of listings per request |
| [Legacy Collectibles](https://www.legacy-collectibles.com/) | `legacy-collectibles` | BigCommerce base class — `article.card`, `data-entity-id`, query-string pagination. Their spec table supplies the caliber, maker and bore grade; 1,001 listings |
| [IMA-USA](https://www.ima-usa.com/) | `ima-usa` | Shopify base class — `products.json`, no HTML parsing and no detail fetch |
| [Centerfire Systems](https://centerfiresystems.com/) | `centerfire-systems` | Shopify; three surplus collections out of a general retailer's catalog |
| [Classic Firearms](https://www.classicfirearms.com/) | `classic-firearms` | Magento base class — schema.org JSON-LD; facet-walked, because they disallow `?p=` |
| [J&G Sales](https://www.jgsales.com/) | `jg-sales` | WooCommerce **Store API** — the catalog as JSON, no browser and no detail fetch |
| [SARCO, Inc.](https://www.sarcoinc.com/) | `sarco` | Searchanise base class — the search widget's own JSON API, plus a product-page fetch for the description the API truncates |
| [Apex Gun Parts](https://www.apexgunparts.com/) | `apex-gun-parts` | Magento — ordinary pagination, because their robots.txt is empty. **Parts kits only; they sell no complete firearms** |
| [Arms of America](https://armsofamerica.com/) | `arms-of-america` | Custom (`CatalogPagesScraper`) since the shop left BigCommerce in December 2026 — their parts kits and their four Swiss C&R rifles; their modern AK builds are left alone. Migration 0090 moved the stored listings from BigCommerce ids to path keys |
| [Bowman Arms](https://bowmanarms.com/) | `bowman-arms` | BigCommerce — parts kits, which is all they list |
| [DuPage Trading](https://dupagetrading.com/) | `dupage-trading` | BigCommerce — 20 bayonets and 3 WWII rifles; their grid renders each product twice |
| [Atlantic Firearms](https://www.atlanticfirearms.com/) | `atlantic-firearms` | PrestaShop base class — three of their nine sections; the other six are gear and modern builds |
| [Recoil Gun Works](https://www.recoilgunworks.com/) | `recoil-gun-works` | BigCommerce — 229 police trade-ins across pistols, rifles and shotguns, every one priced |
| [Officer Store](https://officerstore.com/) | `officer-store` | BigCommerce — 13 LE trade-in Glocks, graded by condition |
| [Arms Unlimited](https://armsunlimited.com/) | `arms-unlimited` | BigCommerce — 20 used and collectible, twelve of them military; their gear and current-production sections are not read |
| [AIM Surplus](https://aimsurplus.com/) | `aim-surplus` | Its own JSON API — 162 police trade-ins and 18 curio-and-relic, all priced; the largest *live* police catalog here. Since 2026-10-25 also its NFA suppressors, ~210 |
| [eBayonet](https://ebayonet.com/) | `ebayonet` | WordPress with a bespoke plugin, read through its public REST API. Was five Word-exported pages until September 2026 |
| [Surplus Defense](https://www.surplusdefense.com/) | `surplus-defense` | **Wix Stores base class** — 45 listings and every one collector milsurp |
| [Joe Salter](https://shop.joesalter.com/) | `joe-salter` | **OpenCart** — 320 collector listings, every one priced; **no photographs, because their robots.txt disallows `/image`** |
| [GunPrime](https://gunprime.com/) | `gunprime` | **Spree on Rails** — the collector and police trade-in shelves; their six firearm categories are a modern gun shop and are left alone |
| [Simpson Ltd.](https://www.simpsonltd.com/) | `simpson-ltd` | **Firebase Cloud Functions** — the Luger, military rifle, antique, German trainer and bayonet shelves of a 19,201-item shop, and since 2026-11-06 every shotgun: Shotguns and Drilling & Combination whole, and the shotguns alone from six makers' rifle shelves by their stated Type |
| [Madison Guns](https://madisonguns.com/) | `madison-guns` | BigCommerce — their whole 164-listing used rack plus the antique shelf, because the surplus in it is not shelved apart. **First shop keyed by an id found *inside* the card** |
| [DBG Firearms](https://www.dbgfirearms.com/) | `dbg-firearms` | Wix Stores — their 128-listing used rack, where the Mausers, Enfields, Mosins and M1s sit among modern trade-ins. **Taught the Wix class to stop on a repeated page**: their sections serve the last page again for any page past the end |
| [Clyde Armory](https://clydearmory.com/agency-trade-in/) | `clyde-armory` | BigCommerce — 44 agency trade-ins (Glocks, a P320, HK VP9 and HK45, Mini-14s, shotguns, SBRs) beside trade-in optics and uppers. **First shop read through a shipped intermediate certificate**, because its server leaves it out |
| [What A Country](https://whatacountry.com/) | `what-a-country` | Bespoke ASP.NET — thirty surplus parts kits on one page (Colt M16A1, M1 Carbine, AMD-65, Suomi, MG3, HK11, FAL, UZI, DPM, RPD, STENs). The product page is read every scan, because it is the only place a sold kit says so |
| [Botach](https://botach.com/) | `botach` | **Algolia base class** — the search index their widget reads, with its published search-only key. Only the trade-in shelf: 22 published listings, police trade-ins labeled by their own titles |
| [Civilian Marksmanship Program](https://thecmp.org/) | `cmp` | Custom — the grade-and-price tables for Garands, 1903s, 1917s, Krags, carbines and 1911s. Never its auctions |
| [WW2 Collectibles](https://ww2collectibles.com/products/products_list/rifles/) | `ww2-collectibles` | Custom (AppSoft CMS) — 146 collector rifles and pistols, 67 of them sold with their last price; K98 snipers, G43s, SVT-40s, Lugers, Nambus. New-made reproductions and a blank-firer are left out |
| [Nickerson Military](https://www.nickersonmilitary.com/military-firearms-for-sale/) | `nickerson-military` | One hand-edited WordPress page — 29 priced lines under era headings; no photos, links or ids, so each listing is keyed by its own title and a line that disappears is de-listed |
| [Allegheny Arsenal](https://mg34.com/product-category/guns-for-sale) | `allegheny-arsenal` | BigCommerce — the 42 military listings of a 113-listing gun shelf, chosen by title; the new retail stock beside them is left out |
| [Langara Arms & Antiques](https://www.langaraarms.com/product-category/military-rifles-shotguns/) | `langara-arms` | WooCommerce Store API — military rifles, military handguns and antiques; ~143, all priced |
| [Pre98 Antiques](https://pre98.com/product-category/long-guns/) | `pre98` | WooCommerce Store API — long guns and handguns; each title's listing date ("TUE OCT 6,") taken off, "SOLD" read as sold |
| [David Condon, Inc.](https://www.davidcondon.com/inventory) | `david-condon` | Custom (`CatalogPagesScraper`) — nine firearm sections, ~460 listings, about half sold; product page once for the write-up and gallery |
| [OldGuns.net](https://www.oldguns.net/) | `oldguns` | Custom (`CatalogPagesScraper`) — five hand-written pages, ~170 guns, each listing an anchor; the last dollar figure before "(View Picture)" is the price |
| [Horse Soldier](https://www.horsesoldier.com/products/firearms/) | `horse-soldier` | Custom (`CatalogPagesScraper`) — Civil War longarms, handguns and carbines, ~160; SOLD and ON HOLD read as not for sale |
| [1898andB-4](https://www.1898andb-4.com/) | `1898-and-b4` | WooCommerce Store API — antique pistols and longarms, military and Civil War; "PENDING SALE" read as gone, a zero price as none |
| [Merz Antique Firearms](https://www.merzantiques.com/) | `merz-antiques` | WooCommerce category pages (the Store API takes 2.7s a product) — Winchesters, Colts, Remingtons, Marlins and rare guns; the stock code and [A]/[M] class taken off titles |
| [Shoot It](https://www.shootitllc.com/collectibles/curio-relic/) | `shoot-it` | BigCommerce — curio-and-relic and antique shelves: engraved Colts, Winchesters, lawman's guns |
| [Cherry's Fine Guns](https://www.cherrys.com/) | `cherrys` | GoCombine's public catalog JSON since the shop's December 2026 redesign (the spreadsheet-exported tables are gone); keyed by the shop's stock number, as before |
| [LugerMan](https://lugerman.com/product-category/firearms/curio-and-relics/) | `lugerman` | WooCommerce Store API — Lugers and other collector pistols; raffle tickets left out |
| [Moka's Raifus](https://mokasraifus.com/) | `mokas-raifus` | WooCommerce Store API — the gun shelf (118, suppressors and ADAR accessories left out) and, from 520 parts, only the 46 complete kits: original-barrel AK, PKM, StGW57, UK59 and a USGI M1A1 Thompson |
| [Old Steel Arsenal](https://oldsteelarsenal.com/product-category/rifle/) | `old-steel-arsenal` | WooCommerce Store API — Rifles, Pistols, Revolvers and (since 2026-11-06) Shotguns; ~300, all priced, about half military (Finnish Mosins, K98ks, Hakims, Garands, police P6s). NFA and accessories left out |
| [J & J Military Antiques](https://jjmilitary.com/product-category/antique-firearms/) | `jj-military` | WooCommerce Store API — American military antique firearms; ~60 once the parts, tools and empty cases filed in the same section are left out |
| [Kittery Trading Post](https://www.kitterytradingpost.com/used-guns/handguns/) | `kittery-trading-post` | BigCommerce — the used-handgun rack only; ~790 listings, about four in ten carry guns (J-frames, Detective Specials, Micro 9s, P365s, Shields) |
| [We Buy Guns](https://store.webuyguns.com/handguns/) | `we-buy-guns` | BigCommerce — every handgun used; ~40 listings, about three in ten carry guns |
| [Greentop](https://www.greentop.com/shooting/used-guns/pistols/) | `greentop` | Magento — Used Pistols, Used Revolvers and (since 2026-11-06) Used Shotguns and Used Tactical Shotguns, ~270; every title states the barrel length, which the carry rule reads |
| [Muzzle-Loaders.com](https://www.muzzle-loaders.com/collections/traditional-muzzleloaders) | `muzzle-loaders` | Shopify — Traditional Muzzleloaders and Muzzleloader Pistols, ~240 reproduction flintlock and percussion guns; inlines and kits left out |
| [Tortuga Trading](https://www.tortugatrading.com/collections/firearms) | `tortuga-trading` | Shopify — original antique flintlock arms, ~40; only what the shop files as a firearm |
| [Track of the Wolf](https://www.trackofthewolf.com/parts/list/2584/1) | `track-of-the-wolf` | Custom — six flintlock and percussion sections paged by path, ~50 antiques, customs and used Pedersolis |
| [Comer's Gunworks](https://www.comersgunworks.com/catalog/black-powder-weapons-and-defarbing) | `comers-gunworks` | Custom — Black Powder Weapons, ~65 reproductions and a few originals; defarbing services left out |
| [The Gun Works](https://thegunworks.com/product-category/custom-and-production-guns/) | `the-gun-works` | WooCommerce Store API — Oregon muzzleloading shop: custom flintlock and percussion rifles and pistols, used customs and originals, new Traditions, Lyman and Uberti rifles, pistols and revolvers; ~80. Parts, kits, inlines and shotguns left out |
| [Locked & Loaded](https://www.lockedloaded.com/category.php?cat=handguns) | `locked-loaded` | Its own storefront since November 2026, read from the gun.deals price feed (`/gun-deals-feed.php`, one 42 MB request) — in-stock handguns in the carry calibers, ~4,360, nearly all a distributor's new guns. Coreware's Meilisearch catalog until 2026-11-18 |
| [Florida Guns](https://www.floridaguns.com/product-category-group/handguns) | `florida-guns` | Coreware, Meilisearch catalog (`coreware_search`) — as Locked & Loaded was until 2026-11-18; 29 handguns in the shop itself |
| ~~DeLeon RX Guns and Ammo~~ | ~~`deleon-rx`~~ | **Dead — removed 2026-11-16.** Answered 403 to every request, home page included, from 2026-11-11, after nine days of refusing product pages. Scraper, the `coreware_store` base it alone used, fixtures and 4,607 listings removed. Not to be re-added unless the shop agrees to allow this application |
| [G4G Guns](https://g4gguns.com/) | `g4g-guns` | WooCommerce Store API (`woo_carry`) — a distributor's catalog; in-stock handguns in the carry calibers |
| [Frisco Guns](https://friscoguns.com/) | `frisco-guns` | WooCommerce Store API (`woo_carry`) — as G4G; its "DEMO" guns read as used |
| [James River Armory](https://www.jamesriverarmory.com/index.php?dispatch=categories.view&category_id=27) | `james-river-armory` | CS-Cart — "Available Firearms", 11: M14s, BM-59s and BM-62s, Yugoslav M72s, a Galil, Civil War reproductions; every product page read every scan |
| [October Country](https://www.octobercountry.com/categories/Rifles-%252d-Muzzleloaders/) | `october-country` | BigCommerce — Idaho muzzleloading supplier: Traditions and Pedersoli sidelock rifles and muskets, Pietta percussion revolvers, a used section; ~30. Inlines, kits and loading stands left out |
| [Antique Weapon Store](https://www.antiqueweaponstore.com/) | `antique-weapon-store` | WooCommerce Store API — North Carolina antique arms dealer's Firearms category: original flintlock, percussion, matchlock and wheellock guns, ~155 with the sold ones, ~30 in stock. A cannon barrel, spanners and a holster left out |
| [Cimarron Firearms](https://www.cimarron-firearms.com/products/revolvers/percussion-revolvers-2.html) | `cimarron` | Magento — the importer's percussion revolvers, which it sells direct; 24, at its own prices |
| [Veteran Arms](https://veteranarms.com/shop/muskets) | `veteran-arms` | Ecwid inside Joomla, drawn in headless Chrome — living-history reproduction muskets and pistols, matchlock to Civil War; 42, nearly all sold out on 2026-10-24 |
| [Military Heritage](https://militaryheritage.com/muskets.htm) | `military-heritage` | Hand-built HTML catalog -- Access Heritage's reproduction muskets, carbines, blunderbusses and pistols, vent undrilled; 60. **No prices**: they load from an API robots.txt rules out, so every listing reads "View on site for price" and as available |
| [Capitol Armory](https://www.capitolarmory.com/suppressor.html) | `capitol-armory` | Magento (`.product-item-info` cards) — Austin suppressor dealer; 334 cans, each card in or out of stock |
| [Rainier Arms](https://www.rainierarms.com/suppressors/) | `rainier-arms` | Magento — the suppressor wall, ~210; robots.txt asks for eight seconds |
| [Silencer Central](https://www.silencercentral.com/shop/silencers/) | `silencer-central` | Algolia from Magento — the Silencers tree less its Archive, ~315; a secured search key read from the page every scan |
| [KY Gun Co](https://www.kygunco.com/category/shooting/guns/class-iii/suppressors) | `ky-gun-co` | Typesense (`search.keenesdepot.io`) — records the shop files as "Silencer" and in stock, ~260 of ~1,000; and since 2026-10-27 its in-stock used guns, ~110 |
| [Primary Arms](https://www.primaryarms.com/nfa/suppressors) | `primary-arms` | SuiteCommerce item API — searches for "suppressor" and "silencer", the shop's NFA-flagged records only, ~180 |
| [Mile High Shooting](https://www.milehighshooting.com/suppressors/) | `mile-high-shooting` | BigCommerce — Thunder Beast, Abel and HUXWRX cans, ~90 |
| [Bud's Gun Shop](https://www.budsgunshop.com/categories/firearms/used) | `buds-gun-shop` | Laravel + htmx, plain HTML -- the used section, ~160 (pistols, rifles, shotguns), each card's price in cents in `data-product-price`; the product page adds the condition rating and maker |
| [Silencer Shop](https://www.silencershop.com/silencers.html) | `silencer-shop` | Algolia from Magento, as Silencer Central -- the Silencers tree, 836 cans; backorder counts as for sale, "is_resale" as used |
| [Bereli](https://www.bereli.com/rifle-suppressors/) | `bereli` | Meilisearch behind a BigCommerce theme; the key read from the theme bundle each scan -- ~150 suppressors |
| [Impact Guns](https://www.impactguns.com/used-guns/) | `impact-guns` | BigCommerce -- used guns, ~90, rebuilt, demo, blemished and rental guns left out by name |
| [Jim's Firearms](https://www.jimsfirearms.net/firearms-used_guns) | `jims-firearms` | ColdFusion, a newer template -- used guns, ~80, a ten-second crawl delay |
| [RCF Guns](https://www.rcfguns.com/used-guns) | `rcf-guns` | A Duda photo gallery -- ~370 used guns, in-store only, keyed by photograph |
| [Buffalo Arms](https://www.buffaloarms.com/) | `buffalo-arms` | Magento -- eleven black powder sections, the first page of each only (robots.txt disallows query strings) |
| [Click-Click-Boom](https://click-click-boom.com/shop/firearms/) | `click-click-boom` | WooCommerce Store API -- a Minnesota shop's used guns, ~200 of its 512 firearms, by its own condition attribute; no `orderby` (robots.txt disallows it) |
| [Double Shotguns](https://doubleshotguns.com/shop/) | `double-shotguns` | WooCommerce Store API -- a Pennsylvania shop's new and used shotguns, rifles and handguns, ~120; serials taken out of the descriptions |
| [Griffin & Howe](https://griffinhowe.com/shop/category/gun-room/shotguns/) | `griffin-howe` | WooCommerce base class (its Store API answers 500) -- the gun room's shotguns, ~330, new or pre-owned by the card's categories; since 2026-11-30 its used revolvers too, ~39 |
| [Vintage Doubles](https://www.vintagedoubles.com/catalog/) | `vintage-doubles` | Its own catalog, one page per category -- British and European doubles, drillings and double rifles, ~255; thumbnails only (the rest is Zoomify tiles) |
| [Action Firearms Florida](https://actionfirearmsflorida.com/product-category/used-inventory/handguns/) | `action-firearms` | WooCommerce Store API -- a Fort Lauderdale shop's used handguns and long guns and its curio shelf, ~145; serials taken out of titles and descriptions |
| [Hyatt Guns](https://www.hyattpolice.com/used-firearms/) | `hyatt-guns` | X-Cart, plain HTML -- a Charlotte store's used section, ~357 handguns, rifles and shotguns, a ten-second crawl delay |
| [SafeSide Tactical](https://www.safesidetactical.com/usedguns) | `safeside-tactical` | Its own ColdFusion storefront -- a Roanoke store's used and consigned guns in stock, ~10; the price only on the product page, read every scan |
| [National Armory](https://naguns.com/product-category/mil-surp/military-arms/) | `national-armory` | WooCommerce Store API -- the Military Arms category (~310) and, from the same day, the Pre-Owned tree (~1,420 used pistols, revolvers, rifles, shotguns and tactical), ~1,730 in all, every one priced; refused in October before the shop had a surplus section. Its long titles list what comes with the gun ("... Leather Holster"), which the head-noun rule read as accessories; the scraper re-reads those on the title up to the first accessory word (see the December survey) |
| [Panzerfaust Armory](https://panzerfaustarmory.com/) | `panzerfaust-armory` | **Hostinger's website builder**, the tenth platform base class -- the whole catalog is one JSON request; Rifles and Pistols, ~89, Ammo left out |
| [Estate Guns & Ammo](https://estategunsandammo.com/collections/military-surplus-firearms/) | `estate-guns` | BigCommerce base class -- the Military Surplus Firearms page, 6 |
| [Zastava Arms USA](https://zastavaarmsusa.com/surplus/) | `zastava-arms-usa` | WooCommerce Store API -- the surplus shelf (category 150), 10: an M57 Tokarev, PAP M70s, and the magazines, pouches and ammunition beside them |
| [Axolotl Arms](https://axolotlarms.com/product-category/used/) | `axolotl-arms` | WooCommerce Store API -- Military Surplus and the two used groups, the second kept to what the shop files as a gun; 381 on the first dry run |

**Retired 2026-11-02: Target Sports USA and Vance Outdoors**, scrapers and
database rows both removed. Target Sports moved from AspDotNetStorefront to
Shopify in late October; its "Used Guns & Police Trade-In" section now
redirects to its handgun collection, none of its 486 collections is used or
trade-in, and one trade-in Glock is all its 5,800 products hold. It had
never imported a listing, the old section being sold out from the day it was
built. Vance put every page, robots.txt included, behind a Cloudflare
challenge on 2026-11-01, a bot control this application does not get around;
it had three or four used guns in stock at a time.

**Retired 2026-11-03: Sportsman's Outdoor Superstore**, scraper and database
rows removed. A day after Vance, which runs on the same ColdFusion storefront,
it put every page, robots.txt included, behind the same Cloudflare challenge
(403 from 2026-11-02, from the production VM and from a laptop alike). It was
one of the main police trade-in sources, 40 to 60 listings a scan, so it was
given a day in case the block lifted before being retired. The base class's
``sources`` and ``card_in_stock`` hooks, added for Vance, went with it.

### Planned

**This list is now also in the application.** `app/scrapers/planned.py` carries
the vendors still queued, and the Sites page shows them under **Coming
soon** with what each is waiting on. It is deliberately narrower than this
section: only vendors that are still going to be built, never one that was
measured and refused — Impact Guns, USA Gun Shop, Edelweiss Arms, The Mosin
Crate, Century Arms, Gideon Tactical, Birmingham Pistol Wholesale, KY Gun Co,
Bud's Gun Shop, Victory Arms — because listing a refusal as "coming
soon" quietly reverses it. `backend/tests/test_planned_sites.py` fails if a planned vendor
gains a scraper, so a shipped site cannot go on promising itself.

The platform column matters more than the site, because the reusable base
class is most of the work: ten are now shipped — WooCommerce (HTML and Store
API), BigCommerce, Shopify, Magento, PrestaShop, Wix Stores, Searchanise,
Algolia and Hostinger's website builder — and a site on any of them is a subclass of a few lines.

#### The six measured in September 2026 — four resolved, two blocked

Every row below was fetched before it was written down, so the platform column
here is a measurement rather than the URL-shape guess the next paragraph warns
about.

| Vendor | Outcome |
| --- | --- |
| [Madison Guns](https://madisonguns.com/) | **Shipped.** 164 used listings plus one antique shelf; see the table above |
| [DBG Firearms](https://www.dbgfirearms.com/) | **Shipped.** Their "Mokas Raifusak Surplus" section was the obvious one and was measured and passed over: 27 listings, of which 18 are magazines, slings, pouches and furniture sets and the other nine guns are all on the Used rack. The Firearms section adds only 11 new modern guns. So the Used rack alone is read — 128 listings, every one priced, 125 reading as a rifle or handgun |
| [Botach](https://botach.com/) | **Shipped**, through the search endpoint as the roadmap said it should be. A 717-firearm tactical retailer of which one shelf, "Trade-In / Used Guns", is surplus. 29 of its 51 records are unpublished (404 pages, eight of them trade-ins at a placeholder $1,000) and are skipped; 22 remain, 7 of them out of stock |
| [Gideon Tactical](https://gideontactical.com/) | **Refused: it is Officer Store.** Both domains serve the same BigCommerce store — 18 listings each, all 18 titles identical, all 18 product ids identical. Building it would have imported a second copy of a catalog already read, under a second site name. That matters beyond the duplication: the hot-deals rule requires a group of peers to span **at least two shops**, and one shop wearing two names would have manufactured exactly the cross-vendor agreement the rule exists to demand. Refusals are recorded here and never in `planned.py` |

**And the two still waiting, both re-measured on 2026-09-23 and unchanged:**

| Vendor | Slug | Platform | Waiting on |
| --- | --- | --- | --- |
| ~~[Clyde Armory](https://clydearmory.com/agency-trade-in/)~~ | `clyde-armory` | BigCommerce | **Shipped, 2026-09-24.** The server sends its Sectigo DV certificate without the intermediate (*Sectigo Public Server Authentication CA DV R36*), which browsers fetch for themselves from the certificate's AIA address and Python does not. "Waits on them" was the wrong conclusion: the same public intermediate is shipped with the scrapers and added to certifi's roots, so verification is complete rather than relaxed. 44 agency trade-ins, one page |
| [WIS Transfers](https://www.wistransfers.com/product-search-results?product_category_group_id=48256) | `wis-transfers` | PHP shop behind **AWS WAF** | **The shop works; its firewall refuses us.** Re-measured 2026-09-24: our MilsurpMonitor user agent gets `x-amzn-waf-action: challenge` (202, empty body) from `awselb` — on robots.txt as well — while a browser's user agent gets the "All Police Trade-Ins" page, 533 KB. The "202, empty" was never an empty shop; it is a bot-control rule. Passing it by claiming to be a browser would be evading a control the site chose, which this application does not do (see the user-agent note in the README). **Waits on WIS allowing the MilsurpMonitor agent**, the same kind of permission Joe Salter gave for `/image/` |

Two more joined the queue on 2026-09-26, from the police trade-in survey below:
**Sportsman's Outdoor Superstore** (`sportsmans-outdoor`) and **Target Sports
USA** (`target-sports-usa`), both shipped the same day. Three more joined on
2026-09-27 from the military-surplus survey below: **Allegheny Arsenal** and
**WW2 Collectibles** (both shipped the same day) and **Nickerson Military**
(shipped the next). WIS Transfers was the only vendor left on the coming-soon list until Liberty Tree Collectors joined it on 2026-10-06 (see the October survey below).

The platform column below was originally **inferred from the URL shape** — a
`/product-category/` or `/product-tag/` path means WooCommerce, `/collections/`
means Shopify, and a trailing `-cNNNNNNNNN` means Shift4Shop/3dcart. That
inference was wrong often enough to matter; see **Platforms, verified** below,
which measured it instead and is what to trust.

### What to take from a site that also sells parts

Several of these dealers carry a large accessories and components inventory
alongside the firearms. **The only non-firearm category worth ingesting is
"parts kits".** Individual components — stocks, magazines, springs, barrels,
bayonets, slings, cleaning kits, ammunition — are explicitly out of scope: they
turn over constantly, they swamp the listing count, and nobody is watching this
application for a price drop on a recoil spring.

A parts kit is a different thing: it is a whole disassembled firearm minus the
receiver, it is priced and tracked like a firearm, and it is exactly what
someone following surplus stock wants alerting on. Royal Tiger's "Parts Kit"
section is the reference case, and `classify.enrich()` already has somewhere to
put the distinction.

Scrapers for parts-carrying sites should therefore ingest the firearm
categories plus any parts-kit category, and skip the rest of the parts tree
rather than importing it and filtering later.

### The source-list audit — **Shipped**

Legacy Collectibles was being read at 13% and nobody noticed for weeks, so the
same question was put to every other vendor: **does this shop's own navigation
call something a catalog that we are not reading?** Every site's category list
was fetched and every candidate section was counted before anything was
changed.

Five shops were under-read, and the misses were not marginal:

| Vendor | Was | Now | What was missing |
| --- | --- | --- | --- |
| **Collectors Firearms** | 218 | **691** | US Model 1861 and 1842 muskets, a B.S.A. Snider, a Spandau 1871/84, a Vetterli-Carcano, a Type 14 Nambu, an Astra 600/43, Mauser S/42 Lugers, a C96 flatside, a byf 44 P.38 |
| **Ancestry Guns** | 12 | **36** | A Gustave Young-engraved Colt M1849, a Civil War surgeon's M1860 Army, a Confederate 3rd Model Dragoon, a Sharps U.S. Navy M1855, an 1866 Winchester musket, a Brown Bess |
| **CO Gun Sales** | 171 | **218** | Snider-Enfield Mk II\*\*, Schmidt-Rubin 1889, a Swiss Modell 1842/59, two W+F Bern cadet rifles, a Whitney breech-loading carbine |
| **J&G Sales** | — | **+12** | A Swiss K11, a Carcano M.91 cavalry carbine, a Yugo M57 Tokarev, an Arisaka Type 38 trainer, three Springfield 1903s, a Krag, an Izhevsk 91/30 |
| **Checkpoint Charlie's** | 163 | **349** | A Winchester Hotchkiss 1879 carbine, a Quality Hardware M1 Carbine, a Krieghoff Luftwaffe flare pistol, Allen & Wheelock and Remington derringers |

Axis Arms gained their Curio & Relic section, which held one listing the other
two did not.

Checkpoint Charlie's is the one that needed a second look at *why*: they were
read through `/product-tag/cr/`, and C&R eligibility is a legal fact about a
gun's age rather than a claim the shop makes about every old gun it stocks. 186
of the 264 listings in their military and antique leaves carry no such tag.
**A tag is a filter, not a catalog.**

**Five shops were checked and needed nothing**, which is worth recording so the
work is not repeated: IMA-USA (the five collections read cover 272 products and
every other antique-firearm collection adds nine), Centerfire Systems (their
other firearm collections are AK, AR, 1911 and shotgun), Classic Firearms
(`/firearms/` has one C&R and two military-surplus leaves and this reads all
three), SARCO and Apex Gun Parts.

**The lesson, three times over.** Each miss came from taking one thing a shop
said about itself and stopping there. On Collectors Firearms a parent category is
a page of **sub-category tiles with no products on it at all** — the MCT
Defense trap recorded elsewhere in this document — so "Antique Handguns" looked
like a section and was a menu; the two leaves under it are 74 listings. On
Ancestry Guns the three sections have **no product in common**, so "Curio &
Relic" being the C&R section did not make it the catalog. And Checkpoint Charlie's were read through a *tag*, which is a filter over a
catalog and not the catalog. *Open every parent before judging it, check
whether sections overlap before assuming one contains another, and do not
mistake a filter for a catalog.*

**What it costs.** Collectors Firearms ask for a 10-second crawl delay and get
**30** — their limiter refuses 10, and refused 20 as well once this scraper grew
from two sections to nine — so their 473 new listings are something over three
hours of first-scan wall clock, paid once. The others are minutes —
Checkpoint Charlie's especially, whose detail arrives through the Store API,
so a section there costs its category pages and one request per page of cards.

**A browser would not help here, and it is the obvious next idea.** This is
rate limiting rather than bot detection: they answer plain requests perfectly
well, they just will not answer that many. Headless Chrome makes *more*
requests per page — stylesheets, scripts, fonts, images — so it would reach the
limit sooner and pay Chrome's overhead to do it. What would genuinely reduce
the count is their sitemap, which robots.txt declares and which would replace
the ~70 category-page fetches; that is worth doing and is not done.

**Collectors Firearms moved to a fortnightly scan** because of it. Their
default was daily, which was defensible for two sections and is not for nine:
even a later pass, where every product page has already been read, is ~70
catalog pages at twenty seconds each. Antique and collector stock does not turn
over in a day. That needed a new cadence on the site list, which stopped at
weekly — it is spelled **"Every 2 weeks"** and not "biweekly", because that
word means both "every two weeks" and "twice a week".

#### "Unchanged" is not "already read" — **Fixed**

The category sitemap saves a section whose `lastmod` predates our last
successful scan. On 9 Sep that skipped **U.S. Military Antique Long Guns**, and
it was right about the fact and wrong about what to do with it: the section was
unchanged, and it was also 132 listings this scraper had never opened, because
it was one of the seven sections added *after* the last successful scan.

The trap closes permanently. A section nobody reads never changes either, so it
would have been skipped again on every run from then on — and five more of the
new sections (Military Handguns, U.S. Martial Antique Handguns, Foreign
Military Antique Handguns, Lugers, Mausers) were still ahead of that run and
would have gone the same way. A twelve-hour scan would have finished having
read three sections of nine, reported success, and de-listed nothing, so
nothing would have looked wrong.

The fix is to ask both questions instead of one. `ScrapeContext` now carries
`stored_categories` — the sections this site already holds listings under, read
once at the start of a run before it writes anything — and
`ctx.holds_category(name)` answers it. A section is skipped only when the shop
says unchanged **and** we have read it before; otherwise it is read, with a log
line saying why. The saving is not discarded, only made to wait until it is
true.

**Still open, and smaller:** a section counts as read the moment one listing
from it is stored, so a section interrupted part way through counts as fully
read. Closing that needs per-section read state, which is a schema change; the
practical mitigation today is that an interrupted run never updates
`last_success_at`, so the next run compares against the same "since" and walks
whatever it walked before.


### Legacy Collectibles: read the catalog, not three corners of it — **Shipped**

Found by asking why 142 of their listings de-listed in a single day. A sample
of 24 found only **5 genuinely sold**; the other 19 were still on sale, under
sections this scraper did not read. Chasing that turned up the real problem:

| Section | Listings | Read before |
| --- | --- | --- |
| `/hand-guns` | **696** | no |
| `/rifles` | **281** | no |
| `/us-military` | 105 | no |
| `/walther-ppk` | 52 | no |
| `/new-firearms` | 78 | yes |
| `/antique-long-guns` | 38 | yes |
| `/antique-handguns` | 22 | yes |

**We were reading 127 of 977 — thirteen percent.** And the 87% skipped was not
modern stock but a Commercial Mauser C96, a Swiss Bern 1906/29 Luger, a
Kriegsmarine Mauser 1934 rig, a 1902 American Eagle Luger, Walther PP and P.38
rigs, an Izhevsk M91/30, a Robbins & Lawrence Mississippi Rifle. The "Modern
Handguns"/"Modern Long Guns" sections this scraper declines — and was right to
decline — are different and far narrower sections than these two.

The new source list is `/hand-guns`, `/rifles`, the two antique sections,
`/us-military` and `/walther-ppk`. **A live walk returns 1,001 unique listings,
no warnings, and a price on every one**: 530 rifles, 460 handguns, 11 that the
classifier would not type from a title. The four narrow sections are there only
for what the first two lack — 4 antique handguns, 6 antique long guns, 11 US
military rifles, 4 Walther PPKs.

**Two sections are deliberately absent.**

- `/discounted-items` is 57 listings unreachable elsewhere and 55 of them are
  gear: Luger holsters, a K98 bayonet, a Hospital Corps pouch, binoculars, a
  Luftwaffe overcoat, a book. The standing rule refuses all of it.
- `/new-firearms` is gone, and its removal is the fix for the de-listing. A
  rolling new-arrivals feed de-lists everything that ages off it, which is
  indistinguishable from a withdrawal. With the catalog itself read, its only
  unique listing was one already sold.

**One classifier change fell out of it**, measured against all 3,067 stored
listings before being accepted: `_CATEGORY_IS_ONLY_A_TYPE` knew `long guns`
with its space and `handguns` without one, so "Hand Guns" did not count as a
bare type at all and six of their guns read as accessories on a word in the
title — a Radom VIS 35 "Red Grips", a PPK rig "W/ SS Mags", an M1911A1
"Documented In Clawson Book". Bringing the spelling into line moves nothing
else anywhere.

**What it costs.** The first scan fetches about 880 new product pages at five
seconds apiece — a little over an hour, paid once. After that only new arrivals
need one.

### Four BigCommerce shops keyed by URL path — **Shipped**

Found while building Madison Guns, whose Stencil theme puts nothing on the
`article.card` and hangs the product id off the quickview button one element
down: `<button class="quickview" data-product-id="5948">`. Four shops already
shipped were in the same position — Arms of America, Bowman Arms, Recoil Gun
Works and Arms Unlimited — and had been stored under URL-path keys, which lose
a listing's price history the day a shop renames the product.

**It was planned as a migration that re-read each catalog, and it shipped as
something smaller.** A migration that fetches from vendors runs inside the
package install, offline or not. Instead a card read by id also names the path
key it replaces (`ScrapedItem.replaces_keys`), and the scan adopts the stored
row and renames it. `key_from_inner_id` is now on for every BigCommerce shop, so
each of the four converted on its next ordinary scan — dev and production alike
— with no migration and no extra requests; a product page already read under
the old key is not read again.

Measured on the dev database: Bowman Arms 17 of 17 renamed, Arms of America 45
of 47, Recoil Gun Works 227 of 234, Arms Unlimited 18 of 18 still listed —
nothing new imported, nothing de-listed that was still for sale. The nine that
stayed on path keys are cards carrying no id or two different ones (bundles,
training pistols), which fall back to the path by design and keep the same key
every scan.

### Sold listings on BigCommerce — **Shipped**

Reported: a $1,095 Winchester titled "SOLD - Excellent Winchester Model 9410
Parker Compact" sitting in the Available section. The cause was wider than one
listing — **`bigcommerce.py` never set `is_sold` at all**, alone among the five
platform base classes, so all three shops on it read as fully in stock forever.
A sold listing's card in the grid looks exactly like an in-stock one; only the
product page says.

`bigcommerce.sold_out()` now reads two signals, because the shops split evenly
on which they publish:

| Signal | Legacy Collectibles | Bowman Arms | Arms of America |
| --- | --- | --- | --- |
| schema.org `availability` | 15 of 15 | 4 of 4 | **0 of 6** |
| Stencil `.alertBox--error` | yes (reads "SOLD") | — | yes |

The schema.org reader moved out of `magento.py` into `base.py` on the way —
`product_json_ld()`, `offer_of()`, `is_sold_out()`. It was never Magento's
idea; three of the four platforms here publish it.

**Measured over 52 product pages with both signals in place: 14 listings move
from available to sold and none the other way.** Six of seventeen Bowman kits,
five Arms of America kits, and three of thirteen Legacy listings — one of them
a $5,175 Atlas Gunworks the shop had renamed "SOLD - ..." *since it was last
read*, so nothing in the stored record gave any sign.

**The banner check is scoped to that element and must stay that way.** "Out of
stock" also appears in the theme's JSON configuration, in the option list of a
product whose *variants* differ in stock, and on every related-product card in
the page footer — an in-stock PPSh-41 kit at $599.99 carries the phrase five
times over.

**The catalog grid says so too, and it says so on every scan.** That was left
open when the product-page reading shipped, and is now done: `sold_from_card()`
reads the same signal off the card in the grid — `a.card-figcaption-button`,
which reads "Add to Cart" on an in-stock product and is swapped for "Out of
stock" or "SOLD" on a sold one, plus Legacy's badge over the photograph. It
costs no request at all, and it matters because a product page is fetched
**once**: without it a listing that sells after that fetch stays available for
as long as it stays in the catalog.

Measured across the three shops' whole catalogs from the grid alone: 27 of Arms
of America's 47 and 7 of Bowman's 17 read as sold, 12 of them stored as
available, and **not one moved the other way**. One of the twelve can be caught
no other way at all — Bowman's Colt 653 answers 403 to every request, retries
included, so its product page is never read.

**Scoped to those elements, never the card's whole text.** A card carries its
own title, and Legacy Collectibles rename a sold listing "SOLD - ..." — so
reading the text would make a title sufficient evidence on any shop that had
merely used the word, which is how Apex Gun Parts describe most of their kits
("Sold as a Set").

What remains open is only this: a listing that sells **between** scans of its
site is shown as available until the next one. That is true of every vendor
here and is a property of the scan interval, not of this fix.

### Legacy Collectibles' spec table — **Shipped**

Found by auditing every stored description after the Apex stylesheet bug. **All
258 Legacy Collectibles listings had no description at all**, and that was not a
scraper fault in the ordinary sense: they publish no prose. What they publish
instead is a specification table, and it is worth more than prose would be:

    Year: 1911-15   Maker: Mauser   Type: C96
    Caliber: 7.63mm Mauser   Bore: 9/10   Condition: ~94-95%

It is BigCommerce's stock **custom fields** feature — `table.productView-custom-fields`
— not one shop's theme, so reading it lives in `bigcommerce.py` and any shop on
the platform can claim it with a few lines. A subclass says which of its own
field names mean something here (`custom_field_map`), and only the four columns
a vendor can state are accepted: caliber, country, manufacturer, condition. A
shop that says nothing gets nothing guessed at.

**The fields are named rather than poured in as text, and that was measured.**
The first attempt fed the table to the classifier as a description: six of eight
listings gained a caliber and one **regressed** — a Magnum Research Desert Eagle
reported its manufacturer as "Luger", out of "Caliber: 9mm Luger". A stated
value outranks a derived one everywhere else in this application; naming the
field is what makes it stated.

**Measured on forty of their listings, against what was stored:**

| | |
| --- | --- |
| Gained a caliber | 17 |
| Gained a manufacturer | 13 |
| Gained a bore grade | 40 |
| Caliber corrected | 13 |
| Manufacturer corrected | 13 |
| Reclassified as a different kind | **0** |
| Lost a value it had | **0** |

The corrections are the interesting half. A Sig P320 and a Krieghoff Luger had
their manufacturer read as "Luger"; a Beretta Mod 96 was a Smith & Wesson
because it is chambered in .40 S&W; a Spanish Model 1893 was filed as 8mm Mauser
when it is 7x57; a Springfield M1A was .308 when its own title says 6.5
Creedmoor. Every one of those was the classifier doing its best with a title,
and every one is now the vendor simply saying so.

**The cost is spellings, and it is a real one.** They write "S&W", "6.5
Creedmore", "5.56x45" and "9mm Luger" where this catalog has settled on other
forms, so their listings propose those to the armory as calibers and makers to
approve or merge. That is what the armory's merge screens are for, and there is
no way to accept a vendor's stated value without accepting their spelling of it.

**The description is for the reader, not the classifier.** `description_from()`
restates the table as prose, and measured on the same forty it changes no
classification, matches no additional armory model, and gains one country. What
it carries that nothing else does is **Year** and **Type** — 1911-15, C96 —
which have no column and would otherwise never reach a detail page.

One thing left open: `condition` now holds two vocabularies. It is shown as
"Bore condition" and is not filtered on, so their "9/10" and "Like New" sit
happily beside the seven grades `BORE_GRADES` derives — but that has to be
settled before anything filters on it.

### Atlantic Firearms — **Shipped**, and the fifth platform

The most-visited site on this list — roughly 837,000 visits a month when that
was last measured — and the shop the PrestaShop base class was written for.

**Three sections of nine, and measuring all six candidates before writing
anything is what kept the other four out:**

| Section | Rows | Verdict |
| --- | --- | --- |
| `/parts-kits` | 77 | **Taken.** 38 read as kits — Yugo, AK, VZ58, Galil, RPD. The other 39 are bare barrels, AR uppers and "IGLIM packages" of trigger guards and sights |
| `/c-r-eligible` | 38 | **Taken.** FN 1910s, a Radom P-64, a Bernardelli 60, Yugo M48A and M24/47 |
| `/knives-blades` | 13 | **Taken.** 8 AKM bayonets, and that bucket is small enough to want them |
| `/military-surplus` | 180 | **Refused.** 98 read as neither gun nor kit: gas masks, rucksacks, ammo pouches, thread protectors, magazine grips |
| `/surplus-guns-gear` | 165 | **Refused.** The name is honest — guns *and gear* — and it overlaps the above |
| `/soviet-russian-surplus` | 20 | **Refused.** GP-5 gas masks, AKM wood grips, recoil spring assemblies |
| `/other-cool-firearms` | 180 | **Refused.** "Classic Military Arms" is modern Bula Defense M14 builds. The Arms Unlimited call, for the fifth time |

The four refused sections are 318 unique listings between them, 123 of which
are gear. Refusing them is the standing rule working rather than timidity.

**A live run over the three taken returns 128 listings and no warnings**: 55
kits, 47 rifles, 13 handguns, 13 neither. Fifty-five rather than the 38 a
title-only count suggested — the product pages say "kit" where several titles
do not, which is the corroboration rule earning its keep again.

**The caveat is the price, and it is a real one.** **71 of the 128** show no
price at all — PrestaShop hides it on an out-of-stock product. They are worth storing and start reporting a price
when the shop restocks, but a price watcher gets less from this vendor than the
listing count suggests. That is a smaller version of what dropped Century Arms,
where the prices were hidden by policy rather than by stock, and it is written
down so nobody re-measures it hopefully.

**Two things the build turned up**, both now in the base class:

- **Their theme wraps every card twice.** Each `article.product-miniature` sits
  inside a `div.js-product`, so a plain comma-selector matched 24 cards for 12
  products. `_cards()` keeps the innermost match — the inner element is the
  card, the outer is the grid cell holding it — which fixes it for any
  PrestaShop theme rather than only this one.
- **The cover is not the gallery.** `.product-cover img` is one photograph and
  `.product-images img` is the strip of seventeen that contains it. The walk
  stops at the first selector that yields anything, so the gallery selector has
  to come first or every listing stores a single picture and calls it complete.

Their robots.txt is PrestaShop's generated one: it disallows the facet and sort
parameters — `?order=`, `?tag=`, `?search_query=`, `?limit=` — and says nothing
about `?page=`, so pagination is permitted where filtering is not.

### DuPage Trading — **Shipped**

Requested, and it was as cheap as the measurement suggested: a subclass of a
slug, a name, two URLs and one selector override.

| Section | Listings | Priced |
| --- | --- | --- |
| `/bayonets/` | **20** | 20 |
| `/firearms/` | **3** | 3 |

A live run returns 23 listings, no warnings, and a price on every one.
**Nineteen of the twenty bayonets read as bayonets** — M1905s with M3
scabbards, AFH- and ENS-marked M1s, an M5A1 with its M8A1 scabbard — and the
one that does not is a USMC K-Bar, which is a fighting knife and is right to
sit outside the bucket.

Their two bare M8A1 scabbards are worth a note, because on the title alone the
classifier calls them neither: a scabbard is only a bayonet if the listing says
so, which is the rule `classify._is_a_bayonet` was written around. Their
*descriptions* say so, so the detail fetch settles it — which is the corroboration
rule doing exactly what it is for rather than an exception to it.

**Twenty bayonets nearly doubles that bucket**, which held 24 across the whole
catalog before them.

The three firearms are WWII rifles and all read as such: a Springfield Armory
M1 Garand, a Winchester M1 Garand, and an M14 rebuilt on a Criterion barrel.

**Their grid renders each product twice**, and the count nearly went into this
document wrong because of it: the base class's `li.product article` alternative
matches a second `article` inside every product, so 20 listings arrive as 40
and 3 as 6. The `seen` set collapses them by key, so nothing would have been
stored twice — but the scan log would report double what the shop sells, and a
count that is wrong in the logs is one somebody later trusts. `card_selector`
is narrowed to `article.card`.

**Most of the shop is left alone**, on the standing rule: `/parts/` is broken
down to the barrel, receiver, stock and trigger groups of an M1 Garand and an
M14, `/rifle-stocks/` is USGI and reproduction stocks and handguards, and
`/militaria/` is gear. There is no parts-*kit* section, so this is one of the
shops where "parts, not parts kits" is the whole of the decision and costs
nothing. `/firearms/us-military-firearms/` is the same three guns one level
down, so only the parent is a source.

Their robots.txt is the stock BigCommerce template — cart, checkout, account
and their faceted-search parameters. Nothing in the way.

### Parts kits as a coverage push — **Shipped**

That rule had been in this document since the beginning and **no scraper had
ever followed it.** Audited across the fourteen vendors read at the time: not
one named a parts-kit section in its `sources`. The 25 parts kits then in the
catalog were entirely incidental — 22 from Royal Tiger, whose scraper walks the
whole site rather than a list of categories, and 3 from `classify` recognizing
the word "kit" in a title that happened to arrive through a firearms section.

Both jobs below are now done for the vendors worth doing them for: two existing
shops gained a parts-kit section, and five new shops were added for their kits
(What A Country the last, in September 2026). The long tail of candidates is
resolved -- each shipped, dropped or blocked, as the table below records -- and
the browse-filter question at the end is settled: kits filter by the model they
build.

**1. Add the section to the vendors already read — done for two of the four,
and the other two were measured and refused.** Every section below was fetched
and run through `classify` before anything was added, which is the whole point
of the caution that follows:

| Vendor | Parts-kit section | Measured | Verdict |
| --- | --- | --- | --- |
| Centerfire Systems | `/collections/parts-kits-surplus-parts-kits` | 417 listings over two pages; 413 read as a kit, the other four being conversion and armorer's repair kits — FAL, AK, UZI, PPS43, MG42, Tavor | **Added, and scanned:** 417 new listings |
| CO Gun Sales | `/product-category/parts-accessories/parts-kits/` | 27 listings, of which a $9.99 cleaning kit, a $24.95 service kit and a gas block are not kits | **Added**, with the classifier taught to refuse those |
| SARCO | `Parts & Kits` (465) | Solenoids, feed trays, sears, extractors, springs, screws, rail covers | **Refused.** This is precisely the recoil-spring problem, at 465 items against a 2,446-listing catalog |
| SARCO | `Kits / Sets` (22) | Mixed: genuine 1911 builders kits beside spring sets and magazine pairs | Marginal; left out with the above |
| J&G Sales | category id **3773** | The section is real, five products deep, and returns none through the Store API today — as does their Military Mausers section, whose 56 are out of stock | **Added.** Costs one request; picks them up when they restock |

**Two things this cost, both worth writing down.** J&G answered 500 to
everything for a few minutes and the conclusion drawn was that their site was
down; it was a wobble behind their Cloudflare cache and the site was up in a
browser throughout. And their category list pages: reading the first 100 of 224
categories and concluding there was no parts-kit section was the same mistake in
a different shape. A negative from one request is not a negative.

Note the CO Gun Sales URL. The obvious `/product-category/parts-kits/` answers
200 with a page of sub-category *tiles* — "FAL Parts (23)", "Luger Parts (1)" —
and a dozen products among them; the full path under `parts-accessories` is the
real section. That is the MCT Defense trap in a shop that otherwise works, and
the same trap that later hid five sections at Collectors Firearms.

**The caution, and it is the whole difficulty — now enforced in code.** "Parts
kits" as a *vendor category name* is not the same thing as a parts kit. SARCO's
"Parts & Kits" is 465 items and most are single components; the ampersand is
doing the work.

`classify._is_a_parts_kit` no longer believes a section heading on its own: it
proposes, and the listing has to corroborate by saying "kit" somewhere of its
own. That is what separates a Royal Tiger ZB37 parts kit — which says so only in
its description — from the **M3 Tripod Mount** and the **Zeiss periscope** filed
beside it, both of which were parts kits until this existed. A cleaning,
service, repair, maintenance or conversion kit is disqualified by name.

**2. Thirteen candidate sites, measured — and four of them are now shipped.**
Every URL below was fetched. The platform column is from response headers and
markup, not from the URL shape:

| Site | Entry URL | Platform | What the fetch showed |
| --- | --- | --- | --- |
| Apex Gun Parts | `/parts-kits.html` | Magento | **Shipped** (`apex-gun-parts`). A live run over five of their six pages: 98 listings, no warnings, 93 reading as kits and **a price on every one**. The five that miss are titled "Parts Set" or "Parts Selection" rather than "kit", which is the corroboration rule doing its job — Beretta M38/49 SMG, BGS FAL, Brazilian 1908 Mauser, Hotchkiss M1909 LMG, STEN Mk 3, C93, CETME C and L. Their "Rifles" and "Handguns" menus are *parts* sections, so there is nothing else here to take |
| Arms of America | `/all-products/parts-kits/` | BigCommerce | **Shipped** (`arms-of-america`). 47 listings on a full run, and every one lands where it should: 43 kits and the 4 Swiss C&R rifles, nothing miscategorized. PPSh-41 with drum, IWI UZI, Yugo M72B1 RPK, Polish Radom DPM and RPD, Sig STG 57, VZ61, G3/HK91. 25 of the 47 carry no price, which is BigCommerce hiding it on an out-of-stock product. Their modern AK builds are left alone |
| Bowman Arms | `/parts-kits/` | BigCommerce | **Shipped** (`bowman-arms`). 17 listings, all 17 reading as kits and all 17 priced — the only shop on this list where both are true. One product page (their Colt 653) answers 403 to every retry, so the run is PARTIAL with the catalog entry kept — Polish PM63 RAK, WZ.43/52, Yugoslav M56, Israeli FAL, Colt 653, G36 Schnittmodell, 1928 Thompson. No firearms section to leave out |
| Atlantic Firearms | `/parts-kits` | PrestaShop | **Shipped** (`atlantic-firearms`), with two other sections. 77 listings, 38 reading as kits; see its own section above for why the other four candidate sections were refused |
| Every Gun Part | `/parts-kits/` | BigCommerce | **Refused.** 177 listings and only nine name anything milsurp — and those nine are modern production (Springfield Armory 1911A1, ArmaLite AR10, Walther PPK). The rest is Del-Ton, Charter Arms, Röhm, Rock Island, Taurus, Ruger, Glock, SCCY, Bryco Jennings. A parts-kit section is not automatically a *surplus* parts-kit section |
| Centerfire Systems | `/collections/parts-kits-surplus-parts-kits` | Shopify | **Already a shipped vendor** — this is job 1 above, not a new site |

**The long tail, re-measured, and it is mostly gone.** Every remaining candidate
was fetched again rather than trusted from the notes above, which was the right
call — half of them have changed since:

| Site | Then | Now | Verdict |
| --- | --- | --- | --- |
| Max Arms | WooCommerce, 16 cards, no prices | `maxarms.com` is now the personal site of an AI product manager | **Dropped.** The shop is gone |
| Robert RTG | 200, 33 prices | **Connection reset** at TCP level, on the root as well as the section | **Blocked** |
| Proteus Armaments | 200, 18 prices | **403** from Cloudflare | **Blocked** |
| APP Arms Co | 403 from nginx | 403 from nginx, unchanged | **Blocked** |
| Numrich | client-side | 200, 170KB, 2 prices, no cards — Miva (`mm5-GPC-basket-id`) | **Dropped.** Individual parts only, no complete kits — the recoil-spring case the standing rule keeps out |
| What A Country | bespoke ASP.NET | 200, 64 prices, product links like `/colt-m16a1-parts-kit.aspx` — a Colt M16A1 kit, an M1 Carbine kit, a Hungarian AK63D underfolder | **Shipped** (`what-a-country`). 30 kits, every one priced and described; half on sale, and the sale price is the one recorded |
| MCT Defense | one product page | Dealers and importers only — they do not sell to the public | **Dropped.** Wholesale only; see its own entry under Data quality |

So of the thirteen: **five shipped**, **one refused on measurement**, **three
dropped** (one domain gone, one wholesale only, one parts only), **three
blocked**, and one that was already a vendor. Nothing on this list is waiting
to be built.

**Two figures in the tables above were wrong before they were measured
properly, both in the same direction.** Apex was recorded as "837 product blocks
in one 722KB page" from a loose grep of the markup; their own toolbar says
"Items 1 - 20 of 102", which is six pages of twenty. Arms of America was
recorded at 86 cards and 82 prices; the section is one page of exactly 43
`article.card` elements with 43 distinct product links, and 25 of the 43 carry
no price at all. A grep over markup counts markup, not products; the only honest
count comes from running the scraper.

**Settled: a kit is filterable by the model it builds — Shipped.** Choosing
"Parts kits" and then a model in the Browse rail answers "show me the MG42
kits". A kit is linked to the armory model its title names, which is the gun
it *builds* (`armory.fill_in(is_parts_kit=True)`); it takes the link and
nothing else, because the model's caliber, maker and form describe the complete
gun. Bayonets are still never linked — they name a model they merely fit — and
the armory's re-link on approval now follows the same rule, where it used to
link anything that mentioned a model and give it that model's caliber.

When it shipped, 139 of 714 kits linked (97 AK-47s). The rest name models the
armory does not have yet, so **discovery now reads kit titles too**: 97
candidates arrive pending for approval, led by the MG42 with 107 kits, the
Polish wz. 1958–1965 AKs, the AKM, the HK21 and the AA52.

### Police surplus — **Four shipped, two refused** of ten measured

Departments trade in their duty weapons in lots, and a dealer sells them as a
named section: Glock 22s and 17s, M&P 40s, 870s, and increasingly AR-15
patrol rifles. It is not milsurp and it is squarely the same *question* —
somebody's service weapon, sold on, in quantity, at a price worth watching.

**The boundary, and it has already caught this list out once.** Arms Unlimited
was written, run and backed out because their `/surplus/` section is police
trade-in *gear* — Tasers, holsters, a water bottle — and their `/rifles/` is
modern Colt M4s. That judgment about the gear stands. What was never checked
is whether they also list trade-in *pistols*, because the section was condemned
whole; the scraper was a two-line BigCommerce subclass and restoring it is
cheap if the handguns are there.

**What has to change in the classifier, and it may be nothing.** A police
trade-in Glock reads as a handgun already. The problem is the opposite of the
surplus rules' usual one: much of the vocabulary exists to *reject* modern
stock, because "not a surplus dealer" has been the right call four times now
(Arms Unlimited, Legacy's Modern sections, Centerfire's AR-15 collections,
Atlantic's "Classic Military Arms"). Police surplus is modern by definition, so
the distinction can no longer be "is it old" and has to become "is it
*surplus*" — a fact about the vendor's section, not about the gun. Read the
sections that say so and leave the rest, exactly as with parts kits.

#### The ten sites, as they answer today

| Site | Section | Platform | What the fetch showed |
| --- | --- | --- | --- |
| **Recoil Gun Works** | `/police-trade-in/firearms/pd-trade-rifles/` | **BigCommerce** | 200, **12 cards, 54 prices**. Stock Stencil — `article.card`, `SF-CSRF-TOKEN`, `fornax_anonymousId`. A four-line subclass, and the readiest of the ten |
| **Officer Store** | `/firearms/used-firearms` | **BigCommerce** | 200, **9 cards, 31 prices**. Same shape, same cost |
| **Impact Guns** | `/police-trade-in-guns/` | BigCommerce + **Searchanise** | **Refused** — measured and empty. See below |
| **USA Gun Shop** | `/used-guns/` | WordPress | **Refused — not a dealer.** It is an affiliate price-comparison site: 89 of its product links go to `classic.avantlink.com`, with Bass Pro affiliate links beside them, and the cards say "Compare price" and "sold by". Its listings are other shops' stock and its prices are other shops' prices, so following it would duplicate catalog that belongs to the dealers themselves. Its robots.txt also asks crawlers off the pricing API in as many words — *"every bot fetch counts as an AvantLink click with no real buyer"* — which is a request worth honoring whatever else were true. The platform note was wrong too: `wp-content` throughout, but no WooCommerce Store API (404) |
| ~~**GunPrime**~~ | `/tags/police-trade-in` | **Spree on Rails** (Passenger) | **Shipped.** "No standard cards" was wrong — it is Spree's own markup, `data-hook='products_list_item'` with `id='product_N'` and the price in a `content` attribute. Read from the tags rather than the categories; see the section below |
| **AIM Surplus** | `/categories/firearm/police-trade-ins` | **Laravel + Vue 3** | **It has an endpoint, and the browser reading would have been wrong a fourth time.** The page is 39KB with zero prices, and `/js/store.js` (507KB) names the routes: `/data/search`, `/data/search/suggestions`, `/data/products/`, `/items/`. `/data/search` answers with JSON — a 500 for a guessed parameter shape, which is an endpoint refusing a bad query rather than a route that is not there. Its robots.txt is `Disallow:` with nothing after it: everything is permitted. **The next one to build**, once the query shape is worked out |
| ~~**Southern Tactical**~~ | `/firearms/police-trade-in-firearms` | nginx, not identified | 200, 36KB, 3 prices. **Dropped: not viable.** Three prices in 36 KB, no endpoint found, and no evidence the catalog is worth the build |
| **GovDeals** | `/en/firearms-live-ammunition` | Akamai bot management | 200 but `_abck`/`bm_sz` cookies and no prices. A government *auction* site, not a shop — the price model is bids, which this application has no idea about. Bottom of the list, and arguably out of scope |
| ~~**Clyde Armory**~~ | `/agency-trade-in/` | BigCommerce | **Shipped.** The handshake failure was a missing intermediate certificate, not a transient; see the queue above |
| **Palmetto State Armory** | `/guns/used-guns-surplus-firearms-trade-ins.html` | Magento, Cloudflare | **403** to a plain request. Blocked, like APP Arms Co |

**Suggested order**, cheapest first: ~~Recoil Gun Works and Officer Store~~
(both shipped); ~~then Impact Guns~~ (refused — its police section is empty and
its "Used Guns" is 8% surplus); ~~then re-open Arms Unlimited's handguns~~ (restored). USA Gun Shop,
GunPrime is its own build. AIM Surplus needs an
endpoint found. GovDeals is an auction and Palmetto is blocked.

**And take their milsurp while there.** Several of these are general dealers
with surplus and parts-kit sections of their own — Impact Guns' catalog is
12,340 items and Palmetto's is larger still — so each build should read the
site's own navigation for C&R, military-surplus and parts-kit sections at the
same time, on the same rules that govern every other vendor here. That is one
visit rather than two, and the section-by-section measurement is the same work
either way.

**Decided, and it is their own Type.** "Police surplus" now sits in the browse
filter between Parts kits and Other. The column is `items.is_police_surplus`
(migration 0016) and it sits **alongside** `is_rifle`/`is_pistol` rather than
replacing them: a PD Trade Glock is a handgun and everything except the browse
filter should keep getting that answer, so `KINDS` in `services/search.py`
subtracts police surplus from Rifles and Handguns in the one place that cares.
Making the column lie would have been cheaper and wrong.

A listing earns the flag from **the vendor's section and nothing else** — a PD
Trade Glock 22 is mechanically the same object as any other Glock 22 and no
title distinguishes it — with one condition measurement forced: it must also be
a firearm. Those sections are not pure. Officer Store shelve used Glock
magazines among the pistols, and Recoil file Federal HST and Speer Gold Dot on
the parent page above theirs.

#### The second survey, September 2026 — **two shipped, eight not**

A web search for police trade-in dealers not already read, then a fetch of each
one before anything was written down, as before. Every fetch used our honest
MilsurpMonitor user agent, and robots.txt was read for each. Multi-page walks
waited 1.5 seconds between pages.

| Site | Section | Platform | What the fetch showed | Outcome |
| --- | --- | --- | --- | --- |
| [Sportsman's Outdoor Superstore](https://www.sportsmansoutdoorsuperstore.com/category.cfm/sportsman/used-firearms) | `/category.cfm/sportsman/police-trade-in-glocks` and `/used-firearms`, paged by `/currentpage/N` | ColdFusion, custom | **Mostly an archive, it turned out.** The survey walk stopped at 40 pages and read 631 and 695 listings. Walked to the end, the two sections hold **1,895 products over 116 pages, and about 20 are in stock.** The rest are "No Longer Available" pages kept up with their last price and no date. Each card has schema.org `Product` microdata, and its "In Stock" label agreed with the product page's structured data 12 times out of 12. Glocks, 870 Police Magnums, Mossberg 590s, Sig P227s, and a Bulgarian Makarov in the used section. robots.txt disallows the `/make/`, `/model/`, `/under/` and `/order_by/` filters, not the categories or `/currentpage/` | **Shipped 2026-09-26: 18 listings on the first dry run; retired 2026-11-03** (behind a Cloudflare challenge). Only in-stock cards are read. The archive (1,877 listings) is left out, since its prices cannot be dated. A listing we hold whose card goes silent is marked sold rather than de-listed. Police surplus comes from the Glock section's name, and in "Used Guns" from a title saying "Police Trade-In" or "Police Trades"; the Makarov stays plain used. The survey's prices were also slightly high: it read the struck-through "suggested" price instead of `itemprop="price"` |
| [Target Sports USA](https://www.targetsportsusa.com/used-gunspolice-trade-c-998.aspx) | `/used-gunspolice-trade-c-998.aspx` | AspDotNetStorefront | 17 police trade-ins (Glocks, Sig P226/P229s, M&Ps, an XD). The category page shows no price, and every card has the same "Add To Cart" button whatever the stock, so each product page's schema.org microdata is read on every scan: name, price, maker, image, `availability`. **Measured when built: all 17 `SoldOut`.** robots.txt allows both pages | **Shipped 2026-09-26, reading nothing until they restock; retired 2026-11-02** (moved to Shopify with no used section). Only in-stock listings are imported, as at Sportsman's. A held listing that sells out is reported sold. It is 17 requests a day to catch a restock the day it lands. It has no recorded fixture yet, since a recording of an all-sold-out section parses nothing (listed in `NOT_RECORDABLE` with that reason) |
| [KY Gun Co](https://www.kygunco.com/group/police-trade-in) | `/group/police-trade-in` | Nuxt, over a public **Typesense** search (`search.keenesdepot.io`, collection `kygunco_products`) | The endpoint works with the search-only key the page itself uses. It is the cleanest data source in the survey, and the section is empty: `groups.id:=178` returns one listing, out of stock and marked "New". The 160 used guns are general stock with 6 trade-ins | **Refused: empty today.** Worth a recheck. If the group fills, the build is a few lines on the endpoint |
| [Bud's Gun Shop](https://www.budsgunshop.com/categories/firearms/used) | Police Trade-Ins, category 910 | Laravel + htmx | The old police category now redirects to `/products`. The used section holds 127 guns over six pages, 8 of them police trade-ins (6%) and 3 milsurp. The data is clean (`data-product-name` and `data-product-price` in cents on every card), but there is no section to read | **Refused**, on the same grounds as Impact Guns' 8%. **Its used section shipped 2026-10-27** (`buds-gun-shop`) |
| [Birmingham Pistol Wholesale](https://birminghampistol.com/tags/police-trade-in) | `/tags/police-trade-in` | Spree on Rails | **It is GunPrime.** robots.txt is byte-for-byte GunPrime's, down to GunPrime's own sitemap address. All 12 product ids on the police page match GunPrime's. Pages take about 40 seconds to answer | **Refused**, as Gideon Tactical was: a second copy of a catalog already read would forge the two-shop agreement hot deals relies on |
| [Guns.com](https://www.guns.com/firearms/police-trade-ins) | `/firearms/police-trade-ins` | Cloudflare | **403**, `cf-mitigated: challenge`, to our agent | **Blocked** |
| [CDNN Sports](https://www.cdnnsports.com/firearms/collectible-used.html) | `/firearms/collectible-used.html` | Magento behind Cloudflare | **403**, `cf-mitigated: challenge` | **Blocked**. A pity: it is a known liquidator of trade-in lots |
| [DK Firearms](https://dkfirearms.com/) | Italian police Beretta 92S | Cloudflare | **403**, `cf-mitigated: challenge`, on the home page | **Blocked** |
| [Ammunition Depot](https://www.ammunitiondepot.com/) | none | Magento | No trade-in section. A search for "LE trade-in" returns Federal LE ammunition and new Colt LE carbines; the one trade-in Model 64 is a single product | **Refused: no section** |
| [Accurate Tactical (Memphis)](https://accuratetacticalmemphis.com/shop) | none | Odoo | A police-supply store (batons, patches, caps) with the odd trade-in gun among them | **Refused: no section** |

Copper Customs, named in a forum thread about LE6920 trade-ins, did not answer:
the connection timed out twice. It was not measured.

**Shops already read that sell trade-ins outside what we read — Classic
Firearms, Shipped 2026-09-26.** Classic shelve police trade-ins in two
sections of their own, found in their navigation:
`/firearms/handguns/leo-police-trade-ins/` (63 listings) and
`/firearms/rifles/leo-police-trade-ins/` (15). Both are now read, under
category names the police-surplus rule already recognizes. The first live run
read **69: 60 handguns and 9 rifles.**

- **The rifle section is not all trade-ins.** Six of its fifteen are new guns
  with a law-enforcement name: Henry's Golden Boy "Law Enforcement Tribute",
  Hi-Point's "LEOP" Leopard, Savage's 10 GRS LE, FN's PS90 "Law Enforcement
  Edition", and two Live Free Armory "LEO Carbines". Every real trade-in says
  so in its title ("Used LE Trade In", "Law Enforcement Turn-In", "Used ...
  Surplus"), and none of the new ones do. So in those two sections a listing
  is read only when its title says used, trade-in, turn-in or surplus. That
  rule decides what we read from this one shop. The police flag still comes
  from the section alone, as everywhere else.
- **The facet walk had a gap, now fixed in `MagentoScraper`.** Classic bar
  their own pagination, so sections are read one facet value at a time, and
  the walk needed one facet group whose every value fits on a page. The police
  handgun section has none: 9mm holds 30, Glock 35. The only group that fit
  covered 4 listings, and it would have read 27 of 63. When no fitting group
  covers the whole section, every value of every counted group is now walked
  (17 pages here), and that reached 60. The three sections already read are
  unaffected, since each has a fitting group that covers it.
- **And it is measured, not warned about.** At first the walk warned "may
  miss a few" every time, which made every Classic scan PARTIAL. A site that
  is always partial teaches people to ignore partial. The walk now counts the
  cards it reached against the section's own count: 90% or more (61 of 63 here)
  is logged, and only a real shortfall is a warning, with the numbers.

Madison Guns' Colt 6920 trade-ins already arrive through its used section,
which is read whole. A listing Classic shelves in both a surplus section and a
police one (an Italian police Beretta 92S, say) is read once, under whichever
section comes first, and the surplus sections come first.

#### The first two — **Shipped**

**Recoil Gun Works** (`recoil-gun-works`): **229 listings, 0 warnings, every
one priced** — 161 pistols, 39 rifles, 29 shotguns. **222 of the 229 are sold**:
this shop leaves sold stock up, and on the grid it is indistinguishable from
stock they have, so the browse page's default "Available" filter shows seven of
them. Not a reason to skip the shop — a trade-in that sold is a price somebody
paid for a department Glock on a day that has passed — but the catalog count is
not coverage here. Glock 17/19/21/22/23/26 in
Gen 4 and 5, Sig P226s on German frames and P220s, CMMG, Windham, Rock River,
Bushmaster and S&W M&P-15 patrol rifles, Remington 870 Police Magnums and
Mossberg 590A1s. The survey's "12 cards" was page one of fourteen.

Three sections read, four refused, and the refusals are the judgment worth
keeping. `/police-trade-in/` looks like *the* section and is a mixed shelf —
its first page holds ammunition and a $10.99 magazine — so the firearms are
taken one level down as three leaves. `equipment` and `magazines` are gear.
And `/surplus/` is the trap of the four, because the name is exactly right and
the contents are not: Scott M98 respirators, UTM and Simunition marking
cartridges, a P226 UTM conversion kit, an AR-15 conversion bolt carrier.
Sampled and rejected, the same call as Arms Unlimited's `/surplus/`.

**Officer Store** (`officer-store`): **13 listings, 0 warnings, every one
priced** — 11 pistols, and the two "other" are Glock magazines shelved among
them. Their titles carry a condition grade, which almost nothing else in this
catalog does: "LE Trade-In Glock 21 Gen 4, .45 ACP, 3 Mags, Grade 2" at $339.99
against a Grade 3 at $329.99. That is a vendor stating plainly what surplus
listings usually leave to a photograph.

Both are four-line BigCommerce subclasses. The base class needed no changes at
all, which is the one prediction in this section that held exactly.

#### Impact Guns — **Refused**, and the shelf is empty

The largest catalog on the list and the one that looked readiest after the two
BigCommerce shops: the Searchanise key `4u8N0h9r5t` still works, the base class
needed no changes, and the subclass would have been four lines. The build was
never the obstacle.

**Their police trade-in section holds nothing.** The page exists, declares
itself (`categoryId 1631`, `category":"Police Trade In Guns"`) and says in its
own markup: *No products. 0 items.* The API agrees --
`restrictBy[categories]=Police Trade In Guns` returns `totalItems: 0`. This
document listed them for the URL, and the URL is a shelf with nothing on it.

**Their "Used Guns" (117) is not this catalog's subject.** All 117 titles were
pulled and sorted:

| | Count | What they are |
| --- | --- | --- |
| Modern used | **106** | Colt King Cobra *Factory Blemished*, Stag 15 Tactical SBR *Demo*, Glock 43 Rebuilt, Glock 21 Gen3 Used, Detonics Pocket-9, Bushmaster Hunter 450 |
| Milsurp-ish | 11 | Mosin M91/30 Ex-Dragoon, three Russian SKS-45s, a Century SKS, a Norinco SKS |
| Police trade-in | **0** | — |

And the eleven thin out on inspection: an Auto-Ordnance M1 Carbine is current
production and a High Standard Supermatic Trophy matched only on the words
"Military Grip". Nine genuine in 117, or **8%** -- which is Every Gun Part's
ratio almost exactly (177 listings, 9 milsurp), and that was refused. Taking it
would import 106 modern used handguns and ARs to gain nine surplus rifles.

**"Military Guns" (228) is the same trap with a better name**: Springfield M1A,
HK MK23, Colt AR6951, Auto-Ordnance M1 Carbine, a Traditions mini cannon.
Current production in military patterns. That is the "not a surplus dealer"
call for the fifth time, after Arms Unlimited, Legacy's Modern sections,
Centerfire's AR-15 collections and Atlantic's "Classic Military Arms".

One measuring note worth keeping, because it would mislead the next person:
**the Searchanise facet counts do not match the category counts.** The
`categories` facet reports `Used Guns: 1`; asking for the category directly
returns 117. Trust `restrictBy`, not the facet bucket.

#### Wix Stores — **Base class shipped**, and Wix does not need a browser

This document has said *"Wix renders client-side, so expect the browser path"*
since the platform table was first written. It is wrong. The catalog grid and
the product page both arrive as HTML with the store's data already in them;
what renders client-side is the interactivity, not the content. That is the
**fifth** "needs a browser" reading to be wrong here, after J&G Sales,
Centerfire, SARCO and AIM Surplus, and at this point the inference should be
treated as evidence of nothing at all.

**Wix is the easiest platform on this list to read**, which was not expected
either. It marks its own furniture with stable `data-hook` attributes —
`product-item-root`, `product-item-product-details-link`, `product-item-name`,
`product-item-price-to-pay`, `product-item-out-of-stock`, and `description`,
`sku`, `product-price` on the product page. Those are Wix's, not a theme's, so
they survive a shop restyling itself. The BigCommerce and WooCommerce classes
both had to start from CSS selectors chosen out of one vendor's markup, and
both have since needed per-shop overrides; this one may not.

Two things the class had to learn:

* **Paging is `?page=N`.** Wix hides an SEO pagination list beside its
  "Load More" button (`product-list-pagination-seo`), so the pages a person
  reaches by scrolling are reachable by asking. Guarded by robots.txt —
  Surplus Defense disallows only `*?lightbox=`, but Collectors Firearms'
  `Disallow: /*?*` is the standing reminder that a query string is not always
  available.
* **Strip the image transform.** Wix serves everything through
  `…~mv2.jpg/v1/fill/w_1000,h_750,…/file.jpg` and the page never references
  the original. Cutting from `/v1/` gives it: **1.7MB against 53KB** for one
  M1 carbine photograph. Hunter's Lodge taught this on the same CDN, where the
  difference was OCR that worked against OCR that returned nothing.

**It did not unlock The Mosin Crate, and the reason took two goes to get
right.** The first reading was "no products": their `/shop-1` answers 200 with
625KB of Wix scaffolding and zero product hooks, zero `/product-page/` links
and zero prices, and Wix generates a `store-products-sitemap.xml` only for a
store with stock — Surplus Defense has one, The Mosin Crate's index lists
`pages-sitemap.xml` and nothing else. Every one of those observations is true
and the conclusion drawn from them was wrong.

**They do not use the store app they have installed.** The stock is *prose*, on
the page, beside group photographs of numbered items — the same shape as
Hunter's Lodge's scanned flyer, one technology up. And it is strikingly
regular:

```
#1  - RIA 1903 12th Cav C&R 30.06 - G   - $1599**SOLD**
#5  - Lahti L-35 C&R 9mm          - G   - $2099**SOLD**
#3  - Maynard Cav Carbine ATQ     - F/G - $1199**SOLD**
#DC - SMKH Tungsten 15rd Box 8mm  - B   - $259
```

`#<number> - <description> - <grade> - $<price>[**SOLD**]`, with grades from a
fixed set (N, V, G, G/V, F/G, B) and a sold marker that varies only in its
asterisks. A pattern written in five minutes matched **43 of 43** lines on the
one page.

**And 41 of the 43 are sold.** What is actually for sale is an AR lower pack
and a box of 8mm ammunition — no firearms at all. So this is a shop that sells
out a crate at a time and leaves the record up, and the two live items are
things this catalog does not take anyway.

**Refused, and worth re-checking rather than re-deciding** — emphatically so
here, because the format is parseable and the stock when it lands is exactly
the subject: a French Lebel 1888, an RIA 1903 12th Cavalry, a Steyr M95, a
Maynard cavalry carbine, a Lahti L-35, a Romanian TTC, and a run of USMC 1903s.
Catch a crate drop and this is worth a bespoke text scraper of perhaps fifty
lines. Their newsletter announces the drops.

Pasadena Pawn, the third, now answers 114 bytes and is gone. So the Wix group
is one live site of three — which is an argument for the base class having been
worth writing anyway, since it is what made the other two cheap to dismiss.

#### Surplus Defense — **Shipped**

Forty-five listings across three sections and **every one of them collector
milsurp**, which is a combination this list does not offer often: an IBM Corp.
M1 Carbine of 1943, a Spanish Oviedo Mauser 1917, a matching Russian 91/30 Tula
1939, an M41 Carcano, a Turkish M1938 Mauser, a WW1 German DWM 1916 Artillery
Luger matching with its holster, two T-Series Browning High Powers, an 1895
Nagant revolver, a chromed 1941 Mauser Luger, an SS dagger, an SA dagger by
J.P. Sauer und Sohn, and a Japanese Imperial Type 98 sword.

**Their edged weapons are read, unlike most shops'.** The standing rule keeps
gear and components out, and an SS dagger, an SA dagger by J.P. Sauer und Sohn
and a Japanese Imperial Type 98 sword are neither — they are the collectible
objects this catalog is about, at $550 to $1,500 apiece. `/accessories`,
`/ammunition`, `/field-gear` and `/flags-and-armbands` are left alone on the
usual grounds.

**They file under "Other", and that is a gap rather than a decision** — worth
recording because the first draft of this section claimed the opposite. The
classifier has a bayonet bucket and these are not bayonets, so all five land
with the accessories; measured, not assumed. Whether daggers and swords should
join bayonets, or whether the browse filter wants an edged-weapons Type of its
own, is a question for whoever next touches those buckets, and it wants asking
against more than five listings.

**Eighteen of the forty-five are out of stock**, and on this platform that is
how a shop says sold: the price is removed along with the availability, so a
card with no price here is gone rather than "call for price". Their
`/sold-items` page is deliberately not read — what it holds is already in the
three sections above, marked out of stock, and reading it too would file each
sold rifle twice.

#### AIM Surplus — **Shipped**, and the fourth "needs a browser" that did not

**180 listings, 0 warnings, every one priced** — 162 Police Trade-Ins and 18
Curio and Relics, 123 handguns and 53 long guns. The largest *live* police
catalog of the four: Recoil has 229 but only seven in stock.

This document said it was "a bespoke application, not BigCommerce" and told
whoever picked it up to look for the endpoint first, because that reading had
been wrong three times. It was wrong a fourth. Two routes, both named in
`/js/store.js`:

```
/data/search?q=&g=&category=<id>&filter=&sort_by=&pagesize=<n>&page=<n>&mode=category
/data/products/<id>
```

**Send every parameter, including the empty ones.** `/data/search?q=glock`
answers 500 and so does `?category=firearm/police-trade-ins`, which is what
made this look like a route that was not there. The full form is a 200. And a
category is a *numeric id* — the page carries its own in `data-category-id`.

**Their `properties` list is better than parsing**: Manufacturer, Caliber and
Capacity arrive as named fields, so the caliber and the maker are read rather
than inferred from a title. Almost nothing else on this list does that.

**Where the images live, because nothing on the site will tell you.** The API
returns bare filenames and no page anywhere carries a product image — the whole
site renders client-side, and fourteen guessed paths returned 404. The bucket
is named in exactly one place: an inline Vue template binding a *category*
thumbnail to `'https://dvjr4l3xblvos.cloudfront.net/categories/' +
category.image`. The products sibling of that path answers 200, and the
`master` key is full resolution.

**A gallery is not all photographs.** A video sits in the same array as
`{"embed": "zPvfPM28-SI", "master": "zPvfPM28-SI"}` — a YouTube id, with
`master` reused to carry it rather than naming a file. Read as a filename it
becomes a CloudFront key that does not exist, and the bucket answers **403
rather than 404**, so eight queued downloads looked like a host blocking us
instead of eight URLs that were never pictures. Three of the eight were the one
product video several trade-in listings share. Entries carrying `embed` are
skipped.

**Two of seven firearm sections read.** Handguns (392) and Long Guns (179) are
a modern dealer's shelf — BCM RECCE-16s, Radical Firearms, Spike's Tactical —
with the occasional Yugo SKS among them; NFA Items (221) is suppressors and
short-barreled rifles; Receivers (69) and Frames (30) are components. The
trade-ins cross-listed under Long Guns are collapsed by the `seen` set.

#### Arms Unlimited — **Restored**, on a section nobody had opened

Written, backed out, and restored. **The original refusal was right about what
it examined**, and both halves were re-checked before this shipped:
`/surplus/` really is police trade-in *gear* — Tasers, Taser batteries, a
Magpul rear sight, a stainless water bottle — and `/firearms/` really is
current production: Beretta A300s and 92FSs, B&T suppressors, a Colt M4A1
SOCOM. Both still refused.

What the call got wrong is that it condemned the shop whole. There is a third
section, `/used-collectible-firearms/`, and it is the trade-in stock this
document wondered about:

**20 listings, one page, 0 warnings, every one priced.** Twelve are military —
Zastava M57 7.62x25, M88A 9mm and two M83 revolvers, a Beretta 70 .32 ACP, an
M79 Thumper 40mm, a French FRF2 sniper rifle with scope, a SIG PE57 in 7.5x55
Swiss, HK AG36 37mm and HK69A1/MZP1 40mm launchers, and an 1881 Colt Gatling
gun. Five are modern used (a Remington 870, a Glock G44, a DPMS A15, two Colt
carbines) and two are collectible rather than surplus, including Benny Binion's
personal Colt Single Action Armys.

**Sixty per cent on subject**, against the 8% that got Impact Guns refused on
the same page. That is the number the two decisions turn on, and it is why one
shipped and the other did not.

`/department-trade-program/` turned out to be a page describing how a
department trades its duty weapons in. It holds no products; what comes out of
it is shelved under used and collectible with everything else.

**One known gap, measured and left alone.** A Gemtech SeaHunter suppressor in
that section reads as a rifle. The classifier's own judgment is correct —
without a category it says accessory — and it is the section name *"…
Firearms"* that promotes it, which is the deliberate rule that a vendor's
category outranks the heuristics. One listing in twenty, against a heuristic
with a history of regressions: recorded rather than fixed. The four listings in
the stored catalog that mention a suppressor are all guns *with* one, and all
classified correctly.

#### A spec list puts the product first — **Fixed**

Recoil write every title as `PD Trade | 870 Police Magnum | 12GA | Wood Stock`,
and the accessory test reads English word order: the thing being sold sits
last, with nothing firearm-shaped after it. In a specification list that is
exactly backwards, and it cost seven firearms — two Mini-14s and an LWRCI REPR
read as a stock and a barrel, four 870s and a 590A1 as stocks.

The head-noun question is now asked of the first pipe-delimited segment.
**Measured before it was written: no listing in the stored catalog of 4,121
uses a pipe in its title**, so the narrowing provably cannot change what any
existing vendor is filed as — re-classifying the whole catalog moved exactly
one listing, a Steyr Model 1909 that is a pocket pistol and was stored as a
rifle, which is unrelated drift and a `make reclassify` away.

**Worth deciding before building**: whether police trade-ins want their own
Type in the browse filter, or simply sit among the handguns and rifles. They
partition cleanly by vendor section, so either is available.

### Civilian Marksmanship Program — **Shipped** 2026-09-26

The CMP (thecmp.org) is the federally chartered seller of U.S. service
firearms, and so the reference price for them: a Field Grade Garand at a dealer
means something next to CMP's. It is not a shop with a cart. What it publishes
is a page per firearm listing the **grades** it is selling, each with CMP's item
code and a price, "SOLD OUT" with a date, or "Available at Stores".
`scrapers/cmp.py` reads those, and nothing else.

- **Six pages, once a day:** the M1 Garand, M1903/1903A3, M1917 Enfield,
  Krag-Jørgensen, M1 Carbine and M1911A1 pages. robots.txt allows everything.
  **Never read:** CMP's auctions (run on GunBroker) and its forums.
- **A grade is a listing**, keyed by CMP's item code (`RM1308EXPERTRC`). Its
  title says what the code says: grade from the code (`EXPERT`, `SG`/`FG`,
  `RACK`), the Garand's cartridge, and the receiver or finish ("Expert Grade
  M1 Garand, .308 with an International Harvester receiver"). The grade comes
  from the code rather than the prose: descriptions say "service grade or
  higher criteria" and "checked with a FIELD gauge", and taking those as the
  grade named a 1903A3 Expert a Field Grade.
- **Sold out is sold, and keeps its last price.** A listing handed over with no
  price keeps the stored one, so the history shows when each grade was
  available and at what. "Available at Stores" is in stock with no mail-order
  price, and says so.
- **The 1911 page has no table.** Its grades are read from its prose:
  "Service Grade $1300", "SOLD OUT – Range Grade – $1150".
- **An empty page is normal, except where it is not.** The Carbine, Krag and
  1917 pages list rifles only now and then. The Garand and 1911 pages always
  list grades, so an empty one fails the scan (the layout changed) rather than
  de-listing every Garand. A page that will not load fails the scan for the
  same reason.
- **Every listing says buying from CMP needs eligibility** (U.S. citizenship,
  a CMP-affiliated club, and more) and links to the requirements.
- **Photos are CMP's own**, one per firearm (each page's `og:image`). CMP
  photographs the type, not each grade.
- **The first live read, 2026-09-26:** 24 grades. Two Expert Garands (.30-06
  and .308) at $1,150, the 1903A3 Expert at $1,050, and three M1917 grades at
  the stores. Service, Field and Rack 1911s at $1,300, $1,200 and $1,100.
  Everything else sold out.
- **"Back in stock" alerts — Shipped 2026-09-26.** At CMP a grade coming
  back *is* the event, and a watch used to alert only on a price reaching its
  target.
  - A scan that sees a sold-out listing available again stamps
    `items.restocked_at` (migration 0047). Only a scan does: a single-page
    re-read reports "sold out" only when the shop publishes it, so silence
    there is not a restock.
  - A watch can ask "Email me the moment it is back in stock", with or
    without a target price (`watched_items.alert_restock`). One return is one
    email (`restock_alerted_at`), and a return before the watch was made is
    not news.
  - "Back in stock" is also digest news for every watcher, alongside sold and
    price moves. The alert email's subject says "… is back in stock".

### Black powder, a Type of its own — **Shipped** 2026-10-08

Asked for the same day as Concealed carry: percussion and flintlock guns --
rifles, muskets, pistols, revolvers, fowlers -- originals and reproductions
alike, as a category of their own, with the shops that sell them (see the
survey below).

**How a listing qualifies** (`app/services/blackpowder.py`): a firearm, not a
parts kit, whose finer kind already says percussion or flintlock, or whose
title says flintlock, percussion, cap and ball, matchlock, wheellock,
muzzleloader or black powder, or names a gun that only ever was one (Brown
Bess, Charleville, Hawken, a Kentucky or Pennsylvania rifle, a longrifle, a
fowler, a blunderbuss, a rifle-musket). **Not** a gun converted to fire
cartridges (Richards-Mason Colts, Remington pocket conversions, a Snider, an
Allin trapdoor), even where the armory's model calls it a percussion revolver;
not a "black powder cartridge" rifle; and not a cartridge gun whose title says
"black powder frame" or "(black powder loads)" or names its cartridge.

**Measured on production's 14,930 guns** before shipping: 774 for sale qualify.
The first draft took military rifles sold as "Long Rifle" (a Steyr M95, a
Carcano) and ".22 Short, Long & Long Rifle"; only the one word "longrifle"
counts now. "Musket" alone counts -- 1795 and 1808 contract muskets, Potsdams,
East India Company and Confederate Richmond muskets -- except a cartridge gun
sold as one (a Peabody-Martini, a Winchester 1873 "44-40 Musket", an SMLE made
into a .410) and a bayonet-training "fencing musket". A gun filed under the
shop's own muzzleloading section counts too ("Traditional Muzzleloaders"), and
a modern inline never does.

**It outranks the other gun Types**, Concealed carry and Police surplus
included: a percussion revolver is never a carry gun or a trade-in, so it is
counted once, here. Browse Type, a Hot deals tab with its own email switch,
migration 0060 (`items.is_black_powder`,
`hot_deal_preferences.include_black_powder`), and the same single call from the
scan and from `reclassify`, which fills it in on upgrade.

### A user agent per shop, and Greentop's serial numbers — **Shipped** 2026-10-08

**`scraping.user_agent_overrides`**, a mapping of host to agent, for a shop that
needs something other than the configured one. Added for Old Steel Arsenal,
whose server answered production's agent with 429 on every catalog request and
this application's default agent, and no agent at all, with 200. Keyed by host
so it reaches every request to that shop -- scan, photographs, watchlist
re-reads, robots.txt -- and robots.txt is matched against the agent actually
sent. Empty by default; every other host keeps `user_agent`. The same day,
every platform's "robots.txt disallows" warning learned to say "could not read
robots.txt" when that is what happened, which is what had sent the Old Steel
Arsenal diagnosis to the wrong file.

**Greentop's titles carry each gun's serial number** ("Used GLOCK 19V 9X19
CHFR895 4" MATTE…"), always the word before the barrel length. It is taken out
in the scraper now: a serial number does not belong on a public page here, and
the armory's discovery was proposing every one as a model ("CHFR895",
"CEZE544") -- four of the 110 the queue held that evening.

**Production's queue, worked through again**: 110 models, 10 makers and a
caliber, mostly the used-handgun shops' model codes. 24 merged into the rows
they duplicate (SP 101 into SP101, the VP9 variants into VP9, KELTEC into
Kel-Tec), about 70 approved (the Kahr, SCCY and Shadow Systems lines, the CZ
P-10s, a Sig M11-A1 and MK25), and 16 switched off: the serials, title
fragments ("II 45", "LBL 3"), and codes that name more than one gun ("P15",
"MC1").

### Concealed carry, a Type of its own — **Shipped** 2026-10-08

Asked for on 2026-10-08: used compact and subcompact pistols in 9mm, 10mm,
.40 and .45, and the small revolvers people carry (.32 H&R, .327 Federal, .38
Special, .357), as a category of their own. Two decisions were the owner's:

- **Concealed carry outranks Police surplus.** A traded-in Glock 19 is shopped
  for as a carry gun, so that is the one Type it is counted in. Police surplus
  keeps the duty guns (Glock 17s and 22s, P226s, rifles, shotguns), and the
  Types still partition the catalog: every listing is in exactly one.
- **.380 counts**, beside the calibers asked for: the LCP, the Bodyguard, the
  P238 and the PPK/S are what a pocket carry gun mostly is.

**How a listing qualifies** (`app/services/carry.py`). It has to be a handgun,
in a carry cartridge (or in none stated, where the model settles it -- a Glock
26 is a 9mm). And it needs a carry size, from one of three kinds of evidence:

- a model that only comes small (Glock 19/26/43/48, Sig P365, P238, P6, HK P7,
  S&W Shield and Bodyguard, a J-frame, an LCR or SP101, a Detective Special);
- a size the title states ("Compact", "Subcompact", "Snub Nose", "Officer's
  ACP");
- for a revolver, a barrel of three inches or less.

It never reads the description: prose compares ("a P365-sized gun"), and a
duty Glock called "great for carry" is still a duty Glock.

**.32 ACP and .25 ACP were added the same day**, at the owner's request, with
the pocket pistols that came in them: the Baby Browning and FN 1905/1910, the
Colt Vest Pocket and Pocket Hammerless, Walther's PP, PPK, TPH and Models 8
and 9, the Mauser HSc and Sauer 38H, Beretta's 1934/35, 950, Tomcat and Bobcat,
the CZ 27, Seecamp, Kel-Tec P32 and the rest. That took the category from about
150 listings for sale to 531. Most of the 338 it gained are WWII collectibles --
Police Eagle PPKs, wartime HScs, SS-contract PPs -- which are pocket carry
pistols by design and so moved out of Handguns.

**Measured on production's 6,856 handguns** before shipping: 146 listings for
sale qualify, and 354 in all, sold ones included. The tests pin the cases it
gets right and the look-alikes it was caught taking on the way: a CZ Model 38
(a J-frame number on a Czech pistol), a PPS-43 (Walther's "PPS" inside an
armory model's name), an 1870s S&W .38 Single Action (the caliber read as a
model number), a Colt Peacemaker "Centennial" (an S&W J-frame's name), and a
Lahti "Officer" pistol.

**Where it shows:** the browse page's Type list, beside Handguns; Hot deals,
as its own tab and its own switch under "Email me about these", subscribed by
default like the others. Migration 0059 adds `items.is_concealed_carry` and
`hot_deal_preferences.include_concealed_carry`. The flag is decided last, from
the fields everything else has settled, by one function the scan and
`reclassify` both call, so the package's catch-up fills it in for every stored
listing on upgrade.

### Military surplus survey, December 2026 — **five shipped**, in progress

The owner's list of more military-surplus shops, sent one site at a time from
2026-12-03 and measured as each one came in. Each was fetched before its
verdict was written down. **Check this section and the surveys below it before
surveying again**: three of the first nine had been measured before.
The four that could be added were built the same day, 2026-12-03, and Axolotl Arms, first filed as unreachable, followed once a second look showed the first one was wrong.

| Site | Verdict |
| --- | --- |
| [National Armory](https://naguns.com/product-category/mil-surp/military-arms/) | **Shipped** (`national-armory`). **This reverses the October refusal.** The collector survey turned it down as "a 51,000-item distributor catalog with no used section"; it now has a Mil-Surp category (id 105303) whose Military Arms child (id 148051) holds about 280 guns, every one priced and 160 in stock: SKSs, Ishapore No. 1 Mk IIIs, Chilean 1895 Mausers, a pre-ban Colt AR-15 A2. WooCommerce with the Store API answering. Siblings Mil-Surp Ammo (113) and Military Accessories (74) are not guns. Its Pre-Owned tree (rifles, pistols, revolvers, shotguns and tactical) was added the same day at the owner's request: 1,418 more listings, every one priced. Its titles run the same way ("... Fluted Barrel Hogue Grips Magwell" on a 1911), so a listing the rules call no firearm takes its typed section's kind (Pistols, Revolvers, Rifles, Shotguns); Tactical and the Pre-Owned catch-all, which holds two suppressors, get the title reading. "New old stock", the trade's phrase for unsold inventory, stopped reading as a rifle stock for a Ruger AR-556; production's seven titles saying it kept their reading. Two guns of the 1,729 stay filed as other: the Walther Sportmodell below, and a sold MA-15 whose title ends "Carbon Fiber Handguard". **About 22 of the 311 were misfiled, and that was fixed the same day.** The shop names the gun first and then what comes with it ("1950 Beretta .32 ACP Postwar Italian Police Pistol Leather Holster M1935", "1943 Long Branch No. 4 Mk I* ... Spike Bayonet", "1937 ... Arisaka Type 38 ... Rifle Dust Cover"), and the classifier's head-noun rule takes the last accessory word for the thing being sold. In general that rule is right ("M1 Garand Rifle Leather Sling" is a sling), and price cannot overrule it: at a $300 floor it would have promoted 385 production listings, among them Luger holsters at $995, $575 bayonets and dozens of suppressors. What settles it here is the section, which holds guns alone, so the fix lives in the scraper: a listing the rules call no firearm is classified again on its title up to the first accessory word that follows a gun or a model, and the answer is stated as its kind (`classify.kind_before_extras`). A stripped action ("Receiver & Bolt") stays a part. "Pistole" joined the handgun words for the Hi-Power "Pistole 640(b)"; "Hi-Power" itself was tried and left out, because it promoted a $75 set of P35 grips. One gun remains filed as other, a Walther Sportmodell whose title and description name no type. The stripped receivers, a Krag action, a demilled kit and an inert LAW tube are rightly not firearms |
| [Panzerfaust Armory](https://panzerfaustarmory.com/) | **Shipped** (`panzerfaust-armory`), **on a new platform.** Hostinger's site builder (Zyro), whose store is one open JSON request: `api-ecommerce.hostinger.com/store/store_01KQDB5R29KT28P3QFQJ44NHNR/products` returns all 98 products (count 98, limit 2000) with title, slug, description, images, a price per variant and `is_available`. 78 are available. Almost all are surplus guns (Mausers, Mosins and M39s, Carcanos, Garands, M1 Carbines, P38s, Lugers, CZ 52s); a handful are crates of surplus ammunition, to be left out. Needs a small scraper of its own, since no base class covers the platform |
| [Estate Guns & Ammo](https://estategunsandammo.com/collections/military-surplus-firearms/) | **Shipped** (`estate-guns`), **small.** BigCommerce (the `/collections/` path is theirs, not Shopify's), and a plain request gets the page. Six guns on the surplus page, every one priced, four with Add to Cart: a Chinese and a Tula SKS, a 1900 Carl Gustafs M/96, an Oviedo 1945 Mauser, a CZ 27 and a Beretta 1935. The BigCommerce base class fits |
| [Zastava Arms USA](https://zastavaarmsusa.com/surplus/) | **Shipped** (`zastava-arms-usa`), **small.** WooCommerce with the Store API answering. The Surplus page is an Elementor page whose guns are filed under category 150 (`partd-surplus`, 10 products): a factory-refurbished M57 Tokarev at $409.99, in stock, and three PAP M70 surplus rifles at $899.99 to $1,049.99, sold out. The rest of the category is magazines, pouches and parts. Category 247, One-off Firearms, was opened and left out: its options are new custom ZPAPs, not surplus. Two titles here found classifier gaps, both fixed: "(Serbian Law Enforcement stock)" is stock meaning inventory, and it filed the Tokarev under other; a $11.99 blank-firing adapter read as a rifle |
| [Langara Arms & Antiques](https://www.langaraarms.com/product-category/military-rifles-shotguns/) | **Already read** (`langara-arms`, shipped in October). Its Military Rifles/Shotguns category is one of the scraper's three sources; production held 95 active listings there on 2026-12-03, the same as the Store API's total, and that morning's scan succeeded |
| [Edelweiss Arms](https://edelweissarms.com/) | **Still refused, re-measured 2026-12-03.** The product sitemap lists 4,022 products; a random 30 of them were all `OutOfStock`, every one with a price in its schema. The earlier verdict stands: a gallery of past sales, with nothing to track |
| [Top Gun Supply](https://www.topgunsupply.com/firearms/military-surplus-guns.html) | **Still refused, re-measured 2026-12-03.** The surplus section holds one product, a Yugoslavian SKS, out of stock. The rest of the shop is new guns and accessories |
| [InterSurplus](https://intersurplus.com/) | **Refused: a Canadian shop that does not sell to the United States.** Its "Shipping - USA" page says so outright and refers American buyers to a U.S. partner (MESJCO LLC); its shipping policy says shipping is only to Canada. Prices are in Canadian dollars. Shopify behind a Cloudflare challenge (403 to a plain request; a headless browser passes). The catalog itself is real: 250 firearms, 248 available |
| [Axolotl Arms](https://axolotlarms.com/product-category/used/) | **Shipped** (`axolotl-arms`). **The first verdict, "unreachable", was wrong.** The 520s were real, but they were the shop refusing an old browser, not the shop being down: its server answers Cloudflare's 520 to any client that does not claim a current Chrome. Our own agent, curl's and a Chrome/131 agent all get it; Chrome/135 and later, including production's configured Chrome/156, get the page. The first check used a Chrome/131 agent and a browser engine that sent one too, so every probe looked like an outage. The owner could browse the site, which is what sent it back for a second look. No browser is needed: it is WooCommerce with the Store API answering, and robots.txt allows it. **If it starts refusing again, check how old the configured agent's Chrome version has become.** Read: Military Surplus (category 13721, 11 products: a Sig M17 overrun among inert RPGs and an MRE case) and the used guns, which the shop files twice: "Used" (13353, 239) and a "Used DS" group (its three children, 513, 225 of them also under Used). The rest of the store, about 21,800 new guns from a distributor, is not read. Two fixes found in the dry runs: (1) the type comes from the shop's own categories ("revolvers", "bolt-action-rifles"), because "Used" says nothing and a Browning A-Bolt, a Colt Trooper and a Steyr AUG came out "other"; (2) the second used group keeps only what the shop files as a gun. Its other 162 products were new distributor stock (shells, ammunition, chokes, lights, red dots), and the classifier had promoted some of them from their own words, such as a "Handgunner Backpack" and a "12 Gauge" choke tube. The source labels are all "Used", because "Used Handguns" reads to the classifier as a stated type. First full dry run: 381 listings, 147 handguns and 222 rifles. Newsletter: the footer link to /newsletter/ (Klaviyo). |

### Black powder dealers survey, October 8 2026 — **four shipped, two blocked**

Asked for with the Black powder category: the best places to buy percussion
and flintlock guns, originals and reproductions, Dixie Gun Works by name. 30
candidates measured, every one fetched with this application's own user agent,
robots.txt and its crawl delay honored, and every strong one fetched again with
the application's own HTTP client before it was built.

| Candidate | Verdict |
| --- | --- |
| [Muzzle-Loaders.com](https://www.muzzle-loaders.com/) | **Shipped** (`muzzle-loaders`). The largest reproduction catalog found: Pedersoli, Pietta, Investarm, Traditions, about 240 sidelock guns. Its inline muzzleloaders (about 350 of 1,875 products) and its kits are not read |
| [Tortuga Trading](https://www.tortugatrading.com/) | **Shipped** (`tortuga-trading`). Original English and Continental flintlocks, mostly five figures |
| [Track of the Wolf](https://www.trackofthewolf.com/) | **Shipped** (`track-of-the-wolf`). Antiques, contemporary customs and used Pedersolis; "shipped out for inspection" reads as not for sale |
| [Comer's Gunworks](https://www.comersgunworks.com/) | **Shipped** (`comers-gunworks`). Reenactors' reproductions; the maker leads each title because the shop sets it apart |
| **Dixie Gun Works** | **Blocked**, on the coming-soon list: Cloudflare challenges this application on the home page itself |
| **Lodgewood Mfg** | **Blocked**, on the coming-soon list: 85 guns, but Cloudflare challenges the application's HTTP client while letting a command-line fetch through, as at Family Firearms & Finishes |
| Buffalo Arms | **Maybe.** About 160, but robots.txt disallows query strings, so only the first 16 of each section can be read. **Shipped 2026-10-28** on that footing (`buffalo-arms`) |
| Antique Weapon Store, October Country, Cimarron | **Maybe.** Small: 22 in stock, about 22, and an importer's 24 at list price. **Shipped 2026-10-24**, on request (see below) |
| Taylor's & Co. | **Weak.** An importer's MSRP on 336 product pages at a ten-second crawl delay |
| Middlesex Village Trading, C&C Sutlery, Jedediah Starr, Log Cabin Shop, Fall Creek Suttlery, Midwest Civil War Relics, Kibler's | **Weak.** Fixed catalogs that never move, stock only in prose, stale, tiny, or kits |
| Chambers Flintlocks, Muzzleloader Builders Supply, Deercreek, Caywood, Atlanta Cutlery, Military Heritage, Henry Krank, Pedersoli's own shop | **Refused.** Kits and parts, made to order, non-firing, or not in the US. Military Heritage re-measured 2026-10-24 and **blocked** by its robots.txt instead (see below) |

**Shelves at shops already read, not added:** Collectors Firearms' flintlock and
percussion sections (130 to 160 guns, but their thirty-second crawl delay makes
it about an hour and a half more per pass -- **added 2026-10-24** on request); Simpson's "Modern Blackpowder",
deliberately not read; Kittery's black powder shelves, mostly inline; Greentop's
used black powder sections, empty today. The black powder rule itself picks up
what the existing antique dealers already list.

**Two classifier fixes these shops turned up.** A vendor section named
"muzzleloaders" or "black powder weapons" now counts as a firearms section, as
"curio & relic" does (not a bare "weapons", which is also where a shop files
knives). And a muzzleloader described by its stock's wood -- "Pedersoli Rocky
Mountain Hawken - Maple Stock .54 Cal Percussion" -- is the rifle, not the
stock, when the title also says percussion or flintlock.

### Used concealed-carry handguns survey, October 8 2026 — **three shipped, one shelf added**

Searched for with the Concealed carry category above: shops with a shelf of
used compact pistols and carry revolvers, at public prices. Shops refused
earlier only for being off-topic were measured again under the new scope;
those blocked, duplicated or gone were not. Every candidate was fetched with
this application's own user agent, robots.txt read, and the shipped three
fetched again with the application's own HTTP client before they were built --
the check Shop Family Firearms failed the same day.

| Candidate | Verdict |
| --- | --- |
| [Kittery Trading Post](https://www.kitterytradingpost.com/used-guns/handguns/) | **Shipped** (`kittery-trading-post`). 788 used handguns, about 40% carry guns. Stock BigCommerce |
| [We Buy Guns](https://store.webuyguns.com/handguns/) | **Shipped** (`we-buy-guns`). 38, all used, about 30% carry. Stock BigCommerce |
| [Greentop](https://www.greentop.com/shooting/used-guns/pistols/) | **Shipped** (`greentop`). ~185 used pistols and revolvers, about 30% carry, a 5-second crawl delay honored. Its titles state each barrel's length, which is why the carry rule now reads a pistol's barrel too (3.6" or under) |
| Recoil Gun Works' Sig certified pre-owned shelf | **Added** to the existing `recoil-gun-works` scraper: ~30, half of them carry guns. Not police surplus, and filed under its own name so it does not read as such |
| Collectors Firearms' pre-owned handguns | **Added 2026-11-30**, newest pages daily (see "Collectors Firearms' used handguns" below). Originally **not added.** ~1,350 used handguns, ~18% carry -- but the shop asks for a ten-second crawl delay, refuses at ten and is read at thirty, fortnightly. 136 more category pages and 1,350 product pages at thirty seconds is about eleven more hours of their bandwidth per pass |
| KY Gun Co, Bud's Gun Shop, Impact Guns | **Maybe**, re-measured under the new scope: 164, 158 and 122 used guns, about one in five carry guns. Each needs work the shipped three did not -- a Typesense client, a parser for Bud's Laravel pages, and a title filter to keep Impact's new and demo guns out of its Searchanise results |
| Vance Outdoors | **Maybe.** 36 used guns, mostly Ohio State Highway Patrol trade-ins, on the same ColdFusion platform as Sportsman's. **This contradicts the earlier survey**, which refused Vance as having no used shelf; it has one now |
| Jim's Firearms, RCF Guns | **Maybe.** Jim's: 47, a third carry guns, a new parser and a ten-second delay. RCF: ~258 and about half carry guns, the highest share found -- but a photo gallery with no product ids, links or cart, and it looks in-store only |
| Select Fire Weaponry | **Weak for carry guns**, but about 40% of its ~130 used and consignment guns are milsurp (K98ks, M91/30s, a Type 14, a Glisenti, a C96): worth measuring under the original scope |
| Tar River Arms, Gun Shoppe of Sarasota, Boss Firearms, Johnson's Sporting Goods, Florida Gun Exchange | **Weak.** Too small, mostly sold, mostly long guns, or a PDF |
| Texas Gun Store | **Refused: it relists Bud's.** 42 of 108 titles are Bud's word for word at about 15% more |
| Kansas Gunshop | **Refused: looks like a scam storefront** |
| Midwest Guns | **Refused.** The shop hides its prices on the page; reading them out of its Store API would override that choice |
| Accurate Firearms, Rifle Gear | **Blocked** (403 / Cloudflare challenge) |

### Parts kits, police surplus and milsurp, October 8 2026 — **three shipped**

Asked for on 2026-10-08: more parts-kit shops (a Thompson in particular), more
police surplus, and any milsurp shop not yet covered. Every candidate was
fetched with this application's own user agent, with robots.txt read and at
least 1.5 seconds between requests to a host. **Check this section and the
ones below before surveying again**: the first pass re-suggested Century Arms,
Gideon Tactical, Impact Guns, Bud's, Palmetto, CDNN, RTG, APP Arms and Numrich,
all measured and turned down earlier.

**Police surplus has nothing new to add.** Every police trade-in shelf that is
reachable and worth reading is already read. The rest were refused or blocked
earlier, for the reasons recorded below.

| Candidate | Verdict |
| --- | --- |
| [Moka's Raifus](https://mokasraifus.com/) | **Shipped** (`mokas-raifus`). 1,318 products; the gun shelf and the 46 complete kits are read, among them a USGI M1A1 Thompson at $1,494.99 (out of stock, so a restock alert is the way to catch it). DBG Firearms resells a few of their guns, but only 5 of DBG's 130 titles match one here, so these are two shops and not one under two names. **Found the next day: about half its catalog is WooCommerce *variable* products** -- each gun an option of one product ("Welt Waffen Pistol - 1" to "- 6") -- plus an always-in-stock option called "RESTOCK EMAIL SIGNUP", which is a waiting list. WooCommerce calls a product in stock when any option is and quotes its cheapest option, so a sold-out AP66 read as available at $99.99. The Store API base now reads each page's variable products' options in one batched request (`?type=variation&parent[]=...`), sets aside placeholders (restock, sign-up, notify, waitlist, coming soon, pre-order, deposit), and calls a product in stock only when a real option is, priced at the cheapest real one in stock |
| [Old Steel Arsenal](https://oldsteelarsenal.com/product-category/rifle/) | **Shipped** (`old-steel-arsenal`), 285 listings. Plano, Texas. WooCommerce with the Store API answering: 321 listings in the firearms category (id 836), every one priced. About half are milsurp (Finnish M39s, an S/42 K98k, a Hakim, a Swedish M96, a 1943 Garand, a West German police P6); the rest are used modern guns and suppressors. The rifle, pistol and revolver categories are read; the whole site is 1,170 products, mostly accessories |
| [J&J Military Antiques](https://jjmilitary.com/) | **Shipped** (`jj-military`), built as a maybe on request. An antique-firearms category of 94: Jenks and Ward-Burton carbines, Colt percussion revolvers. About thirty are parts, tools and empty factory cases, and a part names the gun it fits ("Spencer M-1865 Carbine & Rifle Hinge Pivot Screw") well enough for the classifier to call it a carbine, so anything the shop also files under Gun Parts, Tools or Holsters/Boxes is left out: 62 listings. Its shelf also found a classifier bug: "Whitney Navy Percussion Revolver Altered to Cartridge" read as ammunition, because "cartridge" was the last noun; a cartridge conversion is now stripped before that test |
| [Shop Family Firearms](https://www.shopfamilyfirearms.com/firearms-for-sale.html) | **Blocked**, on the coming-soon list. Built on request: 76 listings on one `?viewall=1` page (the survey's 27 was the default page size), clean Shift4Shop cards with the shop's catalog id, sale and regular prices, and an availability sentence; the product page has a labeled write-up and the full gallery. Then the first recording failed: Cloudflare answers this application's HTTP client with a challenge (`cf-mitigated: challenge`, 403) while a plain command-line fetch with the same user agent gets the page. That is the shop's bot control telling our client apart, so the scraper was taken back out rather than made to look like something else -- the same call as Liberty Tree and WIS Transfers |
| [WWII BAR Man](https://www.wwiibarman.com/) | **Weak.** Shopify, readable, but nearly all BAR parts and demilled receivers; one M1A1 Thompson kit at $2,950, sold out |
| IMA-USA's Thompson parts sets | **Not added.** IMA titles them "Parts Set", and a listing has to say "kit" to be filed as one -- the reason Apex's "Parts Set" listings stay out |
| Perry Adams Antiques, Historical Arms, Northwest Gun Supply, The War Front, Dirty Bird Industries, Carolina Shooters Supply, HK Parts | **Weak.** Mixed with militaria or artifacts, unpriced, mostly parts, or a supplier's catalog that overlaps Centerfire |
| The Armory (VA), Top Gun Supply, Orion7 (m1garand.com), Miltech Arms, BuyMilSurp, Sportsman's Guide, Surplus City Guns, Adams Guns | **Refused.** Empty shelves, a price list by grade rather than listings, parts only, gear only, in-store only, or last updated in 2016 |
| Gallo Inc | **Gone.** "Store Unavailable"; its kits page now carries Bowman's name |
| Old Arms of Idaho, McKay Enterprises, Childers Guns | **Blocked** (403) |
| machineguns.us | **Refused: looks like a scam.** A "Thompson Full-Auto 1928" at $2,599 (a transferable one is $25,000 and up) and garbled titles |

### Collector and antique dealer survey, October 2026 — **ten shipped, one blocked**

Asked for on 2026-10-06, and searched for the gap the list had: every police
trade-in shelf worth reading was already covered, so the new finds are antique
and collector dealers. Every candidate was fetched before it was judged, and
then fetched again with this application's own user agent before it was
built. Fourteen candidates; the five judged strong and the six maybes were
built at the owner's request, so ten shipped (see the table above) and one is
on the coming-soon list.

| Candidate | Verdict |
| --- | --- |
| Langara Arms & Antiques, Pre98 Antiques, David Condon, OldGuns.net | **Shipped** — the strong four, military-heavy |
| Horse Soldier, 1898andB-4, Merz Antiques, Shoot It, Cherry's Fine Guns, LugerMan | **Shipped** — the maybes: antiques, collector and high-end pieces more than military, built on request |
| **Liberty Tree Collectors** | **Blocked**, on the coming-soon list: about 67 priced C&R guns and readable HTML, but Cloudflare answers this application with 403 on every catalog page while a browser is let through. Waits on the shop, as WIS Transfers does |
| College Hill Arsenal | Weak — 26 guns, an OpenCart store |
| WW2 Armory | Weak — about 25, on the same CMS and in the same area as WW2 Collectibles; ownership to be checked before anything, because one shop under two names would manufacture the cross-shop agreement the hot-deals rule demands |

**Refused** (so they are not checked again): Hyatt Guns, Citizens Armory
Imports and GrabAGun (Cloudflare challenges); Shiloh Relics (Vercel checkpoint,
429); Cabela's and Bass Pro's Gun Library (403 "Site Maintenance" to scripted
requests); Kiesler Police Supply (login wall, LE/military/FFL only); Lou's
Police Distributors, Global Ordnance, Shooting Surplus, ANV Surplus, Lockhart
Tactical, Bereli, Vance Outdoors and Midwest Gun Works (new guns, no used or
surplus shelf); National Armory (a 51,000-item distributor catalog with no used
section); S&H Civil War Antiques (prices on request); Contact International
(wholesale, no prices); CMR Classic Firearms (shop marked away, $0.00
everywhere); Fagan Arms (mostly swords and armor, about seven guns); Antique
Arms Inc. (about 18, not updated since January); Heritage Arms (7); Southern
Tactical (JavaScript-only catalog with no prices in the HTML); Hallowell & Co.
(fine sporting guns); Old Town Station (domain for sale); buygunss.com (looks
like a scam storefront); and Southern Ohio Gun, Mitchell's Mausers, PW Arms,
Cobblestone Arms, Sportsman's Fine Arms, Mohawk Arms and
antiquemilitaryrifles.com (no answer from the domain).

**Built along the way:** `CatalogPagesScraper`, a base class for a shop with no
platform (see the README); and the Store API now reads a zero price as none,
the rule the other two price parsers already followed -- 1898andB-4 price
everything pending at "0".

### Military surplus survey, September 2026 — **three shipped, the rest refused or gone**

A web search for military-surplus and C&R dealers not already read or
refused, then a fetch of each before anything was written down. Every fetch
used our honest MilsurpMonitor user agent, robots.txt was read for each, and
multi-page walks waited 1.5 seconds between pages. Measured 2026-09-27.

| Site | Section | Platform | What the fetch showed | Outcome |
| --- | --- | --- | --- | --- |
| [Allegheny Arsenal](https://mg34.com/product-category/guns-for-sale) | `/product-category/guns-for-sale`, paged by `?page=N` | BigCommerce (Stencil) | **113 listings over five pages, every one priced**, the product id on each card (`data-product-id`), "Only 1 left in stock" badges. Mostly surplus and collector pieces: No. 4 Mk1 (T) snipers, an SVT-38, P08 Lugers, a Japanese Type 2 paratrooper rifle, semi-auto belt-feds (Vz.59, PKM, SG-43, Breda M37). But it is mixed: a Nighthawk 1911, a Blaser LRT and a new Franchi sit on the same shelf. The rest of the shop is parts, by weapon. robots.txt disallows only the cart, account and search pages | **Shipped 2026-09-27: 42 of the 113.** A BigCommerce subclass. The shelf is two shops in one, so a listing is read only when its title says it is military: a marker the shop writes on surplus ("C&R", "WWII", "USGI", "Bring Back", "Police Trade In") or a military model name (Mosin, Enfield, P08, Nambu, the belt-feds). That reads the Lugers, Mosins, No. 4 (T)s, a Thompson and the belt-feds on surplus parts, and leaves out 14 closeout Remington 700 barreled actions, POF ARs, Vigilance .50s, a Kriss and a Nighthawk. A Bramit suppressor, a "not available for sale" teaser and a "Trench Gun Conversion Service" name a war and are left out too. "Luger" alone is not a model name, because "9mm Luger" is a caliber |
| [WW2 Collectibles](https://ww2collectibles.com/products/products_list/rifles/) | `/products/products_list/rifles/` and `/pistols/`, paged by `?pagenum=N` | AppSoft CMS, custom | **Rifles: 89 listings, 50 of them SOLD. Pistols: 64, 22 SOLD.** Each card carries `data-id`, `data-name` and `data-price`, and a SOLD label when it has gone. Arisakas, K98s, Lugers, P38s, CZ 27s. The pistol shelf also holds blank-firing replicas (a Kimar "PPK style" 8mm PAK), which are not firearms. robots.txt disallows nothing | **Shipped 2026-09-27: 146 listings, 67 of them sold.** A parser of its own (`ww2_collectibles.py`). Rifles, Pistols, and Machine Guns Semi-Auto for the three guns found nowhere else (a PPS-43, a Tantal and a 1919A4 on original kits); in that section only a title saying "Semi-Auto" is read, which leaves out its magazines and loaders. Machine Guns, Submachine Guns, Shotguns and Class 3 were measured and add only display pieces, pouches, magazines and repeats. Left out: nine DK Production Group reproductions (new-made MP38s and STG44s) and the blank-firing pistol. Flare pistols stay, as handguns, like everywhere else. Sold cards keep their last price and are read as sold, as at Recoil. The product page gives the description (labeled fields: maker, date, caliber, condition, bore) and a full-size gallery, 12 photos on a typical gun. No mailing list on the site |
| [Nickerson Military](https://www.nickersonmilitary.com/military-firearms-for-sale/) | `/military-firearms-for-sale/` | WordPress, one hand-written page | **One price list, "UPDATED 09/18/2026"**: 29 lines under era headings ("WORLD WAR II RIFLES"), each a title and a price. Garands, M1 Carbines, M1917s, a Krag, a Reising, a No. 4 (T). No photos, no links, no ids. Two lines are the same Yugo M48 at different prices | **Shipped 2026-09-28: 29 listings.** `nickerson_military.py` reads the page's paragraphs: a bold one is a heading (the category, title-cased with WWII and the numerals kept), and a line ending in a price is a listing. Each key is the title slugged, a repeated line gets `-2`, and every listing links to the page, as at Empire Arms. A line that disappears is de-listed, and the shrink guard still holds back a page rewritten wholesale. The one air rifle on the list (a Daisy 853 trainer) is left out. Their "Military Surplus" page (boots, blankets, MREs) and "Hunting & Target" page (sporting guns) were opened and are not read. No mailing list; their other outlet is an eBay store |
| [Victory Arms & Munitions](https://www.victory-arms.com/milsurps) | `/milsurps` | OpenCart | **One listing** ("Showing 1 to 1 of 1"). The shop is mostly surplus accessories and ammunition | **Refused: nearly empty**, as KY Gun Co was. Worth a recheck |
| [OWS-Ammo](https://ows-ammo.com/product-category/military-surplus/) | `/product-category/military-surplus/` | Cloudflare | **403** to our agent, robots.txt included | **Blocked** |
| [Hinterland Outfitters](https://www.hinterlandoutfitters.com/) | none | Cloudflare | **403** on the catalog; a general retailer carrying InterOrdnance's new production | **Blocked**, and out of scope anyway |
| [Champion Firearms](https://www.championfirearms.com/) | none | Volusion | A general retailer. Its only police-sounding category is new Remington 700 Tactical & Police rifles | **Refused: no section** |
| [InterOrdnance](https://interordnance.com/) | none | WordPress | An importer and defense contractor. No shop, no listings | **Refused: not a retailer** |

**Gone, not measured:** Mitchell's Mausers (the site is offline and the
company has stopped selling), SOG International / Southern Ohio Gun (closed in
2018), and SAMCO Global Arms (stopped importing in 2015; the domain does not
answer). Cherry's Fine Guns answers only over plain HTTP and sells
commemoratives, not surplus. Marketplaces (GunsInternational, GunBroker,
Centurion Auctions) were left out by design: they are many sellers and
auctions, not a shop's prices.

### The build order

Grouped by **backend platform**, because one platform base class unlocks a whole
group. Within each group the most popular site comes first, so the base class is
proved against the catalog most worth having.

**How well that has worked, now that two groups are built.** The base classes
earned their keep — a new shop on either really is a slug, a name and a list of
URLs. What did not hold is the claim this section used to make, that the ten
WooCommerce sites would be "ten selector-tweaks once the first one works". Two
of the ten were not WooCommerce at all. Three of the remaining eight are blocked
on a client-side catalog, a Cloudflare challenge and a page of category tiles —
none of which a base class can help with. And of the five that shipped, one
needed its title read from a different element, one needed cards de-duplicated
because the theme emits each twice, one needed two entirely new ways of finding
a photograph, and one needed the scan taught to survive a shop that refuses its
own pages.

So: group by platform, because it is still the best predictor available and the
base class is real leverage. Just do not read a group of four as four cheap
sites. Read it as one base class plus four unknowns.

**How "popular" was decided, and how far to trust it.** Where a third-party
traffic estimate exists it is quoted with its date; those are estimates, not
measurements, and they move. Everything else is ordered on softer evidence —
catalog size, how often a dealer is named in "best online gun store" round-ups
and collector forums, and how long they have been trading. Sites with no figure
are ordered by judgment and are the ones to re-check before committing to an
order. The ordering is a starting point for scheduling work, not a claim about
these businesses.

#### Group A — WooCommerce · base class **shipped**

Ten sites were filed here on the URL-shape guess. Two of them turned out to be
BigCommerce and moved to Group B; of the eight that remain, **five are shipped**
and three are blocked on something other than the platform.

`app/scrapers/woocommerce.py` covers the group: `li.product` cards, the post id
as the external key, sale-aware prices, lazy-loaded images, gallery
de-duplication, and pagination by following the shop's own "next" link. A new
shop in this group should be a slug, a name, a list of category URLs and — if
its theme is customized — a couple of selectors in front of the defaults.

**Three findings from the first build that apply to the whole group.**

1. **The WooCommerce Store API is not a shortcut past the catalog, but it is
   the right way to read detail.** Every shop here publishes
   `/wp-json/wc/store/v1/products`. Replacing the *catalog* walk with it is what
   it looks like it should be good for and mostly is not: filtering to a
   category, or reading past the first ten products, needs a query string — and
   Collectors Firearms disallows `/*?*`, against a catalog of 207,000 products,
   so an unfiltered walk is not an alternative.

   Reading *detail* with it is a different matter, and better than the product
   pages on every axis measured. The card already carries the product id, so
   `?include=` fills in a page of listings in one request; on Checkpoint
   Charlie's that is 13 requests and 90 seconds down to 2 and 8. It also returns
   **more text than the product page does** — median 399 characters against 143
   — because the prose lives in the *short* description and the theme renders
   only part of it above the fold. That is a quiet data-loss bug this group has
   had all along, and nothing about the scraped pages would have shown it;
   `store_api_details = True` is the fix, one vendor at a time, each measured.
2. **robots.txt is now obeyed** (`app/robots.py`), which changes scan planning
   more than anything else here: Collectors Firearms sets `Crawl-delay: 10`, so
   their scan is half an hour of wall clock and almost no bandwidth.
3. **Two of these shops sit behind a Cloudflare challenge.** dkfirearms.com
   returns 403 to plain HTTP, so it needs the browser path Royal Tiger already
   uses rather than the `requests` path. Expect the same of others in the group;
   it is a per-site fact, not a platform one.
4. **A published `Crawl-delay` may be optimistic.** Collectors Firearms asks for
   ten seconds, was crawled at exactly ten, and returned 429 after sixteen
   minutes. A 429 now sets a standing slower pace for the rest of the scan, and
   a shop measured to need more than it advertises gets a `min_request_delay`.
   Budget the *first* scan of a large shop in hours, not minutes; later scans
   only pay for listings that are new.
5. **A 429 does not always mean "too fast".** Past the 300s ceiling there is no
   slower left to go, so a refusal there is a refusal and fails immediately
   rather than sleeping through three more attempts. A page that cannot be read
   then costs what was on that page and nothing more — a product page costs its
   listing the gallery, a catalog page ends that section. Checkpoint Charlie's
   is the case that paid for all of it.
6. **Count the photographs before calling a shop done.** Titles and prices being
   right is what a working scraper looks like, and CO Gun Sales had both for 144
   listings while storing no pictures at all. "No `<img>` on the page" does not
   mean "needs a browser": theirs are a CSS `background-image` on the card and
   JSON in a `data-wcsvi` attribute on the product page, and the site is
   entirely static.

| # | Site | Entry URL | Status | Notes |
| --- | --- | --- | --- | --- |
| — | **Collectors Firearms** | `/product-category/rifles/foreign-military-rifles/` | **Shipped** | ~284K visits/mo. Foreign and U.S. military rifles. `Crawl-delay: 10`, and their limiter wants more — see `min_request_delay` |
| — | **Ancestry Guns** | `/product-category/curio-relic/` | **Shipped** | Curio & Relic only. Their `h2` is a "Share on:" widget, so the title comes from the `h3` |
| — | **Axis Arms** | `/product-category/rifles/` + `/handguns/` | **Shipped** | Elementor loop: the `h1` is the name and the `h2` is the price. Cards match twice (article and inner div); de-duplicated by post id |
| — | **CO Gun Sales** | `/product-category/curio-relics-cr/` | **Shipped** | Stock WooCommerce for titles and prices, and nothing like it for pictures: the page carries no `<img>` at all. The card's photo is a CSS `background-image` and the product gallery is JSON in a `data-wcsvi` attribute, so all 144 listings arrived with no photograph until both fallbacks existed. The old entry URL here said `/page/6/`, which was somebody's browsing position; pagination follows the shop's own "next" link |
| — | **Checkpoint Charlie's** | `/product-tag/cr/` | **Shipped** | A product *tag*, which renders the same loop and paginates the same way. This entry read "shipped, but barely" for a long time: their pages answered 429 to any pace and any headers, and a full run took 56 minutes to walk 24 listings and save 5. It was never rate limiting — their CDN refuses one specific user agent string — and it is now the fastest shop here, with detail read a page of listings at a time through the Store API. See "Not rate limiting" below |
| ~~1~~ | ~~J&G Sales~~ | — | **Shipped** | The HTML observation was right and the conclusion drawn from it was wrong. The catalog is rendered client-side, but the same WordPress install publishes the WooCommerce **Store API** — the whole catalog as JSON, with prices, stock, galleries and descriptions, and no browser. See `scrapers/woo_store_api.py`. The lesson is the one this section already draws about platform inference: what the HTML looks like is not what a site *is* |
| — | ~~MCT Defense~~ | `/product-category/firearms/` | **Dropped: wholesale only.** The entry URL was found and the Store API answers; see below |
| — | ~~DK Firearms~~ | `/product-category/surplus/surplus-firearms/` | **Parked — Cloudflare** | Moved to the bottom of the list deliberately. Not a rendering problem and not a scraping problem: the site answers plain HTTP with a `cf-mitigated: challenge` interstitial, so what is being asked for is a way *around* a bot check the operator switched on. Everything else in the queue is a site that will simply answer. **Dropped** on review: asking for a way around a bot check the operator deliberately switched on is not work this project wants to do |

**Moved out of this group.** Legacy Collectibles and Arms Unlimited were listed
here on the URL-shape inference this section warned about, and they are not
WordPress: their robots.txt names `cart.php`, `checkout.php` and
`productimage.php`, and nothing in their markup parses as WooCommerce. They are
BigCommerce, and belong in Group B.

#### Platforms, verified

The groupings below were originally **inferred from the shape of a URL**, and
that section said so. Having now checked every remaining site by its response
headers and cookies — which are unambiguous where markup is not — most of those
guesses were wrong. What follows is measured, not inferred.

The first pass at this used HTML markers and was useless: a pattern for
Magento's static paths matched eleven of sixteen sites. Cookies settle it —
`SF-CSRF-TOKEN` and `fornax_anonymousId` are BigCommerce, `_shopify_y` is
Shopify, `X-Magento-Vary` is Magento, `ssr-caching` is Wix, `OCSESSID` is
OpenCart.

| Platform | Sites | Notes |
| --- | --- | --- |
| **BigCommerce** | Legacy Collectibles, Arms of America, Bowman Arms, Arms Unlimited, Edelweiss Arms, SARCO | **Base class shipped** (`app/scrapers/bigcommerce.py`). Six sites, one platform, and the markup is close to WooCommerce's: `article.card`, an entity id per card, a "next" link. Two of these were in Group A on the URL guess. Of the six, **five shipped** — Arms of America and Bowman Arms arriving from the parts-kit push and Arms Unlimited from the police one, each a subclass of four lines. Arms Unlimited had been dropped as out of scope and was restored on a section nobody had opened; Edelweiss Arms is the one refusal, and not for the reason recorded for years — it is stock-less rather than price-less. SARCO is on the platform and is *not* read by this class: its grid is drawn by Searchanise, so it goes through `searchanise.py` instead — but the external keys are deliberately the same `bc-<id>`, so it could move here without arriving as a duplicate catalog |
| **Shopify** | IMA-USA, Centerfire Systems | **Both shipped** (`app/scrapers/shopify.py`). Cheapest per site, and the estimate held: structured JSON, no browser, no detail fetch. Centerfire had been filed as a one-off build on the URL guess |
| **Wix** | Surplus Defense, ~~The Mosin Crate~~, ~~Pasadena Pawn~~ | **Base class shipped** (`app/scrapers/wix_stores.py`), and **no browser needed** — see the section above. Only one of the three is a Wix *store*: Surplus Defense shipped. The Mosin Crate has the app installed and sells in prose beside group photographs, with 41 of its 43 numbered items sold; Pasadena Pawn answers 114 bytes and is gone |
| **Magento** | Classic Firearms, Apex Gun Parts, ~~Century Arms~~ | **Base class shipped** (`app/scrapers/magento.py`), and two sites of the three kept. Classic Firearms was listed as Unknown until its markup was read: 59 `mage.` markers and a `/media/catalog/product/cache/` image path. It is the most-visited site on the list. Apex Gun Parts arrived later, from the parts-kit push, and is the one shop here that runs on the base class's **stock selectors unchanged** — the theme is plain `li.product-item`. Century Arms is dealer-only and was dropped |
| **Laravel (custom)** | AIM Surplus | `laravel_session`; a bespoke application, not BigCommerce |
| **Spree (Rails)** | GunPrime | `data-hook` attributes throughout, `SpreePaths` in a script tag; behind Phusion Passenger. Its taxon block states each product's own categories, which is what does the filtering |
| **PrestaShop** | Atlantic Firearms | **Base class shipped** (`app/scrapers/prestashop.py`). The most-visited site on the list, and still a class of one — which is the arithmetic the BigCommerce group got wrong, so it is worth saying plainly. The class is small and the shop is worth reading; a second PrestaShop vendor would be nearly free |
| **OpenCart** | Joe Salter | `OCSESSID`; not Shift4Shop |
| **WooCommerce (blocked)** | ~~DK Firearms~~, ~~MCT Defense~~ | See Group A. J&G Sales was here and shipped through the Store API; MCT Defense is dropped — wholesale only |
| **Unknown** | Simpson Ltd | No marker in headers or cookies, and the home page answers with 2.8 KB — a splash or a client-side shell rather than a catalog. Needs a real entry URL before anything else can be said |
| **WordPress (custom post type)** | eBayonet | `/wp-json/wp/v2/item`, with price, status and gallery published as post meta. Was hand-written Word pages until their September 2026 rebuild |
| **Refused a plain request** | Liberty Tree (403), Fernwood Armory (403 + Cloudflare) | Not identified; both need the browser before anything else can be said |

#### Group B — BigCommerce · base class **shipped**

Four sites on the platform, and the shape is familiar: `article.card` per
product, a numeric entity id on the card, a price element, and a `rel="next"`
pagination link.

It did not pay off the way the count suggested — at first. Of the four, one
shipped, one was written and then dropped as out of scope, and the remaining two
were each blocked on something the platform has nothing to do with: a
client-side catalog and a shop that does not publish prices. The lesson recorded
here was that "four sites, one platform" counted sites rather than catalogs.

**It paid off later, from a direction this group did not list.** Arms of
America and Bowman Arms both came out of the parts-kit push, both are
BigCommerce, and each is a slug, a name and one or two URLs — no selector work
at all. So the base class is now four shipped sites rather than one, and the
right reading of the original lesson is narrower than it was written: counting
sites overstates what a *queue* is worth, but it does not overstate what a base
class is worth, because the class goes on being claimed by sites that were
never in the queue.

The questions the WooCommerce work produced apply here and are worth asking
before writing anything: is it really this platform, does the catalog arrive in
the HTML, is that page products or categories, and did the photographs come with
it?

`app/scrapers/bigcommerce.py` covers the group. Two things differ from
WooCommerce and are the reason it is a separate base class rather than a
subclass: **the key**, because Stencil themes are inconsistent about carrying
`data-entity-id` and the URL path is the fallback; and **pagination by query
string** (`?page=2`), which a shop is entitled to disallow in robots.txt — the
walk asks before each page rather than assuming.

| # | Site | Entry URL | Status |
| --- | --- | --- | --- |
| — | **Legacy Collectibles** | `/new-firearms/`, `/antique-handguns/`, `/antique-long-guns/` | **Shipped.** `data-entity-id` on every card, so a listing keeps its identity through a rename. Their two "Modern" sections were dropped after the first run: Glocks, Sigs, Kimber 2011s and FN SCARs, 43 listings and not one of them surplus — the Arms Unlimited call again. `/new-firearms/` is a new-arrivals feed rather than a category and carries some of the same, but it is also the only place a Portuguese-contract Mauser Luger appears |
| — | **SARCO, Inc.** | Searchanise — Pistols, Shotgun, Shop All Firearms | **Shipped, and not on the base class this group is about.** The measurement that filed it here was right — zero cards and zero prices in 236 KB — and so was the platform: it *is* BigCommerce, and the product pages are ordinary Stencil. Only the catalog grid is client-side, drawn by a Searchanise widget from a public JSON API whose key the page carries in plain sight. 429 listings kept of 512 offered: 83 bare frames and stripped receivers are skipped as components, and the sections are read specific-first because the vendor's section name outranks the classifier — under the parent category 200 of their 283 pistols read as handguns, under "Pistols" 281 do. Their rifles live in a category called "Rifles \| Military Surplus Guns" and the pipe makes it unaskable, so those 75 come through the catch-all and are left to the classifier and the armory. See `scrapers/searchanise.py`, and the second finding under Group A about what an empty page does and does not prove |
| — | ~~Edelweiss Arms~~ | https://edelweissarms.com/ | **Refused. Not price-less — stock-less.** Re-measured properly: nine products sampled across `long-guns/switzerland`, `handguns/lugers` and `handguns/semi-automatic`, and **all nine are `OutOfStock` with no price on the grid or the product page**. Even their *New Arrivals* page is twelve sold items. The earlier note said "worth having for new-stock alerts, worth nothing for price tracking" — the first half is wrong too, because there is no new stock to alert on. This is a gallery of past sales. The stock is superb and entirely beside the point: a ZFK 31/42 sniper rifle, DWM Artillery Lugers with stock and holster, a SIG Vetterli 1868 prototype — all sold, none priced. Nothing here can be tracked |
| — | ~~Arms Unlimited~~ | — | **Dropped: not a surplus dealer.** Written, run against the live site, and backed out. Their `/surplus/` section is police trade-in gear — Tasers, holsters, a water bottle — and `/rifles/` is modern Colt M4s. 97 listings landed correctly and none of them belonged in this catalog. The scraper was a two-line subclass; restoring it is easy if modern stock is ever wanted |

#### Group C — Shopify · base class **shipped**

The cheapest group by a distance, and the only one whose estimate held up.
`/collections/<handle>/products.json` returns the numeric product id, the
title, the price, availability, the SKU, the full gallery at original
resolution and the description — so `app/scrapers/shopify.py` does **no HTML
parsing and no per-listing detail fetch at all**. That second point is the win:
the detail fetch is where every other scraper spends its time, and a collection
of two hundred products is one request here.

Measured on the live sites before writing anything, because the two rules that
have caught this project out both applied:

- **Pagination is `?limit=250&page=N`,** and a query string is exactly what
  ruled out the WooCommerce Store API — Collectors Firearms disallows `/*?*`.
  Both of these shops allow it, and neither publishes a `Crawl-delay`. The walk
  still asks robots.txt before each page.
- **The catalog has to be scoped to collections.** Centerfire's unscoped
  `/products.json` opens with Browning hunting ammunition, and their two
  largest collections are 455 AR-15 rifles and 288 AR-15 pistols. That is the
  Arms Unlimited mistake waiting to be made a third time.

| # | Site | Collections read | Status |
| --- | --- | --- | --- |
| — | **IMA-USA** | `original-antique-guns`, `collectible-antique-guns`, `antique-long-guns`, `antique-handguns`, `garand-u-s-rifles` | **Shipped.** 197 listings from the first collection alone, every one with a price, a gallery (21–27 photographs) and a description. `/collections/all` is 2,898 items including gun parts and holsters, so it is not read |
| — | **Centerfire Systems** | `c-r-eligible` (360), `firearms-classic-firearms-military` (147), `firearms-certified-used` (25) | **Shipped.** A general retailer with a genuine surplus section. Sold-out listings keep their price, which is what tells "sold" apart from "call for price" |

#### Group D — one site each

Each of these is its own build, so weigh it on its own merits. Atlantic Firearms
is the most-visited site on the whole list and is worth building despite that.

| # | Site | Entry URL | Platform | Audience signal | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | Atlantic Firearms | https://atlanticfirearms.com/military-surplus | PrestaShop | ~837K visits/mo (Similarweb, Aug 2024) | The most-visited here. Big surplus section |
| — | ~~Classic Firearms~~ | — | **Magento** | 1.6M visits/3mo (Similarweb, Jul 2026) | **Shipped.** Moved to Group G |
| 3 | AIM Surplus | https://aimsurplus.com/categories/firearm/curio-and-relic | Laravel | ~357K visits/mo (Semrush, Apr 2026) | Bespoke application. An earlier list guessed BigCommerce from the URL shape; the cookies say otherwise |
| — | ~~Century Arms~~ | — | Magento | Importer, widely stocked by the others | **Dropped: dealer-only prices.** See Group G |
| 5 | Joe Salter | https://shop.joesalter.com/CandR-Firearms-curio-and-relic-handguns-rifles | OpenCart | Long-established collector dealer | Not Shift4Shop, which the `-cNNNNNNNNN` URL suffix suggested |
| 6 | Simpson Ltd. | https://www.simpsonltd.com/ | Unknown | Trading since 1962 | **Needs an entry URL.** The home page is 2.8 KB with no platform marker; whatever the catalog is, it is not there |
| 7 | eBayonet | https://ebayonet.com/wp-json/wp/v2/item | WordPress REST API | Specialist; 825 listings | Mostly bayonets (712), plus gun parts, helmets, books and uniforms |

**eBayonet, measured rather than guessed.** No e-commerce platform at all: an
Apache server, hand-maintained pages, and no `robots.txt` (it 404s, which the
crawler treats as "no restrictions"). The pages were saved out of Microsoft
Word — `MsoNormal` classes and `<o:p>` tags throughout — so the markup carries
no product structure whatsoever. What it does have is a consistent shape:

- The catalog is five pages split by country initial: `bayonetsa_f.htm`,
  `bayonetsg.htm`, `bayonetsh_m.htm`, `bayonetsn_s.htm`, `bayonetst_z.htm`.
- Each listing is a `<p>` beginning with a stock number, which is a stable
  external key and better than most shops manage.
- Countries are `<hr>` plus a bold heading, so the country is recoverable from
  position — this site would populate that facet properly.
- The "G" page alone is 211 KB with 118 prices, so the catalog is substantial.
- No images on the listing pages, so listings would carry no photograph.

This is the Empire Arms treatment — static HTML, block parsing on a delimiter —
rather than a platform base class, and it is worth doing now that bayonets have
their own type rather than sitting in the accessories pile.

#### Group G — Magento · base class **shipped**

Two sites, one platform, and one of them is the most-visited on the whole list.
That was the argument for building it, and the last of those arguments
available: everything remaining is one site each. In the event only one of the
two was worth keeping — which is the argument's weakness stated plainly, since
it counts sites rather than catalogs.

**The base class then paid for itself somewhere the group never anticipated.**
Apex Gun Parts came out of the parts-kit push, not out of this group, and it is
seven lines: a slug, a name, a URL and one source. Their theme is stock
`li.product-item` with a stock "next" link, so none of the selectors below need
overriding, and their robots.txt is served empty — so unlike Classic Firearms
they permit `?p=N` and the facet walk is not needed. Six pages, 102 listings.
That is the second time a base class built for one group has been claimed by a
site from outside it, after BigCommerce.

They are the WooCommerce situation exactly — the same platform underneath, different theme classes on top:

| | Classic Firearms | Century Arms |
| --- | --- | --- |
| Cards | `.products-grid .item` (custom `product-card` theme) | `li.product-item` (stock Magento) |
| Per page | 24 | 20 |
| Pagination | `?p=N` | `?p=N` |
| Images | `/media/catalog/product/cache/…` | same |

So: a base class with overridable selectors, the fourth time that shape has
paid.

**The catch, and it is a real one. Classic Firearms disallows its own
pagination.** Their robots.txt carries `Disallow: /*?p=` with an `Allow:` only
for `/news`, so page 2 of a category is off limits — 24 listings per section is
all the category pages can honestly give. Three routes past it were checked:

- `?product_list_limit=96` **is** allowed by robots, and is **not honored** by
  the site: it returns 24 cards either way. Dead end.
- Their sitemap index is declared in robots.txt and product pages are allowed,
  including `sitemap_longguns.xml.gz`, `sitemap_handguns.xml.gz` and
  `sitemap_firearms.xml.gz`. The sanctioned route to the whole catalog, at one
  request per product and a mixed bag to filter, since those files carry modern
  AR-15s alongside the surplus.
- **Better than either, and the next thing to do for this site: their caliber
  facets are paths, not query strings.**
  `/firearms/rifles/military-surplus/30_06/` is 19 rifles and needs no query
  string at all, so it is allowed as it stands. Walking those would reach most
  of the catalog well within the rules and at a fraction of the sitemap's cost.

Century Arms allowed `?p=` and needed none of this, which was the argument for
pairing them. It was dropped for an unrelated reason; see below.

| # | Site | Sections read | Status |
| --- | --- | --- | --- |
| — | **Classic Firearms** | `/firearms/rifles/military-surplus/`, `/firearms/handguns/military-surplus/`, `/firearms/c-and-r-eligible/` | **Shipped, facet-walked.** Their robots.txt bars `?p=`, so each section is read one caliber facet at a time. A live run returned **122 listings from the rifle section** rather than the 24 a single page can show — every one with a price, a gallery and a description, all from their JSON-LD |
| — | **Apex Gun Parts** | `/parts-kits.html` | **Shipped, and not from this group.** Added by the parts-kit push; the base class took it with no selector overrides at all. Their robots.txt is served empty, so ordinary `?p=N` pagination is permitted and the facet walk is not needed. Six pages, 102 listings |
| — | ~~Century Arms~~ | `/surplus-corner/firearms` | **Dropped: dealer-only.** Written, run against the live site, and backed out — the same call as Arms Unlimited, for a different reason. Seventeen of the first twenty listings have no public price and about fifteen are modern commercial stock. Its 31 listings were deleted from the database |

**What reading the cards changed.** This group was recommended as "two sites,
one platform, and one of them is the most-visited on the list". Half of that
survived contact:

- **Classic Firearms is everything hoped for.** Their product pages carry
  schema.org `Product` JSON-LD — name, SKU, price, availability, description and
  original-resolution images — so the base class reads structured data first and
  the markup only as a fallback. That is the opposite of the other three base
  classes and is the right way round wherever a shop publishes it.
- **Century Arms turned out not to be worth having, and was removed.** Of the
  first twenty listings, seventeen say "DEALER LOGIN REQUIRED TO PURCHASE"
  where a price would be, and roughly fifteen are modern commercial stock —
  Antonio Zoli over-unders, an Armalite M15, a row of Arminius .38 revolvers.
  The three with prices are the three that are genuinely old. It was built,
  scanned once, and then the scraper and its 31 listings were deleted.

  Being on a platform already supported is a statement about cost, not value.
  This is the fourth time — Arms Unlimited, Edelweiss Arms, Century Arms,
  Impact Guns — so the check is now written into the README: read twenty cards
  and count how many carry a price, how many are surplus and **how many are in
  stock**, *before* writing the subclass. The third of those was added when
  Edelweiss was finally measured rather than assumed: it is not price-less, it
  is stock-less, and a scraper would have imported a hundred sold listings that
  never change again.

**Three things the build cost, worth not repeating.**

1. **Guessing category URLs cost two 404s.** `/firearms/curio-relic/` and
   `/firearms/handguns/surplus-handguns/` are the obvious names for those
   sections and neither exists. The real ones are in the site's own navigation.
2. **The obvious external key was the wrong one.** Classic Firearms' cards carry
   a `data-product-id` — on a financing widget that appears on in-stock products
   and not on sold-out ones. Keying on it would have made a rifle selling out
   look like one listing de-listed and a different one arriving. Only Magento's
   own `product-item-info_<n>` wrapper counts.
3. **Their cents live in their own element.** `$1599<span
   class="decimal">99</span>` reads as "$1599 99" and parses to $1599.00, while
   the JSON-LD says 1599.99 — a phantom price change on every re-scan that
   skipped the detail fetch. Removing the cents by *text* is the trap after
   that: "$1599 99" minus the first "99" is "$15 9", which parses to $15.99.

#### Group E — Wix · **not a group**

Filed as three sites on one platform needing the browser. Measured, it is one
site worth having, and no browser is needed for it.

**The browser part was wrong.** Wix renders client-side, which is true of the
*rendering* and not of the data: a Wix Stores page embeds its whole catalog as
JSON in the HTML for search engines. Surplus Defense's `/all-products` carries
a `productsWithMetaData` blob with the product id, name, price, SKU,
`isInStock`, a "SOLD" ribbon, the URL slug and the media URLs — 20 products of
a stated `totalCount` of 58, so it pages, but plain HTTP reaches all of it.

**The group part was wrong too.** Being on Wix says nothing about having a
shop:

| Site | What it actually is |
| --- | --- |
| **Surplus Defense** | A real Wix Store. Embedded catalog JSON, 58 products, genuine surplus — a Krag-Jorgensen and a Type 14 Nambu holster on the first page. **Worth building** |
| The Mosin Crate | `/shop-1` is a Wix Pro Gallery, not a store: 71 dollar amounts on the page and the first is the shipping table. No catalog blob |
| Pasadena Pawn and Gun | Also a Pro Gallery, and the prices are **in the image filenames** — `Savage Model 1899 Takedown Rifle – .300 Savage - Frank 30__$975__.jpg`. No product ids, no stock, no product pages. Their navigation is Glock, Taurus, Canik and Sig, so it is a modern shop besides |

#### Browser-backed fetching — no longer the leverage it looked like

This section used to name three sites blocked on the *same missing piece*, and
call building it the best remaining work. Two of the three have since shipped
with no browser involved, which is worth recording as a finding rather than
quietly editing away.

| Site | What was said | What was true |
| --- | --- | --- |
| J&G Sales | Catalog rendered client-side | It is. The same WordPress install publishes the WooCommerce Store API — the whole catalog as JSON. **Shipped** |
| SARCO, Inc. | Catalog rendered client-side | It is. The Searchanise widget that draws the grid reads a public JSON API, key in the page source. 429 of its 512 firearms, in nine requests. **Shipped** |
| ~~DK Firearms~~ | Cloudflare answers plain HTTP with 403 | Still true. **Dropped** — see above |

**The finding: "the catalog is not in the HTML" says nothing about whether a
browser is needed.** A client-side grid has to get its products from
*somewhere*, and that somewhere is an HTTP endpoint the page itself will tell
you about. Both of these took under an hour to find — a `grep` for the widget
script, and one request to the API it names — against an estimated multi-day
build for browser-backed fetching. **Look for the endpoint before reaching for
Chrome.**

What is left, then, is not a mechanism blocking three sites. It is one site,
and a browser may not unblock it: DK Firearms is a Cloudflare challenge rather
than a rendering problem, and headless Chrome does not reliably pass one.
Getting past it is bot-check circumvention rather than scraping, which is why
it now sits at the bottom of Group A rather than at the top of a plan. The
Wix sites need no browser either (Group E), and Royal Tiger — the one site that
genuinely does — already has `app/scrapers/browser.py` to itself.

Build browser-backed `get_text()` when a site turns up that actually needs it.
Right now none does.

#### Group Z — refused a plain request

Neither could be identified without a browser, which is itself the finding.

| Site | Entry URL | What happened |
| --- | --- | --- |
| Liberty Tree Collectors | https://www.libertytreecollectors.com/Rifles-C&R-c179758763 | 403. Note the literal `&` in that URL |
| Fernwood Armory | https://www.fernwoodarmory.com/militarysurplus.html | 403 behind Cloudflare. Static HTML underneath, so likely similar in shape to Empire Arms |

#### Group F — built

| Site | Entry URL | Platform | Status |
| --- | --- | --- | --- |
| Royal Tiger Imports | https://royaltigerimports.com/ | WooCommerce / Elementor | **Built** — browser-driven; infinite scroll, Load More and pagination |
| Empire Arms | https://www.empirearms.com/ | Static HTML | **Built** — two catalog pages, and the "New Stuff" lists its email links (2026-11-23) |
| [Hunter's Lodge](https://www.hunterslodge.com/) | https://www.hunterslodge.com/ | Scanned flyer image | **Built** — OCR; see below |

#### Hunter's Lodge — the OCR case — **Built**

Hunter's Lodge does not publish an HTML catalog. It posts a **scanned flyer
image** that is replaced every couple of months, with a small block of text
above it giving the month and year. Everything the site sells for that period is
inside that one picture.

Implemented as `app/scrapers/hunters_lodge.py` (the vendor) and
`app/scrapers/flyer.py` (the reusable flyer machinery).

- [x] **Change detection, not crawling.** A scan checks the flyer's Wix media
      id and the month/year above it. If neither has moved, the run finishes in
      one request having read nothing — measured at 0.19s against the live
      site. Cadence defaults to **weekly**.
- [x] **OCR the flyer** once it does change. Tesseract, via `pytesseract`.
- [x] **Segment the flyer** so each product is its own item. Done by cutting on
      the page's *rules*, not its whitespace: an advertisement is inked edge to
      edge, and on the real page not one of its 4813 pixel columns is blank, so
      a classic XY-cut finds nothing to split.
- [x] **Title and description come from the OCR** of that listing's own block.
- [x] **The photo is a crop of the flyer**, padded, upscaled when small (capped
      at 3x, which is the point past which enlarging only magnifies the paper
      grain), and stored as PNG rather than JPEG — these are crops of an
      already-compressed scan, and small text is what JPEG is worst at.

Platform work this needed, all of it now in place:

- [x] OCR dependency: `pytesseract` in `requirements.txt`, `tesseract-ocr` in
      both installers. The import is lazy and the site reports a clear error
      when it is missing, so a machine without OCR runs everything else.
- [x] Image *derivation*: `ScrapedItem.generated_images` carries `(key, bytes)`,
      and `ImageStore.store_bytes()` writes them with the same layout, naming
      and thumbnailing as a download.
- [x] A stable `external_key`: `<wix-media-id>-<issue>-<NNN>`. Both signals are
      used, so a vendor who re-uploads the same image under a new issue is
      treated as having published something new.
- [x] `ScrapeContext.report_unchanged()`, because "I checked and there is
      nothing new" is not the same statement as "the catalog is empty" — and
      without the distinction an unchanged flyer would de-list the whole site.

**Measured accuracy, honestly.** Against the real July 2026 flyer this recovers
22 listings with names and prices. That is most of the page but not all of it,
and a few listings take a neighboring panel's price. Every listing carries the
crop it was read from and keeps the raw OCR text as its description, so the
source is always one click away.

- [x] **Panel-bounded listings.** Side-by-side panels within one half of the
      page were read interleaved, so a product quoted its neighbor's price —
      the CZ 50/70 pistol kit came out at the Turkish Mauser's $322.88. The
      page is now cut recursively on its own rules and a panel boundary ends a
      listing, while still letting a heading cross the single rule the flyer
      draws between a name and its description.
- [x] **Whole product names.** The flyer breaks a name over as many lines as it
      needs — "S&W" / "K-FRAME," / "SNUB-NOSE" / "REVOLVER KITS" — and only the
      last line was kept. A run of heading lines is now one name.
- [x] **Heading attachment.** Four faults, found by measuring rather than
      squinting — the metric is "does this title begin with a product name",
      which took the reader from 60% to **88%** (23 of 26 listings):
      1. A name is set *on* the rule beneath the panel above it, so assigning
         a line to a panel by its midpoint put it in the gap and it belonged to
         neither. Panels are now assigned by area of overlap, with the nearest
         panel below as a fallback.
      2. A group that ended without a price was discarded — and it is almost
         always a name looking for one. The heading lines are now carried into
         the next listing, which is what fixed titles reading "needs TLC" and
         "frame for".
      3. A bulleted line is a product and anything above it is the section
         header it sits under, so "OLE ZEKE'S TREASURES" was taking the title
         of the first item beneath it.
      4. Every product here is named in capitals, so lower-case words in front
         of the first capitalized one leaked in from a neighbor: "Swedish
         steel. GAHENDRA MARTINI RIFLE".
- [x] **Content-versioned photo URLs.** `/items/<id>/photos/<id>` is built from
      two reused database ids, so the same URL could come to hold different
      content — and did, every time a site was cleared and re-scanned. The URL
      now carries a `?v=` token derived from the stored file, so changed
      content is a changed URL.
- [x] **Bulleted lists survive OCR losing the bullet**, and the price is taken
      as the first amount in a listing rather than the largest — the order the
      page is written in. 26 to 30 listings, and the prices that were borrowed
      from a neighbor are the item's own.
- [ ] **The last three.** "1903 TURKISH CONTRACT MAUSERS", "WW2 ENFIELD NO1 MK2
      PARTS KITS" and "CZ 52 SEMI AUTO ASSAULT RIFLES" still take their title
      from their own prose. In each case the heading is on the far side of a
      *column* boundary from its body, which is the one boundary nothing is
      allowed to cross — and for good reason, since crossing it is what made a
      product quote its neighbor's price. Worth revisiting only with a way to
      tell the two cases apart.
- [x] **Confidence handling — Done.** Each price word keeps tesseract's
      confidence (`TextLine.price_confidence`), and a listing carries the
      confidence of the word its price came from. Below `DOUBTFUL_PRICE` (80)
      the price is **withheld** — the listing reads "call for price" — and the
      scan warns with the figure that was read, so it finishes PARTIAL for
      somebody to check against the flyer. Measured on the September 2026
      flyer: 28 of 29 prices read at 92–96, and one ("COLT PP .38 FRAMES",
      $29) at 40, with nothing in between.
- [x] **Mail a new flyer the moment it is read — Done.** `app/services/flyer_alert.py`.
      A scan that stores listings under a flyer signature not yet in
      `flyer_notices` (migration 0040) mails every reader the whole flyer —
      each listing with its crop from the scan — and records the signature so
      it is never sent twice. A PARTIAL read still sends and says so; a FAILED
      one sends nothing, and an unchanged flyer stores nothing and never
      reaches the mailer. Readers whose digest names its sites and leaves
      Hunter's Lodge out are skipped. The site is now checked **daily** rather
      than weekly: the scraper's default changed, and migration 0040 moves an
      existing row from the old weekly default (a cadence someone chose on
      purpose is left alone). Only active listings count, so the previous
      flyer, de-listed by the same scan, is never news again. Any scraper can
      opt in with `announces_new_catalog` and a `catalog_signature()`.

**Supporting work this implies**

- [x] **Done** — Support for scrapers that generate their own images rather
  than downloading them by URL. `ScrapedItem.generated_images` plus
  `ImageStore.store_bytes()`; used by Hunter's Lodge and available to any other
  flyer- or PDF-based vendor.
- [x] **Done** — Reusable platform base classes. What was planned as
  WooCommerce and Shopify became ten: WooCommerce (HTML and the Store API),
  BigCommerce, Shopify (`/products.json`), Magento, PrestaShop, Wix Stores,
  Searchanise, Algolia and Hostinger's website builder (2026-12-03). A site on any of them is a subclass of a few lines.
- [x] **Dropped** — A `Shift4ShopScraper` for **Group D**. The `-cNNNNNNNNN`
  URLs that suggested Shift4Shop belonged to an OpenCart shop; Joe Salter is
  read that way, and the other site did not survive measurement.
- [x] **Done** — Per-site `robots.txt` awareness and pacing. Every request asks
  robots.txt first, a published `Crawl-delay` is honored per host, and each
  scraper sets its own `min_request_delay` on top of the global one. A 429 or a
  refusal rests the host (`app/services/cooldown.py`).
- [x] **Done** — Detect when a site's markup changes. The canary
  (`app/services/canary.py`) runs each scraper for a few listings on a
  schedule and reports a shop that stops answering or stops parsing, and a
  scan that reads nothing de-lists nothing. **And a scan that would de-list
  more than 30% of a site's active listings de-lists none of them**, finishing
  PARTIAL with a warning that says how many and how to accept it
  (`cli.py scan --site <slug> --accept-delist`, and since 2026-10-19 **Scan
  and accept de-listing** on the site's card, shown only after a scan held
  back, confirmed first and written to the audit log. Asked for when Clyde
  Armory dropped 27 of its 45 listings, which the CLI de-listed that day). The
  threshold was measured:
  across 42 dev scans that de-listed anything, none above 13% was an ordinary
  sell-through — the larger ones were the J&G Sales outage (100%) and scraper
  rewrites (Legacy 50%, Royal Tiger 40%). Sites under 20 listings are not
  guarded, and Hunter's Lodge is exempt (`max_delist_share = None`) because
  each new flyer replaces its whole catalog.
- [x] **Done** — A per-site scraper self-test: `make scan site=<slug> dry=1`
  (or `cli.py scan --site <slug> --dry-run --limit N`). Reads the first N
  listings through the same `ScrapeContext` a scan uses and prints each one's
  price, key, photos, category and the bucket the classifier puts it in, plus
  any warning that would make a real scan PARTIAL. Stores nothing.

---

## 2. Packaging and distribution

### Debian packages and a PPA — **Shipped** for Resolute

Production runs from it: `ppa:bceverly/milsurp`, installed with `apt` on the
home VM since September 2026.

- `debian/` packaging: `control`, `rules`, generated `changelog`, `postinst`,
  `postrm`, the systemd units and the prune and canary timers.
- Install layout matching `scripts/install-production.sh`: `/opt/milsurp`,
  `/etc/milsurp`, the `milsurp` service account.
- `postinst` applies outstanding migrations before it starts the service, so
  an upgrade migrates the database.
- **Release trigger:** a `v1.2.3.4` tag runs `.github/workflows/release.yml`,
  which builds the frontend, vendors the Python wheels, builds and signs the
  source package, verifies the binary installs, and `dput`s the source to
  Launchpad. The tag must match `pyproject.toml`.
- **If an upload does not appear on Launchpad**, re-run the "Publish to
  Launchpad" job. 3.0.0.1 was uploaded cleanly by `dput` and never reached the
  queue; the same signed files went through on the second attempt.
- **Still planned:** other Ubuntu series. `scripts/build-deb.sh` builds for the
  series it runs on, because the vendored wheels have to match the target's
  Python ABI, so each further series needs a build per series rather than a
  second changelog line.

## 3. Application features

### Search and discovery

#### Saved searches, and a per-search email — **Shipped**

Name a set of browse filters, see them listed, run one, and have its results
mailed with your digest. Requested, specced here, and built.

**A saved search is the browse page's own query string under a name.** Not a
column per filter: the filter set has grown four times already and a column
each means a migration each time. So `saved_searches` is `(user_id, name,
query, sort, email_enabled, email_item_limit)` and "run this search" is a link
to `/?<query>` — there is no second search implementation to drift from the
first.

**The query is validated when it is saved, not when it is sent.** A saved
search runs unattended every morning, so a row that has rotted into an unknown
parameter would otherwise mail an empty result with nobody there to see the
error. `services.search.parse_query` refuses an unknown parameter, an unknown
sort, a non-numeric price or an unknown type at save time, with a 400 in front
of the person who can fix it. It is also what canonicalizes the stored form —
sorted, with the paging parameters dropped — so two searches built by the same
clicks in a different order are one search, and so an email is never silently
capped at whatever page size the user happened to be on.

**"Send now", per search.** Each card has a button that mails that one search
immediately. It is **out of band**: it touches neither `next_send_at` nor
`last_digest_cutoff`, because pressing it is not the daily digest arriving
early and must not make the next real one skip what it covered. It ignores
`email_enabled` too — "send this every day" and "send it to me now" are
different questions, and seeing what a search would mail before committing to
the daily one is most of why the button is there. A search matching nothing
sends nothing and says so on the page; an empty email is worse than a line of
text on the screen the button is on.

**The email is capped and the run is not.** The cap is a per-search dropdown
(5, 10, 20, 30, 50, 100) on the saved-searches page; opening a search shows
everything it matches. It sends **the whole result set, capped** — not "what is
new since last time". A saved search is a standing question and its answer is
what matches today; the digest's other two sections are about change and this
one deliberately is not. Where the cap bites, the section says so — "Showing 5
of 12 matches — see them all" — and links to the search.

**The sort is part of the search and the email is in it.** `search.run` applies
the saved sort and the rows are rendered in the order it returned them. An
email assembled by grouping or re-filtering a list it already had would come
out in whatever order the second query chose, which is the failure this was
most likely to have.

**Its rows link to our own item page, not to the vendor.** That is what was
asked for and it is the better link: the item page carries the price history,
the full gallery and a "View on vendor site" button, so the vendor is one more
click rather than the only destination. Titles are truncated at 80 characters
and descriptions at 160, on a word boundary, with a real "…".

**What it cost elsewhere.** `SORTS`, `apply_filters` and the search-term parsing
moved out of `api/items.py` into `services/search.py`. They had one caller and
now have two, and the two have to agree exactly — a saved search that returned
one set of listings in the browser and another in the email would be worse than
no saved search at all.

**Two things deliberately not done.** There is no sharing and no approval step:
a saved search is the user's own, every route is scoped to the current user,
and somebody else's id answers 404 rather than 403. And a saved search is *not*
scoped by the digest's site selection — one that names its sites says so in its
query, and one that does not is asking about the whole catalog on purpose. A
user with no sites selected but a mailing saved search now gets a digest, where
before they got nothing.

#### The rest of the search work

- **Shipped** — A substring index for the search box, on **both** engines.
  Migration 0034, a generated `items.search_document` column, `pg_trgm` on
  PostgreSQL and an FTS5 trigram table on SQLite. Measured over 11,038
  listings: **43-190ms per query before, 4.5-6x faster overall**, with the
  common single-term queries 10-80x — and **0 differences in the answers**
  across 39 queries on PostgreSQL and 28 on SQLite.

  **The roadmap asked for FTS5 and FTS5 was the wrong answer**, which the
  measurement said before any of it was written. A word index tokenizes, and
  this catalog tokenizes badly: `M1911A1` is one token, so searching "1911"
  lost 86 listings; `K98k` is one token, so "k98" lost 59; "8mm" lost 108. And
  `S&W` reduces under PostgreSQL's English configuration to the single token
  `w`, which returned **1,736 listings instead of 211**. Token search cannot
  match inside a word, and matching inside a word is exactly what this search
  box has always promised.

  So: trigram indexes, which **accelerate the existing semantics instead of
  changing them**. Both engines have one natively — `gin_trgm_ops` serves
  `ILIKE '%x%'` directly, and FTS5's `trigram` tokenizer does the same for
  substrings — so the two dialects differ in how the index is asked, never in
  what it answers.

  **One document, not six indexes.** The six searched fields are concatenated
  into a generated column, joined by a **newline**, which is the detail that
  makes this equivalent rather than merely similar: a space would let the
  phrase "germany rifle" match a listing whose country is Germany and whose
  category is Rifle, and neither field contains the phrase. A newline cannot be
  typed into the search box.

  Three things found by measuring rather than reasoning:

  * **Two-character terms take the old path on purpose.** A trigram index
    cannot serve them, and PostgreSQL will *try* — scanning the GIN index,
    narrowing nothing, rechecking every row it visited, at 91ms against 47ms
    for the plain scan. On SQLite it is worse than slow: FTS5 indexes nothing
    shorter than a trigram, so a two-character MATCH returns **nothing at all**.
  * **The first SQLite version was wrong in a way only a corpus test finds.**
    Both terms of a two-word query carried the same bind parameter name, so the
    second overwrote the first and "mosin german" executed as "german AND
    german". Building the subquery through SQLAlchemy rather than `text()`
    gives each clause its own anonymous bind.
  * **The column has to be unwritable.** Mapped as an ordinary column it went
    into every INSERT, which a generated column refuses outright — 239 failing
    tests. `FetchedValue` is what says the database owns it.

  Degrades rather than breaks. A database between installing the release and
  running its migration, or a PostgreSQL whose role may not `CREATE EXTENSION
  pg_trgm`, falls back to the original six-column scan — which is the old
  behavior exactly, and therefore a safe thing to land on rather than an error
  to raise.
- **Shipped** — Price filter in the browse rail: a histogram, two handles and
  two number boxes. The roadmap line asked for a slider "rather than free-text
  min/max" and was wrong about the starting point — **there was no price
  control on screen at all.** `min_price` and `max_price` have been on the API
  since the beginning and nothing in the rail ever set them.

  **The scale is logarithmic, and that is the whole reason it works.** This
  catalog runs from a $2 clip pouch to a $750,000 Gatling gun, so on a linear
  axis every listing but a handful lands in the first column of the histogram
  and the first pixel of the track. Log-spaced, the shape is legible: a clean
  peak between $242 and $708 holding 3,582 of the 10,900 priced listings, with
  the tail visible and not dominating. The handles move linearly in pixels
  while the value moves by ratio, which is how prices are compared — $200 to
  $400 is the same kind of step as $2,000 to $4,000.

  **The histogram ignores the price filter itself**, for the reason the kind
  facet ignores the kind — and more sharply, because this one is a slider.
  Shaped by its own setting it would redraw as only the slice you chose, and
  there would be nothing left on screen to widen back towards.

  Native `<input type="range">`, two of them on one track, because a
  hand-rolled slider is a keyboard trap waiting to happen and these arrive with
  arrow keys, Home/End and a screen-reader contract already written. The number
  boxes stay and stay authoritative: they take a figure somebody already has in
  mind, and the slider is a faster way to the same two values rather than a
  replacement. Dragging commits on release, not per pixel.

  Three smaller decisions, each because the obvious version misleads. A handle
  at the end of the track means *no bound* rather than "the cheapest listing in
  the catalog today". Values are rounded to something a person would type —
  $417.8231 makes the box look broken — on a step that grows with the number.
  And listings with no price at all are counted in the note rather than
  silently excluded, because "call for price" is common in the trade and any
  range sets them aside.
- **Shipped** — "Similar listings" on the detail page. The price spectrum
  above it answers "is this a good deal?" and stopped one step short: it says
  *cheaper than 8% of them* and offered no way to reach the them, so a reader
  told their rifle was dear had to retype the model into the search box.

  **Graded, not boolean**, and every row says which band it came in on — the
  same model and cartridge, the same model in another cartridge, the same
  cartridge from the same country, the same cartridge. A list that mixed the
  same rifle at another vendor with a different rifle in the same round,
  unlabeled, would be worse than useful. The order is the value order, and the
  cartridge is the spine: it is nearly always stated, nearly always right, and
  a buyer will not cross it, so country and maker only ever narrow within it.

  Two things it took measuring to get right:

  * **The bands exclude each other in SQL**, rather than being deduplicated
    afterwards. They are nested by nature — every "same gun" row is also a
    "same cartridge" row — so a row the closest band's LIMIT cut off turned up
    in the next one wearing the wrong label: twelve K98ks and a limit of ten
    produced two K98ks announced as "the same model, another cartridge".
  * **Two slots are held back for the wider bands.** 3,978 of 8,690 active
    firearms — 46% — sit in a model-and-cartridge group of nine or more, so
    without it the list is *entirely* the same gun on nearly half the catalog.
    Held back rather than fixed: a gun nothing else resembles still gets a full
    list. A CZ75 page now offers six CZ75s by price and then a CZ85 and a
    CZ75BD.

  Accessories are excluded wholesale rather than band by band — a bayonet that
  fits an 8mm Mauser is not an alternative to the rifle, and the cartridge on
  it is the rifle's anyway.

### Upgrades and accessories for the guns you own — **Slices 1 and 2 shipped** 2026-10-27 and 2026-10-28

Asked for on 2026-10-27: "if i put my firearms in the system, it sure would be
cool to have the system provide me a single click link to upgrades and
accessories (magazines for pistols, speedloaders for revolvers, etc.) ... it
wouldn't have to be perfect but if it was say 80% close and had some
additional false positives, i still think it would be useful."

**Where it starts.** The collection's "For your guns" view
(`app/services/foryourguns.py`) already matches what is for sale to each owned
gun -- ammunition and clips by caliber, parts and accessories by the armory's
spellings of its model. The matching works; the supply does not. The shops
read are gun shops, and the accessory sections read are surplus parts and
bayonets, so magazines, speedloaders, holsters and grips almost never appear.

**Three layers, cheapest first.**

1. **Search links -- Shipped (slice 1).** Under each owned gun, one-click
   links to the stores' own search for that gun and the kind of accessory its
   kind of gun takes: magazines, holsters, grips and sights, and parts for a
   pistol; speedloaders and moon clips for a revolver; magazines, slings and
   scope mounts for a rifle; chokes for a shotgun. Nothing is scraped -- it is
   a link the reader follows -- so a store that blocks the scanner (Brownells
   at times, MidwayUSA) can still be linked, and the results are the store's
   own and current. Stores: GunMag Warehouse (asked for by name: "typically
   where i find magazines at the lowest prices"), Brownells, MidwayUSA,
   Primary Arms and Numrich Gun Parts. See `app/services/shoplinks.py`.
2. **What fits, from the stores that say so -- Shipped 2026-10-28
   (`app/services/fitting.py`, migration 0086).** The plan here was to read the
   accessory sections of shops already scanned and match their titles; the
   layer-3 survey found better: stores whose records name the guns a product
   fits. **GunMag Warehouse**'s Algolia records carry `compatible_firearm`
   ("Glock 17, Glock 19, Glock 26, ... Shadow Systems CR920"), so it is asked
   about each model in readers' collections, one query each; **Speed Beez**'s
   WooCommerce "Gun Model" attribute names revolvers ("GP100 -- .357, 6
   Shot"). Each store line goes through the armory's own matcher, so "S&W M&P
   9" is our M&P9. Kept in `accessory_offers`, apart from the browse catalog;
   refreshed daily by the scheduler (and `cli.py fitting-refresh`); shown on
   "For your guns" as "Magazines and speedloaders that fit". Measured on
   production: 54 GunMag offers for the guns in its collections, the Beretta
   92FS alone with Mec-Gar, KCI and factory magazines. The gun-family table
   below stays planned: a store's own fit list makes it unnecessary for these.
   *Earlier plan, superseded:* The scrapers
   already work there: Primary Arms (its item API carries structured fields),
   KY Gun Co (its Typesense records carry brand and caliber), Botach, and the
   surplus magazines and parts at Sarco and AIM Surplus.
3. **Specialists whose catalogs are organized by fit -- measured 2026-10-28.**
   GunMag Warehouse and Speed Beez are now read (above). The rest, by how
   fit is stated: **Mec-Gar** (WooCommerce, 177; "Firearm Make" attribute, the
   model only in the title), **5-Star Firearms** (BigCommerce, ~30 speedloaders;
   a "Compatibility:" list by maker on each product page), **Apex Tactical**
   (Magento; categories are the gun), **ProMag** (BigCommerce; categories by
   maker), **Numrich Gun Parts** (Miva, ~300,000 parts filed under model pages,
   no prices in the listing HTML), **Hogue** (Magento, title only, ten-second
   delay), **Crimson Trace** (its fit filter is a robots-disallowed `prefn`
   URL). Not viable: HKS (a fit chart, no store), Check-Mate (no retail
   catalog), KCI USA (no answer). Next in line: Mec-Gar and 5-Star. Earlier
   note: Their products are already filed by the gun they fit, which is
   worth far more than reading titles. Revolvers: HKS and 5-Star / Speed Beez
   speedloaders, by frame and caliber. Magazines: GunMag Warehouse (Magento
   with an Algolia index, as at Silencer Central -- readable the same way),
   Mec-Gar, ProMag, Check-Mate, KCI. Surplus parts: Numrich Gun Parts, filed
   by model and schematic, Mosins and Mausers and M1s included -- probably the
   best fit for this application. Grips, lasers, triggers: Hogue, Crimson
   Trace, Apex Tactical. Holsters: Galco, DeSantis (fit per model, but
   enormous catalogs). Brownells, MidwayUSA and OpticsPlanet were blocked when
   the suppressor survey measured them.

**Design points for layers 2 and 3.**

* **Families, not models.** The 80% depends on knowing that a Glock 17
  magazine fits a 19 and a 26, that a K-frame speedloader fits a Model 10 and
  a Model 64, that any single-stack .45 magazine fits a Government Model. A
  small table of fit families in the armory -- keyed by model and caliber --
  does most of it; matching the exact model in a title alone misses most.
* **Accessories are not the browse catalog.** These catalogs run to tens of
  thousands of products; filed as listings they would swamp the gun Types and
  the counts. A separate accessory table with its fit, or keeping only what
  fits a model somebody owns.
* **A revolver needs caliber and cylinder count, not just frame.** A
  six-shot K-frame .38 loader does not fit a seven-shot 686+.
* **A shop's own fit field beats its title** wherever one exists (Shopify
  tags, a search facet for "compatible model").

### Watchlists and notifications

#### Want lists — **Shipped** 2026-09-30

People think in wants rather than filters: "an Inland M1 Carbine, not
refinished, under $1,400". The browse page could already express all of that
(the price slider is the ceiling, the collector details below are the rest) and
a saved search could remember it. What it could not do was interrupt anybody:
it waited for the digest, and a surplus bargain that waits a day is usually
sold.

So a saved search has a second switch, **"Alert me the moment one appears"**
(`saved_searches.alert_instantly`, migration 0049). On every scheduler tick
each such search is asked what matches it now that has a reason to be news:
first seen, reduced, or back in stock *since the alert was switched on*. Three
decisions carry it, each tested in `test_wantlist.py`:

- **Never the backlog.** Switching the alert on stamps `alert_since`, so the
  forty listings already matching (the ones the search page already shows) are
  not mailed at once.
- **Once per listing.** `saved_search_alerts` records what each search has
  announced, so a rifle reduced twice under the ceiling is one message. Every
  fresh match is marked, not only the ten a message shows, and the ids marked
  are the ones the message was built from, so a listing arriving between the
  send and the mark is still news next tick.
- **Only what is for sale.** A saved search may ask for sold listings as a
  research question; an alert about one would announce something nobody can buy.

A reduction counts only when it is a *drop*: a price that rises and stays in
range is not news. Email and push go out together, and either one counts as
delivered, as for a watch alert.

- **Shipped** — Per-user watchlist: star a listing, hear when its price moves
  or it sells, and name the price you would pay. A monitor you have to visit is
  half a monitor, and this is the half that was missing — the catalog could say
  what was on the shelves and whether a price was good, but not "tell me when
  *that one* moves", which is the question somebody has about the rifle they
  have decided they want and will not pay this week's price for.

  **What counts as news is defined once**, in `services/watchlist.py`, and used
  by both the digest that mails it and the page that shows it — two copies of
  that rule would disagree eventually, and the disagreement would be silent.
  Sold and de-listed outrank everything, then a target reached, then ordinary
  movement.

  **A target is a promise to stay quiet.** Naming $700 means "do not tell me
  until then", so a rifle drifting $900 → $925 says nothing — while a sale
  still does, because that is about whether there is a rifle at all rather than
  what it costs.

  It reuses the digest's own `since` watermark rather than storing a last-
  notified price. A second clock is one more thing to keep wound, and it would
  disagree with the digest's the first time an email failed to send.

  The star is a *state*, not an event: `PUT` rather than `POST`, so clicking
  twice leaves one watch, and the same call sets a target on something already
  starred. The watch travels on the item detail response rather than being
  fetched separately, so it paints in its true state — a second request means
  an empty star for a moment on a listing somebody is watching, which reads as
  having lost the watch.

  A watchlist is now reason enough to send a digest on its own: somebody
  following one rifle and no sites at all has asked a narrower question, not a
  smaller one. The section goes first in the email, above new listings and
  price reductions — those are the catalog talking, this is the answer to
  something the reader asked.
- **Shipped** — Price-target alerts that do not wait for the digest. A rifle
  reaching $700 an hour after the daily digest sends was news twenty-three
  hours later, and on a shelf where one rifle is one rifle that is often too
  late. Opt-in per watch, and offered only where a target is named: "tell me
  the moment it reaches nothing" is not a request.

  **The alert itself fetches nothing.** It reads the database on every
  scheduler tick (60s) and mails what it finds, so it is exactly as fresh as
  the price it reads. On its own that halved the worst case — from about 48
  hours (a day for a scan to notice, a day for a digest to mail) to about 24 —
  and the entry below closes most of the rest by re-reading watched listings
  every two hours instead of waiting for their catalog scan.
- **Shipped** — Watched listings are re-read on their own clock, every two
  hours, against catalogs scanned once a day. A watchlist is tens of listings,
  so this is a few requests an hour against shops that take thousands during a
  single scan — the cost is negligible *because it is one page per listing*.

  **The expensive part turned out not to be needed.** The plan was a
  single-product price parse per platform, nine of them. What the shops
  actually needed was **three generic layers on the base class**, because what
  a shop publishes depends on its *theme* rather than its platform — six
  BigCommerce shops publish schema.org and a seventh publishes only a meta tag,
  and Royal Tiger is not registered as a WooCommerce shop at all yet serves
  WooCommerce product pages.

  | layer | shops |
  |---|---|
  | schema.org `Product`/`Offer` | 12 |
  | Shopify per-product `.js` | +2 |
  | Open Graph / `itemprop` meta | +5 |
  | WooCommerce price markup | +3 |

  **Twenty-two of twenty-eight**, verified against a live product page from
  every shop: twenty-one matched the stored price exactly and the twenty-second
  was the poller working — Recoil Gun Works had reverted a sale after the last
  scan, and the check found $399.99 where the database still said $369.99.

  Two shops came free that were not expected. **Royal Tiger** needs a headless
  browser for its *catalog* and serves ordinary server-rendered WooCommerce
  product pages, so it can be polled over plain HTTP; **Checkpoint Charlie's**
  had merely been in cooldown during the first survey.

  **A shop that publishes nothing is skipped, not guessed at.** Those keep the
  freshness their scan gives them. Reading a price out of theme markup would
  eventually mail somebody about a rifle that is not on offer, which is worse
  than telling them a few hours late. Six are in that state, and two of them
  structurally: Hunter's Lodge has no product pages at all — its listings are
  OCR of one scanned magazine advertisement — and eBayonet is five
  hand-maintained pages of prose with no storefront behind them. AIM Surplus
  and Simpson Ltd. render their prices client-side; Empire Arms publishes
  `<font class="auto-style40">. . $695.</font>` and Joe Salter an unclassed
  `<h2>`, either of which could be parsed and neither of which could be
  trusted to keep meaning the same thing.

  **The WooCommerce layer earned its caution twice.** Royal Tiger first
  returned **$0.00** — the theme renders its header mini-cart with the very
  same CSS class, and an empty cart says zero. A zero would have read as the
  largest price drop in the catalog and been mailed to every watcher of that
  rifle. The same page also carries $29.99 and $199.99 in related-product
  headings. So the search is scoped to the product summary rather than the
  document, a zero is refused outright, and a discounted product's struck-
  through `<del>` price is passed over in favor of the `<ins>` one: reporting
  a price the shop is not charging is the one mistake that matters to somebody
  waiting on a number.

  It reads through `ScrapeContext` like everything else, so robots.txt, the
  cooldown register and the politeness delay all apply — this is now the most
  frequent thing the application does and would be the first to earn a block
  otherwise. A price it finds is stored in the same columns a scan writes, with
  a `PriceHistory` row carrying **no** `scan_run_id`: this did not happen
  during a scan, and inventing a run to point at would put a lie in the scan
  history to keep a foreign key company.

  Measured end to end against five live listings: five checked, four prices
  read and every one matching, one skipped, nothing failed.

  **The alert has its own watermark, and it is a price rather than a time.** It
  fires between digests and so cannot use `last_digest_cutoff` — without a
  memory of its own it would mail the same $650 on every scheduler tick until
  somebody bought the rifle. A price is the right shape because the question an
  alert asks is "is this a number I have not told you about", so a vendor who
  puts a price back up and drops it again has genuinely done something worth a
  second email, where a timestamp would have said "already mentioned".

  Out of band in the way "Send now" on a saved search is: it touches neither
  `next_send_at` nor `last_digest_cutoff`, because an alert is not the digest
  arriving early and moving the watermark would swallow the week's new listings
  to deliver one price. It ignores `enabled` too — that flag answers "send me a
  digest on a schedule", and asking to be told the moment a rifle hits $700 is
  a different request made per watch.

  Dispatched on the scan cadence rather than the digest one, since what makes
  an alert due is a price changing and that happens when a scan finds it. The
  watch is marked only after the send returns, so a failed email is retried on
  the next tick rather than recorded as delivered. Its subject names the
  listing and the price: "3 new listings" in a notification shade is not what
  somebody who asked to be interrupted at $700 needs to see. A sold listing is
  never alerted about — the digest carries it, but it is not a buying
  opportunity, and interrupting somebody to say they missed one is the wrong
  side of useful.
- **Fixed** — Checkpoint Charlie's, and it was never about them. The planned
  entry said to make it work or take it out, and offered three options — find a
  pace it tolerates, write to the dealer, or delete it. All three were wrong,
  because every one of them assumed the refusal had something to do with how
  much we were asking for.

  **The cause was our user agent.** They sit behind Hostinger's CDN, and the
  CDN was refusing one exact string: `X11; Linux x86_64` together with
  `Chrome/124.0.0.0`, which is the stock user agent of headless scraping
  tooling. Either half alone passed — Linux with a current Chrome was fine,
  Windows with Chrome 124 was fine — so it was a signature match, not a
  judgment about robots.

  Four measurements took it apart, and each one killed a theory:

  * **A single request was refused.** Not the tenth, not the hundredth: the
    first, with nothing before it. No pace can fix a limit that starts at one,
    which retired "find a pace it tolerates".
  * **The 429 had an empty body, no `x-powered-by` and no `x-litespeed-cache`
    header**, where the working pages had all three. It was generated at the
    edge. Their server never saw any of it, so writing to the dealer would have
    asked them about traffic they had no record of.
  * **The same URL answered 200 and 429 depending on the cache.** A cached
    category page came back 200; the identical URL with a cache-busting query
    came back 429. That is what made it look like a rate limit for months — the
    catalog was being served from cache and everything else was hitting the
    rule.
  * **Alternating user agents, seconds apart, on the same URL**: ours 429,
    Firefox 200, ours 429, Firefox 200.

  The agent now says what it is —
  `Mozilla/5.0 (compatible; MilsurpMonitor/1.0; +https://milsurpmonitor.com)`.
  Honest, it cannot go stale the way a pinned browser version does, and it
  gives a vendor something to allow or refuse deliberately and an address to
  complain to. **Verified against all 28 shops with the canary before the
  change was made**: every one answered, and Checkpoint Charlie's went from
  `RESTING` to `ok 3 in 1.3s`.

  `backend/tests/test_user_agent.py` pins it, including the sample config —
  which sets the value explicitly, so an installation copying it would get
  whatever that line says whatever the code default is.
- **Shipped** — Read Checkpoint Charlie's detail through the WooCommerce Store
  API instead of their product pages. A WooCommerce card already carries the
  product id — it is the `post-N` class the external key is built from — so a
  whole page of listings can be filled in with one `?include=` request instead
  of one product page each. `store_api_details = True` on a scraper turns it
  on; `WooCommerceScraper._detailed()` asks the batch first and falls back to
  the old path for anything it cannot answer.

  Measured against the live site, one section, the same twelve listings:

  | | requests | time | median description | images |
  | --- | --- | --- | --- | --- |
  | product pages | 13 | 89.9s | 143 | 152 |
  | **Store API** | **2** | **7.9s** | **399** | 152 |

  **The description is the part worth noticing, not the speed.** The prose these
  shops write lives in WooCommerce's *short* description, and the theme renders
  only part of it above the fold — so every description scraped from a product
  page has been quietly losing most of its text, on every WooCommerce vendor in
  the list, for as long as this has run. The scraper now takes whichever of the
  two fields is longer, which is the short one on this vendor and could be the
  other one elsewhere. Image totals are identical, which is the check that the
  two paths are reading the same thing.

  Only Checkpoint Charlie's has the flag on. It applies to most of the vendors
  here and each one should be measured the same way before being switched — the
  before-and-after this file asks of every other entry. `backend/tests/
  test_store_api_details.py` covers the batching, the longest-field rule, the
  per-listing fallback, and that a shop without the flag never calls it.
- **Fixed** — A product-page refusal can no longer end a scan. The cooldown
  register is keyed by **host**, and the evidence that fills it is often
  path-specific: a shop whose catalog answers 200 and whose `/product/` pages
  refuse publishes a host-wide pause, and the *next* section's first catalog
  page then raised `HostResting` — which `_stream` correctly treated as fatal,
  because a section that yielded nothing is a failure rather than a partial
  result.

  That is how Checkpoint Charlie's produced 9 failed scans against 1 partial
  while the scraper's own `MAX_DETAIL_FAILURES` logic was working exactly as
  designed. The user agent fix removed that trigger; this removes the
  fragility, for the next vendor that serves a catalog and refuses detail
  pages.

  `_walk` now catches `HostResting` and treats it as *our* decision rather than
  the vendor's refusal of that page: the section is marked not-read, the
  listings already collected are kept, and the walk moves on. A scan in which
  **every** section was skipped this way still fails loudly — with a message
  saying so, and saying that nothing was de-listed — because a silent empty
  scan is the outcome worth being afraid of. `backend/tests/
  test_resting_sections.py` covers both halves.
- **Shipped** — Web push notifications, as an alternative to email for the one
  thing worth interrupting somebody over. Migration 0035,
  `app/services/webpush.py` (the two RFCs), `app/services/pushnotify.py` (the
  application), a service worker, and a panel on the Security page.

  **Written against RFC 8291 and RFC 8292 rather than added as a dependency**,
  which is the call the two-factor code made against RFC 6238 and for the same
  reasons: the Debian package vendors everything, `pywebpush` brings a
  transitive tree for work that is a hundred lines of `cryptography` calls, and
  the subtle parts — the exact info strings, the record delimiter, the JOSE
  signature encoding — are subtle whoever writes them. The primitives are not
  hand-rolled: P-256, HKDF, AES-GCM and ECDSA all come from `cryptography`.

  **What makes that safe is the cross-check.** The tests seal a message with
  our code and open it with `http_ece`, an independent implementation of the
  same RFCs, held as a development dependency and never shipped. A round trip
  against ourselves would have agreed with whatever we had misread.

  **`cryptography` was not actually a dependency**, which is the trap that
  would have shipped. It was in every development virtualenv because semgrep's
  `pyjwt[crypto]` pin drags it in, so everything worked here — and `pip install
  -r requirements.txt` on a clean machine did not install it, so the package
  would have shipped a venv where every push raised ImportError. Now declared.

  Three decisions worth the words:

  * **A subscription belongs to a device, not an account.** The same person on
    a phone and a desktop has two, and a reinstalled browser has a new one.
  * **Either channel counts as delivered.** Push runs alongside the email
    rather than replacing it, and marking the alert on either means an
    installation with no SMTP can finally be told about a price — where before
    it would re-send the same alert on every tick forever.
  * **A dead subscription is deleted, not retried.** 404 and 410 are the push
    service saying the browser is gone and there is no second opinion worth
    having; anything else is counted, and eight consecutive failures ages it
    out, because a message sent into nothing forever is worse than a row nobody
    misses.

  `milsurp secrets` generates the VAPID pair, and **inserts the settings into a
  config file that predates them** — refusing would have made the command fail
  on every already-installed machine, which is all of them.

  The **Send a test** button is not a nicety. Four things must line up —
  browser support, a secure origin, permission, a registered service worker —
  and when one is wrong everything still looks right: the switch says On and
  nothing ever arrives. One notification landing is the only proof worth
  having.

### Vendor mailing lists: sales read from the inbox — **Shipped** 2026-09-26

The outbound notification account is being subscribed to the mailing lists of
the shops we already read. Their emails announce sales, markdowns and new
arrivals, often days before a scheduled scan would notice, and some of it (a
coupon code, an end date) never appears on the product page at all. The
feature: check that inbox on a schedule, find the vendor emails, follow their
links to the listings they name, update those listings, and let the usual
notifications take it from there.

Six bites, each shippable alone, in this order, after the groundwork below.

#### 0. The signup links, and which lists we are on — **Shipped** 2026-09-26

- **Every shop's mailing-list signup, found on the shop's own site.** Each
  scraper declares `newsletter_url` and a `newsletter_note` saying how to sign
  up there. 28 of the 33 shops have one:
  - dedicated signup pages, such as Botach's, AIM Surplus's and Joe Salter's
    `/mailing-list`;
  - Mailchimp or Constant Contact pages the shop links to (J&G, Ancestry,
    Empire, Apex);
  - most often, a form in the home page footer (every BigCommerce shop);
  - popups (Klaviyo at Royal Tiger and Recoil, Privy at Clyde).

  Five have no signup anywhere on the site: Hunter's Lodge, Axis Arms,
  Simpson Ltd., DBG Firearms and What A Country. Apex's Constant Contact page
  challenges bots, so it opens only in a browser.
- **Declaring one is part of adding a vendor.** `test_newsletter_signup.py`
  fails if a scraper leaves it undeclared, and the README's "Adding a vendor
  site" says so.
- **The Sites card links it**, as a chip beside the scan status. It is green
  when `sites.marketing_email_at` (migration 0041) says mail from that shop has
  arrived, red when it has not, and a gray "No mailing list" where there is
  none. The red chips are the to-do list for subscribing the notification
  account.
- **The chips were all red until bite 1 shipped** the same day, because
  nothing read the inbox before that. The demo data marks SARCO as received
  and J&G as awaiting confirmation, so all three states can be seen and
  tested.

#### 1. Reading the inbox — **Shipped** 2026-09-26

- **IMAP, read-only, headers only.** The inbox is opened with `EXAMINE` and
  headers are fetched with `BODY.PEEK`, so nothing is marked read, moved or
  deleted. The account is the one in `email:` in config.yaml (a Gmail app
  password opens IMAP as well as SMTP), plus new `imap_host` and `imap_port`
  settings that default to Gmail's.
- **The switch and the cadence are on the Sites page**, in a "Vendor mailing
  lists" panel beside the chips they turn green. The panel has:
  - on/off (off by default);
  - how often (1 to 24 hours, default 2);
  - "Check the inbox now";
  - the last result: how many messages were looked at and how many were new
    from the shops, or why it failed;
  - the most recent vendor emails.
- **Only vendor mail is stored** (`vendor_emails`, migration 0043), once per
  `Message-ID`. The search window overlaps the previous check on purpose, and
  the ID is what keeps a message from being counted twice. Each one sets its
  shop's `sites.marketing_email_at`, so the chip turns green.
- **Whose mail is it — measured on the real inbox, not guessed.** Of the
  first 13 messages after the signups:
  - Most shops send from their own domain, sometimes a subdomain.
  - Apex sends through Constant Contact's *shared* domain,
    `customerservice-apexgunparts.com@shared1.ccsend.com`, with `Reply-To`
    their own address.
  - So a message belongs to a shop when its domain is the From domain, the
    Reply-To domain, or written into the From address itself. No per-shop
    setting is needed. A scraper can still name extra sender domains
    (`newsletter_sender_domains`) for a shop whose mail says neither.
  - One message was "Brownells via SafeOpt", an opt-in marketer that came
    along with a signup. It matches no shop and is correctly ignored.
- **Double opt-in is its own state.** J&G, GunPrime and Centerfire each first
  sent a "confirm your subscription" request. A confirmation request is
  recorded but does not turn the chip green. Until real mail follows it, the
  chip is amber, "Confirm subscription", with a note to open that email and
  click. "Subscription Confirmed" (Joe Salter) is the list working, not a
  request. On the first real run, nine shops turned green and J&G amber.
- **"Check the inbox now" runs in the background.** It first ran inside the
  web request. Once link-following arrived (bite 2), a check took minutes, and
  the proxy in front of the app timed the first production click out with a
  504 while the work went on and finished. The button now starts the check and
  returns at once, and the panel shows "Checking the inbox…" and polls until
  it is done. The scheduler and the button share one lock, so the same emails
  are never followed twice at once.
- **A failure is recorded, not raised.** A refused login or a timeout is
  stored on the settings row and shown in the panel. A missing account
  reads as "no email account in config.yaml", not as a quiet week.

#### 2. From an email to the listings it names — **Shipped** 2026-09-26

**The plan changed when it was measured.** It said to decode tracking links
locally and never click them. Then the first mail was measured: every shop but
AIM Surplus wraps every link in a mailing service's click tracker, and only
Mailchimp's links carry the real address inside them. Decode-only would have
read 2 shops of 12. With the administrator's agreement, links are now
**resolved**:

- **One request per link, to the tracker only, redirects off.** Only the
  `Location` it answers with is read, the page it points to is never loaded,
  and requests are 0.25 s apart. It registers a click by the subscribed
  account.
- **Cheapest first:**
  1. a link already on the shop's site is used as it is;
  2. a link carrying its destination (Mailchimp's `p=` payload, a `url=` or
     `original_uri=` parameter) is decoded with no request;
  3. anything else is resolved, up to three hops, each decoded first where
     possible. Clyde's SendGrid link redirects to a Privy link that carries
     the shop address in `original_uri`, so only SendGrid is asked.
- **Only trackers are ever requested.** A tracker is a known mailing-service
  host, or a click-style subdomain of the shop's own domain (Listrak runs
  `link.botach.com`, `enews.ima-usa.com`,
  `link.sportsmansoutdoorsuperstore.com`). That rule came from two bugs the
  first live run found:
  - Botach's own-domain tracker links were taken as shop pages, so 30 of them
    were counted as "followed" without being resolved.
  - Joe Salter's auction links end at a GunBroker search, and the resolver
    requested it. Now a chain that lands anywhere that is neither the shop nor
    a tracker stops there as "offsite".
- **Footer links are never resolved.** Unsubscribe, preferences, privacy,
  terms, "view in browser", "forward to a friend" and social icons are
  recognized by their text or image alt. Subscription-management addresses
  are recognized by path (`manage.kmail-lists.com`, `list-manage.com/
  unsubscribe`, `…/subscribe`, Constant Contact's audience pages), including
  after decoding. The first Mailchimp link decoded in the measurement was an
  unsubscribe link.
- **Bodies are read for vendor mail only**, in the same read-only session.
  Each email's text is kept (capped at 20,000 characters) for bite 3.
- **A link that names a listing we hold** (matched on the address with and
  without its query, tracking parameters removed) is re-read now through the
  shop's `check_price`, the watch poll's single-page read. The price is stored
  exactly as a scan would store it, and the outcome is recorded: new price,
  unchanged, sold, unreadable, or failed.
- **A link to a page we do not hold** queues a scan of that shop now, unless
  it was scanned in the last six hours. New sale listings are found by the
  shop's own scraper, within the sections it reads.
- **Every link is recorded** (`vendor_email_links`, migration 0045) with where
  it led and how. The panel shows each email's followed-link count and the
  listings it re-read.

**Which shops' mail has been followed — the running record.** Every shop with
a mailing list has a state in the panel, computed from what its mail actually
did:
- **followed:** its links reached its site;
- **unresolved:** mail was read but no link resolved, so it needs a look;
- **waiting:** no newsletter yet. Confirmation requests don't count.

As of 2026-09-26, measured against the real inbox:

| Shop | Mailing service | State |
| --- | --- | --- |
| AIM Surplus | plain links | followed |
| Apex Gun Parts | Constant Contact | followed |
| Botach | Listrak-style tracker on `link.botach.com` | followed |
| Centerfire Systems | Klaviyo | followed |
| Classic Firearms | Klaviyo | followed |
| Clyde Armory | SendGrid into Privy | followed |
| GunPrime | Klaviyo | followed |
| IMA-USA | tracker on `enews.ima-usa.com` | followed |
| Joe Salter | Mailchimp | followed |
| Officer Store | Klaviyo | followed |
| Sportsman's Outdoor Superstore (retired 2026-11-03) | tracker on `link.sportsmansoutdoorsuperstore.com` | followed |
| J&G Sales | Mailchimp (confirmation request only) | waiting |
| Every other shop with a list | — | waiting |

When a waiting shop's first newsletter arrives, its state moves to followed or
unresolved on its own. An unresolved shop usually means a tracker host this
code does not know yet, which is one entry in `maillinks._TRACKER_HOSTS`.

**Mark confirmed.** A double opt-in list's chip is amber until real mail
follows the request. Mailchimp sends no "you're confirmed" message unless the
list owner turned that on, and J&G has not, so a confirmed list can stay amber
until its next newsletter. The amber chip now has a "Mark confirmed" button
(`sites.newsletter_confirmed_at`, migration 0044, recorded in the audit log).
A fresh request after it turns the chip amber again.

#### 3. What the email knows that the page does not — **Shipped** 2026-09-26

Built before much sale mail had arrived, at the administrator's request, and
measured against the mail there was: welcome emails.

- **An offer is read from each email's text**, with URLs removed first
  (`services/offers.py`, stored in `vendor_offers`, migration 0046). Only
  explicit wording is read:
  - a discount: "5% off", "$10 off", "free shipping";
  - a code: a token of letters *and* digits following the word "code";
  - terms: "first order", "orders $150+", "regular priced items only";
  - an end: "valid for 30 days", "72 hours only", or "through / until / ends"
    followed by a date or weekday, read as the end of that day in US Eastern.

  Anything vaguer leaves the end empty, and the offer is shown for 14 days.
- **Measured on the real mail:**
  - Botach, IMA-USA and Centerfire sent personal welcome codes; Centerfire's
    "CODE VALID FOR 30 DAYS" gave an end date.
  - Officer Store sent a free-shipping code.
  - AIM Surplus sent a discount whose code is behind a link.
  - Confirmations, plain welcomes and Joe Salter's GunBroker "Ending Time"
    lines correctly read as no offer.
- **Personal codes stay private.** A welcome email's code, or one "for your
  first order", belongs to the notification account: shops send each
  subscriber their own, often single-use. It is marked personal, shown only to
  administrators ("welcome code for the notification account"), and never
  reaches a reader. Every code measured so far is personal.
- **Shown, never applied.** The listing page has a "From the shop's emails"
  panel with the shop's live offers, and the Sites panel shows each email's
  offer in words. No code is ever applied to `current_price`: a price you get
  only at checkout with a code is not the shelf price.

#### 4. Sale prices that end — **Shipped** 2026-09-26

- **A sale that shows on the page was already an ordinary price change**, and
  bite 2 records one found through an email exactly as a scan would.
- **New: an hour after an offer's end, the shop is looked at again.** The
  listings its email named are re-read at once, and the shop is queued for a
  scan (`inbox.settle_ended_offers`, run every scheduler tick, one indexed
  query). A "4 days only" price does not read as current on day 5. Each offer
  is settled once (`vendor_offers.ended_checked_at`).
- **A return to the regular price is never news.** It updates the listing and
  drops it from hot deals on the next pass, and bite 6's rule means a rise is
  never mailed.
- **Where a price came from is recorded.** `price_history.source` is "email"
  for a price the inbox reader found and "watch" for the watchlist poll (None
  for a scan), so the price bands can later tell a short sale from a shelf
  price.

#### 5. Email-sourced deals go out like any other — **Shipped** 2026-09-26

- **When an inbox check changes any price**, the hot-deal pass and its emails
  run at once, instead of at the next scheduled pass up to eight hours away.
  Watchlist target alerts needed nothing: they run every tick and read the
  stored price, which bite 2 updates exactly as a scan would.
- **A queued scan runs its own usual follow-ups**, including saved-search
  matches for new listings.
- **The notification says why.** Hot-deal and watchlist emails carry a "From
  these shops' emails" block: each shop behind the listings mailed, with its
  live offer in words ("15% off with code LABOR15 (regular priced items only),
  until Oct 1"). It is one block per message, since an offer belongs to the
  shop, not the gun, and ten Classic listings would otherwise repeat one code
  ten times. It notes that codes are used at the shop's checkout and are not
  in the prices shown. **A personal code never appears**, since a welcome code
  sent to the notification account is not the reader's to use. The Sites panel
  and the emails word an offer through the same function (`offers.describe`).

#### 6. Notification memory that does not last forever — **Shipped** 2026-09-26

Shipped ahead of the rest, because it was a bug today rather than part of a
feature: it needs no inbox.

Both `WatchedItem.alerted_price` and `HotDealNotice.price` recorded the price
that was mailed, and *any different price* counted as news. That was wrong in
two ways:

- **A recurring sale went dark.** $500, then $450 (mailed), back to $500, then
  $450 again: the second $450 equalled the watermark and was never mailed. On
  the hot-deal side, a notice was already dropped when the listing stopped
  being a deal, so the recurring sale worked there, but only when the rebound
  took it out of the deals and a pass ran in between. On the watchlist side
  nothing ever cleared the watermark.
- **A rise was mailed.** $650 mailed against a $700 target, then $690: still
  under the target, different from the watermark, so it went out as though it
  were good news.

The rule is now in one place, `services/renotify.py`, used by both. A listing
that still qualifies is news when:

1. it was never mentioned to this reader;
2. the notice is older than `renotify_after_days` (a reminder);
3. it is **a new low**, below the price mentioned; or
4. it is **back at or below the price mentioned, after going above it** since.

Everything else, including every rise, is not news.

- "Went above it" is read from `price_history`, which already records every
  price a scan sees, so no new state is written as prices move. It will work
  unchanged for prices found through vendor emails (bites 2 and 4).
- **`renotify_after_days`** is on `hot_deal_settings` (migration 0042): 30 by
  default, 0 for never, and at most 365. It is edited on the Hot deals page
  and governs watchlist alerts too, so one setting answers "how long do we
  stay quiet about the same price".
- Tests follow the stories: the recurring markdown mailed twice, a steady
  price quiet until the expiry and then reminded, a rise never mailed, a
  partial retreat after a rise not mailed. One old hot-deal test asserted the
  "went away and came back is not news" behavior on purpose. It was rewritten,
  because that behavior is the bug.

### Data quality

#### How effective the armory actually is — **measured**, and acted on

Measured over 4,562 active listings by re-deriving every field twice: the text
alone, then the armory on top, exactly as `_apply_catalog` does. The gap between
the two is the armory's contribution.

**What it was doing well, and what it was not.**

| contribution | listings | share |
| --- | --- | --- |
| caliber spellings normalized | 1,453 | 31.9% |
| blank country filled from the model | 474 | 10.4% |
| rifle/handgun settled by the model | 1,432 | 31.4% |
| …where that *changed* the text's answer | **1** | 0.0% |
| blank manufacturer filled | 83 | 1.8% |
| blank caliber filled | 64 | 1.4% |
| dealer's caliber kept over the model's | 141 | 3.1% |

Normalization is the real value and always was — it is what makes the browse
filter work. **Filling in blanks, the thing it is named for, was 1.5%.** The
kind refinement corrected the text exactly once in 1,432 opportunities: cheap
insurance, not a feature to invest in.

**The cause was not matching, it was content.** Of 359 approved and enabled
model rows, 240 have no caliber, 308 no maker, 200 no kind, 195 no country —
and **194 (54%) say nothing at all**. Over half the approved armory matches a
title and then contributes zero. Model coverage itself is 41.3% of listings
(51.0% of firearms), and a further 46 rows are approved but switched off.

**What shipped from it.**

- **The maker's country** (migration `0017`), the largest single lever: 1,247 of
  the 1,407 country-blank listings already carried a maker. Country coverage
  69.2% → **91.5%**. Weakest of the three answers and asked last — see
  README.md → "The armory".
- **A cartridge no longer supplies the maker** ahead of a firm the title names.
  133 corrected, 8 lost, 7 of those 8 also corrections.
- **Vendor shelf labels out of the discovery queue.** "LEO", "PD", "Trade-in"
  and friends were being read as part of a maker's name: five of eleven pending
  maker proposals were `LEO Trade-in Armalite`, `PD Trade Bushmaster`,
  `Trade-In Daniel Defense`, `Trade Rock River` and `River Arms LAR-15`. A
  designation now stops the walk too, which was proposing `Armalite M15`
  alongside `Armalite` from the same title.
- **The item page shows the match**, with the pattern's facts, the reference
  link and whether the row is actually approved.

**Not done, deliberately.** Family-level rows — a bare `Mosin-Nagant` beside the
M91/30, M44 and M38, and the same for Glock, Colt, Mauser and Smith & Wesson —
would have reached 1,057 of the 1,992 unmatched firearm listings and taken model
coverage to ~64%. Considered and declined: a family row cannot state a caliber,
and the fields it would fill are better filled by the maker's country above.

#### Designations the queue could not see — **Shipped**

The catalog has grown past 10,900 listings and 8,774 firearms, of which **3,775
(43%) match an armory model**. Running the discovery pass over the other 4,999
proposed **ten**. Not because the armory is complete — because `DESIGNATION` was
written for `M91/30`, `K31` and `No.4 Mk.I` and is blind to how the collector
trade actually writes a gun. Four shapes were added after measuring each against
the live catalog:

- **One letter and two or three digits** — `C96`, `P38`, `G43`, `P210`. 98
  Mauser C96s sat unlinked because the letters branch wants two letters and the
  `P\.?\d{2}` branch could not reach three digits.
- **Letters, a space, digits** — `DSM 34`, `KKW 34`, `AB 63`, `ZFK 55`. The
  space is the whole point; `DSM-34` was the only form that matched. This one
  cost something: allowing the space turns any short capitalized word before a
  number into a designation, so `CASE 45`, `AUTO 22`, `LINE 32` and `WITH 2`
  joined the stop list.
- **A pattern year carrying its update** — `1896/11`, `96/11`, `06/24`. The
  slash is what makes it a designation rather than a date. A trailing-slash
  guard came with it: `WF BERN 96/11` was yielding `BERN 96`, because the
  letters branch starts further left and so wins.
- **The prefix vocabulary read case-insensitively**, plus `Modele`, `Modelo`,
  `Mle`, `wz.` and the American ordnance `Model *of* 1917`. 106 listings gained
  a designation, and the vendors who write a whole title in capitals are exactly
  the ones whose titles are terse enough to need it.

**And the bare year, which is not a shape at all.** The Swiss, Swedish and Luger
trades name a gun by the year its pattern was adopted and nothing else — `WF
BERN 1911`, `CARL GUSTAFS 1896`, `DWM 1906` — and 944 listings here are written
that way. A four-digit number has no shape that tells it from a date, so
`year_candidates` is context instead: the year must be one a gun could be
*named* for (1800–1945; everything later in this catalog is a date of
manufacture), a firm's name must sit immediately to its left by the same
walk-back the maker rule uses, no date word may follow it, and — as with a
maker — the same name must turn up in two different listings. That threshold
drops 207 one-off candidates and keeps 92. The maker stays in the proposed name
on purpose: a bare `1911` would match every Colt automatic in the catalog and a
bare `1896` would match a serial number.

Of the 4,999 unlinked firearms, **1,375 now offer a designation shape and
another 949 a corroborated maker-and-year**. One pass proposed 307 models, 27
makers and 2 calibers, all pending. See `services/discovery.py`.

#### Which firms build which model — **Shipped**

857 approved models and **743 with no maker at all**, because the table had
never been populated past the seed. The rule for what to attach was already
written, in `_model_rules`:

```python
manufacturer=(row.manufacturers[0].name if len(row.manufacturers) == 1 else None),
```

One firm fills the blank; several state nothing. So a Ruger 10/22 gets one row
and an AR-15 gets eight — Colt, DPMS, Rock River, Bushmaster, Ruger, Delaware
Machinery, Armalite, Wolf — and correctly declines to guess which built the one
in front of you. Populating it was the work, not designing it.

**The catalog answers it.** For each model, the maker is re-read from its
listings' own text — never the stored column, which may have been filled *from*
the model. Three rules, in order of confidence: the model's own name says it
(96 models); one firm is named in 60% of the listings that name anything and a
fifth of all of them (194); otherwise every firm named twice is a builder (22).
That leaves 292 for a human, all of them under eight listings — a long tail
rather than the main event.

**Three things in the manufacturer table had to go first**, or the pass would
have cemented them:

- **`Luger`, `Tokarev` and `SKS` were approved firms.** Luger's spellings
  included `P08`, Tokarev's `TT-33` — so the cartridge "9mm Luger" was naming a
  maker, which is how `CZ75` came out as `Luger 19, CZ 10`. SKS is a model. All
  three disabled rather than deleted, and **779 listings** stopped being
  attributed to Luger. DWM, Mauser and W+F Bern built those pistols.
- **`WF BERN` and `Bern` were two rows for one Swiss arsenal**, both with no
  country, which is why the K11 looked like it had two makers. Merged, renamed
  `W+F Bern`, country Switzerland.
- **The year rule made duplicate rows**, not aliases: four separate models for
  one 1929 W+F Bern, three for the Swedish m/96, and `Remington 1903` beside the
  M1903 Springfield that already knew everything. Merged by hand.

**By hand, and that is the finding.** The automatic version of the last one
grouped by (firm in the name, trailing year) and wanted to fold the Swiss
Vetterli M1878 into a Colt revolver, the Springfield Trapdoor into a Winchester
1873, and J.P. Sauer & Sohn into SIG Sauer. Same year is not the same gun, and a
merge is the one armory edit whose undo is an archaeology exercise.

Firearms now carrying each fact: **maker 8,027 of 8,781 (91%)**, caliber 95%,
country 93%, model 5,898 (67%).

#### Zero-listing models, and why most of them stayed — **Shipped**

66 approved models accounted for no listing at all. The split decided what to
do with them: **17 came from the shipped seed and state three or four facts
each** — Glock 29/32/33, S&W Model 19 and 36, Benelli M4, ZB26 — and are simply
guns nobody stocks this month, which is what a reference table is for. The other
**47 came from discovery and state nothing at all**.

37 of those are now disabled, under a rule worth stating because it is what
makes it safe: **every listing they match is already won by a better row**, so
switching them off changes no listing's answer. `M13` loses to `P7`, `RED 9` to
`C96`, `Model 49` to `FN-49`. Five more are named only by bayonets and
scabbards (`M8A1`, 21 accessories), and four are mangled names of the year
rule's own making — `Taylor's Company 1860` and `J.P Sauer Sohn 1913` match
nothing because the maker walk-back drops an ampersand.

Disabled rather than deleted, and the safety property was measured rather than
assumed: a disabled row spawns no duplicate on the next pass, adds nothing to
the pending queue, and still blocks the name being proposed again, because
`propose_model` looks a name up regardless of status.

**Ten were deliberately left alone**, because switching them off would have
cemented a wrong answer rather than a harmless one. Each is a *conversion* of
the pattern it was losing to — an 1871/84 is the repeating Mauser and an 1871
the single-shot, a 1909/47 is the Argentine rebuild, a VZ52/57 is the 7.62x39
conversion — and a conversion's designation always contains its base, so the
base matches too and wins the tie. They have their kind, country and cartridge
now, read off their own listings, and a `position` ahead of the base. Eleven
designations that resolved to the wrong row now resolve to the right one, and
the bases still win their own listings.

`Zastava M59/66` was the same shape without the slash: it and the generic `SKS`
both knew four things and both sat at position 1000, so the tie fell through to
the row id and the older, Russian `SKS` won — filing 14 Yugoslav carbines as
Russian.

**A maker who built both settles nothing** — fixed. `classify.stated_kind` read
the bare word "Mauser" as saying *rifle*, because the maker is in
`RIFLE_PATTERNS` and the fallback runs whenever a title carries no type noun.
787 titles were decided that way and **230 of them are handguns**. The cost was
not the flag but `_contradicted`: a Mauser pistol whose model row states a
handgun kind had the whole match discarded — caliber and maker with it — so
Model 1914s, HScs and M1910s came back carrying no model at all.

`_break_the_tie` already refused to let `_AMBIGUOUS_MAKERS` outvote a model
designation; `stated_kind` now applies the same rule at the other end, where
*unopposed* is not the same as *decisive*. It has one caller, `_contradicted`,
so the blast radius is exactly the bug. 58 listings gained a model they had
none for and 14 moved to a better one — `Mauser Model 1934` to `M1934`,
`MAUSER P.08 BYF 41` to `Luger P08`, `Model 1914/34` to its own row — and
nothing regressed.

#### The armory's three properties, re-measured and then pushed — **Shipped**

Re-running the measurement above over 10,886 active listings, then acting on
each of the three things the armory actually does.

| contribution | first measured | before this pass | after |
| --- | --- | --- | --- |
| caliber spellings normalized | 31.9% | 16.2% | 16.3% |
| blank country filled from the model | 10.4% | 13.1% | **22.1%** |
| rifle/handgun settled by the model | 31.4% | 28.9% | **46.7%** |
| …where that *changed* the text's answer | 1 | 3 | 4 |
| blank manufacturer filled | 1.8% | 0% | 0% |
| blank caliber filled | 1.4% | 7.5% | **11.6%** |
| model rows that say nothing at all | 54% | 44% | **3%** |

**Filling blanks, which the first measurement found at 1.5%, is now 33.7%** —
and the whole of that came from filling model rows rather than from matching
more of them. Model coverage barely moved (54.3% → 54.2%); what changed is that
a match now tells you something. 405 rows were given a kind, 402 a country and
435 a caliber, every fact read off the listings the row already accounts for and
only where they were unanimous. Form coverage went 76.2% → 79.9%.

**Two of the fills were overreach, and the repo's own tests caught both.**

- A caliber read off the listings is not the same claim as a caliber the
  *designation* settles, and for a modern civilian design the two come apart.
  Every AR-15 in this catalog happens to be 5.56; an AR-15 is 5.56, .223 Wylde
  or .300 Blackout depending on the upper. Nine such rows say nothing again.
- The shipped file requires that a row carrying a kind carries a country, on
  the reasoning that a kind cannot be guessed from a title and so marks a row
  somebody judged. 105 rows had gained a kind and no country. 60 found one —
  from their listings, or failing that from their maker, which is the weakest
  answer and asked last everywhere else — and **45 gave the kind back** rather
  than ship half-curated.

**The manufacturer fill is 0 and structurally so.** All 4,475 listings matched
to a single-maker model already name that maker in their own text, because the
model→maker links were derived from exactly the text `manufacturers.extract`
reads. The links earn their place in the armory UI and on listings yet to
arrive; they will never show up in this column, and reporting them as a
contribution would be taking credit for a circle.

**Normalizing was the property with the least headroom and still had some.**
310 active listings carried a caliber the table could not spell — and the cause
was not missing aliases but unfinished bookkeeping: `22 Caliber` and `22 CAL`
were marked merged into `.22 LR` without their spellings ever reaching it, so
272 Simpson listings sat in the browse filter as their own entry. Merging them
into `.22 LR` would also have been wrong: 213 of the 272 name nothing finer
than the bore. They are now `.22 Caliber`, a bore row with the bare forms as
aliases, which is what the "N Caliber" rule says to do when there is no dotted
base to merge into. With that, two duplicate rows folded away, a pending
`6.5x53mm Daudeteau` approved, `7.92x94mm Patronen` added and 34 alternate
spellings filled in, **310 unnormalized listings became 37** — and all 37 are
the cases previously ruled ambiguous on purpose (`30 Caliber`, `32`/`38
Centerfire`, `577/45`).

**A telescopic sight is written exactly like a metric cartridge.** "a bushmaster
4x32 scope mounted", "ajack 4x90 m/43 scope", "a nightforce nxs 2.5-10x32
scope" — 29 listings took one as their caliber. Nothing in the number separates
them, so `_metric_caliber` reads the word beside it: the real ones say "8x52r
*cartridge*". The window is twelve characters and deliberately not wider, because
at twenty it catches two more scopes and also throws away the Siamese Mauser's
8x52mm, whose description reads "cartridge, rear *sight* base". 29 down to 7,
and four of those seven were real cartridges the table simply did not know.

**Enfield and Mannlicher were tried on `_AMBIGUOUS_MAKERS` and backed out.**
Both are genuinely ambiguous — the No.2 Mk I is the British service revolver,
the Mannlicher M1894 a blow-forward pistol — but adding them changed **not one
model match**, because the eight unmatched Enfield revolvers have no armory row
to match in the first place. The cost was real: `\benfield\b` is the only rifle
signal in "British Enfield No.4 Mk.I .303", so 51 Lee-Enfield titles would have
stopped saying "rifle" and `_contradicted` would have lost its guard on them.
Zero benefit for a real cost is not a trade. Those revolvers want a model row.

#### Bulk switch-off and delete, and a proposer that stops cutting cartridges in half — **Shipped** 2026-09-28

The model queue had reached 157 rows, and about twenty of them were the same
mistake: a designation read up to a decimal point. "FAL 7.62x51" proposed
"FAL 7", "AUG 5.56" "AUG 5", "PA7.65" "PA7", "PPS 40S&W" "PPS 40S". The
designation pattern now refuses to end where a decimal number or an "&"
carries on. Checked against all 13,029 production titles: 38 kinds of junk
candidate gone (72 proposals), nothing real lost, nothing new proposed. A
second guard, against a cartridge word after the number ("GIRK 308 Win"), was
tried and dropped: "Short", "Long", "Remington" and "S&W" follow too many real
designations ("Type 38 Short Rifle", "P226 .40 S&W", "M1858 Remington").

**The selection bar gained Switch off and Delete…** on all three tabs, beside
Promote and Send back (`POST /api/armory/{table}/disable` and `/delete`,
`services/armorybulk.py`). Switch off is the reject: the row stays, so a scan
cannot propose the name again. Delete asks first, in the bar, and says that.
Every row is audited on its own with the snapshot revert needs, so either can
be undone row by row from the audit log. A single maker delete never recorded
anything, and through the bulk path it does.

**The queue itself was ruled on** in production the same day, through the
deployed code's own promote and merge, and the audited switch-off: 123
approved (190 listings re-matched), 29 switched off (the half-cartridges, item
codes, production years, and "Model 65" and "Model 52", which three different
guns share), 4 spelling variants merged (1891/59 into 91/59, SVT38, PM63,
Mod. 63), and SPM16 left for a person. The makers' queue had already been
worked through by hand.

#### Production's armory in the repository, and the repository's in production — **Shipped** 2026-09-28

The first export of production's armory was not a superset of the shipped
file. Nine rows had been fixed in the repository after production loaded its
armory, and production still had the broken versions: "PSL 7" and "TTC 7" (a
cartridge cut in half) credited to "CO" (a fragment of "& Co."), "M1865" and
"U.S. M1864" the same, "Mle 1874" and "10/22" under bare designations,
M91/30 and M44 unmerged, and two stray aliases ("A111" on the M1911A1, "AV1"
on the M91/30). Copying the export over the seed file would have undone the
repository's fixes.

So production was brought into line first, through the application's own
merge and an audited edit per row: Cugir and Triplett & Scott added, Joslyn
restored, the six rows renamed to the repository's names and rewritten from
it, Joslyn M1864 added, the two merges made. 13 listings re-matched. Then
production was exported again, and that export is the seed file: nothing the
repository had is missing from it, and what it adds is production's own
curation (240 models, 21 makers and 21 calibers added, and 25 rows changed,
mostly by new spellings).

The shipped-armory tests then caught two spellings production's approvals had
made ambiguous: "M1919" added to the M1919A4 while the Spanish M1919 pistol
already answered to it, and a bare "Model 320" approved beside the "Israeli
Model 320" that claims the same string. The alias came off and the bare row
was switched off, in production, and the file re-exported.

#### Calibers however they are spaced or dotted — **Shipped** 2026-09-28

About 670 of production's 9,945 rifles and pistols had no caliber, and a good
share of them named one in a form nothing would read: "357 mag", "45acp",
"40 S&W", "38 Special", "45 (Long) Colt", ".38-200", "30 Luger". Two layers
were at fault.

- **The classifier's patterns demanded the dot.** They now share one rule,
  `_DOT`: a cartridge's leading dot is optional when a word follows the number
  ("357 mag"), may follow anything when present ("Hunter.308win"), and when
  absent the number may not follow a letter, digit, dot or hyphen, so the
  "30-30" of a Winchester 94 is no .30 Carbine. A bare number still needs its
  dot. ".38-200", ".30 Luger" and "45 (Long) Colt" were added. Measured on all
  12,367 active production listings: 225 more found a caliber, none lost one,
  and the 49 that changed answer were corrections (P210s and Lugers "chambered
  in 7.65mm (30 LUGER)" filed as .32 ACP, Enfield No. 2s as .303, Thompson
  "M1 Carbine 45 ACP"s as .30 Carbine).
- **The armory's spellings were literal** apart from stretchable spaces, so
  "10mm" never read "10 mm" and every spacing needed an alias of its own.
  Caliber spellings now forgive a space where a number meets letters, and a
  missing leading dot before a name (`armory.caliber_pattern`); maker spellings
  are unchanged. A spelling can no longer start inside a longer number either:
  "5.4mm" had read as a 4mm cartridge and "13.5mm" as 5mm.
- **An exact spelling belongs to its own row.** That fixed a bug older than
  the rest: ".40"'s alias "40 Caliber" is a longer spelling than ".40 S&W", so
  the bare-bore row was tried first and matched inside it, and about 110
  police-trade Glocks and Sigs were filed under ".40" with not one under ".40
  S&W". ".44 Colt", ".41 Colt", ".44 Henry", ".450/455" and ".32 Colt" were
  swallowed the same way. It also keeps "7.65 MM", a row kept apart because it
  does not say which 7.65, from being claimed by .32 ACP's "7.65mm".

The stored values move on each shop's next scan, or at once with `reclassify
--recompute --fields caliber`.

**Run in production on 2026-09-29, that recompute did harm as well as good.**
It changed 99 listings: 45 corrections (".40" to ".40 S&W", Thompsons to .45
ACP, P210s to .30 Luger), and 54 losses, because re-reading a title often
finds only the bore where the stored value came from a richer source:
"7x57mm Mauser" became "7mm", "11mm Mauser" "11mm", ".44 Russian" ".44", and
some firearms lost their caliber entirely. The 54 were put back from a snapshot
taken first, and the 81 ".40" listings the command may not touch (no recorded
source, or vendor-stated and mis-filed by the old matcher) were moved to ".40
S&W" where their titles say so. ".40 S&W" went from 0 listings to 122.

So the rebuild may no longer make a caliber vaguer (`classify.is_vaguer`: a
bare bore, or a prefix of what is stored), nor clear one from a firearm; the
stored value is kept with its source and counted. Replayed against that run it
stops 48 of the 54 and none of the 45. The other six are the classifier naming
a different cartridge of the same bore (a Gras as 8x50mmR, Swiss 1893s as
7.5x55), which no general rule can tell from a correction like ".38 Special"
to ".38 S&W" -- so a recompute still wants a snapshot and a look at the diff.

**The six, and the 560 guns with no caliber — Fixed** 2026-09-29. The six
were rules the classifier lacked, not judgment calls: "8x56mmR" and "8x50mmR"
with the "mm" written in, "7.5x53.5" and "GP90" for the Swiss 1889/1911
round, ".442", ".476" and ".577/450" for the Webley, Enfield and
Martini-Henry. Each has a rule now and a test in `test_caliber_spelling.py`.

The no-caliber firearms were mostly antiques whose bore is stated in words
or on its own: ".69 caliber", "58 cal", "18 bore", "12 GA", "a .45-70".
`_worded_bore` reads the first three (bores 4 to 32 only, so "3 bore" in a
barrel description is not a caliber), `_HYPHENATED` the black-powder
".NN-NN" family, and the bare-bore list grew from the modern handful to the
musket and rifle-musket sizes. A dotted cartridge's dot became optional
where nothing else could mean the same thing (`_DOT`: "45 ACP", "308 Win",
"30 Carbine"), but never where the number is also a model or a year.
Measured on production's 12,367 listings: 356 gain a caliber, none lose or
change one, and 231 of the 561 firearms that had none now have one.

The demo seed now sets each firearm's form (rifle, carbine, pistol) the way a
scan does. It used to leave it empty, so the Form facet had nothing to show
until an earlier test in the run had created a listing, and the Inventory
spec passed or failed depending on which tests ran before it.

#### Import marks, matching numbers, finish and condition — **Shipped** 2026-09-30

For surplus these set the price more than the model does. An all-matching,
unmarked K98k and a Century-stamped mixmaster are different objects at the
same model number, and the vendors say which is which in prose.
`app/services/traits.py` reads them out of the title and description on every
scan (migration 0048 backfills what is already stored; `cli.py traits-backfill
--recompute` re-reads after a rule change). Each reading keeps the **vendor's
own sentence**, which the listing page quotes under the value.

Measured on production's 9,970 active firearms before it shipped, with samples
read by hand at each step:

| Reading | Yes | No | Silent |
|---|---:|---:|---:|
| Import marked | 2,462 | 222 ("no import marks") | 7,286 |
| All matching | 2,422 | 1,135 (any stated mismatch) | 6,413 |
| Refinished | 358 | 1,589 ("original finish") | 8,023 |
| Overall condition stated | 1,858 | — | 8,112 |

The rules exist because of the sentences that caught the first draft out, and
each is a test in `test_traits.py`:

- **A denial contains the word.** "Not import marked", "I can't find an import
  mark" and "no signs of having been refinished" are read for their negation,
  within four words and not across a conjunction ("no pitting and an import
  mark" is a mark).
- **Generic prose.** "Surviving examples, especially with matching numbers,
  are highly desirable" is about the model.
- **Hedges.** "May have been a factory refinish", "appears to be an old
  refinish", "I do not think this one has been refinished".
- **The wrong part.** A refinished *stock*, a non-matching *box*, *holster* or
  *shoulder stock*, an exception to the condition rather than the numbers
  ("all matching … except for the bore").

**The condition grade is not read from the `condition` column**, and finding
out why was the most useful result of the measurement. Every value in that
column is a *bore* grade: the classifier derives one from the description, and
the scrapers that carry a vendor field (Simpson's "Bore", Legacy's "9/10, ME:
2, TE: 1") carry the bore field. The listing page already labels it "Bore
condition". So the grade comes from a sentence about the whole gun ("overall
condition is very good", "CONDITION: Excellent", "in fair surplus condition"),
provided the few words before it do not name a part or an accessory.

Filters: **Condition** and **Collector details** in the browse rail, with the
three pairs grouped under headings, saved searches keeping both.

#### A placeholder where there is no photograph — **Shipped** 2026-09-29

A listing can have no photograph for good: Nickerson Military's list is text
and Joe Salter's robots.txt keeps us out of its images. Or it can have none
yet, while its photos wait in the download queue. The pages drew a gray box
with an icon, each in its own way (the inventory, Hot Deals, the watchlist,
similar listings and the detail page all had their own empty style), and the
emails left the picture cell out, so a photo-less row's title started where
its neighbors had a photograph and the column went ragged. A listing past the
email's photo budget looked the same as one with no photo at all.

Now there is one placeholder: the mark, faded into a pale square, drawn by
`scripts/brand.py` from the same geometry as the favicon.
`frontend/public/no-photo.svg` is what `components/NoPhoto.jsx` shows, and
`AuthImage` uses it for a missing or failed photo, so the pages no longer
special-case an empty thumbnail. `backend/app/assets/no-photo-email.png` (901
bytes) is attached once to any digest, hot-deals alert or flyer email that has
a row without a photograph, and every such row points at it.

#### Market bands sort by column — **Shipped** 2026-09-28

The price bands' name, Listings and Typical headings sort when clicked, with
the Armory's header component (now `components/SortHeader.jsx`) and its bore
order for calibers (now `sorting.js`). Busiest first until a heading is
clicked; a name starts from A, a count or a price from the top, and a second
click reverses.

#### A shop's stock picture goes to the back — **Shipped** 2026-09-28

Madison Guns opened 171 galleries with a red "STOP -- you must be 21+ (or 18+)
to purchase this item" sign, so it was the thumbnail on every one of those
listings. Each copy is at its own URL, at two sizes, and one differs from its
siblings by 14 bytes, so it is recognized by a 64-bit difference hash
(`image_store.difference_hash`, within 6 bits) rather than by bytes. A scraper
lists such pictures in `demoted_images`, and a matching photo is moved to the
end of its gallery after it downloads and whenever a gallery is re-ordered; the
rest keep their order and move up. Kept rather than deleted, since it is still
what the shop published. The 171 stored galleries were re-ordered in
production the same day.

#### The mailing-list panel stays short — **Shipped** 2026-09-28

The Vendor mailing lists panel sits above every shop's card, and its recent
mail and per-shop link tally had grown to push the cards a screen down. They
are now behind a "Recent mail and links" button, in a dialog.

#### The armory page keeps its place — **Shipped**

The eye on each armory row leaves the page, and the armory holds a tab, a
Showing filter, a sort, a search box and often a half-finished edit. Opening the
listings in a new tab was the obvious fix and does not work here: the bearer
token lives in `sessionStorage` — deliberately, so a forgotten session on a
shared machine dies with the tab — `sessionStorage` is per-tab, and a browser
copies it into neither a plain `target="_blank"` tab nor one opened with
`rel="noopener"`. Both were measured; both came back `null`, and the new tab
landed on the sign-in screen.

So the state went into the URL instead, where the tab and the Showing filter
already lived. The sort is now `?sort=key` or `?sort=-key` and the search
`?q=`, both derived from the address bar rather than mirrored into React state
— the property this page already insisted on, because a `useState` beside the
URL gives one fact two sources of truth and Back moves one of them. Two
consequences fell out for free: switching tabs drops the sort in the *same*
navigation, so one Back undoes the whole move, and each history entry now
carries the sort belonging to it, which is what an effect resetting the sort on
every tab change used to paper over. The search replaces rather than pushes, so
six keystrokes do not become six history entries.

#### A model's facts describe a gun — **Shipped**

`M1935` is a Beretta pistol in .32 ACP. It is also the Turkish and the Austrian
M1935 bayonet, and asking for .32 ACP in the browse filter returned blades. The
listings were typed correctly — not a rifle, not a handgun — and took the
pistol's caliber, maker, country and model link anyway.

**704 non-firearm listings were carrying an armory model**: 103 under the AK-47,
62 under the Luger P08, 41 under the M1917 Enfield. 240 of them had taken a
caliber from it, 189 a country and 105 a maker — a `GERMAN K98K BAYONET` filed
as a Mauser, a `TURKISH M1935 BAYONET` filed as a Beretta in Italy.

The rule already existed for the *kind* and is now the whole of `fill_in`: the
armory knows what a model is, it does not know whether this listing is selling
one. A listing that is not a firearm is offered nothing from the row it matches.
Its own caliber still comes back normalized, because that is spelling rather
than knowledge and a box of .32 ACP ammunition really is in .32 ACP.

Two things followed:

- **A bayonet has no caliber of its own.** The cartridge in its title is the
  rifle's — `1891 Carcano Bayonet`, `NORWEGIAN M1 GARAND BAYONET`, `CZECH VZ24
  MAUSER BAYONET` — and the classifier was reading it, which put 89 blades into
  the caliber list independently of the armory. A caliber the *vendor* put in a
  field of their own is still kept; a parts kit keeps its caliber either way,
  because a 9mm Sten kit really is 9mm.
- **`reclassify --recompute` can now clear a field, not only change one.** Every
  recomputed field but the maker ended in `or item.<field>`, so the wrong answer
  was the one thing a rebuild could never reach. The fields nobody names in
  `--fields` are still protected by the filter that puts the stored value back.

#### Where a price sits among the same gun — **Shipped**

The first thing in this application that answers "is this a good deal?", and it
is the armory's payoff rather than more of the armory: a listing matched to a
model and carrying a maker and a cartridge has peers, and **123 such groups
cover 1,220 active listings**. The item page draws where this one sits among
them. See README.md → "Is this a good deal?" for the design and the measured
reason the bar is scaled by rank rather than by dollars.

**And a correction to the section above.** It said filling in the 194 silent
model rows was "the largest remaining lever". Measured afterwards, it is not:
those rows match **275 listings between them**, and the fillable payoff is 57
listings gaining a caliber and 32 gaining a country. The number was asserted
without being checked, against this document's own rule. The largest remaining
lever is promoting the pending models — **+436 listings matched, 0
regressions** — which is one bulk action and no data entry at all.

Two more things that measurement turned up, both worth knowing before spending
an afternoon on model rows:

- Several "missing" calibers are not missing. Walther PP (98 listings), PPK
  (54), M1911A1 (33) and Colt SAA (28) each state *two* cartridges and so
  correctly say nothing. That is the armory working.
- The 46 approved-but-disabled rows are disabled on purpose — `Model 1911`,
  `M14`, `M16`, `P14` — and the silent rows are the same shape. For an
  ambiguous bare designation, disabling or merging is more correct than filling
  in, because one answer would be wrong for half the matches.

**Still open.**

- **Promote the 104 pending models.** +436 listings, one action.
- **Fill in the silent rows if convenient**, worth ~89 listings, top twenty
  worth 98 of the 275. The eye on each armory row opens the listings it accounts for,
  which is the check to make while doing it — and the models under an expanded
  maker carry the same eye, so checking whether a firm really built something
  no longer means opening the row, reading its name, switching tabs and finding
  it again.
- **Fill in the 194 rows that say nothing.** The largest remaining lever and no
  code at all.

#### eBayonet — **Shipped**, and the first vendor with no storefront at all

**724 listings, every one priced, 721 with photographs**, $5–$3,800, median
$150. Bigger than all four police-surplus vendors put together, from five
hand-maintained files.

**A listing is a run of paragraphs, not one paragraph**, and that is the whole
site. The stock number and description open it, the photographs follow as their
own paragraphs, and the price is a paragraph of its own at the end. Reading only
the paragraph that opens a listing finds a price on **11%** of them — which was
the first measurement taken here, and it was wrong. Walking to the next stock
number finds one on **100%**.

**The photographs are text, not markup.** There is not one `<img>` tag in a
megabyte of HTML: the pictures are bare URLs typed into the prose. A count of
image tags says this site has no photographs; it has 3,099.

**Eleven stock numbers are duplicated on purpose.** A bayonet carried by two
countries is written out on both of their pages — once in full, once as
"15450 Mukden Mauser bayonet. SEE LISTING UNDER MANCHUKUO." The stock number is
the external key, so keeping both means one overwrites the other and which one
depends on the order the pages were read in. The marked ones are dropped, and
where there is no marker the row with a price and photographs wins over the
stub.

#### Joe Salter — **Shipped**, and the first vendor with no pictures on purpose

**320 listings across four sections, and every single one is priced** — which
no other vendor here manages. $10–$54,995, median $795. OpenCart, the seventh
platform, reached with nothing but `?limit=` and `?page=`.

**It ships without photographs, and that is the vendor's decision.** Their
robots.txt is four lines and two of them are `Disallow: /files` and
`Disallow: /image`. Every product photograph OpenCart serves lives under
`/image/cache/catalog/…`, so the whole gallery is out of bounds. This crawler
obeys robots.txt, so the listings arrive with prices, descriptions and calibers
and no pictures. The alternative was not building it.

**The shop's own count is larger than the shop's own pages.** "Showing 1 to 15
of 116" sits above a page carrying **fourteen**, and reading all eight pages of
that section yields **102**. Asking for `?limit=100` yields the same 102 — so
the missing fourteen are not lost in pagination, they are counted by the
storefront and not rendered by it. The first version of this scraper used the
stated total as its stopping condition and lost a page per section to it. The
total is now read only to report the shortfall, and an empty page is the end.

**The catalog tile is already a whole listing** — stock number, title, price,
truncated description — so the detail fetch only replaces the truncation, and a
product page that fails costs a description and nothing else.

#### GunPrime — **Shipped**, and the vendor's own taxonomy does the filtering

**Spree on Rails, the eighth platform**, behind Phusion Passenger. No browser,
no endpoint hunting: `id='product_N'` is a stable key and the price is in a
`content` attribute rather than only in the rendered "$349.00".

**The scope is the two tags, not the six categories, and that is the decision
worth recording.** `/categories/firearms/*` is about 1,300 listings of Del-Ton
AR pistols, Kahr P9s, Mossberg Shockwaves and suppressors. Reading it would
repeat exactly what Arms Unlimited and Century Arms were backed out for — 97
listings that landed correctly and none of which belonged here.
`/tags/collectible` is a Colt Python, a matching Mauser P.08 Luger and a
Waffenamt Browning Hi-Power; `/tags/police-trade-in` is the shelf four other
vendors here are already read for.

**The police tag is 35% not-a-firearm** — ammunition, magazines, duty holsters,
a weapon light — and none of that had to be guessed from a title, which is how
bayonets ended up under Rifles elsewhere. Every product page states its own
taxons, in a block Spree hooks separately from the site navigation:

| taxon | what it is |
| --- | --- |
| `categories/firearms/pistols/semi-auto-pistols` | a gun |
| `categories/ammunition` | a box of cartridges |
| `categories/accessories/firearm` | a duty holster |

A listing is kept when its own categories put it under firearms, and the same
block hands over `manufacturer/glock` for the maker at no extra cost.

**The photographs need a configured exception, like Joe Salter's.** robots.txt
disallows `/rails/active_storage/*`, which is where every product image is
served from. The page also carries a presigned
`gunprime.s3.us-east-2.amazonaws.com` URL for each photo, on a host with no
robots.txt of its own — it answers 403, which this crawler reads as *off
limits*, not as permission. Taking those to sidestep the rule on the vendor's
own domain would be circumventing it, so the scraper reads the
`/rails/active_storage/` form and asks `ctx.allowed()`. Those URLs redirect to
the same S3 object and reissue the signature, which is the other reason to
prefer them: the S3 signature expires after seven days and a queued photo would
not survive a weekend.

#### MCT Defense — **Dropped: wholesale only**, and a note here was wrong

This sat in the queue as *"Unblocked: the WooCommerce Store API answers, 139
products with prices and stock as JSON, the same route J&G Sales shipped on."*
Half of that was right and the important half was never checked.

The Store API does answer. **But 257 product rows across all five categories
carry 0 prices between them** — every `prices.price` is the string `"0"`,
`is_purchasable` is false throughout, `price_html` is empty, and the product
pages carry no dollar figure anywhere. The rows are not individual guns either;
they are model groups: "Beretta 84 Model Pistols", "Israeli Surplus/Used
Pistols", "Zastava Yugo M72 RPK Rifles".

The reason is on every product page, in their own words:

> MCT Defense provides services to governments, militaries and law enforcement
> agencies, government contractors and sub-contractors, defense and homeland
> security companies, civilian wholesale importers and distributor gun dealers.
> **No sale to individuals.**

Same call as Century Arms and Arms Unlimited, and reached before anything was
written rather than after. **The lesson is narrower than "measure first", which
the roadmap already says: an endpoint answering is not the same as an endpoint
carrying what you need, and `200 OK` with a well-formed body is exactly what a
priceless catalog looks like.** Read the values, not the shape.

#### Simpson Ltd. — **Shipped**, and the "needs a browser" note was wrong

The recorded blocker was: *"the catalog is in Firestore (project
`simpsonltd-bfd2b`) and its rules refuse an unauthenticated read; anonymous
sign-in is disabled too. Needs the browser path."* Every word of that is true
and it is **the wrong door**. The React bundle does not read Firestore
directly — it calls Cloud Functions on the same project, and those answer a
plain unauthenticated GET:

```
https://us-central1-simpsonltd-bfd2b.cloudfunctions.net/fetchDataByCategory_v3
https://us-central1-simpsonltd-bfd2b.cloudfunctions.net/fetchSKU_Inventory
https://us-central1-simpsonltd-bfd2b.cloudfunctions.net/searchWebItems_v3
```

**Seventh vendor filed as unreachable that had an endpoint**, and the second
this month whose roadmap note was written from the shape of a response rather
than from reading it — see the MCT Defense entry for the other. Their
robots.txt is `Disallow:` with nothing after it, and both the function host and
the image host 404 on robots.txt, so nothing here needs an exception.

**One request is very nearly a whole listing**: title, full description, asking
price, caliber, action, bore *and stock* condition graded separately, FFL
class. The gallery is the exception — the catalog gives two thumbnails
(`C75280AT.webp`) of the six to ten photographs a listing has, so
`fetchSKU_Inventory?sku=` fills it in. Note the lower-case parameter: `SKU=` is
answered with *"SKU parameter is required"*, which reads as a broken endpoint
rather than a misspelling.

**The scope is the decision worth recording.** Simpson list **19,201 items,
every one priced, pictured and in stock** — sold stock is simply not returned.
That is three times everything this application holds, and most of it is a
sporting catalog: 3,057 shotguns, with Winchester, Remington, Ruger, Savage,
Marlin and Anschutz beside them. What is read is about 5,200 listings across
nineteen shelves — Lugers (1,157) whole, German .22 Trainers (355) whole,
Antiques (371) whole, Military Rifles (1,658), Mauser, Walther, Swiss, P-38,
Webley, Star, Czech, Hi Power, FN, and Bayonets (280). `SOURCES` holds what is
taken and `NOT_READ` holds what is not, so widening it is an edit to one tuple.

**The category endpoint takes `page` and `limit`, not `currentPage` and
`itemsPerPage`.** Those are what `searchWebItems_v3` beside it takes, and this
one *accepts* them, echoes `currentPage` back unchanged and serves page one
every time. The first version of this scraper used them and collected ten
listings per shelf — 190 against 5,200 — while making 116 requests per shelf to
do it, because nothing in the response says the parameter was ignored: the row
count and `totalPages` both look right. The names came out of the React bundle
in the end (`&page=…&limit=…`), which is where they should have come from
first. `limit` caps at 100.

#### What the other two measured, before anything was written

| vendor | finding |
| --- | --- |
| **Simpson Ltd.** | The way in is the shop-by-category links — `/products/category/<Category>/page/N?subcategory=<Sub>` — but those are 2.8 KB React shells. The catalog is in **Firestore** (project `simpsonltd-bfd2b`); its rules refuse an unauthenticated read and anonymous sign-in is disabled. Still needs the browser |
| ~~**Southern Tactical**~~ | **Dropped**, on review: 36 KB of page carrying three prices, no endpoint found behind it, and nothing to suggest the catalog repays the work |
| ~~**DK Firearms**~~ | **Dropped** on review. The blocker was never technical: the site answers plain HTTP with a `cf-mitigated: challenge`, so building it would mean working around a bot check its operator switched on deliberately |

#### The modern shelf — **Shipped**, and the armory is no longer milsurp-only

The question this raised was whether a *milsurp* catalog should name a Glock at
all. It should: four vendors here sell a police trade-in shelf beside the
surplus, and the armory was blind to all of it — Officer Store 0 of 14, Recoil
Gun Works 8 of 229, AIM Surplus 11 of 180.

**56 models and 12 makers**, measured against the stored catalog before being
believed: Glock 17 through 48 one row per number, the Sig P-series, S&W's M&P
line and service revolvers, the Remington 870 and 700, Mossberg 500/590,
Beretta's 92FS/PX4/APX/96, Benelli M4, IWI Zion, Ruger Mini-14, and the AR-15
and AR-10 platforms. Makers: Mossberg, Bushmaster, Daniel Defense, Armalite,
Stag Arms, LMT, JP Enterprises, IWI, DPMS, Windham Weaponry, Benelli, Kimber.

**+341 listings matched, 0 regressions.** Model coverage 41.3% → 48.8%; country
91.6% → 93.3%; caliber 89.2% → 90.2%.

| site | before | after |
| --- | --- | --- |
| Recoil Gun Works | 8/229 | **165/229** |
| AIM Surplus | 11/180 | **129/180** |
| Officer Store | 0/14 | **14/14** |
| Legacy Collectibles | 504/992 | 523/992 |
| Centerfire Systems | 414/914 | 425/914 |

**What makes a modern row dangerous here, and it is not what it looks like.**
The risk is not that a Glock is out of scope — it is that modern designations
collide with real service rifles. A bare `G43` alias matched a **Walther Gewehr
43** ("WWII German Walther 'ac 44' G43 Semi-Auto Rifle 8mm Mauser") and a bare
`G36` matched a **Heckler & Koch G36**, both of which are in this catalog.
Neither was caught by reading; both were caught by measuring what each alias
hit that was *not* a Glock. Every bare `G<number>` is now qualified as
`Glock G<number>`, which still catches "Glock G23 Gen 4" — the shape the bare
form existed for. `backend/tests/test_modern_shelf.py` fails if one comes back,
and also fails if two rows that can both match claim one spelling.

**A row states a caliber only where the designation settles it.** A Glock's
number encodes its cartridge, so those state one; a P229 was sold in three and
an AR-15 in more than this catalog has rows for, so those state none rather
than picking. The same rule the rest of the armory runs on, and the reason the
blank-filling is worth anything.

**Israel became a country the classifier can name**, because 27 active listings
say Israel or Israeli and the armory had nowhere to put an IWI row's origin. 15
listings gain a country and 27 more are corrected off Germany — an IMI Uzi, a
Jericho 941 and a Desert Eagle are not German.

**Everything arrived pending**, as everything in the seed file does: nothing in
it has been checked by the person running the site, so nothing decides anything
until they promote it. The numbers above are what promoting them does.

- **Shipped** — The maker list is a table, not code, with an admin page at
  `/manufacturers`. Aliases are literal text rather than patterns, order is part
  of the data because it decides ties ("Mosin-Nagant" before "Nagant"), and an
  edit re-files the listings it can reach and reports how many moved.
- **Shipped, and dry** — Cross-catalog field filling (`milsurp infer`): borrow a
  blank caliber, country or maker from another vendor's better-described listing
  of the same thing. It matches titles only and demands two nearly unique words
  plus agreement on rifle/handgun/neither, which on the current three vendors
  finds nothing. That is the intended behavior at this catalog size; it gets
  better with every vendor added. See `app/services/crosscatalog.py` for what a
  looser version got wrong.
- **Shipped** — Accessory-versus-firearm classification, twice reworked against
  the site owner's own reports. First pass: forty-two IMA-USA slings, bayonets,
  cases, cheek pads, oilers, wire hangers, cartridge belts and one film-prop
  en-bloc clip were arriving as rifles, because those dealers name the gun a
  part fits before naming the part and file the whole lot under "M1 Garand &
  U.S. Rifles". Second pass, the mirror image: eighty-six genuine firearms were
  sitting in "Other parts & accessories" — a $39,995 pair of flintlock holster
  pistols, a $29,995 drilling, Walther, Glock, SCAR, Galil, CETME, M1A and
  Winchester listings — because a collector's dealer names the model and stops,
  or names the gun and then everything it is made of. Both halves pull against
  each other, so every rule is measured over all 1,930 stored listings before it
  is kept and 77 of the reported titles are now test cases. See the head-noun
  and specification rules in the README.
  A third pass cleared the last ten: deactivated and display pieces (an inert
  M2HB, a non-firing training rifle, a scale replica revolver), goods named
  beside a gun rather than instead of one (a revolver "As Featured In … Firearms
  Book", a pistol with a "Butt Cap", a machine gun on its tripod), a
  "Percussion Pistol Carbine" in .58 that the caliber rule turned into neither,
  and a Beretta whose model the vocabulary only recognized without the word
  "Model" in the middle.
  A fourth pass, from the same source, cleared two more: a Beretta whose extras
  were bundled with a "+" rather than a "with", and a Smith & Wesson written as
  a dash-separated spec list whose third entry was its grips. `make reclassify`
  now also applies the reference catalog, which it did not — so promoting a
  model taught every future scan something that reclassify then quietly undid
  on the listings already stored. Its summary line also counted "other" as
  everything that is not a rifle or a handgun, which silently included the
  bayonets and parts kits printed beneath it: it read 131 against a filter
  showing 88.
- **Shipped** — A count beside each Type in the filter rail, and the total
  beside "Anything". Counted over every other filter but not over Type, so the
  numbers say what choosing one would give rather than restating the choice
  already made.
- **Shipped** — An armory of manufacturers, models and calibers (`/armory`), which
  is the first thing in the application that states facts rather than guessing
  at them. Calibers carry every spelling the trade uses, so ".32 ACP" and
  "7.65mm Browning" are one row and one filter. Models carry their aliases,
  their kind, and *all* of their makers and *all* of their calibers — the M1
  Carbine had nine makers, and a Steyr M95 is 8x50mmR or 8x56mmR depending on
  when it was rebarreled. Both are join tables, which is why there is one M1
  Carbine rather than nine. With exactly one maker or caliber the catalog fills
  a listing's blank from it; with several it says nothing, because it does not
  know which this one is. Kind is finer than the browse filter: rifle, carbine,
  shotgun, pistol, revolver, each also in flintlock and percussion, because a
  Trapdoor Carbine and a Trapdoor Rifle are different guns. Every row is
  awaiting-approval or production and only production rows decide anything,
  which is what would make it safe for a scan to write down every designation
  it meets — see the discovery item below, which is still not wired up. Merging folds
  "Mosin" into "Mosin-Nagant", carrying the spellings across and restamping the
  listings. The catalog seeds from a versioned file, exports back to one, and
  syncs with a plan-then-apply flow.
- **Shipped** — The maker list folded into it as a third tab. It was a page of
  its own where each firm carried a flat textbox of model names, which could
  only say "this firm made something called M44" — so a designation two firms
  both made had to be dropped from maker-matching, because a list per firm
  cannot express one thing built by two. Maker rules now read the armory's
  models: one with exactly one maker names that maker, one with nine names
  none. Expanding a firm shows what it built, with "+ Add model" pre-checking
  it, and a cartridge can be added without leaving the model dialog. The two
  registries are one cache now — the maker rules depend on the armory, so
  promoting a model has to clear both, and not doing so meant promoting
  "Inland" left "Inland M1 Carbine" with no maker and nothing to explain it.
  Not called "Registry", deliberately: in the US firearms world that word means
  a government list of owners.
- **Shipped** — A listing records which armory model it matched (migration
  0012, a foreign key rather than a copy of the name), the browse rail offers a
  Model filter, and the detail view names the model with its kind and a
  reference link. 592 of 1,994 listings name one. Models are matched from the
  title only: reading descriptions gave sixty-three listings the Walther PP,
  a third of them CZ pistols described as copies of it and one of them a box of
  ammunition listing what it suits.
- **Shipped** — A model carries its **country of origin** (migration 0013),
  seeded for all 57 shipped models and filled into any listing whose own text
  names no country. That was the commonest blank left: the classifier reads
  "RUSSIAN M44 CARBINES" and "SWEDISH MAUSER M96" perfectly well and has
  nothing to say about "M1 Garand, EXC, all matching". Origin of the *pattern*,
  not provenance of the gun — a Mosin-Nagant is Russian however many Finland
  rebuilt — so the fill is one-directional and a listing that states a country
  keeps what it states. Unlike the maker it is never a choice: all nine firms
  that built the M1 Carbine built an American carbine, so a model can state the
  country even where it cannot name a maker. The admin box suggests the
  classifier's own spellings, because both answers land in the same column and
  a model recorded as "USSR" against listings read as "Russia" would split one
  country into two half-empty filters.
- **Shipped** — Filter the browse page by the finer kinds. A **Form** facet
  beside Caliber, holding revolver, carbine, shotgun, percussion revolver and
  the rest of `FirearmKind`. It is a *second* question from the five Types,
  which partition the catalog and cannot express "show me the revolvers" — a
  flintlock pistol and a percussion revolver are both Handguns there — so the
  two compose: `?kind=pistol&form=revolver`.

  The note above said "the data is there through the model link; only the
  reading of it is missing", and that was half right. Reading it through the
  join would have worked and would have thrown away the better source on the
  shelves the armory does not reach: Simpson Ltd. state a type per listing.
  So it is resolved once and stored on `items.kind` (migration 0021) — the
  model's kind first, because it is curated and the finer of the two, then the
  vendor's word — and facets then tally a column like every other one.

  **6,623 of 10,964 listings carry one**: 2,769 pistols, 2,416 rifles, 994
  carbines, 276 revolvers, 78 shotguns, 42 percussion revolvers, 40 percussion
  rifles, 8 flintlock rifles. The 4,341 with none are a state rather than a
  gap, and nothing sweeps them into a bucket. Labeled server-side from the
  armory page's own `KIND_LABELS`, so the two pages cannot drift.
- **Shipped** — A third source for that kind: the listing's own title. The two
  above are the curated model and `items.stated_kind`, which is the vendor's
  *category* column — so nothing read the title, and 1,548 active firearms sat
  with no kind while 835 of them said "Revolver", "Carbine" or "Rifle" in plain
  text. `classify.form_in_title` reads it, and **untyped firearms went 1,548 →
  683, 17.8% → 7.9%**.

  It ranks last on purpose. Measured against the 7,146 listings that already
  had a kind, the title agreed 1,338 times and disagreed 268 — and the
  disagreements run both ways: "M95 Steyr Mannlicher Carbine" was stored as a
  rifle and the title is right, while "German K98 8mm Rifle" is a Karabiner and
  the model row is. So it fills blanks and never overrules.

  Two rules earn their keep. **`.30 Carbine` is a cartridge**, and it is the
  only one in the catalog whose name contains a form word (114 listings) — so
  an occurrence a number introduces is discounted, and one that is not is kept:
  a Ruger Blackhawk in .30 Carbine is a revolver, an M1 Carbine in it is still
  a carbine. And **ignition sharpens the form**, because `FirearmKind` is
  really ignition by form: "Percussion Revolver" lands in `percussion_revolver`
  rather than `revolver`. `flintlock_pistol` went 0 → 20, `percussion_pistol`
  1 → 17, `percussion_carbine` 0 → 4.
- **Shipped** — Edged weapons and suppressors stop being rifles.
  `_HEAD_NOUN_ACCESSORIES` had listed swords, sabers, cutlasses, suppressors
  and silencers from the start, and every one was a dead letter: that constant
  filters a word the scan has *already found*, and the scan runs over
  `_ACCESSORY_NOUN`, which held none of them. So the veto that outranks the
  vendor's category never got a word to veto — and a Civil War cavalry saber
  filed under "M1 Garand & U.S. Rifles" was a rifle, as was a Gemtech
  suppressor under "Used & Collectible Firearms".

  Two guards came out of measuring it against all 11,038 listings. A saber
  bayonet is a **bayonet**, so the sword half must not match first — without
  that, "Model 1841 Mississippi Rifle … with Saber Bayonet Lug" became an edged
  weapon. And a muzzle device is named by its bore rather than counted: the
  bare `22` in "Gemtech SeaHunter 22 Suppressor" was read as a count of
  suppressors, which stripped the only noun in the title. The dotted spelling
  was safe all along, since a leading `.` fails the introducer's lookbehind.

  Exactly 4 listings changed, all of them wrong before and right after, with
  no collateral anywhere in the catalog.
- **Shipped** — A second discriminator for a shared designation: who built it.
  `_contradicted` already settled "Model 1917 is a Colt revolver and an Enfield
  rifle" by asking what *kind* the listing says it is. It cannot settle two
  rows of the same kind — a Mauser Model 1910 and an FN Model 1910 are both
  pocket pistols — so whichever sorted first took the match, and its caliber,
  country and maker with it.

  **Decided by distance, not by presence.** The firm a title means to attach to
  a designation stands next to it; a cartridge is elsewhere in the sentence:

      Astra Model 900 7.63x25mm Mauser   -> Astra
      FN Model 1910 in 7.65mm Mauser     -> FN

  Both read the same way round, and a rule asking only *whether* each name
  appears cannot separate them — each title names a rival and its own, so
  neither is vetoed and sort order decides. Half those answers would be wrong,
  and the wrong half is silent.

  **It fires on nothing today, deliberately.** Rivals are built only from
  makers on *other* rows claiming the same spelling, so a row nobody competes
  with carries no guard at all. That restraint is the design: a maker named in
  a title is a far noisier signal than a type word — it may be a cartridge
  ("Astra Model 900 7.63x25mm Mauser"), and a row may simply not list the firm
  that built it (17 of 20 measured cases). Either, turned into an absolute
  veto, would lose matches that work.

  Measured: 219 approved rows are named by nothing but a bare designation
  ("Model 1910", "Type 53", "Model 1"), and exactly three spellings were
  claimed twice — all three one gun under two names. Those were merged
  (`M44` into `Mosin-Nagant M44`, `M91/30` into `Mosin-Nagant M91/30`), so no
  designation is contested now. With a discovery queue proposing more bare
  designations every scan, the collision is a question of when; building the
  discriminator first costs one pass at cache-build time, and building it after
  means first noticing that a listing quietly took the wrong model's facts.

  **The maker back-fill that was meant to go with this did not survive the
  data.** 480 maker links are implied by listings and missing from rows, and
  filtering the cartridge trap the same way (`CZ75 + Luger` is the 9mm Luger
  cartridge, 18 listings) leaves 52 — of which roughly a third are still wrong,
  and wrong in a way no heuristic here can catch: `CARL GUSTAF 1896 + Mauser`
  (64 listings) is the designer, not the builder. That is the distinction
  `FirearmModel.country` already exists to keep — "where the pattern comes
  from", explicitly not the firm — so inferring makers from listings cannot be
  done safely and the links stay a curation job.
- **Shipped** — The armory tables fit, rather than scrolling sideways. The
  models table overflowed its container by about forty pixels, and only when
  the data happened to be long — so the horizontal scroll appeared and
  disappeared with the rows. A browser with overlay scrollbars draws nothing
  until you are already scrolling, so what sat past the edge did not look like
  it was there: the eye and the trashcan were reported as simply missing, and
  the actions cell is `justify-content: flex-end`, so "Merge…" stayed put while
  the two icon-only buttons beside it went over.

  Fixed by letting the table shrink rather than by pinning what fell off it.
  Four things, each found by measuring rather than guessing:

  * **Headers and cells wrap.** `white-space: nowrap` on a `th` is what let
    "ALSO WRITTEN AS" and "CHAMBERED IN" set a floor no free space could go
    under.
  * **A name is a button, and `.btn` is `nowrap`** — so one long designation
    held the whole Name column open at 339px for rows reading "04/43", and
    took 119px of sideways scroll with it. This was the pending queue, the
    default view and the one most worked in.
  * **"Also written as" moved under the name it belongs to.** It was the widest
    column on the page, 182px of 1114, and "M91/30" is a way of writing
    "Mosin-Nagant M91/30" rather than a separate fact about it.
  * **The controls give up padding before the data gives up room.** At 1024 the
    actions cell was the widest in the table at 197px — more than the names.

  Verified at 1440, 1280, 1100 and 1024 across all three tabs, on the pending
  queue as well as production: zero overflow. The test asserts header-to-cell
  counts too, because removing a column from one of the two tables and not the
  other is the easy way to get this wrong — which is exactly what happened
  first time, silently misaligning the manufacturers table.
- **Shipped** — `armory tidy`, and a correction to what it was meant to fix.
  The residue of approving a discovery queue wholesale was reported as "91
  unqualifiable bare designations, 86 saying nothing at all". **56 of those
  were already switched off by hand** — the count had been taken over approved
  rows without checking `enabled`, so retired rows were being reported as
  outstanding work. Live, it was 34 bare rows and 10 silent ones. `qualify` had
  the same blind spot and would have renamed retired rows; it now requires
  enabled as well as approved, because a switched-off row has been ruled on.

  What the command does is **retire** a row that says nothing, holds no
  listing, and was proposed by a scan rather than shipped in the armory file —
  switched off rather than deleted, because `propose_model` looks a name up
  regardless of status, so a surviving row is a tombstone that stops the name
  coming back while a deleted one returns on the next scan. That is the same
  rule the page's trashcan already states in `comesBack()`. One row qualified.

  It also **fills a blank country** from a row's own listings, and the
  interesting part is that this fires on nothing. Three things had to be
  learned to get there:

  * **One listing is not agreement.** "SOHN 38H" — itself a truncation of
    "J.P. Sauer & Sohn 38H" — would have learned it was Swiss from a single
    listing whose country came through "Sauer"; the firm is German. "X400" is
    a Surefire weaponlight, and its one listing is a rifle sold *with* one.
    Both were unanimous by construction. The floor is two.
  * **The kind cannot be machine-written**, however fillable it looks.
    `TestTheShippedFileNamesItsCountries` takes a kind as the marker of a row
    somebody has judged — "it cannot be guessed from a title" — and requires a
    country beside it on that basis. Filling six kinds falsified the premise
    and tripped the invariant: six judged-looking rows naming nowhere.
  * **The rows still silent are silent for a reason.** "M1896" holds fourteen
    listings across Sweden, Germany, Switzerland and Finland, because that
    designation names different guns in different places. That is the
    bare-designation problem itself, and picking one would be inventing an
    answer rather than finding it.
- **Shipped** — `armory qualify`: a bare designation is renamed to name the
  firm already on it. "10/22" becomes "Ruger 10/22", "M1849" becomes "Colt
  M1849", "Type 53" becomes "Mosin-Nagant Type 53". 119 rows renamed, and
  **not one listing changed its model link** — the old name is kept as an
  alias, so a rename can only widen what a row answers to, never narrow it.

  **Nothing is inferred**, which is the whole safety argument: the firm is
  already on the row and already vouched for, and this only moves it into the
  name so the page and the matcher can both see it. Of 399 bare names, 122
  qualified. The other 277 are refused rather than guessed: 178 have a country
  but no maker, 86 have neither, and 13 have several — nine firms built the M1
  Carbine, and "Inland M1 Carbine" would be a lie about the other eight.

  Approved rows only, because discovery proposes bare designations on every
  scan and renaming the pending queue would churn the list somebody is reading.

  **The country answers where no firm can.** 178 of the 280 bare names carried
  a country and no maker at all, so the pass falls back to the nationality:
  "Model 1896" becomes "Swedish Model 1896", "Type 30" becomes "Japanese Type
  30". A firm still wins where there is one — "Ruger 10/22" narrows more than
  "U.S. 10/22" — and several makers or an unusable one fall through to the
  country rather than to nothing, which is how "CO M1864" would have become
  "U.S. M1864" had the firm not been fixed outright.

  The adjectives are checked rather than trusted: every one of the 27
  round-trips through `classify.extract_country`, because after this pass a
  model's *name is a title the classifier will read*, and an adjective it did
  not recognize would be a row teaching the classifier the wrong thing about
  itself. A country with no entry keeps its bare designation.

  **188 renamed in the second pass, 0 listings lost a model.** 91 approved rows
  are still bare and every refusal is principled: 86 have neither a country nor
  a usable maker, 4 have several makers and no country.

  Two of the 122 were caught by a guard worth keeping: **"CO" was in the maker
  table as an approved firm with eight listings**, read out of "SPENCER
  REPEATING RIFLE *CO* M1865" and "Spencer *Co.* Boston". A junk firm is
  survivable in a column; baked into a model's name it is not, because the name
  is what the page shows and what the matcher compiles. So a firm that is only
  a legal suffix — co, inc, ltd, gmbh, & sons — is refused, as is one that is
  pending or *disabled*: "CO" was approved and switched off, already dealt with
  by hand, and a pass reading only `status` would have quietly undone that.

  It has since been fixed at the source rather than worked around. "CO" reached
  five models and eight listings, and what it was standing in for was three
  firms nobody had written down — **Joslyn**, **Triplett & Scott** and
  **Cugir** (whose listings spell it "Cujir" as often as not). Two of the
  models were truncations as well: `TTC 7` and `PSL 7`, where discovery took
  the head of "TTC 7.62x25mm" and "PSL 7.62x54R" for the designation.

  And M1864 turned out to be the contested-designation case for real, not in
  theory: a **Joslyn carbine** and a **Triplett & Scott rifle**, both sold as
  "M1864", both in this catalog. It is now two rows, both answering to the bare
  spelling, told apart by the maker discriminator above — the first live use of
  it, and it reads each title correctly. `test_modern_shelf.py` was tightened
  to match: a shared spelling is allowed, but only where the rows carry firms
  that no rival shares. Two rows with overlapping makers, or none, are back to
  a coin toss and still fail.

  The shipped `app/seed/armory.yaml` was regenerated with it: 119 added, 119
  removed, every addition a rename of a removal, and the maker and caliber
  lists untouched. Without that a fresh install would re-seed "10/22" beside
  "Ruger 10/22" and manufacture the very collision the maker discriminator
  above exists to resolve.
- **Shipped** — The armory fills its own queue. Every scan ends by reading the
  listings it just stored and proposing the cartridges, firms and designations
  the table cannot explain (`services/discovery.py`); `make armory-discover`
  does the same over a whole catalog. Measured over 2,014 listings: 287 models,
  57 calibers, 20 manufacturers. Everything arrives pending, so nothing it
  writes can change what a scan decides about a listing.
  The design problem was never recall, it was junk — a queue nobody reads is
  worse than no queue — so each rule was measured before it was kept and each
  is narrower than the obvious one. Calibers come from the classifier's own
  reading, which already had to look like a cartridge. Models come from
  designation *shapes* and only from listings that are firearms and that the
  armory cannot already match; parentheses are stripped first, because that is
  where vendors put lot codes and every one of those has a designation's shape.
  Makers are the weak case: a firm's name has no shape, only a position (the
  words before a designation), so a candidate must be seen in two different
  listings before it is written down. A leading-capitals rule was tried first
  and measured at about half junk — "U.S.", "Ben's", "Vietnam Bring-Back
  Chinese".
  Two bugs fell out of building it, both latent for as long as the propose
  functions had existed: the session runs with `autoflush=False`, so proposing
  the same name twice without a commit added two rows and died on the UNIQUE
  constraint at flush — every earlier test committed in between, which is
  exactly why nothing caught it. And a maker propose path did not exist at all.
- **Shipped** — A fifth pass of misclassification reports from the site's
  owner, twenty-eight listings, and two causes. Most had **no rule fire at
  all**: a surplus title is often a maker, a designation and a caliber with no
  gun noun, so a generic "firearms" category is now read as a last resort and
  the caliber decides the kind. The rest were complete firearms carrying an
  accessory word — a barrel count ("SINGLE BARREL"), a missing bolt ("No
  Bolt"), an engraved slide, or a maker whose surname is a gun part ("FRANZ
  STOCK"). A category that is *only* a type word now outranks the accessory
  veto, unlike a collection like "M1 Garand & U.S. Rifles". 33 listings moved,
  29 of them the reported ones and the other four correct.
  A parts kit no longer counts as a firearm as well, and a **cut-up receiver is
  a parts kit** whatever the ATF calls it. That last rule was written twice: a
  bare "cut receiver" pattern took the JRA BM-59 and BM-62, which are built on
  a *billet cut* receiver — freshly machined, the opposite of demilled.
- **Shipped** — The armory curated end to end: 53 merges, 108 fills and 46
  designations disabled. Models carrying a kind went 51 → 159 and a country
  56 → 164; listings pointing at a model that could not say what it was fell
  **745 → 78**. The Lee-Enfields alone had been written six ways by five
  dealers. The disabled rows are the interesting half — `M16` was matching
  French Berthier carbines in 8mm Lebel, `Model 1911` the Colt automatic and
  the Schmidt-Rubin rifle — and they are turned off with a note rather than
  deleted, so the judgment survives a re-seed.
  Two bugs fell out of doing it. Six Zastava M83s titled ".357 Magnum" were
  stored as .38 Special, because the caliber extractor pooled title and
  description and let the *order of the table* decide; the title now wins, and
  68 listings were corrected. And `merge_models` was dropping the `country` of
  the row it folded away — missed when that column was added.
- **Shipped** — …but both of those patterns turned out to be **already fixed**,
  and the entry was stale. Measured before touching anything: 7.65 beside
  "Luger" reads as 7.65 Parabellum on all five live listings, and a bare 8mm is
  held back and weighed against the designation — 244 of 249 correctly Mauser,
  the other five Lebel. The `MODEL_CARTRIDGES` / `_AMBIGUOUS_BORES` split had
  done it and nobody updated this.

  What the measurement found instead was the gap underneath them. Nothing
  claimed a bare 8mm *for Lebel*, so the Mauser fallback took it with the word
  "Lebel" sitting in the title: `French Lebel Model 1886 Rifle 8mm` read as 8mm
  Mauser. The designation table knew Berthier and St Etienne and not the rifle
  the cartridge is named after. Added, and isolated against the whole catalog:
  **zero listings change**, because the nine Lebel listings are already right
  and three of them are bayonets the accessory rules keep uncalibered.

  **A scare this also produced, and the correction to it.** 32 firearms were
  found holding a caliber that `extract_caliber` declines to re-derive — titles
  ending "with bayonet" or "W/HOLSTER" — and that was written up here as 32
  listings about to lose their caliber on the next scan. **That was wrong.**
  The scan fills gaps and does not overwrite: `item.caliber = item.caliber or
  derived["caliber"]`, so a stored value is never replaced by a heuristic. None
  of those listings is at risk.

  Two things were wrong with the diagnosis as well as the conclusion. Only 20
  of the 32 reach `_accessory_leads` at all; the other twelve stop somewhere
  else. And the headline examples — `SWISS K11 W/BAYONET`, the Berthier — are
  in the `accessory_leads=False` group, so the veto was never their reason.
  `SWISS K11 W/BAYONET` states no cartridge and names no designation that
  implies one; its caliber comes from the armory's model match, which is the
  system working.

  What remains is smaller and still real: `_COMES_WITH` exists to tell "rifle
  w/ bayonet" from a bayonet, `_is_a_bayonet` uses it and `_accessory_leads`
  does not. A fix was attempted and **backed out** — guarding on the inclusion
  word rescued the *scabbard* in "Lebel cruciform bayonet with scabbard" and
  turned a genuine bayonet into a rifle, because `_BUNDLED_ACCESSORY` contains
  scabbards and not bayonets. Worth doing with `_BUNDLED_ACCESSORY`,
  `_is_a_bayonet`, `_ACCESSORY_COMPOUND` and `_is_the_head_noun` read together
  first; not worth doing from a wrong model of which one fires.
- **Shipped** — Better maker candidates, though not in the direction this
  entry expected. It proposed reading descriptions as the next signal; measuring
  the queue first said that was the wrong way.

  **Eleven candidates stood over the whole catalog and about one was a real
  firm** — `LUGER`, `TOKAREV`, `SKS`, `Fusil Gras`, `CO`, `Ordnance`, `Weapons
  Micro Galil`. Not "two in three" any more, and for a good reason: approving a
  maker is what stops it being proposed again, so the real firms have been
  taken and what reaches a human now is the residue. The problem is precision,
  and reading descriptions would have added recall — more candidates, the same
  junk fraction, more attention spent.

  Two vetoes, both measured rather than imagined:

  * **A name the caliber tables read as a cartridge is not a firm.** The
    positional rule cannot tell a maker from a designer or a pattern name;
    `extract_caliber` already can. Removes TOKAREV, SKS, Fusil Gras.
  * **A name with nothing in it but a corporate suffix is a fragment** — what
    is left when the leftward walk stops at a comma. Removes CO and Ordnance,
    and keeps "Delaware Machinery" and "Springfield Armory", where the suffix
    is part of a real name.

  **Eleven to six, with the real firm kept.** Deliberately stopped there: the
  obvious next veto — "the name appears in an armory model name" — would reject
  **Mauser**, which is both a firm and a model word.
- **Shipped** — Record whether a stored field was **stated by the vendor or
  derived by the rules**. Migration 0031, four columns on `items` and
  `app/services/provenance.py`.

  That single missing fact was what made `reclassify recompute=1` unusable as a
  maintenance step: scoped to nothing but the caliber it changed **3,187 of
  11,038 listings**, 2,251 of them to nothing at all, because it could not tell
  a caliber the rules guessed from one the dealer printed. A Carl Gustafs 1896
  stated as 6.5x55mm Swedish came back 8mm Mauser; a Carcano carbine whose own
  title reads "6.5X52" came back 7.35x51mm. The scan had always known which it
  had — `item.caliber = scraped.caliber or item.caliber` and then
  `item.caliber = item.caliber or derived["caliber"]`, two lines that knew the
  answer and threw it away.

  Four sources, and the gate is a whitelist: `derived` and `catalog` may be
  rebuilt, `vendor` and `override` may not, and **neither may a value nobody
  recorded**. That last is the important half — every row written before this
  existed has no source, and treating those as fair game reproduces exactly the
  damage. Verified against the real catalog: the same command that changed
  3,187 listings now changes **0**, reports `caliber: 11038` left alone, and a
  four-field comparison over all 11,038 rows confirms nothing moved.

  **A spelling is not a source.** The armory normalizes ".32 ACP" and "7.65mm
  Browning" into one answer and the maker table spells "S&W" as "Smith &
  Wesson"; neither is a new opinion about the gun, so both go through
  `respell`, which changes the value and leaves the source alone. Recording
  them as the catalog's would hand a rebuild permission over the vendor's own
  fields — the original bug wearing a hat.

  **The `override` source closes a hole that predates the module.**
  `reclassify` never read the override table at all, so a rebuild quietly undid
  a person's correction until the next scan put it back.

  Shown on the item detail page under each derived value — "from the shop",
  "read from the listing", "from the armory", "corrected by hand" — because it
  is the difference between a value worth correcting and one worth trusting,
  and the person deciding whether to override cannot tell without being told.
  Nothing is shown for an unrecorded origin: the honest answer there is
  silence.

  **Deliberately not backfilled**, so it earns nothing on the day it ships. A
  backfill would have to guess which values were the vendor's, and that guess
  is the thing being fixed. It was meant to fill in as each site's next scan
  rewrote its rows, and did not until September 2026 — see the next entry.
- **Shipped** — `catch-up` runs a provenance-scoped recompute on upgrade, so
  a rule fix reaches stored listings without anybody remembering.

  **The first attempt would have done nothing, and the reason was a bug in
  the entry above.** It says sources "fill in as each site's next scan
  rewrites its rows". They did not: `provenance.fill` returned early on any
  field already holding a value, so no row written before migration 0031 ever
  gained a source. On the dev database, after weeks of daily scans, 11,039 of
  11,041 listings still had an unknown caliber origin, and the gate refused
  every one of them.

  **The fix is `fill(adopt=True)`**: when a scan re-derives a stored value of
  unknown origin and gets *the same value*, it records where that value came
  from. That is only safe where the vendor cannot have been the source, so it
  is asked only for scrapers that state no caliber, country or maker
  themselves — `SiteScraper.states_facts`, set on the 14 that do, with
  `test_states_facts.py` reading each scraper's source so a new one that sets
  a fact cannot forget the flag. A value the rules would *not* produce now
  stays unknown and untouched.

  Measured: one scan of Axis Arms took it from 83 unknown origins to 1, and
  the recompute over the whole dev catalog then changed nothing but two
  blanks, which the old fill-only pass also filled. A second run is a no-op.
  Its reach grows with each scan, site by site.
- **Shipped** — Carrying a curated armory off a running instance. The armory is
  edited on a live instance and *shipped* from `backend/app/seed/armory.yaml`,
  so the two drift the moment somebody approves a model in production — and the
  only way back was a shell on the server, which an administrator using the web
  pages does not have.

  Two buttons on the Armory page. **Download armory** is a plain link, which
  works only because the session is a cookie; **Email it to me** sends the file
  attached, to the requesting admin's own address and no other, because this is
  the whole curated catalog and a box that could send it anywhere is a way to
  take it out with one stolen session. Both are the same bytes `milsurp armory
  export` writes, and there is a test that what comes out of the browser goes
  back in through `armory sync` with a zero-change plan.

  **The file's own header had been wrong for some time.** Every export told the
  reader to run `milsurp catalog export` and `milsurp catalog sync` — neither
  is a command this CLI has, so anyone following the instructions in the file
  got `invalid choice: 'catalog'`. Now `armory`, pinned by a test, since the
  header is the only instruction most people will ever see.

  The email says what to do in prose rather than as a command line. The steps
  are the same on every checkout; the commands are not — branch, remote and
  whether there is a review step are all site policy, and a message that
  guessed would be wrong on somebody's machine while looking authoritative.
  Naming the file to replace is the part nobody can guess.
- **Shipped** — An armory edit says what it cost the catalog. Approving a
  model, adding an alias to a cartridge, switching a row off or deleting one
  re-matches every listing whose text mentions any of the spellings involved —
  which is the point of the table, and is also several hundred listings
  changing while somebody looks at one dialog.

  **The count was already being computed and thrown away.** `reprocess()` has
  returned it since it was written and the maker endpoints have reported theirs
  throughout; the caliber and model writes dropped it, so the two most
  consequential edits on the page were the two that said nothing. Each now
  answers *"3 listing(s) re-matched."* Deleting returns a body rather than 204
  for the same reason: a dialog that closes on success tells an admin nothing
  about the rows that just moved underneath it.

  Scoped to the armory's own reach — the model link and the caliber. Country,
  maker and kind are settled by rules that live elsewhere, and re-deriving them
  from here would duplicate `_apply_catalog` in a second place, which this
  codebase has already done twice.
- **Shipped** — Undo for an armory edit. Migration 0032,
  `app/services/armoryundo.py`, and an **Undo** button on the audit log.

  **The audit log could not drive it as it stood**, which the planned entry had
  been optimistic about. It recorded *that* a row changed — who, when, which
  fields — and never what those fields held, so it could say "somebody edited
  the K31's aliases at 14:02" and not what they were at 14:01. That answers
  "who did this" and not "put it back", which is the question somebody actually
  has on seeing *412 listing(s) re-matched* under a dialog they have just
  closed.

  So the log gained one column holding JSON. Not a table of its own: an undo
  belongs to the event that needs undoing, it is read exactly when that event
  is read, and a parallel history would be a second thing to write and prune in
  step with the first. Unstructured on purpose — the shape differs per target,
  and a column per field would be a schema change every time an editable field
  is added, for a value nothing ever queries.

  **A delete comes back with a new id, and that turns out not to matter.** The
  listings pointing at a deleted row were unlinked when it went, so restoring
  it cannot restore them by id — but the armory matches by *spelling*, so
  re-reading every listing that mentions the restored names links them to the
  new row and the count comes back where it was. There is a test for exactly
  that, because it is the claim the feature rests on. (The id is deliberately
  not asserted either way: SQLite may hand back the same one, and the feature
  works regardless precisely because nothing depends on it.)

  The button appears only where the server says the change is revertible — an
  armory edit or deletion that recorded a before-state. Everything logged
  before this migration has nothing to restore, and a button that answers with
  an error is worse than no button. A revert is itself logged and is not
  revertible: undoing an undo is the same operation on a newer event, which is
  what somebody means by "actually, put it back again".
- **Shipped** — Admin UI for the rest of the classification heuristics.
  Migrations 0029 and 0030, three tables and one page with three tabs:
  **38 countries, 52 caliber designations and 43 keywords** — the 21 accessory
  words and the two lists that veto them, 8 promotional phrases and 14 firearm
  words. All of it used to be tuples and regular expressions in
  `app/services/classify.py`. Teaching the application that "Ishapore" means
  India, or that a Mauser ES340 is a .22 trainer, was a code change, a review
  and a deploy — for a fact about rifles the operator knows and the programmer
  does not.

  **They could not follow the maker list exactly, and the difference is the
  interesting part.** A maker is matched by `manufacturers.extract(session, …)`,
  called from the scan where a session exists. These three are matched inside
  `classify.enrich`, which *scrapers* call — and a scraper has no database
  session and should not be given one: it runs against somebody else's website,
  and the moment it can write to the database it is a different kind of
  program. So each list is a process-wide registry that loads once and is
  dropped when the table changes, and every write in the API calls
  `invalidate()`. Forgetting that is the failure this shape of code has: the
  edit saves, the page shows it, and nothing classifies differently until the
  process restarts, with nothing on screen to say why. There is a test for it
  on every one of the three.

  **Literal text, never patterns.** A regular expression typed into a form is
  both a way to hang the process and a way to match something nobody meant. So
  a rule is a list of spellings, matched on word boundaries, and the three
  things the regexes could say that a spelling cannot are three columns:

  * `requires` — a second list, also literal. Eleven of the forty-eight caliber
    patterns were "these two things co-occur" rules written `X.*Y|Y.*X`, which
    is how the table says "Mauser and 8mm in the same listing".
  * `whole_word` — the difference between "walther pp", meant to catch a
    Walther PPK, and "ak", which must not catch Krakow. The original drew this
    line with `\b` on some rules and not others; the column makes it visible.
  * `match` on a keyword — `word`, `suffix` or `substring`. The accessory words
    were substring tests, and one was quietly wrong for every Springfield in
    the catalog: "spring" is inside "Springfield", so a Springfield Model 1903
    was an accessory and never got a caliber, 23 of the 28 in the database.
    They are whole words now. `suffix` is the one deliberate exception, for an
    optic, which is named by what it is on the end of. The two veto lists stay
    `substring`, faithfully: "gun" reaching "shotgun" is the point of writing
    it that way, and narrowing them is a change to make on purpose and measure.

  **Seeded from the constants, and measured against them.** The countries table
  is byte-for-byte equivalent: *11,038 listings compared, 0 differences* — which
  took three tries. Seeding each country's own name as a spelling looks
  obviously right and moved 38 listings, because the pattern it replaced for
  Finland was `\bFinn(?:ish)?\b` and never matched the word "Finland". The
  seed carries the spellings the code had and no more; adding "Finland" is now
  a one-line edit on a page, which is the whole feature.

  The caliber table is **not** byte-equivalent, and here is exactly where it is
  not. Measured end to end through `extract_caliber` across all 11,038
  listings: **23 change, every one of them from wrong or absent to right.**

  * `requires` is unordered where three of the original patterns were
    one-directional. `swiss.*rifle` wanted "Swiss" *before* "rifle", which no
    W+F Bern listing writes. Eleven Swiss rifles and a Chatellerault Gras that
    state their identity plainly were getting no caliber at all. The seven
    rules the author wrote both ways round say what was meant; the three
    written one way round are where the hand slipped.
  * The `.22 Long Rifle` rule now accepts the spelling without the leading stop
    and is tried before the Swiss rule. Twelve more, six of them positively
    wrong rather than blank: a Mauser ES340, a Model 410, a Mauser 107 and a
    625B training rifle are .22 rimfire sporters that the `mauser` + `8mm` rule
    was filing as 8mm Mauser, and a Tikka M91 trainer was filed as 7.62x54R.

  Nothing loses a caliber it had, and the part-or-gun verdict is identical on
  all 11,038.

  **The three keyword lists live in one table because their order is the
  rule.** A gun sold *with* an accessory is a gun; a title that names a gun is
  a gun; only then do the accessory words get a say. Split across three tables
  and three tabs, somebody could edit half of a rule, so they are one tab that
  says the order on the page and one registry that applies it.

  **Two things deliberately left alone.** Ordering within the designations is a
  number an operator types, not a drag handle: the first match wins and the
  list is 52 long, so a gap-of-ten scheme that survives an insertion beats a
  gesture that renumbers everything. And nothing on this page rewrites the
  catalog — a rule change reaches stored listings only through `make reclassify
  recompute=1 fields=…`, scoped, because an unscoped recompute also clears the
  makers the vendors supplied. An edit that silently touched eleven thousand
  rows is not something to find out about afterwards.
- **Shipped** — Manual override fields on an item, preserved across re-scrapes.
  Migration 0028, `item_overrides`, one row per listing, applied **last** — after
  the vendor's own fields, after the heuristics, after the armory.

  The pipeline is built to be recomputed, which is what lets one rule fix reach
  eleven thousand listings and exactly what made a correction typed into the
  database last until the next scan. An override outranks all of it, and is
  narrow on purpose: caliber, country, manufacturer, model and kind — the
  derived fields. Price, title and URL are the vendor's own words, and
  disagreeing with those is not a correction.

  **A blank field means "no opinion", never "clear it"**, so correcting a
  caliber does not assert that the country is unknown — the API uses
  `exclude_unset` and an explicitly empty field removes that one override.
  It records who and why: an override nobody can explain is one nobody can
  safely undo, and the person reading it will not be the person who set it.

  In its own table rather than as columns on `items`, so `reclassify
  --recompute` — whose whole job is to rebuild derived fields — cannot mistake
  one for derived data. Clearing an override deliberately does *not* restore
  the derived value: what that should be is the scan's business, and guessing
  from this side would be a second implementation of the pipeline.
- **Shipped** — Vendor boilerplate taken off the end of descriptions.
  `app/services/boilerplate.py`, applied where the scan stores the text so
  every reader — detail page, digest, the classifier reading prose for facts —
  sees the same thing. **1,067 of 10,775 descriptions trimmed, 3.6% of the
  characters.**

  Conservative by construction, and each guard is there because an earlier
  version did the harm it prevents:

  * **Only from the end, whole sentences, stopping at the first that is not
    boilerplate** — so a policy sentence mid-description is never touched.
    "Shipped to my FFL in 1962" is part of a story about a gun.
  * **A cap on how long a removable sentence may be.** Parts-kit contents lists
    have no full stops, so one arrives as a single 700-character chunk; an
    incidental match inside it removed a real description from four listings,
    59% each.
  * **A cut at a mid-text `DISCLAIMER:` marker rather than dropping the chunk
    containing it.** Dealers write condition notes with no punctuation either,
    so the notes and the disclaimer arrive as one sentence — and removing the
    sentence removed the condition report, which is the part a buyer reads.
  * **A floor and a share limit.** `Description **C&R FFL OK**` is 26
    characters and all of them useful: C&R eligibility is a fact about the gun.

  The rule throughout is that leaving boilerplate in is a small harm and
  cutting a description short is a large one, so every judgment call goes the
  same way.
- **Parked** — Optical character recognition of proof marks from photos. Fun,
  but a long way from paying for itself.
- **Shipped** — C&R eligibility. `app/services/curio.py`, three columns on
  `items`, migration `0037` to backfill, a `curio=` filter and facet on the
  browse page, and a line on every listing saying where it stands.

  **The columns hold evidence, not a verdict**, and that is the decision the
  rest follows from. The ATF's first limb is a *rolling* fifty years, so
  "eligible" is a statement about today rather than about the gun: something
  made in 1977 is not eligible now and is in 2027. A column holding the answer
  would be wrong within the year with nothing having changed. So `cr_stated`
  and `manufacture_year` hold what the shop actually said, and the verdict is
  computed when it is asked for — in Python for a listing, as a SQL clause for
  a filter, from one function each so the browse count cannot disagree with the
  page it opens. `test_curio.py` asserts they agree over every combination
  rather than trusting that they were written together.

  **Three states, describing the evidence rather than the law:** eligible by
  age, not eligible by age, not known. Deliberately not "C&R: no" — the other
  two limbs are a museum curator's certification and being novel, rare or
  bizarre, and neither is visible here. A gun under fifty may still be a curio.

  **Firearms only — fixed after it shipped.** The first version gave every
  listing a verdict, so a 1943 cap, a book or a bayonet read as "C&R eligible"
  and the facet counted them. C&R is a class of *firearm*: a listing that is
  neither a rifle nor a handgun, or that is a parts kit (no receiver), now gets
  no C&R line at all and no filter state picks it up — not "not known", which
  would say the question is open. The test sits beside the date arithmetic in
  `curio.applies()` and `curio.clause()`, not in the stored evidence, so a
  reclassify that moves a listing into the firearm buckets needs no re-read.

  **The number was measured twice, and the first one was wrong.** A naive parse
  trusting any four-digit year resolves 66% of the catalog — and is wrong on
  exactly the listings that matter, because a year in a milsurp title is
  usually a *pattern*: `M1911A1` reads as 1911 whether the gun left Colt in
  1943 or a reproduction shop in 2020. Refusing bare years entirely is honest
  and resolves **26%**, which is not a feature. What recovers it is the armory:
  a year is read as a date only when it is not in a designation context
  (`Model 1873`, `Mk III`, `91/30`) *and* does not appear in the curated name
  of the model the listing matched. Measured over 3,919 active listings — 623
  (16%) where the shop says so outright, 413 (11%) with an explicit
  manufacture date, 1,532 (39%) with a year that is not the model's own, and
  1,351 (34%) that say nothing. **66%, arrived at honestly.**

  The backfill runs in the migration rather than in a command somebody has to
  remember: `debian/milsurp.postinst` applies outstanding migrations before it
  will start the service, and this is a derivation over text already stored, so
  there is nothing to re-scrape. 4,072 listings in 0.60s. Re-runnable through
  `cli.py curio-backfill --recompute` for when the patterns are tightened.

  **An unknown `curio=` value is refused with a 400**, where the `kind` filter
  beside it drops one it does not recognize. The failure modes are not
  comparable: a mistyped kind returns more guns than were asked for, and a
  mistyped `curio=eligble` returns *every* listing — including the ones that
  are not eligible — to somebody filtering on exactly that because of what
  they are allowed to buy.

  Three bugs the tests found, one of them nothing to do with this feature:

  * The bulk write worked against a Connection and failed against a Session —
    the ORM reads `execute(update(Item), [...])` as its own
    bulk-update-by-primary-key. It goes through the Core table now, which means
    one thing on both.
  * A Core write goes around the identity map, so anything the caller already
    had loaded stayed stale. It matters to neither caller here, which is
    exactly why it was worth fixing rather than leaving for the next one.
  * **`drop_column_if_present` was unsound, and had been for three
    migrations.** Batch mode rebuilds the table, and the rebuild emits invalid
    DDL for the generated `search_document` column added in `0034` — `near
    "STORED": syntax error`. Nothing had hit it because every column drop in
    this history predates that column; `0037` is the first after it. The helper
    now drops outright where the engine allows it, which is everywhere this
    project runs.
- **Shipped** 2026-12-03 — Antique status (made in 1898 or earlier), on C&R's
  terms. `app/services/antique.py`, one column on `items` (`antique_stated`,
  the shop's own word), migration `0089` to backfill it, an `antique=` filter
  and facet beside C&R on the browse page, saved searches and want lists, and
  an Antique line under the C&R line on every firearm listing. Requested by the
  owner: the Year made filter's "pre-1899" only answered for listings with a
  year.

  **A derived verdict, as for C&R.** The 1898 cut-off does not roll, so a
  stored answer would not go stale, but its evidence is the year evidence C&R
  already keeps, and that is re-read on its own. Deriving it means a better
  year reaches the antique answer without another backfill. `status()` and
  `clause()` are held to one answer over every combination by
  `test_antique.py`. Firearms only, never parts kits; a reproduction reads as
  silence. The other legal route to "antique", a replica that takes no fixed
  ammunition, is not this question.

  **The shop's word, read narrowly.** Measured on production 2026-12-03: 1,282
  active firearm listings use the word, and in descriptions most uses are not a
  claim: "antique condition", "Flayderman's Guide to Antique American
  Firearms", "a well known antique dealer", "NRA antique standards". So the
  word counts in a title unless it names a finish ("Antique Silver"). In a
  description it counts only as a statement of status: beside "no FFL", after
  "considered" or "classified", as "pre-1899" or "pre-98", set off as a label,
  or standing alone at the end, as Joe Salter and Simpson Ltd close every
  antique's write-up. A denial ("not an antique") is read first. That gives 681
  claims out of 36,970 active firearms.

  **Which wins was measured, not assumed.** A year the listing says the gun was
  made in, or a published serial table, outranks the shop: "Antique Colt Single
  Action Army Revolver - 1915 Production" is not an antique. The shop outranks
  any other year, including one the C&R reader found written as a date. That
  was tried as strong and lost: "Finnish M39 Mosin-Nagant on Antique 1895
  Receiver, 1942 Sako Barrel" is an antique by its receiver. Where the shop's
  word met a loose later year (16 listings), the shop was right nearly every
  time: Swiss 1889 and 1897 cadet rifles, a Mannlicher 1888/90, a Colt 3rd
  Model derringer, Joe Salter's Tranter and Vetterli write-ups.

  **The result on production:** 2,431 active firearms antique, 9,433 not, and
  25,106 unknown, the same "Not known" share C&R has and offered as a filter
  state for the same reason.

### Calibers as a managed list, like makers — **Shipped**

Built as specified. `calibers` is a table with a display name, aliases one per
line, a position, an `enabled` switch and the same approval gate the makers have,
and it is edited from the **Calibers** tab of the armory. An edit re-files every
listing it reaches and reports how many moved, through the same `reprocess`
machinery the manufacturers page uses. It was seeded from
`CALIBER_NORMALIZATIONS`, so nothing was lost.

**The bare-bore case is what it turned out to be for.** The plan guessed this,
and a day of curation proved it: the percussion end of the catalog is written as
a number and nothing more. A Colt Dragoon is `.44`, a Colt 1849 Pocket is `.31`,
a Colt 1851 Navy is `.36` — 137 listings between those three — and each is an
honest answer rather than a gap, because a ball is a diameter and not a
cartridge. What the table adds is the ability to say *which* of them is a
diameter and which is a cartridge wearing one as a name.

**What curating it actually found.** 44 merges, 26 renames and roughly 1,100
listings re-filed, and the interesting part was not the tidying:

- **Two condition grades were live matching rules.** `.30 Luger` carried the
  alias `8/10` and `.30 Mauser` carried `1/10`, so a vendor writing "bore rated
  8/10" got a cartridge out of it. Nothing had been hit yet.
- **`7.62x25mm Tokarev` claimed `7.63x25mm Mauser` as an alias**, and they are
  different cartridges — the Mauser round is safe in a Tokarev chamber and not
  the reverse. Every C96 spelled that way was mis-filed.
- **One row held two cartridges more often than expected.** `8x50mmR` was Steyr
  Mannlichers *and* a Lebel; `7mm` was 7×57 Mausers, 7mm pinfires, four Baby
  Nambus and seven Arisaka Type 99s that are 7.7; `.30 Caliber` was twenty-one
  Lugers, a C96, an M1 Carbine and a Brazilian Mauser. None of these is
  reachable by pattern-writing — each listing had to be read.
- **A vendor's own word beats every heuristic.** Simpson Ltd. state a type per
  listing and leave it blank on accessories, which is what `Item.stated_kind`
  now carries. It cut their untyped listings from 1,051 to 284.

**Both lessons from the maker work held.** Position decides ties and is used —
`Steyr M95/30` sits at 999 so it is tried before the ambiguous `Steyr M95`,
which carries both its cartridges and therefore fills neither. And a name
claimed by two rows identifies neither: `.22 LR` carried `.22`, `22 CAL` and
`22 Long` as aliases and swallowed every other .22 rimfire, including a
cartridge — `.22 Long` — that is not it.

**What is left is judgment, not machinery.** Roughly twenty listings name a bore
and nothing else (`7mm`, `11mm`, `14mm`, `10.3MM`, `16x42`), and no rule will
settle whether a "MONDRAGON FSLK 15" is 7×57 or 7.5×55. Those want somebody who
knows the guns, which is exactly what the table exists to let them express.

### Market pricing — "is this a good deal?"

#### What left the shelf, and at what — **Shipped** 2026-09-30

A first answer to piece 1 below from data already in hand, while the external
sources wait. `market.departures` takes the **last asking price** of firearms a
shop marked sold or took down, by armory model or caliber, as quartiles with
the same five-listing floor and one-shop warning as the shelf bands. It is on
the Market page between the shelf and "How fast they sell", and a listing's
page carries its own model's figure under the price spectrum.

It is labeled an asking price throughout, because that is what it is. No shop
publishes what a gun went for, and a listing that was taken down may have been
withdrawn rather than sold. But it is better evidence of where the market
clears than the shelf, which over-represents whatever has not sold. Measured on
production when it shipped: 962 firearms had left the shelf at a known price
(352 marked sold, 610 taken down), enough to quote 27 models and 34 calibers.
The sample is also concentrated: Legacy Collectibles alone is 230 of the 610
taken down, which is what the one-shop flag exists to say. A listing already
gone the first time it was seen is left out, because we never saw it for sale.

The earlier note that "comparing the shelf against what has left it is not
sound at this volume" was about using the *gap* between the two as a verdict,
and that still holds. This quotes the departures on their own, with their
sample size, and draws no verdict from them.

Piece 3's condition axis now exists too: the collector details (Data quality,
below) put a stated condition on one scale, and the collection's valuation
already narrows to the same condition where there are enough listings.

**Planned.** The application can already say what a vendor is asking and how
that has moved. It cannot say whether the price is *good*, which is the question
somebody watching surplus actually has. The pieces:

1. **A reference source for realized prices.** Asking prices are what this
   application already collects, and they are not evidence: a rifle listed at
   $900 for eight months is not a $900 rifle. What is wanted is what things
   *sold* for — completed auction results. Candidates, in rough order of how
   usable they look:
   - **GunBroker** — the largest volume of completed sales in this market, and
     it has a real API. Terms and pricing need reading before anything is
     built; scraping the site instead is likely against its terms and would be
     the wrong way round when an API exists.
   - **Rock Island Auction, Morphy's, Amoskeag** — published results archives,
     smaller volume but skewed towards exactly the collector-grade surplus this
     application follows, and each result carries a condition description.
   - **Blue Book of Gun Values** — the reference dealers actually quote, but
     licensed and priced accordingly.
   Whatever is chosen gets a scraper like any other vendor, obeying robots.txt
   and its own crawl delay, into its own table rather than into `items`.

2. **Something to key the reference against.** This is the hard part and it is
   already underway: `manufacturers` and `manufacturer_models` exist, and the
   caliber work has shown how much of this is domain knowledge rather than
   parsing. A price for "Mosin-Nagant M44" means something; a price for
   "RUSSIAN M44 CARBINES good condition, cracked stock (toe)" does not until it
   has been reduced to a maker and a model.

3. **A distribution, not a number.** Condition dominates surplus prices — a
   matching-numbers rifle and a refurbished one are different objects at the
   same model number — so a single "book price" would be confidently wrong in
   the way this project keeps having to learn. Store the sold prices and quote
   a percentile: "asking less than 80% of recent sales of this model". With the
   condition grade as a second axis where the source supplies one.

4. **The UI.** A small distribution strip on the item detail page with the
   asking price marked on it — the reader can see both the spread and where
   this one sits, which a single "23% below book" cannot show. Then a **Good
   Deal** filter on the browse page, which is the whole point of the feature.

**What would make it dishonest, and must not be skipped.** A minimum sample
before any claim is made, the sample size shown next to the claim, and no
verdict at all for a model the reference has three sales of. The
caliber-to-maker inference in `crosscatalog.py` is the precedent: measured
against the real catalog, the obvious version of that filed thirty-two M1
Carbines under Marlin on the strength of three rows. The same trap is waiting
here, and it is worse, because a number with a currency symbol on it reads as a
fact.

### What it costs delivered — **Shipped** 2026-09-30

A $50-cheaper rifle with $65 shipping is not the better deal, and every price
here was a shelf price. A firearm now carries three numbers added up: its
price, the shop's charge to ship one gun to a dealer, and the reader's own
dealer's transfer fee (`app/services/delivered.py`, migration 0050).

**Shipping is the shop's own figure or nothing.** Each scraper declares
`shipping_long_gun` / `shipping_handgun` with the policy page it was read from
and a note, and `test_shipping_declared.py` makes declaring it part of adding a
vendor, as the newsletter link is. The survey (2026-09-30, every request under
our own user agent and within robots.txt) found **nine of thirty-nine** shops
state a flat firearm charge: Centerfire $19.99, DuPage $32.25 (with the adult
signature), Atlantic $30 per order, Recoil $9.99, CMP $35 per rifle, Simpson's
$50 minimum, and free at Sportsman's, Target Sports and Ancestry. The rest
calculate it at checkout, tier it by order total (Joe Salter), or charge the
carrier's rate (Empire Arms), and declare only a note. An administrator can
override a figure on the site's own page without a release.

**A missing part is said, never assumed free.** When shipping or the fee is
unknown the total reads "at least" and names the missing part. The fee is set
on any listing, next to the total, rather than on a settings page. Firearms
only: a bayonet ships to the door at whatever the cart says.

Not done: ranking Hot deals on the delivered price. A per-shop shipping figure
exists for fewer than a quarter of the shops, so re-ranking on it would reward
the shops that publish one rather than the cheaper guns.

The one fee became a list of dealers on 2026-10-09; see below.

### FFL dealers, and arrows on the full-size photo — **Shipped** 2026-10-09

**A list of dealers in place of one transfer fee.** A reader keeps each dealer
they use at `/dealers` (under Yours in the rail): name, address, website and
transfer fee, entered by hand (`ffl_dealers`, migration 0061; `app/api/dealers.py`).
Every calculation uses the lowest fee on the list -- `User.ffl_transfer_fee` is
now that, computed -- so the delivered price on a listing, the wishlist's
lines and totals, and the C&R waiver all work as before. The listing says whose
fee it is ("$25 transfer at Corner Guns") and links to the list; the wishlist
shows the fee and dealer read-only with the same link. A website typed without
a scheme is taken as `https://`; anything else that is not an http(s) address
is refused, since the page makes it a link. The migration turns a fee already
set into a dealer named "My FFL dealer", and the downgrade puts each reader's
lowest fee back.

**Previous and next on the full-size photo.** The lightbox has arrows over the
photo at its edges and a "2 of 7" count. They stop at the ends rather than
wrapping, as the arrow keys and the thumbnails do, and move the gallery
underneath with them.

### New-gun prices, and the makers' own pages — **Shipped** 2026-10-10 (slice 1) and 2026-10-11 (slices 2–4)

Asked for on 2026-10-10. A used carry gun's listing says what it costs and
what used ones like it go for; it does not say what the same gun costs new,
or where the maker describes it -- which is what a reader goes to Google for.
Four slices, each shippable on its own and each building on the one before.
Concealed carry first, because that is where nearly every gun still in
production is; the milsurp and antique catalog has no new equivalent and is
kept out of all of it by one flag.

**Why not barrel lengths and finishes on the model.** An armory model is a
*design*: "Taurus Tracker", "Glock 19", "S&W 642". A barrel length and a
finish belong to a *product* within it -- the Tracker alone is .44 Magnum,
.357 and .22, in 2.5", 4" and 6.5", black or stainless, each combination its
own UPC at its own price. On the model they would either multiply it into
dozens of rows, breaking the model filter, the valuations and the price
spectrum, or squeeze lists into fields that cannot say which combination
exists. They get a layer of their own under the model instead (slice 2).

#### Slice 1 — Modern production, and the maker's page one click away — **Shipped** 2026-10-10

Migration 0062; `services/makerlink.py`; the Armory page's model and maker
forms. The shipped armory flags 61 concealed-carry models still in production
-- Glocks, the P365 and P320, M&P and Shield, SP101, MAX-9, the XD-S line,
Kahrs, SCCYs, Shadow Systems -- links the 33 of them that the queue had
approved with no maker to their maker, and gives 23 makers their websites.
The vintage carry guns (Walther PP, Mauser HSc, Beretta 1934, CZ 27, Colt
1903) are left unflagged on purpose. A model whose armory row names no maker
still gets the search, through the maker the listing itself names.

* `FirearmModel.modern_production`: still made, or recent enough that the maker
  has a page for it. Off by default; every later slice reads only these.
* `Manufacturer.website`, and `FirearmModel.maker_url` for the model's own
  product page.
* On a listing whose model is in modern production: **the maker's page** when
  the model has one, otherwise **a search of the maker's own site** for the
  model -- the Google search a reader was typing by hand, as one click.
* Both edited on the Armory page and carried by the export and the shipped
  armory file, which is how production gets them: the concealed-carry models
  flagged and their makers' websites filled in.

Value on its own: the one-click link, and a curated list of which models are
current -- the scope every later slice needs.

#### Slice 2 — Variants, and barrel and finish read off listings — **Shipped** 2026-10-11

**What shipped**: migration 0064, `ModelVariant`, `services/variants.py`,
`api/variants.py`, the variants editor in the model's dialog (with "Approve
all pending") and the variant line on a listing. Police surplus was flagged
in production first -- 25 models and 4 maker websites -- and exported, so the
shipped armory now carries 86 modern-production models and 27 websites. A
listing's barrel and finish are read only for a model in modern production,
on every scan and by `cli.py reclassify`; it is linked to a variant only when
narrowing leaves exactly one, and a stated barrel or finish no approved
variant has matches none. `items.variant_id` has no foreign key, like the
other armory links on `items`: SQLite cannot add one beside the generated
search column. Variants travel in the export and the shipped file, matched by
label on sync so their ids -- and the listings linked to them -- are kept.


**And Police surplus joins Concealed carry here** (asked for on 2026-10-10).
Department trade-ins are nearly all current guns -- Glock 17s, 19s, 22s and
23s, P229s and P320s, M&P40s, Beretta 92s, Sig and Smith & Wesson revolvers,
and long guns like the Remington 870 and the Colt and S&W carbines -- so they
want the same new-gun comparison, and "a trade-in at $329 against $549 new"
is the whole case for buying one. The first step of this slice is the same
pass slice 1 made over carry: read production's police-surplus listings for
the models they match, flag the ones still made as modern production, link
their makers, and carry it all in the shipped armory file. The variants, and
the barrel and finish read off titles, then cover both categories from the
start -- the police shops write both just as consistently ("LEO Trade-In
GLOCK 22 Gen 4 .40S&W", "Sig P229 9mm w/ Rail", "4in Stainless").

* `model_variants` under a model: caliber, barrel length, finish, UPC, the
  maker's part number, MSRP and its own maker URL. Pending until approved, like
  every other armory row, and edited on the model's dialog.
* A listing's **barrel length and finish** read from its title. The used-gun
  shops write both in fixed places -- Greentop's `3" MATTE`, `4.75" FDE`,
  `1.875" BLUED`; We Buy Guns' `TWO TONE` -- and finish is a short
  vocabulary: blued, stainless, matte or black, nickel, two-tone, FDE,
  Cerakote. Barrel length is already read for the carry rule.
* **Matching narrows rather than guesses**: model (as today), then caliber,
  then barrel, then finish, stopping when the listing runs out of information.
  "TAURUS TRACKER M44 PRE OWNED" narrows to the .44s and no further; "4"
  STAINLESS" narrows to one. The listing shows what it matched.

Value on its own: used guns compared like with like -- a 2.5" with 2.5"s --
and the variant facts on the page.

#### Slice 3 — The makers' own sites: MSRP, finishes and barrels — **Shipped** 2026-10-11

**What shipped**: `services/makersites.py` and `cli.py armory makers
[--maker NAME]`, run by hand rather than on a schedule -- every pass produces
pending variants for a person to approve, so it runs when somebody is there
to do that. A second pass refreshes MSRP and the maker URL on a variant it
already found (by part number, else UPC) and leaves the approval alone.

* **Ruger**: the line's "models" page (`/products/<line>/models.html`) for the
  cards, then each model's spec sheet for MSRP, UPC, barrel and finish.
* **Smith & Wesson**: the `pistols` and `revolvers` category pages, whose
  `__NEXT_DATA__` carries every product's SKU, MSRP, caliber, barrel and
  finish -- two requests for the whole catalog. A product is given to the
  armory model its name carries most specifically, with a model number only
  counted beside the word before it: "Model 10" is not the 10 in "10mm" on a
  Model 610.
* **Kimber** (2026-10-11): `sitemap.xml` lists every product page at the top
  level of the site, so the catalog is one request; the reader then asks only
  for the pages whose address names the model, and gives each product to the
  model named earliest in it ("micro-9-stainless-raptor" is a Micro 9). A
  product page states MSRP, caliber, barrel, slide finish, product number and
  usually UPC; the configurable family pages ($0.00, no product number) are
  passed over. The armory had **no Kimber models at all** -- 49 of 54 Kimber
  listings for sale matched nothing -- so the shipped armory now carries 17,
  flagged as modern production: Custom II, Stainless II, Pro Carry II, Ultra
  Carry II, Stainless Target II, CDP II, Micro 9, R7 Mako, K6s, EVO SP, 2K11,
  Aegis Elite, Hero Custom, KHX, Raptor II, Desert Warrior, and the existing
  KDS9C given its maker.
* **Walther** (2026-10-11): each line's page, and the sub-line pages under it
  that the site's navigation names (the PDP's Pro, F-Series, Two-Tone, Steel
  Frame, Match ...), is a grid of product tiles with the name, MSRP, item
  number and caliber -- one request a page; the UPC is only on the product
  page and is not asked for. The shipped armory adds the PDP, PPQ, CCP, Creed,
  Q4 and Q5 Match as modern production, gives the existing P22 its maker, and
  teaches the PPK "PPK/S" and "PPKS". The PPQ, Creed, Q4 and Q5 are no longer
  on Walther's site, so the reader finds nothing for them.
* **Both read against their terms of use**, which forbid automated
  collection (Kimber: no "page scrape, robot, spider"; Walther: no "data
  mining, harvesting or similar collection"). Decided 2026-10-11 to read them
  anyway, by hand and lightly, for the MSRP and specifications only.
* **Not built, and why.** Taurus answers its Store API and sitemap with 403,
  and **Sig Sauer answers its home page with a Cloudflare challenge** (403,
  `cf-mitigated: challenge`, 2026-10-11): bot controls, so neither is read.
  Springfield's robots.txt asks for a 300-second crawl delay, which makes a
  catalog a day's work. Glock publishes no MSRP.
* **Not found by the readers**, so worth a "Maker's page" on the model (or
  variants typed in): the Ruger EC9s, the LCP .380 and the S&W Model 64.


* For modern-production models only, read the maker's product page: MSRP, the
  calibers, barrel lengths and finishes it is offered in, the UPC and part
  number of each, and the page's own URL (which fills `maker_url`).
* One small reader per maker, in the shape of a scraper and under the same
  rules -- robots.txt, the request delay, a recorded fixture -- starting with
  the makers behind most carry listings: Smith & Wesson, Ruger, Glock, Sig
  Sauer, Taurus, Springfield, Kimber, Walther.
* What it finds arrives as **pending variants** for approval, not as facts.
* Weekly is plenty: an MSRP changes about once a year.

Value on its own: "MSRP $549" beside a used price, and the full set of
variants without typing them.

#### Slice 4 — Current new prices — **Shipped** 2026-10-11

**What shipped**: migration 0065, `services/newprices.py`, an hourly batch of
60 in the scheduler (on the photo pool, first an hour after start) and `cli.py
armory new-prices [--limit N]`. On a listing linked to a variant: "New: from
$462.23 at 80 stores · 18% under new · gun.deals"; on a vague one, the range
of new prices across the versions it could be. **Read by identifier only** --
the variant's UPC, or a part number that exactly one gun.deals product
carries -- never by name: one search for "Taurus Tracker 44 Magnum" returned
five products, two of them blemished seconds and one a police trade-in. Only
facts are kept (the lowest in-stock price, the count of stores, the link to
the page they came from); none of gun.deals' own content is copied. Their
terms of use, read 2026-10-11, claim copyright in the site's contents and say
nothing of automated reading. Recorded pages in
`backend/tests/fixtures/gundeals/`.

**And a Hot deals signal** (2026-10-11, migration 0066): a listing linked to
one variant whose new price is known is a hot deal when it is at least
`min_under_new_percent` under new -- 25% by default, set on the Hot deals
page beside the other thresholds -- and no more than the same ceiling, for
the same reason (past it, the listing is not the gun it was matched to).
A deal found only that way has no peer figures and says "27% under the price
new"; one found both ways keeps "38% below the usual price" and shows the new
price beside it. One headline, `hotdeals.headline`, words both the page and
the email.


* The current price of each variant new, from gun.deals: its search returns
  products with UPC and part number, and a product's page lists every store's
  price with the out-of-stock offers marked (checked 2026-10-10: a black 4"
  Tracker .44, 2-440041TKR, at about 80 stores in stock from $462.23).
  robots.txt allows the search pages; it disallows `/api`, `/ajax` and the
  store redirects, none of which is needed.
* Per variant, cached daily, and only for variants with a listing for sale:
  low hundreds of requests a day, not thousands.
* On the listing: "New: from $462 at 80 stores", or a range across the variants
  a vague title could be, and "18% under new". A second Hot deals signal beside
  the used median.
* ~~Blocked on their terms of use~~: read 2026-10-11, and they say nothing
  of automated reading; what is kept is facts and a link back, as above.

### One listing per gun when a page sells several — **Shipped** 2026-10-10 (WooCommerce, Magento custom options, Shopify) and 2026-10-11 (BigCommerce)

**What shipped** (`app/scrapers/choices.py`): a scraper that reads a page's
choices hands them to `splits()`, which applies the rule below, and `split()`
makes a listing of each -- keyed `<page key>#<choice id>`, with the choice's
own price, its own sold or for-sale state (a page mixing the two is the usual
case: fourteen of Moka's sixteen M1934s sold, two not), its own photograph
where it has one and its own description where the shop wrote one. Each
carries `split_from`; once a scan has run to completion the combined listing
it names is **deleted**, photographs and all, rather than de-listed -- the
market reads a de-listed listing as a departure, and Classic's grab bag would
have counted as a gun that went for $10 -- and it is kept out of the guard
against a scan that suddenly reads less. A listing made from a page that was
already stored is dated as the page was, so the first scan's ~300 does not
arrive in the digest and the saved-search emails as new. Wired in for:

* **Woo Store API** (Moka's): the variations the scraper already fetched in
  batches to settle stock and price. Replayed against the recording, 36 pages
  became 240 listings.
* **WooCommerce product pages** (CO Gun Sales): `data-product_variations` on
  the page it already reads -- seven MAS 50s by number, nine Lugers by maker
  and year, each with its own write-up. A product with too many variations
  for the page to carry, written `false`, stays one listing.
* **Magento 1 custom options** (Classic): the grab bags' `new Product.Options`
  -- twenty handguns, each priced as shown beside it and matched to its own
  photograph by number (`hg1_2.png` ... `hg20.jpg`), the sold ones being
  disabled buttons. Classic's "Various Grips / Conditions" pages turned out to
  carry no options at all: the shop picks, and they stay one listing.
* **Shopify** (Centerfire): variants, each with its own `available` flag.
* **BigCommerce** (Recoil, Arms of America, Arms Unlimited), 2026-10-11. A
  Stencil page names its choices and nothing else: what each costs, whether
  it is in stock and its picture are asked of the shop when one is clicked, at
  `/remote/v1/product-attributes/<id>`. So is it here -- one POST per choice,
  through `ScrapeContext.post`, which is `get` under every rule (robots.txt
  allows the endpoint and turns away only the older `/remote.php`). Asked only
  when the menu's labels have not already ruled the page out, so an add-on menu
  -- Legacy's certificate -- costs nothing; any refusal keeps the page whole.
  **Two or more menus** (grips by condition), also 2026-10-11: each
  combination -- "Wood / Good" -- is priced as one choice, since that is what
  the shop prices and stocks, and the combinations it does not stock are
  dropped rather than listed as sold: most of a grid is never stocked at all.
  A page of more than 16 combinations is a configurator, not a shelf, and
  stays one listing. Checked live: Arms
  of America's Swiss rifles as five listings each, Arms Unlimited's used 870
  as Wingmaster $250 / Express $299 / Police Magnum $369 and its M83s blued
  $269 / stainless $349, Recoil's S&W 64 wood grips sold and rubber at $369.99
  available -- and the M88A, blued or chrome at one price, left as one.


Asked for on 2026-10-10. Some shops put a whole run of guns behind one
product page and let a dropdown or a row of buttons pick between them, with
the price, the photograph and often the description changing to match. Each
choice is a gun somebody can buy on its own, and stored as one listing they
collapse into a single row at one price:

* **Moka's Raifus**, "Hungarian FEG AP Pistol – .32ACP" (items/16651): each
  pistol pictured and sold by serial number -- "FEG AP Pistol 1 – SN: BB50068
  – Excellent" -- 41 photographs on one listing at the cheapest price. A
  WooCommerce *variable* product: every choice is a variation with its own
  price, stock and image, which the Store API already returns (the scraper
  fetches them in batches to settle stock and price; see `_settle_options` in
  `woo_store_api.py`).
* **Classic Firearms**, "Gunsmith Special Handguns Various Manufacturers and
  Models" (items/1989): 21 photographs, priced from $10. A Magento
  *configurable* product: the page carries the option data (`spConfig` /
  `jsonConfig`) mapping each choice to its own product, price and images.

The shape of the work:

* **A child listing per choice**, keyed `<parent key>#<choice id>` so it is
  stable across scans, with the choice's own price, stock, photographs and --
  where the shop gives one -- its own description; the choice's label
  ("Pistol 1 – SN: BB50068 – Excellent") appended to the title so the grid
  tells them apart. Sold when that choice is out of stock, gone when the shop
  removes it, exactly as for any listing.
* **The parent stops being a listing** once it has children, rather than
  standing beside them at the cheapest price and counting the same guns twice
  in every total. Kept as the place the children were read from.
* **Only where each choice is a different gun.** A variation that is a
  *configuration* -- a barrel length, a finish, a caliber of the same new
  rifle -- is one product with options, not several guns, and stays one
  listing (with the variant work in "New-gun prices" for those). The test is
  the shop's own wording and data: serial numbers, "each pictured", "will come
  as shown", per-choice photographs. Decided per scraper, not guessed per page.
* **Grade tiers split too** (asked for the same day): "Good $279.99 / Fair
  $259.99" on one Centerfire page is two listings, each at its own price --
  the condition is what a buyer is choosing between, and the price filter,
  the market figures and Hot deals all want the grade they are pricing.

**The survey, 2026-10-10.** Every enabled shop: the Shopify and Woo Store API
catalogs read whole, every other shop's product pages sampled (12 each, from
production's own listing URLs), all through `ScrapeContext`. What turned up:

| Shop | Platform | What the choices are | How many |
|---|---|---|---|
| Moka's Raifus | Woo Store API | Individual guns ("Radom P-83 Pistol - 1" ... "- 21"), condition tiers (NOS / Excellent / Very Good), receivers by maker | **61 pages, 297 variations**, of 148 products |
| Classic Firearms | Magento 1 *custom options* (`options[...]` radios, not a configurable) | Grab bags of unrelated guns -- "Gunsmith Special Handguns" is 20 guns, a Phoenix HP22B to an XD-M Elite, 9 of them sold out, priced "$10" as a page; and "Various Grips / Conditions" pages | **5 grab bags of ~20 guns** and ~20 "Various" pages, of 254 |
| CO Gun Sales | WooCommerce (HTML) | Numbered guns (a MAS 50, 1-6), Lugers by maker and year ($2,399 to $4,999.99), revolvers by box | 3 of 12 sampled, so ~50 of 202 |
| Centerfire Systems | Shopify | Condition tiers (vz.50, M1935, P38, K31, Star), SKS by stock damage, kits matching / non-matching | 11 of 549, 7 of them tiers |
| Arms of America | BigCommerce | "Rifle Selection: 1-5" on every Swiss rifle | 4 of 4 |
| Arms Unlimited | BigCommerce | Surplus Zastavas blued or stainless, a used 870 as Wingmaster / Express / Police Magnum | ~6 of 17 |
| Recoil Gun Works | BigCommerce | Condition tiers on trade-ins (Unissued ... Fair), grips | ~20 of 265 |

**Not split** -- one listing, as now: IMA's "Hand Select: Yes / No" (20
products, +$100: a service on the same gun); Legacy's optional certificate of
authenticity; Clyde's magazine size; J & G's "No Preference / Scant / Straight
grip" 1903s (a lot with a preference, not a choice of guns); a new gun's color
or finish (WBP's Jack rifles, Canik colors -- those are variants for the new-gun
work). And no choices at all in the samples of 44 other shops.

**The rule the survey points to.** The option's *name* does not decide it:
Moka's calls numbered pistols "Condition", Arms of America calls rifles
"Options", CO Gun Sales calls revolvers "Box". What decides it is whether
the choices are different guns -- numbered or serial-numbered, a different
maker or model, a condition grade, a damage state -- usually with their own
price and often their own photograph. An upcharge for a service, an
accessory, or a preference over a random pick is not.

**The order, by guns recovered for the work.** WooCommerce first: Moka's
through the Store API it already reads (variations are fetched in batches
today), then CO Gun Sales' `data-product_variations` on the product page it
already fetches. Then Classic's Magento 1 custom options, which recovers the
grab bags. Then Shopify's tiers (Centerfire), which arrive in the
products.json already read. BigCommerce last: Arms of America, Arms Unlimited
and Recoil load each choice's price on demand, so it is a second request per
choice.

### Wikipedia for every maker and model, one click from a listing — **Shipped** 2026-10-11

**What shipped**: migration 0063 (`manufacturers.wikipedia_url` and a
`reference_proposals` table), `services/wikipedia.py`, `api/references.py`,
`cli.py armory wikipedia [--limit N] [--only manufacturers|models]`, a "Wikipedia
suggestions" panel on the Armory page, and a small Wikipedia link beside the
maker's and the model's names on a listing. The pass asks Wikipedia's search
API for each approved row with no article, at one request a second under its
own descriptive user agent, and judges each result by the article's
categories: a firearm, cartridge or maker category is required, and a person
(births, deaths, living people) is refused -- "Arisaka" found the colonel,
who sits in rifle categories too. A proposal whose title names the row
(accents and an encyclopedia's extra words like "rifle" or "Corporation"
aside) is marked confident, and the panel can take every confident one in a
click. Nothing is written to a row until it is accepted; a rejected article
is never proposed for that row again.


Asked for on 2026-10-10: a Wikipedia link for each maker in the armory, a
separate one for each model, and a way to get to either from a listing.

Half of it exists and is thin. Models have had `wikipedia_url` since the
armory was written (the file calls it `wikipedia`), shown as "Reference" in
the listing's "What the armory knows" panel -- one click to open the panel,
another to follow it -- and **84 of 1,214 approved models have one**. Makers
have no such field at all.

* `Manufacturer.wikipedia_url`: a column, the maker form, the export and sync,
  and the undo snapshot, as `website` went in for slice 1 of "New-gun prices".
  Kept apart from `website`: a firm's own site and an article about it are
  different links, and a firm long gone (DWM, Erfurt, Remington Rand) has only
  the second.
* **On the listing itself**, not only inside the panel: the maker's name and
  the model's name in the facts each followed by a small Wikipedia link when
  the armory has one. The panel keeps its "Reference" for the model.
* **Filling it in, which is most of the work.** By hand for 1,214 models is
  not going to happen. Wikipedia's own search API answers "Mauser Karabiner
  98k" with the article, and its pages are licensed for exactly this kind of
  linking; a pass that proposes an article per approved row -- title match,
  firearm infobox present, the maker or the caliber in the infobox agreeing
  with the armory -- would fill the confident ones and leave the rest for a
  person. Proposed rather than written, like everything else the armory takes
  in: a model named "Model 1910" has three articles to choose between.
* Variants have no article of their own and do not get one.

### Ammunition: what it costs to shoot it — **Shipped** 2026-10-11 (all five slices)

*AmmoSeek, the source described here, was replaced by Ammo.com and Graf & Sons
on 2026-10-12; see "AmmoSeek blocked the scanner, and is replaced" below.*

**What shipped**: migration 0067 (`calibers` gains the article, the diameter,
factory and projectile costs with their sources and dates, Lee dies and
AmmoSeek's query; `caliber_bullet_weights`, one caliber to many weights;
`ammo_settings`), `services/ammunition.py`, `api/ammunition.py`, calibers in
the Wikipedia suggestions (`services/wikipedia.py`, a cartridge category
required, "7.62×54mmR" naming "7.62x54R"), the **Ammunition information**
panel on every caliber row of the Armory and beside a listing's caliber, a
**Caliber data** panel on the Armory's Calibers tab for administrators, and `cli.py
armory ammunition [--articles-only]`. Recorded pages in
`backend/tests/fixtures/ammo/`. As built, against what is planned below:

* "Same grain weight" is within 3% of one of the caliber's weights: AmmoSeek's
  148 gr is 150 gr, its 180 gr is not 174 gr. A caliber with no weights yet
  is measured at the weight offered most often, so one junk listing -- three
  "46 grain" 7.62x54R crates on the recorded page -- is never the answer.
* AmmoSeek is asked with the first 100 offers of each caliber, which it sorts
  cheapest per round first; a caliber's query is found once from its page and
  kept. Three requests per caliber for sale per refresh (the page the first
  time, factory ammunition, projectiles), five seconds apart; Lee's catalog
  is five pages; Milsurp Munitions' whole catalog is one.
* An AmmoSeek failure for one caliber falls through to Milsurp Munitions; a
  robots.txt refusal stops the refresh.
* The Wikipedia facts are read hourly for any caliber linked or edited since
  they were last read, and proposals for calibers without an article are
  made at each full refresh.
* **On a worker of its own** (fixed 2026-10-11, after the first install):
  the refresh and the new-gun prices first ran on the photo worker, which has
  one thread, and production's first caliber refresh -- an hour of requests
  five seconds apart -- held 1,551 photos in the queue behind it. They now
  share a single "reference" worker of their own. The Caliber data panel moved
  the same day from the foot of the Email digest page, where it was not
  found, to the Armory's Calibers tab.

Asked for on 2026-10-11: "understanding what it costs to shoot a gun is
probably more important to the economics than the purchase price in most
cases." For each caliber in the armory: its bullet diameter and the bullet
weights it is loaded with, what a round of factory ammunition costs, whether
Lee makes reloading dies for it, and what a reloader pays per projectile --
shown behind an **Ammunition information** button on the caliber's row in the
Armory and on every listing's page.

**Measured on 2026-10-11, before any of it was written:**

* **AmmoSeek: readable, but its terms forbid it.** The pages answer 200 with
  no Cloudflare challenge, robots.txt turns away only the outbound links, the
  report links and the news (and GPTBot entirely), and every caliber page
  fills its table from one POST to `/` (`search_ammo=1` plus the page's own
  query string -- `gun=rifle&cal=277` for 7.62x54R) returning retailer, brand,
  grains, casing, condition, price, rounds and cost per round. But the terms of
  service (`/tos/`) say: "You may not scrape or collect information from
  AmmoSeek.com in an automated fashion without prior consent of the owners of
  AmmoSeek, LLC." The data call was not made while measuring. **Decided
  2026-10-11 to read it anyway**: what is wanted is a rough cost of shooting a
  caliber, not AmmoSeek's listings, so it is read gently and kept small -- one
  request per caliber a day, only for calibers with a listing for sale, only
  the derived cost per round kept, always with a link back to AmmoSeek's page
  for the caliber -- and a block, a challenge or a robots.txt change stops it
  rather than being worked around. Asking AmmoSeek's consent is still worth
  doing and would remove the question.
* **Milsurp Munitions: open.** WooCommerce; the Store API answers
  (`/wp-json/wc/store/v1/products`), robots.txt turns away only the cart and
  admin, the site links no terms page, and each product names its bullet
  weight -- "8x50R Mannlicher (205gr SP)", $59.95. The rounds in a box is in
  the title or the description and has to be read, not assumed.
* **Lee Precision: open.** nopCommerce; robots.txt turns away the cart,
  account and autocomplete paths, none of which is needed, and the conditions
  of use say nothing of automated reading.

#### Slice 1 — Bullet diameter and bullet weights, from Wikipedia

* `Caliber.wikipedia_url`, proposed and accepted exactly as makers' and
  models' are (`services/wikipedia.py`, the suggestions panel), with a
  cartridge category required.
* From an accepted article's cartridge infobox: **bullet diameter** (inches
  and millimeters, as the infobox gives both) onto the caliber, and each
  **bullet weight** in its ballistic-performance table into a new
  `caliber_bullet_weights` table -- one caliber, many weights (7.62x54R: 147,
  150, 174, 181, 185, 203 gr ...). Read through the MediaWiki API's parsed
  wikitext, not by scraping the article's HTML.
* Proposed, like everything the armory takes in: a diameter or a weight list
  waits for approval on the caliber, and an armory editor can type them where
  Wikipedia has no infobox. Exported and synced with the shipped armory.
* **Read once, not on a schedule** (asked for 2026-10-11): when a caliber is
  added to the armory, or edited, and once for every caliber when this ships.
  A cartridge's diameter does not change.

#### Slice 2 — Reloading dies, from Lee Precision

* Per caliber: whether Lee sells a die set for it, and the product page's
  link. Read from Lee's own catalog (the die-set category and its product
  pages), matched by the caliber's name and aliases; a match is proposed, and a
  caliber Lee does not list is recorded as "none found" with the date, so a
  wildcat is not asked about every week.
* Refreshed on the same schedule as the ammunition prices below, and by the
  same "Refresh now".

#### Slice 3 — Factory ammunition cost per round

* **For each of the caliber's bullet weights, the lowest-priced in-stock box**;
  the caliber's cost per round is the **average of those lowest prices per
  round** across its weights, with each weight's own low kept beside it, so a
  reader sees 147 gr at 38¢ and 203 gr at 61¢ rather than only 49¢. Box price
  divided by rounds in the box: no shipping, no hazmat, no tax.
* From AmmoSeek. **Where AmmoSeek lists nothing for a caliber, Milsurp
  Munitions**, which loads obsolete military cartridges (8x50R, 6.5 Carcano,
  7.5 Swiss ...): the cheapest in-stock product for the caliber, by the same
  rule.
* Stored on the caliber with its source, link and date, only for calibers with
  a listing for sale.
* **Refreshed automatically, on a schedule an administrator sets** (asked for
  2026-10-11): a "Caliber data" section with a refresh
  frequency of **daily, weekly or every 2 weeks, weekly by default** -- ammunition
  prices do not move fast -- and a **Refresh now** button that starts a full
  refresh of every caliber at once. The schedule covers AmmoSeek, Milsurp
  Munitions, Lee and the projectile prices; Wikipedia is not on it (slice 1).

#### Slice 4 — The Ammunition information button

* On the Armory page, a button on each caliber's row; on a listing's page, a
  button beside the caliber in the facts. Both open the same panel: bullet
  diameter, the bullet weights, factory cost per round (and per weight), Lee
  dies with a link, and the projectile cost from slice 5 -- each with its
  source and date, and "not known" rather than a blank where there is none.

#### Slice 5 — Reloading projectiles cost per round

* From AmmoSeek's reloading bullets section, by **bullet diameter** (from
  slice 1) and weight: the average price per projectile of the cheapest
  in-stock offers, under the same gentle rules as slice 3.

### The user agent is a Windows Chrome — **Changed** 2026-10-11

The nightly canary flagged Checkpoint Charlie's, and it had not scanned since
2026-10-06: every scheduled scan failed on its first request, an empty 429 at
every pace. Production's config still carried `X11; Linux x86_64 ...
Chrome/124.0.0.0` -- the exact string their CDN blocklists, documented in the
scraper since it was first diagnosed -- while the default had long since
become `MilsurpMonitor/1.0`. Asked for: production and the installer both on a
Windows Chrome. Production's `scraping.user_agent` changed (backup alongside
as `config.yaml.bak-2026-10-11-useragent`), the default in `ScrapingConfig`
and `config.yaml.sample` to match, and `test_user_agent.py` now holds the
shape -- a Windows desktop Chrome, never Linux, never the blocked pair, no
older than Chrome 150 -- and that the sample and the default agree, since the
installer copies the sample. Checked from the production VM: Checkpoint
Charlie's catalog and Store API both 200 with it. The Old Steel override in
production now names the same string and is redundant; it is harmless to keep.

### Modern guns that matched no model: the audit of 2026-10-12 — **Done**

Asked for after a run of examples -- a P320 the armory "knew nothing" about, an
S&W M&P 9mm with no "What the armory knows", an "S & W M1917". Measured in
production: of 1,016 concealed-carry and police-surplus listings for sale, 123
matched no model; afterwards, 32, nearly all trainers, parts and one-offs.
Done in production that day and exported back here as the shipped armory, so
this file is production's.

* **Calibers on the models that had none.** 38 modern-production models --
  the P320, P226, P229, 92FS, SP101, Shield, Bodyguard, XDs, Kahrs, SCCYs,
  Shadow Systems -- carried no caliber, so a title that did not state one got
  nothing from the model and the panel said "Unknown". Each now has its own:
  one where the model is made in one, every one where it is made in several.
  Thirty also had no country, filled from the maker's.
* **About 140 models added** -- Ruger's Blackhawks, Vaqueros, LCP family,
  Security-9, SR1911 and American; S&W's numbered revolvers (60, 586, 640,
  69, 625 ...), SW1911, Governor, M&P M2.0, Shield EZ; Springfield's Prodigy,
  Hellcat, Echelon, Emissary; H&K's USP, VP9, P30, 45 and Mark 23; Taurus'
  Tracker, G2C, G3, Raging Hunter; Beretta's 84, 92X and Model 70; Colt's
  Commander, Defender, Mustang and Cobra; the FN Reflex, P365XL, Bersa
  Thunder, Kel-Tec P-3AT -- and the Kimber and Walther models from slice 3.
  Each was checked against every active listing first: one that would *move*
  a listing off its model was read, and the four kinds that were wrong were
  fixed before anything was written (a family-wide "Springfield Armory XD"
  taking the XD-45s, a bare "Kriegsmodell", and two-digit S&W numbers -- "40
  S&W 14 rd" is not a Model 14 -- now spelled only "Model 14").
* **Spellings dealers use.** "S & W" and "M & P" with spaces now match a
  spelling written "S&W" (`manufacturers.pattern_for`, for every spelling);
  "GLOCK 34MOS", "SIG SAUER 320", "P320XTEN", "SHIELD 9", "BODYGUARD380",
  "M&P9C" and the like were added where a model already existed.
* **The pending queue, decided.** 42 rows scans had proposed -- real guns
  (H&K CC9, Taurus TX9, Panzer Arms' shotguns) approved with their facts,
  magazine and brace names and serial numbers switched off.

### The Armory opens on Manufacturers — **Changed** 2026-10-12

Asked for. The default tab was Models; `#model` still links straight there.

### Shotguns in the ammunition facts — **Shipped** 2026-10-12

A gauge's diameter is its bore, what a slug is sized to (12 ga .729", 20 ga
.615", .410 .410"), from a table rather than an article: Wikipedia's gauge
pages are about gauges in general. Lee's reloading answer for a gauge is its
Load-All II shotshell reloader, read from the gauges that page offers (12, 16,
20, 28, .410).

### Manufacturer, not Maker; and the Manufacturer pages tab does its job — **Changed** 2026-10-13

Asked for: "make sure we use 'Manufacturer' instead of 'Maker' consistently",
and for the (now) Manufacturer pages tab, "have the pending/production whatever
dropdown actually work and allow me to manually enter ones", exported "just
like the rest of the armory".

* Every word on screen that said "Maker" says "Manufacturer": the Market and
  Saved searches filters, the collection form, What changed, a listing's
  variant note, the Armory's forms, its tab, its headings and the reasons a
  suggestion gives. Code identifiers are untouched.
* **Showing works on the Manufacturer pages tab**: Awaiting approval (the
  suggestions), Production (every model with a page, however it got one --
  each editable or removable, and a form to add one by hand), Rejected (with
  "Accept anyway") and Everything. `GET /api/armory/references` takes
  `status`; accepting takes a rejected suggestion too. The Wikipedia tab keeps
  its Showing switched off.
* **Exported already**: a page is the model's `maker_url`, which the armory
  export, the shipped file and "Apply shipped armory" have carried since
  slice 1. The seed file holds the 144 production had on 2026-10-13.
* **The Wikipedia tab works the same way** (asked for the same day): Showing,
  and under Production every manufacturer, model and caliber with an article,
  each editable or removable, with the form to add one by hand. One component,
  `ReferenceLinks`, draws both tabs.
* **And the "no"s travel too** ("yes in all cases"): the export writes each
  row's rejected suggestions -- `rejected_wikipedia` on manufacturers, models
  and calibers, `rejected_maker_pages` on models -- and both "Load shipped
  armory" and "Apply shipped armory" restore them where the database has no
  decision on that address yet, never overruling one it has
  (`armory.restore_rejections`). The seed file carries production's 284
  rejected articles and 7 rejected pages.

### Manufacturer data from Site settings — **Shipped** 2026-10-13

Asked for: "if we don't have a way to trigger the MSRP run in the UX, we need
that added to the settings pages". There was none; it was `cli.py armory
makers` on the server.

* Site settings has a **Manufacturer data** section with two buttons: "Update
  MSRPs and variants" (`makersites.run` -- Ruger, Smith & Wesson, Kimber and
  Walther) and "Find manufacturer pages" (`makerpages.run`). Each shows when it
  last ran, how it went and what it found.
* A press records the request (`manufacturer_jobs`, migration 0073); the
  scheduler looks once a minute and runs one at a time on the background
  worker, so a press never holds a web request open for the length of a read
  of four manufacturers' sites. Neither runs on a schedule.
* `GET /api/manufacturer-data`, `POST /api/manufacturer-data/{name}/run`. The
  command line stays for a run by hand.

### The first production run of the manufacturers' sites — **Fixed** 2026-10-13

88 models read, 605 variants proposed, 15 with nothing found. Of those 15:

* **Ruger LCR and Single-Six** had no page recorded at the time; they have one
  now and read 7 and 1.
* **Four Ruger pages were dead**, answering 200 with "Page Not Found": the
  American Rifle moved to four "Gen II" lines, named in Ruger's menu only by
  their variety ("Standard", "Ranch"). The reader now falls back to the menu
  when a recorded page has no cards, and also takes a line whose address
  starts with the model's name (`americanRifleGenII`): 66 variants. EC9S,
  SR22 and the Ruger American Pistol are on neither Ruger's menu nor any live
  page; their dead pages were cleared in production.
* **The M&P FPC is a carbine**, and only pistols and revolvers were read.
  `/products/rifles` is read too: the FPC finds 17, the M&P15 35 rather
  than 5.
* **And the dialog could not list them**: a model's Variants section answered
  500 for every model the run had filled. The API built its answer straight
  from the row, whose `caliber` is the Caliber rather than its name, and no
  variant had a caliber before these. `api/variants._out` names it.
* **Not on the makers' sites today**: Smith & Wesson Model 64 and 625 and the
  first-generation M&P40 (its M2.0 is a variant of the M&P M2.0), Kimber
  2K11 (not in Kimber's sitemap), and Walther's Creed, PPQ, Q4 and Q5 Match
  (not in Walther's menu). Whether each is still "in modern production" is a
  decision for the Armory, not a reader fault.

### A handgun's frame size — **Shipped** 2026-10-14

Asked for: frame size on a listing "just like barrel length", tested on the
production database "to see how tightly you can get our heuristic parser to fill
it in", kept in the armory, and used "to narrow down pricing comparisons ...
where both the item and the armory have a populated value and there is a
matching variant".

* **One field, two vocabularies** (`services/frames.py`): a pistol's size --
  Long slide, Full size, Compact, Subcompact, Micro, with the 1911's
  Government, Commander and Officer's put on that scale -- and a revolver's
  frame: J, K, L, N, X, or small / medium / large.
* **Read tightly.** A title's size words are the version's name ("SIG P320
  Full size", "BERETTA 92X RDO COMPACT", "WALTHER PDP FS"). A description's
  are mostly adjectives -- "a compact and reliable firearm", "in a more
  compact and lighter weight pistol" -- so from a description only a labeled
  field or a capitalized size naming a version, never after an article, and
  never a "Full-Size Grip". "Government" only as the 1911's name, never "U.S.
  Government property"; "Officer's" only as the ACP. Over production's 8,545
  pistols and revolvers: 292 sizes from the text, every sample read checked
  right; over its 605 variant labels, 75, all right.
* **The armory supplies the rest**: a model only ever made in one size carries
  it (a Glock 19 is a Compact, a Model 10 a K-frame), and its listings take it
  when they state none -- shown as "from the armory". Variants carry their own,
  read from their labels (the manufacturer readers do it as they go; migration
  0075 did it for those already stored) or picked in the variant form.
* **Narrowing** (`variants.candidates`): only where both sides know it and a
  version has the listing's size -- a size no version has narrows nothing.
* The listing page shows Frame size with its quote; the versions' heading
  says "(with its Full size frame and 4.5" barrel)"; Site settings' re-read
  covers frame sizes too; the export file carries `frame_size` on models and
  `frame` on variants.
* **Applied in production with 4.9.0.0**: 77 one-size models -- Glock by its
  own classes (the 43 and 43X Subcompact, the 48 Compact), the P365, Kimber
  Micro, CSX and MAX-9 Micro, the 1911 patterns Full size, Smith & Wesson's
  revolvers by frame letter and Ruger's by its small, medium and large frame
  -- and 906 handguns took their model's size: 1,198 of production's now say
  one, 292 of them in their own words.

### A maker's site keeps "still made" right — **Changed** 2026-10-14

The Model 629, 29, 686, SW22 and eleven more Smith & Wesson models were never
flagged as still made when the flag was introduced -- the audit log has no
change to any of them -- so the reader passed them over while the site listed
eleven 629s. Flagged in production (the Model 29 and 327 were also typed as
pistols, corrected; "U.S. Model 327" renamed Smith & Wesson Model 327). Asked:
"how do we keep them from getting 'un-flipped'?" Nothing automatic clears the
flag -- only the model's dialog, a script, or "Apply shipped armory" from a
stale file, which exporting after every change guards -- and now the reader
sets it: a model in use whose products are on its maker's current site is
flagged, its versions read in the same run, the change audited
(`makersites._still_made`). A model switched off or pending is only named;
one missing from the site is never unflagged by it.

### "Model" and a number is not a gun — **Fixed** 2026-10-14

Twelve rows reached the queue after the generic rows of the morning were
switched off: "Model 1886", "MODEL 88", "Model 1842" ... each gathering every
maker's gun of that number, and "GP90", which is the Swiss cartridge. A
proposal of "Model" and a number now keeps the maker in front of it --
"Winchester Model 1873", as the pattern-year rule always did -- or is not made
(`discovery._BARE_MODEL_NUMBER`). In production the twelve were switched off,
GP90 became a spelling of 7.5x53.5mm, and their listings went where they
belong: new rows for the Steyr Kropatschek 1886, Marlin 1893, Winchester 88,
Mossberg Maverick 88, Browning 1955, Carcano 1941, Husqvarna 1887, Swiss 1893
carbine and 1897 cadet rifle; spellings for the Swedish M96, Joslyn,
Winchester 1886, Sharps 1853, Pattern 1853 and the U.S. Model 1842 pistol,
whose two duplicate Aston rows were merged into it.

### Barrel always shown on a gun — **Changed** 2026-10-14

Asked for: "always display it even if it is 'unknown'". The listing page's
Barrel line is on every gun, "Unknown" where the listing does not state a
length; not on a bayonet or a stock.

### The listing page's main photo at screen size — **Fixed** 2026-10-14

Asked: "is it possible your code in the frontend is doing something that really
spikes memory in a chrome tab?" Measured page by page in the harness, nothing
the pages hold is large -- 6 to 10 MB of script heap, the Armory with every
model listed the most -- and nothing polls or subscribes without stopping. The
photographs are: production has 6,369 over 8 megapixels, the largest 8540 x
6048, 51 megapixels, and the listing page showed the original in its main
column, which a browser decodes to about 200 MB of pixels to draw 700 pixels
wide, more again for each photo of a large gallery walked through.

* `GET /api/items/{id}/photos/{photo}?size=display`: at most 1600 pixels on
  the long edge, made on first request and kept beside the original
  (`ImageStore.display_copy`, `<original>_d.jpg`); the original where it is
  already that small, or unreadable. `prune-images` sweeps the copies with
  the other unreferenced files; the next view makes them again.
* The main photo uses it (`PhotoOut.display_url`); the full-size viewer still
  opens the original, where somebody has asked to see every pixel.

### A Variants tab in the Armory — **Shipped** 2026-10-14

Asked for: "how can i see and approve variants? shouldn't that be on its own
tab?" They could only be reached one model's dialog at a time, which is how the
first read of the manufacturers' sites left 605 waiting unseen. The Armory's
Variants tab lists every model's together -- with the model, caliber, barrel,
frame size, finish and MSRP -- under the same Showing filter (awaiting
approval, approved, switched off, everything) and search as the other tabs, a
waiting count on the tab, and Approve and Switch off for a row, a selection or
everything listed. `GET /api/armory/variants`, `POST
/api/armory/variants/approve` and `/disable`; each re-matches the listings of
the models it touched. A variant is still edited in its model's dialog.

### Dependencies, Dependabot's two pull requests — **Changed** 2026-10-14

semgrep 1.180, FastAPI 0.143, SQLAlchemy 2.1.4, Selenium 4.51, tzdata 2026.5,
black 26.10, types-requests; Playwright 1.64, @vitejs/plugin-react 6.1.2,
Vite 8.3.4. The visual tests follow the installed Playwright to its image.

### Model 1889 and Model 1891 — **Done** 2026-10-14

Two pending rows a scan proposed from a year: "Model 1889" gathered Schmidt-
Rubins, a Bodeo, a Remington shotgun and Colt double-action revolvers, "MODEL
1891" Mosins, Carcanos and Mausers. Both switched off. Their listings belonged
to models that existed but lacked a spelling -- "Swiss Schmidt Rubin Model
1889", "Italian Model 1889 Bodeo", "Carcano Model 1891", "Model 1891 Dragoon"
-- or to guns with no model at all, now added: the Colt Model 1889, the
Remington Model 1889 and the Marlin Model 1891. All fourteen matched.

### A product no model names gets a model, not a neighbor — **Changed** 2026-10-14

The M&P 5.7 and the M&P22X have no model, and the reader filed them under the
M&P M2.0, through its catch-all spelling "S&W M&P |" -- approved there, every
M2.0 listing would have offered a 5.7's price as one of its versions. Asked for:
add the two models and move the variants (done in production, both pending),
and stop it happening again.

* **A catch-all spelling owns nothing** (`makersites._specific`): a spelling
  needs a number or a word of its own -- "M&P9", "M&P Shield", "M&P M2.0" --
  to claim a product; "M&P" alone, m and p, does not.
* **What nothing names is proposed as a model** (`_propose_models`), pending
  and flagged as still made, with its versions waiting under it, to be
  approved together. Products are grouped by their line ("M&P 5.7 10RD
  COMPLIANT" is the M&P 5.7), and a line that begins with a shorter one is a
  version of it: the Model 1854's Stealth, Walnut and Traditional are one
  proposal. A line that begins with a model the armory already has is not
  proposed -- that model was decided -- but the log names it.
* **Measured on Smith & Wesson's catalog that day**: 19 models would be
  proposed (the Model 1854 with 22 versions, the Equalizer, SD40, Volunteer X
  and XV, Models 610, 617, 627, 632, 940, M&P10, M&P12 ...), and 15 models the
  armory has are on the site but not flagged as made -- the Model 686 with 14
  products, the 629 with 11, the SW22, the Model 29.

### semgrep in half the time — **Changed** 2026-10-14

Asked for: "any way to speed up the semgrep run?" It took 647 seconds for 411
files, and the time was not where it looked like it would be: `.gitignore`
already kept it off the 39 GB of photographs, the virtualenvs and
node_modules, and `--jobs` made it slower (915s) -- 98% of the time went to
the dozen largest files, which no worker count shortens.

* **The rules for frameworks the project does not use are left out.** The four
  packs expand to about 1,180 rules; on `scan_service.py` three quarters of the
  matching went to Flask, Django, AWS Lambda, serverless and CherryPy taint
  rules, on `Armory.jsx` four fifths to Express, hapi, Koa and NestJS. 724
  rules are dropped, each family only while nothing imports it or
  `frontend/package.json` does not depend on it, so adding one brings its
  rules back. 328 seconds, the same (empty) findings.
* **The scan ran a different semgrep.** semgrep runs a helper, `pysemgrep`,
  that it finds on PATH, and with `.venv-semgrep` not on PATH it found a pipx
  copy -- 1.177 where 1.179 is pinned -- so a local scan was not CI's.
  `security.sh` puts the scanner's own directory first.
* What is left is the largest file, `Armory.jsx`, at about two minutes alone.

### Each check runs once — **Changed** 2026-10-14

Asked for: nothing duplicated between `make lint`, `make security`, `make
release` and the hooks, and anything `make release` and a hook would both do
done once, in `make release`. The guard is the public repository: nothing runs
at commit, and nothing should reach the repository unlinted.

* **`make release` lints once, first**, before it changes anything, and only on
  a clean tree so what it lints is what it pushes; its pushes tell the hook so
  (`MILSURP_RELEASE_LINTED`). The hook had linted the branch push and then the
  tag push -- the same commit twice.
* **The pre-push hook** skips a push of tags alone, and refuses a push while
  tracked files have uncommitted changes: it lints the files on disk, and a
  fix not yet committed would have passed the commit without it.
* **bandit** runs in `make lint` only (the hook and CI's Lint job), and **the
  Lucky 13** in `make test-backend` only (CI's Unit tests on every Python);
  `make security` ran both again on every push to main.

### A count over each Armory table — **Changed** 2026-10-14

Asked for: "just like we have 'Manufacturer pages in the armory (xxx)'", the
same on Manufacturers, Models and Calibers. Each table is headed by what it
shows and how many -- "Models in production (1,510)", "Calibers awaiting
approval (9)", "Manufacturers in the armory (290)", with "matching ..." while
a search is typed -- counting every row the Showing filter and the search
admit, not the page on screen.

### The variants reviewed — **Done** 2026-10-14

583 of the 593 pending approved in production, through the application's own
code and audit log, and 34 listings linked to their exact version. On the way:
the Ruger Redhawk, Super Redhawk and Vaquero gained the calibers Ruger sells
them in (.45 ACP; 10mm, .22 Hornet, .357, .454 Casull; 9mm, .45 ACP); seven
Shield products the reader had given the M&P M2.0 or M&P45 moved to the Shield
and Shield EZ; and the Smith & Wesson labels' calibers were filled from their
names (Bodyguard 2.0 .380, Bodyguard 38 .38 Special, M&P380 .380 ...). The M&P
5.7 and M&P22X (10) wait: there is no model for them. A product moved to
another of its maker's models is now refreshed where it was moved
(`makersites._elsewhere`), not proposed again under the first.

### Models no longer made — **Done** 2026-10-14

Eleven left modern production, none on its maker's current site: Ruger EC9S,
SR22 and American Pistol; Smith & Wesson Model 64, Model 625 and the original
M&P40 (the M2.0 is a variant of the M&P M2.0); Kimber 2K11; Walther Creed, PPQ,
Q4 and Q5 Match.

### Generic models made to mean one gun — **Done** 2026-10-14

Derived calibers contradicting their model went from 300 to 202. Rows with a
bare year for a spelling -- "U.S. Model 1886" matched Winchester 1886s and
Steyr Kropatscheks, "U.S. MODEL 88" Winchester, Marlin and Mossberg 88s,
"British Model 1853" Sharps -- were switched off where a specific model
already existed (Joslyn M1864, Winchester 1876 and 1886, Krag-Jørgensen, Sharps
Slant Breech) or where they meant nothing (U.S. Model 32, Model 88, Model
1897), and renamed where they meant one gun (Winchester Model 1887, Johnson
Model 1941, Smith & Wesson Model 1955). Spanish Model 1893 and Springfield
Model 1842 lost their bare-year spellings; Pattern 1842 its 7.5x55 Swiss. The
Colt Single Action Army, M1911A1, SMLE, K31, Ballester Molina, Walther PP and
PPK and Colt Army Special gained the calibers they were made in; 11.25mm was
merged into .45 ACP, which it is. The 202 left are the parser misreading single
listings -- "9mm Largo" as 9mm Luger, a Webley ".38" as .38 Special, a bare
".45" -- a parser pass of its own.

### `make test` on every core — **Changed** 2026-10-14

Asked for: "can we parallelize it based dynamically on the number of CPU cores
on the host system like we do on the other projects?"

* **Backend**: pytest-xdist, `-n auto --dist=loadfile`, as the sysmanage
  projects run theirs, from `scripts/test-backend.sh` so `make test`, `make
  test-backend` and CI all get it. Each worker builds its own database from
  conftest's session fixtures; the six PostgreSQL tests share one real
  database and sit in one file, which loadfile keeps on one worker. 5,672
  tests in 4m40s on eight cores, coverage combined as before (89.8%). Named
  files stay in one process, where eight workers starting cost more than
  they save.
* **Frontend**: a Playwright worker per two cores, each with its own app
  server and its own copy of the prepared database -- the suite writes as it
  goes, which is why it was one worker. `playwright.config.js` picks the
  worker's app from `TEST_PARALLEL_INDEX`, so every spec follows without
  change. 13.6 minutes on eight cores against 37 for one worker. Files run in
  parallel, a file's tests still in order.
* **The shipped armory reads eight times faster** (2026-10-14): libyaml's
  safe loader where installed -- 0.12s against 1.02s for the file -- so "Load
  shipped armory" costs 0.40s rather than 2.2, and the Armory specs that call
  it two dozen times stop paying for it. `inventory.spec.js` runs its tests
  across the workers (none depends on another). The suite: 8.6 minutes.
* **A timing test that measured the machine**: the rate limiter's "a full
  register is cheap" asserted 50us per insert, and on CI's two-core runners
  with a worker per core it read 75.9us. It now compares the ceiling's cost
  with the same register's below it, in the same run: about 4x as it stands,
  about 560x with the old one-key eviction, bounded at 25x.
* **What it shook out**: `allRowNames` read a page under its loading spinner
  and skipped it -- a race that only a loaded machine reached. And the
  shipped armory's growth (production's export, 2026-10-13) is now the
  longest pole: `armory.spec.js` loads it over and over and takes about ten
  of those minutes on its own.

### An Armory save no longer reads every listing — **Fixed** 2026-10-17

Asked: "are there any places where adding an index to postgres would help
improve interactive performance?" Measured on production with
pg_stat_statements: almost nowhere. The whole database is about 250 MB
against 1.5 GB of shared buffers, the columns the browse filters use are
indexed, and the browse and facet queries take 5 to 30 ms.

The one exception was `manufacturers.items_mentioning`, which finds the
listings an armory edit can change, so every Save in the Armory runs it. Its
`title ILIKE` / `description ILIKE` pairs can't use an index and read all
20,000 listings: 220 ms for two spellings, and 7 to 9 seconds for a batch of
two hundred. No new index was needed: `search_document`, the search box's
column, already has a trigram index and holds the title and description word
for word. Each spelling is now looked up there first and the ILIKEs only
recheck the hits, which took the same query to 1.8 ms. PostgreSQL only
(`search.trigram_indexed`); SQLite keeps the scan.

### The first carry-shop scans, and two shops that refused us — **Fixed** 2026-10-21

The first scheduled scans (00:49 UTC) went through at G4G (4,339 listings),
Frisco (4,272), Florida Guns (2,900), Locked & Loaded (2,843) and James River
(11). Battlehawk and DeLeon RX, Coreware's older storefront, read a product
page for every new listing, about 4,000 each, and after about two hours both
answered 403: DeLeon from 03:15, until its scan failed on the revolver list at
06:44 (3,786 listings saved), and Battlehawk from 02:48 to every request,
home page included (3,666 saved) until its scan was stopped at 07:51.
DeLeon was answering again by 07:47; Battlehawk still refused its pages, but
not its robots.txt, at 08:07. Both were switched off in production. Battlehawk
still refused at 11:26, and was taken as having blocked us for good: its
3,687 listings were deleted, with their 6,269 photo files, rather than
de-listed, because a de-listing reads as a gun leaving the shelf and 3,687 at
once would have filled the Market page's departures. Nobody had collected,
watched or wished for one; 110 hot deals and 27 saved-search alert records
went with them. Then removed entirely on the owner's word ("remove battlehawk armory
completely and flag it as not viable"): the scraper and its recorded fixture
are gone, so the next start marks its site row unavailable, and the row is
deleted then -- deleting it while the scraper was still registered would have
had the next start add it back, switched on.

The fix (`coreware_store`): at most 400 product pages a scan, about 25
minutes at the shops' pace, with the rest keeping their short titles until a
later scan; no more product pages after the first refusal, which is asked
once (`ScrapeContext` now takes `retries`); and a category list that cannot
be read is a gap (`not_read`) rather than the end of the scan. They stay
switched off until this build is installed.

**The armory after the first scans:** 449 proposed models, nearly all title
fragments from distributor shorthand ("COMM 10R", "BBL 6", "100/10"): 125
approved under maker-and-model names, 144 merged into the rows they duplicate
(Glock "G19" into the Glock 19, the FN 509C, M and T into the FN 509, the
Desert Eagle's five spellings into one), 180 switched off. 65 proposed makers:
19 approved (Magnum Research, Girsan, Rost Martin, Seecamp, Standard
Manufacturing, North American Arms and others), 4 merged, 42 switched off,
the short codes among them ("SPG", "GLK", "SHAS") because a merged name stays
as a spelling. 9 calibers: 7 merged into the rows they spell ("22 Mag" into
.22 WMR, ".40SW" into .40 S&W), "380" and "7x32" switched off. Slovakia was
added as a country (migration 0083) for Grand Power.

### Carry shops, and new or used — **Shipped** 2026-10-20

Asked for: concealed carry pistols and revolvers from eight shops, then "build
all of them including new. distinguish between used and new in the database
and add a search for new versus used", and James River Armory "for rifles".

**Measured first**, each with this application's own HTTP client:

| Shop | Verdict |
| --- | --- |
| Locked & Loaded, Florida Guns | **Shipped.** Coreware with a Meilisearch catalog and a search-only key on the page; complete records (caliber, capacity, UPC, stock), no product page needed |
| Battlehawk Armory | **Not viable** (2026-10-21). Built and scanned once; it blocked this connection after the first scan's two hours of product pages and still refused every page but robots.txt eight hours later. Removed: the scraper, its fixtures and its site row, and its 3,687 listings deleted. Not to be re-added unless the shop agrees to allow this application |
| DeLeon RX | **Shipped**, then **dead** (removed 2026-11-16): it blocked this connection for good on 2026-11-11. See *DeLeon RX removed* above |
| G4G Guns, Frisco Guns | **Shipped.** WooCommerce Store API; distributor SKUs (Lipsey's, RSR, Kroll, CSSI) |
| James River Armory | **Shipped.** CS-Cart, eleven rifles, no bot protection |
| Dahlonega Armory | **Refused.** robots.txt disallows `?page=` and every filter for crawlers like this one, so only the first 48 of 4,356 handguns could be read; its used page lists nothing |
| GrabAGun | **Blocked.** Cloudflare challenges this application (403), as before |

**What these shops are.** Mostly distributors' catalogs of new guns, the same
guns at every one: Locked & Loaded had 5,390 handguns in stock and 282 on its
own shelf. Only the carry calibers are read, about 2,250 there.

**One list of carry calibers** (`carry.is_carry_caliber`), read by these
scrapers and by the Concealed carry category alike: .32 ACP, .380, 9mm, 10mm,
.40 S&W, .357 SIG, 5.7x28mm, .45 ACP, .25 ACP and .22 LR in pistols; .32 S&W
Long, .32 H&R, .327, .38 Special, .357 Magnum, .44 Special and Magnum, .45 Colt
and .22 WMR in revolvers. Added that day: .357 SIG (it had been excluded),
.44 Magnum, .45 Colt, .22 WMR and .32 S&W Long. Every one but 10mm and 5.7
is still under the size rule, so a 6" Redhawk is not a carry gun.

**New or used** (`items.is_new`, migration 0082, `app/services/newness.py`):
the scraper's own filing first (a used category, a new-gun section); then
what the shop sells (`SiteScraper.sells`: "used" for the surplus, antique and
trade-in dealers, "new" for Muzzle-Loaders.com, "mixed" for Centerfire, SARCO,
Comer's and The Gun Works); and on a mixed shop, the section's and the title's
words ("Certified Used", "Pre-Owned", "Trade-In", "Demo"; "New in Box"). The
Inventory rail's **New or used** filter, saved searches and the listing page
read it.

**A title cut short** (`ScrapedItem.title_truncated`): Coreware's older
storefront cuts every title at fifty characters, so the whole title is read
from the product page once and a scan keeps it rather than writing the short
one back over it.

### The Gun Works, and no C&R year for a reproduction — **Shipped** 2026-10-20

Asked for: "please add this site for flintlock and percussion rifles and
pistols: thegunworks.com. is it ok to add in?" Measured first: WooCommerce on
WP Engine behind Cloudflare, but no challenge, to a browser fetch or to this
application's own HTTP client (the fixture was recorded with it); robots.txt
allows the store and asks for ten seconds between requests, which the
fetcher honors; the Store API answers. No mailing-list signup and no
published shipping terms. `the-gun-works` reads twelve sections, finished guns
only: custom rifles and pistols, the used customs and originals, and the new
Traditions, Lyman and Uberti rifles, pistols and percussion revolvers -- 80 on
the first dry run. Left out: each maker's parts sections, the kits, the
inlines (by name, as at Muzzle-Loaders.com), the used shotguns and cartridge
gun, and two parts the used sections sell beside the guns ("Original – Lock –
1842 Model", "Colt 2nd Generation – Pin").

**A reproduction no longer gets a C&R year** (`app/services/reproductions.py`).
A new shop of reproductions brought it to light: the C&R reader took a
pattern's year for the gun's, so production carried 183 guns dated that way,
89 of them Muzzle-Loaders.com's new Piettas and Pedersolis ("1858 New Army",
or "created to replicate the Hawken of the 1840's"), nearly all "eligible by
age". A listing that reads as a reproduction -- the words replica,
reproduction, repro, replicate, non-firing, "1/2 scale", or a maker of copies
(Uberti, Pietta, Pedersoli, Chiappa, Cimarron, Euroarms, Taylor's & Co. and
others) -- now gets no year from its text, unless the shop itself says C&R.
The serial dating shares the same check. Measured against production before
it was applied: a first draft took 376 listings' years, and the cases it got
wrong set the rules. It skips a denial ("NOT A REPRODUCTION"), a plural
("Portugal received K98k replicas"), and the word near a part ("reproduction
P.38 holster", "owners manual (repro)", "Mount is a possible reproduction").
It also leaves out makers that made or sold originals too (Rossi, Navy Arms,
Great Western, Miroku). Applied: 225 listings lost a year they should not
have had. On the way, `curio.backfill(only_missing=False)` now clears a reading
the rules no longer give instead of keeping it for want of a replacement.

### More black powder shops, October 24 2026 — **five shipped, two not viable**

Asked for: Pedersoli and Military Heritage, then "collectors black powder
section - yes. the others: october country, antique weapon store and
cimarron - yes. veteranarms.com is another one like military heritage. check
them too. also, kiblerslongrifles.com too." Each was fetched with this
application's user agent, robots.txt read, before anything was built, and the
four plain-HTTP shops were then recorded and run in full with the
application's own client.

| Site | Verdict |
| --- | --- |
| Collectors Firearms | **Shipped** — six more sections on `collectors-firearms`: flintlock and percussion long guns, flintlock pistols, percussion pistols, percussion revolvers, derringers and pepperboxes, and Colt's black powder replicas. Fifteen sections now, at their thirty-second pace |
| October Country | **Shipped** (`october-country`). BigCommerce; 30 on the first run -- Traditions sidelocks and muskets, two Pedersoli Hawkens, Pietta revolvers, one used gun. Its Buckstalker inline and two revolver loading stands are left out by name |
| Antique Weapon Store | **Shipped** (`antique-weapon-store`). WooCommerce Store API; 154 originals from the Firearms category, 31 in stock and the rest kept as sold. A cannon barrel, two wheellock spanners, a holster and a line-throwing pistol are left out by name -- not a gun sold "with Bayonet", nor one made by the Providence Tool Co. |
| Cimarron Firearms | **Shipped** (`cimarron`). Magento; the 24 percussion revolvers, which its How to Order page says it sells direct (its cartridge guns go through dealers). Its long guns held no percussion rifle. Its own product names are cut at thirty characters ("...CONV 6\" 380 AC") -- the product page says the same, so there is nothing longer to read |
| Veteran Arms | **Shipped** (`veteran-arms`), the second scraper to need a browser. An Ecwid store inside Joomla: the page carries no products until Ecwid's script draws them, and Ecwid's API wants a token the page does not publish. 31 muskets and 11 pistols, all priced and described, two of them in stock on 2026-10-24 -- one an original on consignment, read as used |
| Military Heritage | **Blocked** by its own robots.txt at first, then **shipped without prices** on 2026-10-25 (`military-heritage`, below). About 60 reproductions, shipped with the vent undrilled -- which is what makes them buildable rather than the "non-firing" the October 8 survey refused them as. No page carries a price or stock ("Price available when connected"): both come from `api/checkout.php`, and robots.txt says `Disallow: /api/` |
| Kibler's Longrifles | **Not viable.** Shopify behind Cloudflare, and everything for sale is a kit, including the "Quick Ship" rifles; the finished guns are a gallery. Its product feed answered 429 to every request (`retry-after: 60`, "local_rate_limited") and the collection pages after the first |
| Pedersoli | Not re-measured: Italian, and it sells through dealers. Its guns arrive here through Muzzle-Loaders.com, Track of the Wolf and now October Country |

**Two rule fixes these shops turned up.**

- A byte-order mark is not part of a title. Antique Weapon Store's titles
  begin with one, which Python does not count as whitespace, so every title
  would have been stored with an invisible character in front of it.
  `normalize_whitespace` now drops it, with the zero-width space and word
  joiner.
- A cartridge gun among the black powder: the black powder rule now reads
  "CONV" as a conversion and a modern pistol cartridge (9mm, 10mm, ACP,
  "380 AC") as a cartridge gun. Cimarron's "'62 Pocket Navy Conv 6\" 380 AC"
  and the 9mm Colt Defender in Collectors Firearms' Colt replica section were
  both about to be filed as black powder. On production it changes two
  listings, both Cimarron 1862 Pocket .380 ACP conversions already filed as
  black powder.

**After the first production scans (2026-10-24).** Antique Weapon Store also
files two "vampire killing kits" and a pair of bronze model cannons (plural, which
`\bcannon\b` missed) under Firearms; both are now left out. Veteran Arms'
sections are now "Muzzleloading Muskets" and "Muzzleloading Pistols": its
titles often name only a pattern ("1795 Springfield", "1853 Enfield"), so only
20 of its 42 guns were filed as black powder, and every gun it sells is one.
The armory took the new shops' patterns: the British India Pattern and Pattern
1742, French Model 1777 and 1728, the Eliott carbine and Sea Service pistol,
and `armory qualify` gave the British and French pattern rows their country in
the name ("British Pattern 1769").

**Simpson Ltd. renamed its Cloud Functions.** On 2026-10-23 `fetchDataByCategory_v3`
and `fetchSKU_Inventory` began answering 404 on every shelf, and the scan
failed with nothing read. The site's bundle now calls `fetchDataByCategory_v6`
and `fetchSKU_v2`, with the same parameters and the same answers; `_v6` adds a
`sold` parameter that, left out, returns unsold stock as before.

### Used gun shops survey, November 30 2026 — **four added**

Asked for while hunting a used .44 Magnum revolver, after Collectors Firearms'
used handguns were added (below). 25 shops not measured before, or measured
under an older scope, were fetched from production with its own user agent,
robots.txt first. Used .44 Magnum revolvers were scarce everywhere: no shop had
more than two in stock.

| Candidate | Verdict |
| --- | --- |
| [Action Firearms Florida](https://actionfirearmsflorida.com/product-category/used-inventory/handguns/) | **Shipped** (`action-firearms`). Fort Lauderdale. WooCommerce with the Store API answering: 131 used guns, 86 of them handguns, all in stock and priced, plus a curio-and-relic shelf of 13. Flat $30 to ship a handgun to a dealer. Every title carries the gun's serial, which is taken out. A Ruger Super Blackhawk .44 at $698 |
| [Griffin & Howe used revolvers](https://griffinhowe.com/shop/product-group/gun-room/used-revolvers/) | **Added** to the existing `griffin-howe` scraper: 39, all priced, many antique Colts. Two S&W 629s ($900 and $1,200), the most .44s of any shop |
| [Hyatt Guns](https://www.hyattpolice.com/used-firearms/) | **Shipped** (`hyatt-guns`). Charlotte, North Carolina. Refused in October for a Cloudflare challenge under the old user agent, and answering now. X-Cart: 357 used guns by its own counts, all priced, some military surplus (a 1940 Tula Nagant, a 1964 East German Makarov). A ten-second crawl delay. A Super Blackhawk .44 at $649.99 |
| [SafeSide Tactical](https://www.safesidetactical.com/usedguns) | **Shipped** (`safeside-tactical`), smaller than the survey said. Roanoke, Virginia. The survey counted 184 used guns over eight pages, but a sold card stays up marked "Sold Out" with no price, and in-stock guns are listed first: 10 were in stock. The card has no price, so each in-stock gun's product page is read every scan, about ten requests. A Ruger Redhawk had been on the shelf |
| [Primary Arms used](https://www.primaryarms.com/used-firearms) | **Maybe**, as a section of the existing `primary-arms` scraper: 106 used guns, 56 in stock, mostly budget pistols and police trade-in Colt 6921s. No .44s. Its robots.txt now asks for 20 seconds, which the application already honors |
| Sportsman's Warehouse | **Leaning weak.** 23 used guns through a Constructor.io search, which shows a price band ("$500-$750"), not a price |
| Midwest Gun Works | **Weak.** Re-measured: it has a used shelf now, 187 demo and pre-owned guns, but only about 8 in stock; its three .44s were sold |
| Vizard's Guns & Ammo, Blackstone Shooting, Top Gun Supply, Forgotten Weapons, Carter's Country, Simmons Sporting Goods | **Weak.** Mostly demo guns, a handful each, or empty |
| Greater Pittsburgh Quick Cash, Chuck's Firearms, Sportsman's Finest, Fleet Farm | **Refused.** Stock on Armslist, brochure sites with no store, or no used section |
| CDNN, Palmetto State Armory, GunsAmerica, Scheels, Rural King, TK Custom, EuroOptic, Shoot Point Blank | **Blocked** (Cloudflare challenge, 429 or 503). GunBroker, Guns.com, GunsInternational, Cabela's Gun Library and Turners refused too, earlier the same day |

### Jim's Firearms' new storefront template — **Shipped** 2026-12-03

The scans of December 2 and 3 read nothing from Jim's Firearms, and the
de-listing guard (100% of 67 listings) held them, so nothing was lost. Between
the December 1 and 2 scans the shop moved its used guns from
`firearms-used_guns` to `firearms-used-guns` (the old address redirects) and
changed templates: the cards are now `article.cv2-card` and the product page is
`pdp2`. The scraper reads both markups. The new product page puts "In stock"
on its similar-items cards as well, so whether the gun itself is for sale now
comes from the page's schema.org offer, or the stock badge beside its price,
not from the page text as a whole. The recording was taken again. Croatia and
South Korea were added to the classifier's countries for that day's armory
review (the PHP MV-9 and the Daewoo DP51).

### Collectors Firearms' new shotgun sections, and a moved section is not an empty one — **Shipped** 2026-12-02

The first daily scan after the change below logged six shotgun sections --
Side by Side, Over/Under, Single Shot, Pump, Semi-Auto and Other -- with no
listings. The shop had folded them into one Pre-Owned Shotguns section (about
200 guns), and each old address now answered with the parent shotguns page:
sub-category tiles, no products, status 200. **It had already cost them**: the
re-cut came between the scans of November 13 and 21, and the November 21 scan
read the six as empty and de-listed all 375 guns filed under them. Nobody
noticed for eleven days. The ones still for sale come back when the new
section is read, as active listings with their first sighting unchanged, so
they are not announced as new.

- **Sources.** The six old leaves are replaced by Pre-Owned Shotguns and the
  new, still empty, Pre-1945 Non-Military Shotguns. The antique shotgun leaf's
  address follows its move under antique long guns, which is the address the
  category sitemap knows. A stored gun from the old leaves is re-filed under
  Pre-Owned Shotguns when it is met there, and one that is not met is gone.
- **A safeguard for every WooCommerce shop read as HTML.** A section whose
  first page has no products, and does not carry WooCommerce's own "No products
  were found" notice, while listings from it are still up here, is declared
  unread with a warning instead of taken as empty. A section that really sold
  out still says so and still comes down. Before this, the only guard was
  against a whole scan finding nothing.

### Collectors Firearms' used handguns, newest pages daily — **Shipped** 2026-11-30

Asked for while hunting a used .44 Magnum revolver. Production then held about
380 .44 Magnum revolvers, but only 37 were used, and Kittery Trading Post had
13 of those. Collectors Firearms has about 910 used handguns in Pre-Owned
Handguns and about 250 more in its Smith & Wesson section, where the Model 29s
and 629s are. The October survey passed on these sections (see the
used-handgun survey above). A full read of both every scan would cost about
eleven hours of their server, at the thirty-second pace this shop needs. That
estimate wrongly assumed every product page is fetched on every pass, when a
product page is fetched only once for each listing.

Both sections list newest first: stock number L2026-155xx on page 1, 09xxx on
page 45. So the shop now runs on two rhythms:

- **A daily scan reads the first five pages of each handgun section**, about
  the last fifty guns in each, where new arrivals land. The site's interval
  went from weekly to daily.
- **Every section is read in full about once a week**, the handgun sections
  included. Only a full read notices a sold gun is gone. "Read in full" is the
  oldest sighting among a section's listings still up, which the scan hands
  the scraper as `ctx.section_read_at()`. A partial read keeps the newest
  sighting fresh, and only a full read moves the oldest forward. Due at six
  and a half days (`FULL_EVERY`), so a daily scan that drifts later still
  lands on the seventh.
- **A section read in part, or skipped, is declared unread.** Its listings
  past page five, and the week's collector stock, are not taken as withdrawn.
  The WooCommerce walk takes a `max_pages` on a source for the partial read.
- **A gun in two sections stays in one.** A used Smith & Wesson is in both
  handgun sections. A gun stored under a section this scan does not read in
  full is passed over wherever else it turns up (`ctx.stored_category()`).
  Without that, it would be filed under whichever section was read that day.
- **At most 240 product pages are fetched per scan** (`MAX_DETAILS_PER_SCAN`),
  about two hours. The two sections came with about 1,150 pages, ten hours if
  fetched at once. A listing past the limit keeps its catalog card (title,
  price, one photo) and gets its product page on a later scan.

Costs: a daily scan is the sitemap, ten catalog pages and the new arrivals'
product pages, about 20 to 35 minutes. A full weekly read adds about 116
catalog pages to the 130 it already had, about two hours more.


### Empire Arms' "New Stuff" lists, read from its email — **Shipped** 2026-11-23

A few times a week Empire Arms mails a "New Stuff" list: one page of newly
bought guns, named for its date (`112326.htm` is 23 November 2026), which the
shop says mostly sells "within just a few minutes". Unsold guns move to
`rifles.htm` and `pistols.htm` after 24 hours. Until now we saw only those
leftovers:

- The inbox reader followed the link, found no listing at that address, and
  queued a scan. On 2026-11-23 it skipped even that, because a scan had
  finished five minutes before the email arrived.
- A scan would not have helped anyway. It read only the two inventory pages,
  and the list is laid out differently from them.
- Nothing on the site links to the list, so the email is the only way to
  find it. The archive index stops years back.

Now:

- **The scraper reads the list.** `parse_new_stuff` splits the page on each
  listing's `PHOTOS` link (`<photo>.jpg`), followed by its price. Rifle or
  handgun comes from the listing's own words ("semiautomatic pistol"), since
  the headings are sometimes only a country. The key is the photo's name,
  which is the same one the gun's thumbnail has on `rifles.htm`
  (`AJ12087-1.jpg`). So an unsold gun keeps its listing, price history and
  watchers when it moves.
- **A scan is handed the pages recent email linked.** These are the shop's
  `vendor_email_links` from the last three days, passed as `ctx.email_pages`.
  The scraper reads only the ones still current, on their date and the day
  after in the shop's time zone.
- **The email schedules that scan at once.** `SiteScraper.is_email_page()`
  tells the inbox reader that a link is such a page. The reader then
  schedules a scan even if one just ran, instead of re-reading one arbitrary
  listing at that address.
- **When a list expires, its listings go without tripping the shrink guard.**
  The guard doesn't count listings from an email-only page, because their
  going is the page working as intended. The rest of the catalog is guarded
  as before.

The 23 November list (25 rifles, five already sold) is recorded in
`tests/fixtures/empire-arms/new-stuff-112326.htm.gz`.

### Locked & Loaded moved off Coreware — **Changed** 2026-11-18

The 2026-11-18 rescan failed with "The page no longer publishes
MEILISEARCH_INDEX_NAME, MEILISEARCH_SEARCH_API_KEY, MEILISEARCH_URL." The shop
has left Coreware for a storefront of its own at `www.lockedloaded.com`
(robots.txt: "Coreware -> Trinity cutover", 2026-09-29). Its category pages are
plain HTML, 48 products a page, but robots.txt disallows `?page=` and `&page=`
for every crawler except Googlebot and Bingbot, so only the first page of each
category may be read.

The scraper now reads the shop's price feed for gun.deals,
`/gun-deals-feed.php`, which robots.txt leaves open to everyone but Googlebot.
It's one XML document of every in-stock product: 69,459 offers and 42 MB, of
which 13,718 are firearms with their type, caliber, price, UPC, brand, one
photo and shipping. One request a scan replaces the Meilisearch walk, and it
finds 4,363 in-stock handguns and revolvers in the carry calibers.

* **Hidden prices are kept.** About one firearm in five has `hide="MAP"`,
  `"Email for price"` or `"Add to Cart for best price"` on its `<price>`. The
  shop sends that price to gun.deals for listing, so it is the published
  price, as with the Magento shops' offer prices.
* **The feed is parsed with entity resolution and network access off**
  (lxml, `resolve_entities=False, no_network=True`). A test checks that an
  external entity in the feed is never read.
* **`ScrapeContext.get_text` takes `encoding=`.** Guessing the encoding of a
  42 MB document reads all of it first. The feed declares UTF-8, and the
  scraper says so.
* **New keys, `ll-<path>`.** The feed has no product id, and the new site
  renumbered everything. Its redirects from old links land on near neighbors,
  not the same gun (an old "Shadow 2 Target" lands on a "Shadow 2"), so they
  can't carry a listing over. The 2,754 listings stored under the old `cw-`
  keys can't be matched to new ones. The first scan finds none of them, the
  shrink guard holds them, and it finishes partial. **After deploying, run
  one scan with de-listing accepted**, either "Scan and accept de-listing" on
  the Sites page or `cli.py scan --site locked-loaded --accept-delist`. The
  4,363 arrive as new listings once, and digests cap what they show.

`coreware_search` stays for Florida Guns, which is still on Coreware. Its
tests now use Florida Guns, and the recording under
`backend/tests/fixtures/locked-loaded/` is a trimmed copy of the feed.

### Simpson Ltd.'s nine days of failed scans — **Fixed** 2026-11-18

Every Simpson Ltd. scan from 2026-11-09 failed the same way: about 6,250
listings in, `IntegrityError` on `uq_photo_item_source`. One listing (SKU
C64009) has a gallery on the shop's SKU API that names the same photograph
twice. `ScrapedItem` drops repeated photo URLs when it is built, but Simpson's
detail pass sets `image_urls` afterward, and about a dozen other scrapers do
too, so the repeat reached `_reconcile_photos`. The second copy was inserted
as a new row. **`_reconcile_photos` now drops repeats itself**, keeping each
URL at the first place it appears, so it no longer depends on how a scraper
filled in the list.

That was made worse by a second bug. The scan's general `except` did not roll
the session back, so the `commit()` in its `finally` raised again on the dead
transaction. The FAILED verdict was never stored, and each run sat at
"running" until the reaper abandoned it hours later ("ran for 384 minute(s)",
"the process running it is gone"). **The handler now rolls back first.**
Listings reconciled before an error were already committed, so nothing kept
is lost.

The same morning, the house's Internet connection dropped DNS from about
10:32 to 12:10 UTC. The last fifteen shops in the 10:10 canary failed
(robots.txt could not be fetched), the canary could not send its own email,
and about a dozen scheduled scans in that window failed or came back partial.
Nothing was de-listed, and they recovered without any action from 13:00 on.

### picomatch's ReDoS advisory, excused until 2026-12-15 — **Open**

GHSA-fc5q-39xc-vjpf (published 2026-11-17) is a ReDoS in picomatch through
single-branch repeated extglobs, and it covers every release through 4.0.7, the
newest. npm audit counts it six times, once for each package that leads to it:
picomatch, fdir, tinyglobby, vite, `@vitejs/plugin-react` and
`vite-plugin-istanbul`. That failed CI's security job with nothing to upgrade
to; `npm audit fix --force` offers vite 6.2.7, which is a downgrade and still
ships picomatch.

The exposure is close to nil. picomatch runs only inside vite, at build time
and in the dev server, on glob patterns from our own config. None of it reaches
the browser bundle or sees anything a visitor sends.

`scripts/security.sh` now keeps a list of dated exceptions
(`NPM_AUDIT_EXCEPTIONS`, as GHSA-id:last-day). When `npm audit` fails,
`scripts/npm_audit_exceptions.py` traces each high or critical finding back to
the advisories under it. The scan passes only if every one of those has a live
exception. Any other advisory still fails it, even one in the same dependency
chain. An exception stops working after its date, and the scan fails again,
saying which exception lapsed.

**To close:** when picomatch publishes a fixed release, run `npm update` in
`frontend/` and remove the line from `NPM_AUDIT_EXCEPTIONS`. If there is still no
fix by 2026-12-15, the scan goes red, and it's time to look again on purpose.

### Paging the inventory on a phone — **Fixed** 2026-11-17

Two things the owner noticed. **Next jumped to the top of the page it was
leaving**, showing listings already read until the next page replaced them a
moment later: the scroll ran at the click. It now waits for the new page and
lands in the same frame as its rows (`scrollOnArrival` and a layout effect in
`Browse.jsx`), and the pager's buttons are disabled while the page loads, so a
click visibly took and a second tap cannot skip a page. **On an iPhone, Next
took two taps**: the pager was the last thing on the page, so at the end of a
scroll it sat in the strip iOS Safari keeps for its collapsed toolbar, and the
first tap there only brought the toolbar back. Every `.pagination` now has 96px
plus the safe-area inset beneath it below 768px wide.

### DeLeon RX removed, and the canary's three regulars — **Fixed** 2026-11-16

Since 2026-11-02 the nightly canary had failed on the same three shops nearly
every morning, each for a different reason, and only one of them broken.

**DeLeon RX blocked us.** From 2026-11-02 every scan had product pages
refused (403) and finished PARTIAL; from 2026-11-11 the shop answered 403 to
every request, its home page included, from production and from the
development machine alike. Only robots.txt still answered. Six scans failed in
a row with "No category list could be read", and the canary called it BROKE
rather than REFUSED, because the scraper folded each 403 into a warning and
raised a plain error. Its 4,215 listings still read as for sale, unseen since
2026-11-10. As with Battlehawk on 2026-10-21, it was taken as having blocked
us for good and removed on the owner's word ("remove deleon completely"):
4,607 listings deleted rather than de-listed, with their price history, 113
hot deals and 82 saved-search alert records, and 7,396 photo files (432 MB)
pruned. Nobody had watched, wished for or collected one. The scraper went too,
with `coreware_store`, the older-Coreware base it was the last user of, and
its recorded fixture. The site row was switched off at once and is deleted
after this build is installed, once the start has marked it unavailable:
deleting it while the scraper was registered would have had the next start
add it back, switched on.

**eBayonet timed out against the canary's stopwatch, not the shop.** Its
reader fetches the whole catalog and resolves every photograph before it
builds the first listing, which took 68s to 127s in that fortnight's scans,
all of them successful; the canary allows 90s. It now has
`canary_budget = 240`, as GunPrime does for the same reason.

**Kittery Trading Post read empty at about 06:30 UTC only.** The canary found
nothing in about a second every morning from 2026-11-02, while every afternoon
scan read about 770 listings and the same probe run by hand, alone or after the
shops before it in the sweep, passed. No release went out between the last
good morning and the first bad one, so it is taken to be the shop, at that
hour -- maintenance, most likely. Moving the shop's scan would not test that:
the scans already run in the afternoon and pass, and the canary probes every
shop from one timer whatever its scan time. So the timer moved instead, four
hours later, from 06:10 to 10:10 UTC (05:10 Eastern): past the small hours
everywhere in the country, still before anyone's working day, and still clear
of the 03:10 backup and the 04:20 image prune.

### Every used shotgun — **Shipped** 2026-11-06

Asked for as "more variety in terms of sites to look at for shotguns? we seem
light on those", and, offered the choice between every used shotgun and only
the military and collector ones: "let's get them all please". There were 488
shotguns in stock against some 39,000 rifles and handguns, and most of the
gap was this application's own scope: the shops read already had shotgun
shelves that were left out when each scraper was written, as "a sporting
catalog".

**The shelves already there, opened:**

* **Simpson Ltd.**: the Shotguns shelf whole (31 pages, ~3,050, 98% stated as
  shotguns) and Drilling & Combination (~350). The maker shelves -- Winchester,
  Savage, Stevens, Marlin, Husqvarna, Other Manufacturers -- are mostly
  sporting rifles with a few shotguns among them, so a source's new `only`
  keeps the listings whose stated `Type` it names. Remington, Browning and
  Ruger held none. The first scan after it is about 3,400 gallery requests
  longer.
* **Collectors Firearms**: eleven shotgun leaves, ~620 (Military, Antique,
  Side by Side, Over/Under, Drilling & Combination, Single Shot, Pump,
  Semi-Auto, Tactical, Browning, Other). Short Barrel Shotgun (NFA) and the
  accessories are left out. The leaves mix new guns with used and mark the new
  ones only by a trailing "NEW" after the stock number, which now files them
  new. At thirty seconds a request the first pass after it is about five hours
  longer; the cadence stays fortnightly.
* **Old Steel Arsenal**: Shotguns (13). **Greentop**: Used Shotguns (73) and
  Used Tactical Shotguns (10), titled like its handguns, serial and all, so the
  serial rule applies unchanged.
* **The Gun Works** was looked at and left: one cartridge shotgun.

**Three shops added for their shotguns:**

* **Double Shotguns** (`double-shotguns`), Port Matilda, Pennsylvania.
  WooCommerce Store API: Shotguns (43), Rifles (44), Handguns (32), new and
  used together and rarely saying which, so `mixed`. Every description names
  the gun's serial ("SKU 17743, Serial 0754056"); it is taken out.
* **Griffin & Howe** (`griffin-howe`), Andover, New Jersey. The gun room's
  shotguns, ~330 at 60 a page: Piotti, McKay Brown, Boss, new Berettas and
  their own guns. The Store API answers 500, so the category pages are read
  as HTML; their Elementor cards still carry WooCommerce's classes, and
  `product_cat-used-*` among them says pre-owned. The description is the
  product page's spec table.
* **Vintage Doubles** (`vintage-doubles`). A hand-made catalog, one page per
  category: hammer guns, sidelocks, boxlocks, round actions, drillings and
  double rifles, "Rust & Dust" and other shotguns, ~255. Keyed by its GunID,
  addressed by the row, serial left out, a "WANTED!" row (the shop buying) not
  read. Only the 100-pixel catalog thumbnail is a single image; every larger
  one is a Zoomify tile pyramid.

**Looked at and not added:** Cabela's Gun Library and Mack's Prairie Wings
answer 403; Orvis's gun room prices on request; Fox River Sporting's pages
carry no prices.

### A command-line armory edit reaches the running app — **Shipped** 2026-11-06

The armory, makers, arsenals, countries, caliber designations and classifier
words are compiled into memory, and each `invalidate()` only reached its own
process. A change made with `cli.py armory sync` or a script therefore never
reached the running app until it restarted, and its scans wrote the old
answers back. On 2026-11-06, 53 Diamondback Firearms revolvers had been
re-filed overnight as Colt Diamondbacks after the alias that caused it was
removed from the command line the evening before.

Now `reference_generation` (migration 0088) holds a counter that every write
to those tables moves on, in the writer's own transaction: ORM edits,
many-to-many link changes and bulk statements alike (`app/services/refgen.py`).
Every process compares it with the value it last saw, at most every 10
seconds, and recompiles when it has moved. A new proposal does not move it,
since no cache reads pending rows and scans propose them all day; approving
one, sending one back, or deleting one does. Pinned in `tests/test_refgen.py`.

### The Armory page loads in under a second — **Fixed** 2026-11-06

Reported: 15–20 seconds every time the Armory page opened in production. It
wasn't the database. Every count query on the page took under a tenth of a
second. The unfiltered models list took 10.8 seconds because it counted
mentions in the listings' text for every pending row, including 702 proposals
already switched off. That was 702 phrases searched across 47,000 titles and
descriptions in Python, on a cache that every scan empties. Mentions are now
counted only for rows actually awaiting approval: pending and enabled, 4 that
day. A switched-off row shows its listing count like any other. Measured on
production with the change: 0.5s, and 0.17s on a second load.

### "XD-40", "XD40" and "XD 40" are one pistol — **Shipped** 2026-11-05

A model's spelling is whatever an admin typed, and a title is whatever the
dealer typed: the armory had "XD-40" and "NHM 91" and scans kept proposing
"XD40" and "NHM91" as new models. A last fallback pass
(`armory._spaced_pattern`) makes the gap between a designation's letters and
its number optional, either way round, after the plain, loosened and suffix
passes have all failed, so no match that works today can change.

Measured on production's 35,405 active guns before release, with the real code:
144 of the 7,894 unmatched gained a model (+0.41 points), most from the
wholesale feeds. The largest were 44 "KEL P15" (Kel-Tec P-15), 12 1911 A1,
9 Ruger "Security9" and 8 Radom P-83. No existing match changed. The first
unguarded version gained 174, about 18 of them wrong. Three guards brought
that to about five doubtful:

- **Generic letters keep their spacing:** K, MC, MK, MOD, MP, NO, SP, VZ.
  "XD-S MOD2" had taken "U.S. MOD 2", "Colt GRIZZLY-SP4RTS" "SP 4", and
  "Grand Power K22" the S&W K-22.
- **The number may not run into a cartridge:** "S&W MP 5.7" is not an MP5,
  and "Girsan MC 9X19" is not an MC9.
- **A lone letter and a year keep their spacing:** "M1867" and "M-1849" are
  pattern years several nations share. The full suite caught "DANISH M-1867
  ROLLING BLOCK" taking the Remington M1867, which an earlier fix had ruled
  out.

The ones still doubtful are two Erfurt Kar98a taken by the Karabiner 98k, an
M&P10 M2.0, and a "RUG ... CT 45" taken by the Kahr CT45. Pinned in
`tests/test_feed_titles.py`.

**Its patterns are compiled lazily.** Built eagerly with every rule, they
doubled the cost of rebuilding the registry, which every armory edit does.
Approving the shipped file's pending queue is 17 batches, and the Playwright
test for it went from 24s to 37s and timed out on CI under Python 3.12 and
3.13 (2026-11-06). Now a rule's spaced pattern is compiled only when a title
contains its letters and digits run together, and it is cached across
rebuilds. The test is back to 27s on 3.12.

### Diamondback Firearms pistols filed as Colt revolvers — **Fixed** 2026-11-05

Reported: Frisco Guns' "Diamondback Firearms DB380 Gen IV .380 ACP Pistol"
showing as a revolver. The Colt Diamondback had carried a bare "Diamondback"
alias since 2026-10-11 and was matching 129 active guns, of which 5 were Colts;
the rest were Diamondback Firearms DB380s, DB9s, AM2s and SDRs, each filed as
a Colt revolver. A listing keeps a maker the armory filled in, so 160 of them
also said Colt. Fixed on production: the alias removed (the row still matches
"Colt Diamondback"), those makers set to Diamondback Firearms (the one
Browning with a Vortex Diamondback scope cleared and re-read as Browning),
and the SDR given "S.D.R." and the AM2 "Diamondback AM2". The shipped armory
file was re-exported from production. `tests/test_modern_shelf.py` now fails
on any one-word alias that is the name of a maker the row does not list.

### Armory sync pairs names exactly first — **Shipped** 2026-11-05

Found processing the armory on production after the 2026-11-05 install.
`armory sync` paired file entries with rows ignoring case, and production
holds an approved "Sig Sauer 1911" (25 active listings) beside a disabled
"SIG SAUER 1911" proposal, both in the file. They collapsed into one entry:
the plan offered to write the approved model's aliases onto the proposal,
approve and enable it, and listed the real model as missing from the file,
for `--prune` to delete. Pairing is now by exact name first, and ignoring
case only for a row the file does not name exactly, so a case-only rename is
still recognized (`armory._pair`; `TestNamesThatDifferOnlyInCase`).

The same plan would have blanked seven bullet diameters production filled
in on 2026-11-03 (.264 Win Mag, .338 Norma, .350 and .400 Legend, .450
Bushmaster, 4.6x30mm, 6mm ARC), because the file was behind the database.
It was not applied. The shipped file was re-exported from production
instead, so a sync against it now plans nothing. A plain `reclassify` over
production's 46,398 listings changed 447 and left the rates where the
curation had put them: 77.8% of 35,067 active guns matched to a model,
93.0% with a finer kind.

### Click-Click-Boom's used guns — **Shipped** 2026-11-04

Asked for while looking for more shops that might carry the Raven MP-25:
"did you find any other sites that might have raven mp-25 .25 ACP pistols on
them that we can add to the mix?" None of the shops measured had one in stock
that day; the two worth reading were the used racks of shops that buy guns
over the counter, which is where an MP-25 turns up.

* **Click-Click-Boom** (`click-click-boom`), Waverly, Minnesota. WooCommerce
  with the Store API answering. 512 guns in its Firearms category, all in
  stock (a sold gun leaves the catalog), with no used category: condition is
  the product's own "Condtion" attribute (the shop's spelling, matched by its
  start in case it is corrected), 184 Used and 301 New, and the title
  ("Used ...") where the attribute is missing. 202 kept on 2026-11-04, 79
  handguns among them, including a used Beretta 950B .25 ACP. Left out: new
  guns, a gun marked both new and used (a boxed, unfired collectible), and
  "Special Order" listings. Its robots.txt disallows `&orderby=`, which the
  shared Store API walk sends, so this shop's requests leave it out; the
  endpoint's default order is the same newest-first.
* **D4Guns** -- **Refused.** Its "Used" category claims 10,337 products and
  shows "No products were found"; the Store API publishes 40 products, none
  used. Its used guns are sold as GunBroker auctions, mirrored into the site
  as `gb-listing` pages that link to its GunBroker seller pages, and GunBroker
  is not read here.
* **Sportsman's Outdoor Superstore**, which had the most MP-25s, stays
  retired behind its Cloudflare challenge.

### A platform rests as a whole — **Shipped** 2026-11-04

Asked for after the canary of 2026-11-04 reported Centerfire Systems, IMA-USA,
Muzzle-Loaders.com and Tortuga Trading: "if we hit a 429 on two or more sites
that share a common platform (like shopify) … cool them off by pausing them for
a week and then automatically re-enabling them." All four are Shopify shops,
and Shopify was answering 429 (`Retry-After: 60`) to this address for every
store it hosts, including ones never read here; the shops had been PARTIAL with
429s since 2026-10-31 and FAILED on the first request since 2026-11-03. They
were switched off by hand that day, with a one-off reminder timer on the VM for
2026-11-07.

- `SiteScraper.platform`: "Shopify", "BigCommerce" and "Wix" on those base
  classes. Not WooCommerce, which every shop hosts itself.
- `app/services/platform_rest.py`: each 429 from a shop on a platform is
  recorded (`platform_refusals`, one row per host); the second shop within 24
  hours rests every shop on the platform for seven days, as `host_cooldowns`
  rows with the new `platform` column (migration 0087), and mails the
  administrators once. The evidence is spent on the rest.
- A platform rest is not lifted by a success, is skipped by the scheduler
  (`due_site_ids`), is excused by the canary without asking the shop, and holds
  back the "stopped scraping" mail. "Stop resting" and `cli.py resting --clear`
  lift it per shop. When the week is up the shops are fetched again on their
  own, gently, at the pace one refusal earns.
- Countdowns read in days ("6d 23h") on the Sites page and in `cli.py resting`.

Measured against production's history first: 2,988 scans since 2026-09-05, 42
told 429, none on BigCommerce or Wix, and the only time two shops on one
platform were refused within a day was this one, first on 2026-10-31 22:06
UTC. Pinned in `tests/test_platform_rest.py`.

### Reading the wholesale feeds' titles — **Shipped** 2026-11-03

Asked for after "how well is the armory working in terms of identifying things
these days?" **Measured that day:** 66.7% of the 35,698 active guns were
matched to a model, down from about 83% in September. The fall was the
wholesale-feed dealers added in mid-October (DeLeon, Locked & Loaded, Florida
Guns, Frisco, G4G; 19,500 listings in a week), which title a gun as their
distributors' catalogs spell it: "GLK 17CG5V 9MM PST 17RD FS TL", "Chiappa
Firearms 340285 Rhino 30DS", "Smith & Wesson 150712 686 Plus Deluxe". The
armory knew most of those guns and matched none of the titles. Four changes:

1. **A fallback reading of the title** (`armory.loosened`): a maker the feeds
   abbreviate as a title's first word is spelled out (GLK, CLT, SPG, NAA, CA,
   BRN and others), the company word after it is dropped ("Colt Mfg",
   "Chiappa Firearms"), and so is a stock number in the first four words (five
   or more characters with four digits, so "P365XL" and "1911" never qualify).
2. **Letters run onto a model number** ("AP5SD", "TP9SC", "VP9A1X") are
   allowed after a closing digit, except a unit or cartridge ("Duty 9mm" is
   not the Tisas "DUTY 9", "45ACP" not "GOVT 45"). Both fallbacks run only
   when the plain reading matched nothing, so no working match can change.
3. **The SAR9 was being read as a rifle.** A pattern written for the Romanian
   SAR-1/2/3 (`sar-?\d`) took Sarsilmaz's pistol too, so every SAR9 title
   contradicted its own model; 16 of them had instead taken the Kel-Tec
   SUB2000 through a bare "GEN3" alias, which was removed, along with a used
   Glock 45 it had also caught.
4. **The shop's section says pistol or revolver** when nothing else does
   (`classify.form_in_section`): "Pistols", "Revolvers", "Semi-Auto Handguns",
   "Derringers", "Shotguns". Last of the four sources, after the model, the
   shop's word and the title, and only when the coarse flags agree. 5,500 of
   the feeds' handguns had no finer kind.

The armory was curated the same day from the titles still unmatched: 49 models
(the Chiappa Rhino, the NAA, Charter Arms and Taylor's lines, Canik METE and
Rival, CZ Shadow 2, IWI Masada and Jericho 941, among others), the feeds'
spellings of existing ones ("ECHLN", "PRDGY", "HC 9MM", "BDYGD"), and every
Smith & Wesson "Model N" row given "Smith & Wesson N" and "S&W N" (129
aliases). Measured on production's data before release, with that curation in
place: models 73.0% to 77.2% (DeLeon 69% to 78%, Florida Guns 67% to 80%,
Locked & Loaded 64% to 79%), and the finer kind 79.9% to 93.3%. Pinned in
`tests/test_feed_titles.py`.

Not changed: the Raven MP-25 asked about the same day. The armory has it, and
no shop read here has ever listed one; Raven closed in 1991, and the used-gun
marketplaces where they sell (Guns.com, GunsAmerica, Guns International) all
answer with a Cloudflare challenge.

### The backlog, worked through — **Shipped** 2026-10-28

Asked for: "go ahead and do 1-7 now please", the backlog items as listed that
day, with the Electron desktop app and Hodgdon reloading data taken off the
roadmap at the owner's request (the reloading data is to be done by hand).

1. **More used-gun shops**, for the used carry pistols only sold secondhand:
   Vance Outdoors (Sportsman's storefront; 3 of 36 in stock that day), Impact
   Guns (BigCommerce; rebuilt, demo, blemished and rental guns left out; 6 of
   73 in stock), Jim's Firearms (moved to jimsfirearms.net; ~80, every title
   "Used"), RCF Guns (a photo gallery of ~370 used guns, in-store only, keyed by
   each photograph's file name). See the table at the top.
2. **Accessories that fit, from the stores that say so** -- GunMag Warehouse
   and Speed Beez; see "Upgrades and accessories for the guns you own".
3. **The accessory specialists measured** -- same section.
4. **Two more suppressor shops**: Silencer Shop (836 cans, Algolia) and
   Bereli (~150, Meilisearch). Suppressed Armament is nine cans of its own
   make with no stock state, and is left.
5. **A Suppressors tab in Hot deals**, with its switch in the email
   (migration 0085). A can has no armory model, so it is compared with the
   same can at other shops by a key its title gives (`suppressors.can_key`:
   the maker, then the first two words left once finish, thread pitch,
   length and caliber are taken off -- "SILENCERCO Omega 36M 7.6in ... Black"
   and "SilencerCo Omega 36M" are both `silencerco:omega36m`). On the way: the
   pass's duplicate collapsing had been keyed on whichever group came last in
   an earlier loop, so two guns at one shop at one price could fold into one
   deal; it is keyed on each listing's own group now.
6. **Price bands over time** on the Market page -- see the Market pricing
   entries.
7. **Buffalo Arms**, black powder, the first page of each section only.

### Used guns from KY Gun Co and Bud's — **Shipped** 2026-10-27

Asked for after "i'm not seeing any raven arms mp-25 which is a really common
used pocket pistol": production had seen three in its life, all from one lot of
Sportsman's Outdoor trade-ins. .25 ACP was already a carry caliber; the gap is
supply. Raven Arms closed in 1991, so an MP-25 only ever sells used, and the
shops read are surplus dealers and new-gun catalogs with small used racks.
GunBroker, where most of them sell, is deliberately not read (the owner's
decision, 2026-10-27).

* **KY Gun Co's used guns** (`ky-gun-co`): a second filter on the Typesense
  collection the suppressor scraper already reads -- `condition:=Used`, a
  firearm, in stock: 113 on the first run (trade-in Glocks, a Polish P-83, a
  German P08, a 1979 Python, Parker and Ithaca doubles). Not "Blemished",
  which is new guns with a factory cosmetic flaw.
* **Bud's Gun Shop's used section** (`buds-gun-shop`), refused twice before
  for want of a trade-in section: 160 on the first run, 117 pistols. The
  cards carry the price; the product page the condition rating ("rated at
  80-90%"), the maker and the stock state, once per listing.

### An outage costs a minute, not a night — **Changed** 2026-10-27

From about midnight to 3:55 AM EDT on 2026-10-27 the house's Internet
connection was down -- the host's own logs show DNS timing out and every
outbound service failing, not just this application. Two scans read nothing
(Officer Store, Muzzle-Loaders.com; nothing was de-listed, the empty-run guard
held), and the new-gun price job asked gun.deals about one variant after
another for the whole four hours, about 570 attempts at a twenty-second
timeout each, changing nothing.

Two changes so that costs less next time. **A robots.txt that could not be
fetched is now remembered for a minute** (`robots.FAILURE_SECONDS`): the
request that met it is still refused, and the next requests to that host
within the minute are refused without waiting out another timeout, rather
than one per page; after the minute it is asked again. Still not the hour a
real answer is kept for -- that was how one dropped connection once cost a
whole SARCO scan. **The new-gun price job stops after three lookups in a row
go unanswered** (`newprices.MAX_FAILURES_IN_A_ROW`), leaving the rest, and
every stored price, for its next run.

### Suppressors, a Type of their own — **Shipped** 2026-10-25

Asked for: "what would be some good sites to add for the purchase of
suppressors and the addition of them to the application? try to find like the
top 10 and add them" -- and, asked how they should appear, a Type of their own
and the seven shops that fit the existing machinery first.

**The Type** (`app/services/suppressors.py`, migration 0084
`items.is_suppressor`): a listing that is not a gun, a parts kit or a bayonet,
and either names a suppressor or silencer as the thing sold or sits in a
shop's suppressor section without naming a part. A part is read by which noun
is the head: a part word before "suppressor" describes the can ("Taper Mount
Silencer"), one right after it is the thing sold ("Suppressor Cover"), and
what follows "w/" is what comes in the box ("Suppressor w/ Key-Micro Mount").
Where the shop itself says a record is an NFA item -- KY Gun Co's "Silencer",
AIM Surplus's NFA Items, Silencer Central's Silencers tree, Primary Arms'
`custitem_isnfa` -- the scraper files it under "NFA Suppressors" and that
settles it: Griffin's "Optimus 7 Taper Mount" is their Optimus can, not a
mount. A rifle sold with a can on it, or integrally suppressed, stays a rifle.
Until now suppressors were accessories by design ("Edged weapons and
suppressors stop being rifles", above); this takes the cans out of "Other
parts & accessories" and leaves the mounts, caps and covers there. Browse
Type "Suppressors"; the scan and `reclassify` make the same call, so the
upgrade's catch-up files the ones already stored. No hot-deals tab yet.

**The survey**, every candidate fetched with this application's user agent and
robots.txt read:

| Site | Verdict |
| --- | --- |
| Capitol Armory, Rainier Arms, Silencer Central, KY Gun Co, Primary Arms, Mile High Shooting | **Shipped** (above). KY Gun Co was refused twice before for empty shelves; its suppressor wall is the opposite |
| AIM Surplus | **Shelf added**: NFA Items > Suppressors (id 740), ~210, on the existing `aim-surplus` |
| Bereli, Silencer Shop, Suppressed Armament | **Bereli and Silencer Shop shipped 2026-10-28; Suppressed Armament not viable** (nine cans of its own make and no stock state). Earlier note: Bereli's grid is Algolia with the key in a bundle not yet found; Silencer Shop, the largest, draws its grid by Magento AJAX that robots.txt disallows (a browser or its sitemap and product pages); Suppressed Armament's storefront publishes no product links in its HTML |
| Brownells, OpticsPlanet, MidwayUSA | **Blocked**: a Cloudflare challenge, a PerimeterX captcha and a 403 on the home page |
| EuroOptic, SWFA, Ammo Brothers | **Refused**: 429 on the first request |
| Rocky Mountain Guns and Ammo, KGM Arms | No answer from the domain |
| Silencer Depot | Redirects elsewhere (409) |
| Sportsman's Warehouse, SGAmmo | No suppressors for sale, only accessories |

**After the first production scans (2026-10-26).** The classifier had read a
third of the cans as rifles -- "Rifle Suppressor", ".30 Cal", "Flow 762", or a
bare model name -- and the first rule deferred to it: 96 of Silencer Central's
326 and most of Capitol Armory's first page were filed as rifles, and their
names went to the armory as proposed *gun* models. The rule now overrules that
reading unless the title itself names a gun ("Suppressed Pistol", "Integrally
Suppressed Rifle", a round count such as "30rd"), and is decided before the gun
Types; a can's model link, finer kind and the barrel, frame and capacity read
from its length are cleared. Measured against production before shipping: 251
listings become suppressors, and a handful of Glocks sold with "suppressor
height sights" stop being. A suppressor's thread pitch ("1.375x24",
"1.125x28") is no longer read as a caliber. The armory took the bore ratings
the cans state (.224, .338, .375, .17, 8.6 Blackout, .458 Win Mag,
"Multi-caliber"), the Banish maker, and switched off 30 proposed models that
were suppressor names.


### Military Heritage, without prices — **Shipped** 2026-10-25

Asked for: "go ahead and add the military heritage stuff without prices (mark
them as 'view on site for price' or something along those lines)." The catalog
page (`muskets.htm`) lists all 60 guns as cards -- model code, title, summary,
a link -- and each product page adds the specifications, the history and six
to ten photographs; all of it is static HTML robots.txt allows. The price and
the stock are what it does not publish, so `military-heritage` stores no price
and reads every gun as available. A card can appear twice (once per collection
it is grouped under) and is read once; two pistols share a page; three cards
link only to a photograph and are sold from the catalog page.

**A shop's own words for "no price".** `SiteScraper.unpriced_label` -- here
"View on site for price" -- is sent with each unpriced listing of that shop as
`unpriced_label`, and the browse cards, list rows, item page, similar
listings and watchlist show it in place of "Call for price", which stays the
default: at a shop that publishes prices, a listing without one usually is a
call.

### Guns the catalog does not carry — **Shipped** 2026-10-25

Asked for: "please remove heritage rough rider revolvers and any hi-point
pistol from the database and prevent them from coming in on future scans."
`app/services/unwanted.py` names them, and a scan files every listing as usual
and then deletes one it names before keeping it -- never counted as seen, so
it is not de-listed, alerted on or proposed to the armory, and the run's log
says how many were left out. `cli.py catch-up`, which the package runs on
every upgrade, deletes any already stored, with their photographs' files
where nothing else uses them.

The rules read the settled listing, not the title alone. A Rough Rider is
Heritage's by maker or by a title that opens with Heritage, HTG or HER, and
either names the gun ("RR22", "RGH RDR", "Tac Cowboy", "Rancher", "Barkeep")
or is a Heritage rimfire outside its other lines (the Roscoe, Ranch Hand,
Settler and 92 stay). A Hi-Point pistol is Hi-Point's by maker or title, and a
pistol by its kind, its armory model or a pistol model code ("JHP GEN2 45ACP"
was filed as a rifle); the 995 and 4095 carbines stay, but a 995 sold with a
brace is sold as a pistol and goes. Applied to production on 2026-10-25: 205
Rough Riders and 204 Hi-Point pistols deleted, with 917 photo files.

### A count on every Armory tab — **Changed** 2026-10-17

Asked for: "in the tab hypertext links ... always displayed any >0 counts
parenthetically like you do with variants depending on the showing dropdown".
Every tab's label now carries how many rows it lists under the Showing
setting, whatever the search: "Models (12)" under Awaiting approval, the
whole production list under Production. Manufacturers, Models and Calibers count the unfiltered
lists the page already loads, as the server's `_view_clause` reads a Showing
value; Wikipedia and Manufacturer pages count the suggestions waiting, the
links in the armory and the ones rejected; Variants asks a new
`GET /api/armory/variants/counts`, rather than fetch thousands of approved
rows to count them. A count of none shows no number, as before.

### The second Bud's run reviewed — **Done** 2026-10-17

The run of 2026-10-17 (1 hour 53 minutes, 437 models) left 825 versions, 12
proposed models and 2 calibers waiting.

* **Models:** the Savage Model 1919 (the .22 NRA Match rifle), Cobra CB38
  (a .38 Special derringer) and Tisas Fatih approved; Browning "Model 1919",
  "Budapest Model 1895", "Gewehr 88", "No 4 MK1" and "RAS-47" merged into the
  M1919A4, Steyr M95, Gewehr 1888, Lee-Enfield No.4 Mk1 and RAS47; and a
  Luger cleaning rod, "GARDONE VT 1940" (a Carcano's factory and year), "wz.98"
  and "AK 63" switched off, the last two as their earlier spellings were.
* **All 825 versions approved**, and 7 listings linked to a different
  version.
* **Calibers:** .656 (a Pattern 1859 sergeant's fusil) and 14 Gauge, with "14
  Bore", beside the .629 and the other bores.

### The first Bud's run reviewed — **Done** 2026-10-16

The first full "Update MSRPs and variants" with the Bud's Gun Shop reader
(3 hours 6 minutes, 259 models) left 2,713 versions and 323 proposed models
waiting.

* **Models:**
  * 259 approved, kinds and names put right where needed: the Beretta 686,
    A400 and AX800 and Browning 725 and A5 were shotguns marked as rifles;
    the M400, DB15 and MR556 were AR pattern; Kahr "CT4543" is the CT45.
  * 55 merged into the row they duplicate, such as Winchester "Model 92" into
    the Model 1892, Colt "CR6920" and "M4" into the LE6920, Howa "1500" into
    the M1500, and "Colt Third Model Deringer" into its Derringer.
  * 14 switched off: a BB gun, a flare pistol, a starter pistol, fragments
    of a title ("ARMS COMPANY FULTON MODEL 12" was a 12-gauge), and the
    generic "AR9".
* **All 2,713 versions approved**, after moving 11 that were left under
  merged models, and correcting a 6.8 SPC recorded as 8mm Mauser.
* **A proposed model's bare line as a spelling** (`makersites._distinctive`).
  A proposal took its product line alone as a second spelling, and Bud's
  lines are often just a number: "44", "686", "1911", "617". Each is another
  maker's model too, and "44", merged into the Rossi R92, took a Belgian .44
  Russian revolver for one. 68 such spellings came off today's models. A line
  is now kept as a spelling only when it has a letter and more than three
  characters ("SUB2000"); the full name ("Rossi R92") always stays.

### Capacity, and searching by capacity and frame size — **Shipped** 2026-10-16

Asked for: "i'd like to be able to search on frame size in the inventory",
and capacity: "let's go with the non-California standard capacity and store
it as an attribute of the model and show it on the inventory details page ...
and i'd like to be able to search by capacity."

* **Capacity on each listing** (`services/capacity.py`, migration 0080), as
  the frame size is: the listing's own words where it states one, otherwise
  its model's standard capacity, shown as "from the armory".
  * Measured over production's 16,912 gun listings, 2,183 state one. The
    shapes read: "17rd", "17+1", "One 17-round magazine", "Capacity: 6",
    "magazine capacity (incl) (1) 15rd", "6-Shot Revolver".
  * Only a number tied to a magazine, a cylinder or the word "capacity" is
    read. Not "3rd generation" or "3rd Variation", not "200 rounds through
    it", not "#4 shot", and not "Capacity 1lb" or the "4" of "capacity 4.25"
    barrel", which ran into the next field.
  * "10/13 round capacity" is 13: two magazines, and the larger is the
    standard.
  * A title is read in order, so "with 20rnd and 10rnd Magazines" is 20.
  * Bounded by kind: up to 12 for a revolver, 50 for a handgun, 100 for a
    long gun.
* **A model's standard capacity**, editable in the Armory and shipped in the
  seed. Each model with none is given the capacity its listings state most
  often, where at least two agree; 195 models have one.
  * The restricted-state 10 gives way to the full capacity when the model is
    commonly sold with more: a Glock 17 is 17, a Glock 19 15, a P320 17.
  * Where 10 is the real standard, it stays: the Glock 43X, the Ruger 10/22.
  * Changing a model's capacity re-reads its listings.
* **Searching**: a Capacity box on the Inventory rail ("15", "10-17", "15+",
  "-8") and a Frame size facet with counts. Both work in saved searches and
  the CSV export, and capacity appears on the listing page.
* Site settings' re-read now covers capacities too.

### Site settings shows each job running, and how it last went — **Shipped** 2026-10-16

Asked: "how do i know when update msrps and variants is done? on the settings
page, can we show when something is 'running' and a 'last updated date/time'
and 'last status' (success, warning or failure) for each one of these?"
Nothing recorded that a run was going: the scheduler cleared the request as
it took it, and the result was written at the end.

* **While it runs** (`started_at`, `progress`; migration 0079): the card
  says "Running since 40 minutes ago", with the step the job last reported,
  such as "Bud's Gun Shop: Glock (12 of 34 makers)" or "Pricing calibers: 40
  of 280". A request not yet taken says "Waiting to start". The page looks
  again every 15 seconds while anything is running or waiting.
* **The last run**: its date and time, how long it took, and how it went.
  * Success.
  * Warning: finished, but some of it could not be read, such as a maker's
    site that answered with an error, or a source the caliber data could not
    reach.
  * Failed.
  * Interrupted: the service restarted under it. Marked when the scheduler
    starts, so a card never says "running" for ever.
* Covers the three Manufacturer and Listing data jobs, and the caliber data.

### Bud's Gun Shop reads only what it needs — **Changed** 2026-10-16

The first production run would have been some 6,150 requests at one every
3 seconds, nearly six hours, measured from Bud's list pages on 2026-10-16.
The reader opened the product page of every in-stock product of each brand,
and Browning, with one model still made here, has about a thousand.

Now only the products of the armory's models have their pages read, plus
three of each line no model names: enough for it to be proposed with real
versions (`BudsReader.PER_UNNAMED_LINE`). The list pages, 24 products each,
are read in full as before.

### The release gate waits 90 minutes — **Changed** 2026-10-15

A release failed at "Wait for CI and Security" after 60 minutes, although
CI and Security both went on to pass on the same commit: the suites had
outgrown the wait. It is now 90 minutes (`release.yml`, `TIMEOUT_MINUTES`).
When it happens, re-running the failed job is enough: the gate starts no
tests of its own, and finds the passed runs on its first pass.

### Why a Glock had no MSRP or street price: an audit — **Fixed** 2026-10-15

Asked: "a glock that doesn't have comparable prices for MSRP and street? Seems
like a bug. can you do an audit and fix what you find?" (listing 4246, an LE
trade-in Glock 21 Gen 4).

* **Not the page: no versions.** Versions came only from the makers with a
  reader of their own (Ruger, Smith & Wesson, Kimber, Walther, Armscor).
  Every other maker's still-made models had none. Measured in production:
  * Glock: 21 models, 0 with versions, 325 active listings.
  * Sig Sauer: 10 models, 0 with versions, 252 listings.
  * Springfield (74 listings), Colt (52), Beretta (48), CZ (48), Taurus (44)
    and H&K (42), each likewise.
  * Glock's own site states neither a price nor a model number. Sig Sauer's,
    H&K's and Mossberg's answer every request with a bot challenge, which is
    not worked around.
* **Bud's Gun Shop as the reader for everyone else** (`makersites.BudsReader`,
  suggested by the user). Its robots.txt allows public pages, its llms.txt
  invites automated readers, and its terms say nothing against reading.
  * For a maker with no reader of its own, Bud's in-stock handguns, rifles
    and shotguns under that brand are read, a page at a time.
  * A product not yet recorded has its page read once, for its condition
    (new only: a police trade-in is not a version), UPC, the maker's own
    model number (Glock's "P61950203") and the MSRP Bud's strikes through.
  * A product already recorded is refreshed from its list tile alone.
  * The UPC then finds the street price at gun.deals, as for every other
    version, under the unchanged rule: by identifier, never by name.
  * A product goes to the model whose whole designation its name carries:
    "Glock 19" in "Glock 19 Gen6", not in "Glock 17C". Bud's "17V" reads as
    the 17 V. What no model names is proposed as a model, as for the other
    readers.
  * Glock, measured: 150 requests found 120 new in-stock pistols, with MSRPs
    and UPCs, across 13 models, and proposed the 17C, 19C, 43XC and 45C.
  * The first run reads every product page once, so it takes a while: a
    request every 3 seconds, and about 150 for Glock alone.
* **Bugs found along the way:**
  * **Barrel rounding.** A dealer's whole-inch barrel is usually rounded (a
    MAX-9's 3.2" written 3", a Mini-14's 18.5" written 18", a PPK/S's 3.3"
    written 3"), and 23 listings had no version at all under the 0.15"
    match. A whole number now allows half an inch.
  * **.25-06 read as .25 ACP**, and so were every .25-20 and .25-35
    Winchester: the bare ".25" took the start of the name. They're now read
    first. Production's six listings were corrected, and .25-20 Winchester
    and .25-35 Winchester added to the armory.
  * **A bare "Model 41" spelling** on the S&W Model 41 caught Colt's Third
    Model .41 deringers and a 1941 Johnson rifle. It's replaced with "S&W
    Model 41", "S&W 41", "Smith & Wesson 41" and "Performance Center Model
    41".
* **What is still left, and why:**
  * Most of the remaining 105 listings with no version are configurations
    the maker no longer sells: a PPK in .22, a stainless New Model
    Blackhawk, a Single-Six in .22.
  * The 89 with an MSRP but no street price are waiting on gun.deals'
    once-a-day lookup.

### A saved search from scratch — **Shipped** 2026-10-15

Asked for: an alert "if a certain firearm shows up anywhere", entered "from
scratch for one that doesn't exist anywhere in the database", with "a .32 ACP
version of the Bersa Thunder pistol" as the example. The user's own word for
it was a manually created saved search, and that is what it is: the
instant-alert want list already sent an email and a push the moment a
listing matches.

* **New search from scratch** on the Saved searches page: keywords (every
  word must be in the listing), a manufacturer and a caliber offered from the
  armory as you type (free text still allowed), a price range, and the
  instant alert on by default, with the digest email optional. It saves the
  same query the inventory would.
* No price ceiling is needed for the alert: any listing that newly matches
  is news, once.
* The armory lookup box moved out of the collection form into
  `components/ArmoryInput.jsx`, shared by both.

### Rock Island Armory's site read, and Tisas put right — **Shipped** 2026-10-15

Asked: "do we look up armscor/rock island armory guns on the armscor website
like we do other manufacturers? if not, we need to add that. tisas as well."
Neither was. Rock Island Armory had no website recorded and no model marked
still made, so neither lookup reached it. Tisas had no manufacturer row.

* **A fifth reader, armscor.com** (`makersites.ArmscorReader`). The site is
  HubSpot, with one page per product listed in its sitemap (256 that day).
  Each page has a specification table: the SKU, which is the model number
  listings use ("Rock Island Armory 52000 Pro Ultra Match"), the series,
  caliber, barrel, finish and US MSRP.
  * Discontinued products are passed over, since the reader is what says a
    model is still made.
  * Armscor's names don't name the model ("PRO Ultra Match 6" 45ACP 8rd" is
    a 1911), so a product's line comes from its series. Every 1911 series
    (GI, ROCK, TAC, PRO, TCM, XT, Baby Rock) is the Rock Island 1911.
    Anything else is the model its name starts with: STK100, STK150 and
    STK200, MAPP, RIA 5.0, M206, VR60, VR80, TM22, M1600 and so on.
  * Products named by no model ("All Generations 12GA Pump Action",
    "Single Shot 12GA") aren't read. Nor is the Derya series: another
    maker's guns that Armscor distributes.
  * A pistol's frame is in its name: FS is Full size, MS (the Commander
    length) Compact, CS (the Officer's) Subcompact, Baby Rock Micro.
  * A product's kind comes from the table (a gauge means a shotgun, the
    Revolvers and Rifles series say so), so the models it proposes state
    one.
  * Measured over the whole catalog: 149 current products read, 139 with an
    MSRP, in 23 lines. The run reads the sitemap and each product page once.
* **In production's armory:**
  * Rock Island Armory now has its website (armscor.com) and its country
    (the Philippines), and comes ahead of Rock Island Arsenal in matching
    order. The Arsenal's "Rock Island" had been crediting every Rock Island
    Armory listing to the Arsenal.
  * The Rock Island 1911 is flagged still made, comes ahead of the generic
    M1911A1 (which answers to "M1911" and "1911A1" and had been catching
    them), and answers to the shops' spellings ("Rock Island Armory M1911",
    "Armscor 1911A1", "Rock Ultra", "Tac Ultra", "Pro Ultra"). The STK100
    and VRBP-100 have their maker, kind and country.
  * New manufacturers: **Tisas** (Turkey, its factory site tisasarms.com)
    and **Military Armament Corp**, SDS Arms' brand, whose MAC 9 DS is
    made by Tisas and had been credited to Châtellerault through the French
    arsenal's "MAC".
  * The Tisas 1911 now says Turkey, not the United States, and answers to
    Tisas's line names (Tank Commander, Night Stalker, Carry 9 DS, Carry
    Stingray). PX-9 was merged into PX9. The SS45R and MAC 9 have their
    makers.
  * Every Tisas, SDS and Rock Island Armory listing was re-matched, and the
    seed was exported from production.
* **The Philippines is a country** the classifier reads ("Philippine",
  "Filipino"), added to its list and, by migration 0078, to the countries
  table, so the armory can name it without splitting a filter in two.

### Tisas's own site read — **Shipped** 2026-10-16

Tisas's new US importer, Tisas Arms Corp, is at tisasarmsusa.com, as the user
supplied. Earlier tries had found only a parked domain, a firewall that
refused us, and the factory's Turkish site (SDS Arms stopped importing Tisas
in February 2026).

* **A sixth reader** (`makersites.TisasReader`). The site is BigCommerce, and
  its "All Pistols" page lists the whole lineup in one request: 74 tiles,
  each with its family, name, caliber, finish and MSRP. Each product's own
  page gives Tisas's SKU, the UPC and the barrel. A product already recorded
  is refreshed from its tile, so a run after the first is one request.
* The "Legacy Models" family is the retired one and is passed over.
* **Families to models:**
  * PX-9 goes to the armory's PX9.
  * 1911 Carry, Classics, Duty and Double Stack go to the Tisas 1911.
  * PX-5.7 goes to the Tisas PX-5.7.
  * Regent BR9 goes to the Tisas Regent BR9. Bud's had misspelled it "B9R";
    the model was renamed in production.
  * Fatih is proposed as a new model.
* Versions Bud's had recorded for Tisas are recognized by their UPC, not
  recorded again.
* Tisas's website in the armory is now tisasarmsusa.com, which the
  manufacturer-page finder uses too.

### When a gun was made: its serial and the year — **Shipped** 2026-10-15

Asked for: capture each listing's serial number, store it and show it, and
the year of manufacture too, "parsed from the description or, if that cannot
be done, ... from the serial number lookup" (`services/serials.py`, migration
0077).

* **The serial** is read only where the listing labels it, because a
  description is full of other numbers (SKUs, stock and drawing numbers).
  * Labels read: "Serial no. 165791", "Serial # 5121908", "Serial Number:
    253765", Kittery's "Serial#: AB167255", "SN: 43575", "S/N 780xx".
  * A partly hidden serial is kept as the range it could be: "10550xx" is
    1,055,000 to 1,055,099, and "in the 3,733,xxx range" works the same way.
  * The letter prefix is part of the serial: a "BC" block is not an "AG"
    block.
* **The year, from the description first.** Only phrases about making are
  read: "Manufactured in 1945", "Date Manufactured: 1942", "circa mid-late
  1942", "placing production in approximately 1945", "1917 production",
  "circa 1840s" (read as 1840 to 1849).
  * Never a bare year, which is as often a model ("Model 1903") or an import
    ("1971 IMPORT").
  * Never the start of a production run ("began M1903 production in
    September 1941").
* **Then the serial, placed by evidence.** The published serial tables
  could not be fetched while this was built, and a table typed from memory
  could be wrong. So a serial is placed among the listings of the same
  model and maker that state both a serial and a year: the nearest stated
  serial below it and the nearest above, when they agree within two years.
  The result is shown as "about 1943–1944", naming the two listings, and
  never extrapolated past either end.
  * A model only qualifies when at least five of its listings give both a
    serial and a year, and those years rise with the serials. That leaves
    out, on its own evidence, the guns whose numbers restart each year or
    block: the P38, Luger, K98k and Nambu.
  * A stated year that both of its neighbors contradict (a 1952 National
    Match rebuild among 1943 Springfields) is left out of the evidence.
* **Measured on production's 9,276 gun listings that mention a serial or a
  date:**
  * 2,472 serials and 3,022 stated years.
  * Of the listings with a serial but no stated year, 44 can be placed
    today: 19 M1 Garands, 12 M1 Carbines, M1903s and others. The number
    grows as more listings state their year.
  * Leave-one-out test: placing each stating listing from the others gave
    46 right and 8 wrong. Of the 8, three were the dealer's stated year
    being wrong (a sale or rebuild year), two were Garands at the 1942/1943
    boundary, and two were Model 1868 Trapdoors filed under the Model 1873.
* **On the listing page**, "Made" shows the stated year with its quote, or
  "about" the placed years with the two listings it fell between. "Serial"
  shows the serial as given. Where neither applies, "Made" shows the C&R
  reader's year as before (`curio.py`), so there is still only one line.
* Read on every scan. Site settings' re-read is now "Re-read barrels,
  frames and years". The CSV export gains `serial` and `year_made`.
* Fixed along the way: migration 0075's frame-size backfill loaded whole
  listing rows, so any later column broke it on a fresh database. It now
  loads only the columns it uses, and so does the new backfill.

### Serial tables, and what else to do with the year — **Shipped** 2026-10-19

Asked for on 2026-10-19 ("let's do this stuff"), from the list written down
on 2026-10-15.

* **Published serial tables** (`models.SerialRange`, migration 0081). A
  range is a model's serials from one maker -- or any maker, for a model one
  maker numbered -- from one number to another, made in these years, with an
  optional letter prefix, and the source it was read from, which is
  required. They are shipped in the armory file under each model as
  `serials:`, beside its variants, so "Load shipped armory", "Apply shipped
  armory" and the export carry them. A serial wholly inside a range is dated
  by it ("table": "in Springfield's 50,000 to 99,999, made 1941, as
  thecmp.org publishes"), ahead of the estimate from other listings.

  **Shipped with 732 ranges over 13 models**, each read from a page fetched
  on 2026-10-19 and spot-checked against it. The National Park Service's
  Springfield Armory site gives the M1 Garand (Springfield 1932-1957,
  Winchester 1941-1945) and the M1903 (Springfield, Rock Island Arsenal,
  Smith-Corona). ProofHouse gives the government 1911s (Colt, Springfield,
  Remington-UMC, Singer, Ithaca, Remington Rand, Union Switch & Signal), the
  commercial Colt Government Model, the Python, the Single Action Army, and
  the Winchester 1873, 1892, 1894, Model 12 and pre-64 Model 70. Where the
  sources disagree or have typos, each table's first range says which number
  was kept. The 1911 tables are under both "M1911A1" and "MODEL OF 1911". The
  1894 table is under both "Winchester Model 1894" and "Winchester Model 94".

  **About the sources** (the user's decision, 2026-10-19, after being shown
  the notices): the Garand figures are Scott Duff's, as NPS credits them, and
  Duff's own page asks that they not be copied without permission;
  sightm1911.com carries a similar notice.

  **Letters after the number** count, as letters before it do: a Python's
  "…E" and a post-war Single Action Army's "…SA" are blocks of their own
  (`SerialRange.suffix`, `serials.suffix_of`).

  **Left out:**
  * International Harvester and Harrington & Richardson Garands, and Rock
    Island's "X" block: NPS gives only their serial blocks, with no years.
  * North American Arms' 1918 1911s: the armory has no manufacturer row for
    them.
  * The Colt Series 70's "70G" and "G70" blocks: the serial reader cannot read
    a serial with digits in its letters.
  * Remington's 1903s: the two sources contradict each other.
  * The M1 Carbine: no reachable source had the contractor blocks (one
    refused the fetch).
  * Marlin, Glock, the K98k and the P38: no reachable source.
* **Editing them in the Armory**: a Serial tables tab lists every range,
  with add, edit and delete. Every change re-dates the model's listings at
  once (`api/serials.py`).
* **A Year made filter** on the Inventory rail, typed as a collector says it:
  "1943", "1940-1945", "1950+", "-1898", "pre-1899" (1898 or earlier: antique
  means made before 1899), "after 1945". It filters on the year the listing's
  page shows -- the year made, or else the C&R reader's -- and a span
  ("1943-1944", "circa 1920s") matches any range it touches. Saved searches
  keep it (`made_min`, `made_max`).
* **The C&R verdict uses the year made** (`curio.judged_year`). Where the shop
  says nothing either way, the year is the one the listing says the gun was
  made, or a published table gives it; then the C&R reader's own year; then
  the year its serial places among listings. A span counts by its later year.
  Measured on production first: only 24 listings with no verdict would get
  one, all eligible. But on 21 listings the two readers disagreed about the
  verdict, and the made-year reader was right on most of them. An Eddystone
  "Manufactured in December 1917" had been dated 2026 from the shop's stock
  number "L2026-07471". DWM Lugers of the 1920s were dated 2025 the same way.
  A CMP Garand that its serial places in 1945 was dated 2020. And 1980s
  reproductions of Civil War arms were dated 1863 and 1847, which made them
  eligible. The item page says which year it went by.
* **Misreadings fixed** on the way, found in that comparison. "P2020 Made in
  USA" and "Model 1907 Made in USA" are a model's name and where it was made,
  not a year. "ONLY 2000 MADE" is a count. "Sold in a DCM Lottery circa
  1995" is a sale, as are rebuilt, refurbished and imported years.
* **Loaded in production the same day, and corrected by what it dated.**
  The first pass dated 43 listings from the tables, and among them were an
  "UBERTI SAA PRE OWNED", whose maker had been read as Colt from its ".45
  Colt" caliber and which came out as an 1897 Colt; a 47% scale non-firing
  miniature Single Action Army, dated 1874; and an 1892 Krag-Jorgensen matched
  to the Winchester Model 1892. So a serial now dates a listing, by a table or
  among other listings, only when the listing names its maker in its own words
  (any of the maker's spellings, with a space and a hyphen alike, so "SMITH
  CORONA" names Smith-Corona) and does not read as a reproduction: replica,
  reproduction, non-firing, miniature, or a maker of copies (Uberti, Pietta,
  Cimarron, Miroku, Chiappa, Rossi and others; `serials.datable`). Two
  Winchester 94s whose listings say "Built 1911" and "Built 1917" were dated
  two years later by the table. The table matches ProofHouse, so the dealers'
  years come from elsewhere, and the listing's own words now win: "Built
  1911", "Manufactured 1944" and "Mfg. 1905" are read as stated years, which
  added 115 across the catalog. After both, production has 34 listings dated
  by a table, and 8 placed among other listings (from 27; the rest did not
  name their maker).
* **Migration 0077 fills in years without the tables**, which 0081 makes
  after it. A development database at 0075 failed there on its first upgrade
  (`relation "serial_ranges" does not exist`); production was already past
  0077.
* **Ruger's online serial lookup**: **not to be automated.** Ruger's Terms of
  Use (ruger.com/footer/Terms.html) forbid using "any robot, spider, site
  search/retrieval application, or other manual or automatic device or process
  to retrieve, index, 'data mine,' scrape" the site without Ruger's prior
  written permission. The lookup itself says it is "provided as reference
  only, and accuracy is not guaranteed."

* **The K98k and the P38, by the year beside the maker's code** (2026-10-19,
  `serials.read_code_year`). Their serials restart, so no table dates them,
  but the year is stamped beside the maker's code. Wikipedia's "Karabiner
  98k": receivers were "stamped with a factory code indicating date and
  location of manufacture", with "'K' for 1934 or 'G' for 1935" after an
  "S/" code, and after 1935 "the two- or four-digit year of manufacture".
  Its "Walther P38": "ac (Walther); byf (Mauser), and cyq (Spreewerk),
  followed by the date (e.g.: ac44: Walther 1944 production)". The codes are
  the armory's own maker marks, read only on these models and only within
  each model's years (K98k 1934-1945, P38 1939-1946, which includes Mauser's
  French-supervised svw45 and svw46): "byf 43", "ac41", "dot/1944", "bcd/ar42",
  "S/42 G". A description giving two code years is comparing guns and is not
  read, and a listing that says "no date" or "undated" is never given one.
  Spot-checked on production first: of the twelve years read from
  descriptions, the one wrong was an "AC No Date" P38 that the description
  compared with "AC40" guns, which the no-date rule now leaves alone. Applied
  that day: 124 listings dated, taking dated K98ks from 55 to 94 of 298 and
  P38s from 63 to 148 of 215.

Still not done: the M1 Carbine's contractor blocks, and Remington's 1903s,
which need a source that can be reached and trusted. **Glock's years** too:
no reachable page says how a Glock serial's letters map to years (Wikipedia
notes only that early imports were "AF000" in January 1986), and a mapping
typed from memory is the thing this whole section refuses. Nor are Walther's
"480" code and the undated "ac" P38s read: no source in hand gives their year.

### The last proposals reviewed — **Done** 2026-10-15

All six waiting models and 201 waiting variants were approved after these fixes:

* **Model 63:** kept as is. It is Smith & Wesson's current .22 LR J-frame,
  not a cut-off 637.
* **Renamed:**
  * "Model 396 Night" became the Model 396 (Night Guard is a series name).
  * "Model 43 C" became the Model 43C.
  * The "X95" proposal became the IWI Tavor X95: Israel Weapon Industries,
    a rifle, still made.
* **M&P15-22:** a model of its own (.22 LR). Its twelve products had been
  filed under the M&P15. It sits ahead of the M&P15 in matching order,
  because the M&P15's "M&P 15" spelling also matches "M&P 15-22".
* **Moved:** the Model 1854 in .360 Buckhammer, from the Model 360 revolver
  to the Model 1854.
* **Calibers:**
  * The M&P FPC 5.7 is 5.7x28mm, not 9mm.
  * The Ruger American Rifles in 6mm ARC, 6mm Creedmoor, 7mm-08 and 7mm PRC
    lost their vague "6mm" and "7mm".
  * Calibers were filled in where the product or model settles them.
* The caliber dialog's Reloading boxes now line up on each row. Each row's
  hint sits under the row, and the labels fit on one line.

### What it costs to reload one round — **Shipped** 2026-10-14

Asked for: the bullet, a new case, the powder and the primer, priced together,
which would "get us the total cost to reload one round". The prices change and are read
from Graf & Sons on the caliber data's schedule. The primer is a fact of the
cartridge, read once from its Wikipedia article. The load (which powder and
how much) is a fact too, typed by hand.

* **Why the load is typed by hand.** loaddata.com was the first choice, using
  the user's subscription. Its disclaimer allows its documents "for
  informational and non-commercial or personal use only" and says they "will
  not be copied or posted on any network computer". A site with other readers
  is that, so it is not read, and no credentials for it belong in the
  configuration. The caliber's dialog in the Armory has a Reloading section
  instead: a Powder dropdown of every powder Graf & Sons sells, priced per
  pound, a charge in grains, and optionally the bullet weight the load is
  for. A charge costs the price per pound ÷ 7,000 × grains.
* **New brass** (`services/reloading.py`, Graf's `rifle-brass` and
  `handgun-brass`, 1,168 products): the cheapest new, unprimed case of each
  caliber.
  * Left out: primed and pulled-down cases (a primed case would count its
    primer twice), fired, reconditioned and Lightning's cases, blanks,
    dummies, and "Basic" parent cases meant to be formed into another
    cartridge.
  * Matched by number and words, not by the armory's loose title reading,
    which took "25 Creedmoor" for .25 ACP, "303 Savage" for .303 British and
    "222 Remington Magnum" for .222 Remington.
  * A bare designation still matches its one caliber both ways: Graf's
    "6.5x55mm", or the armory's "30-03" when Graf sells only one 30-03.
  * Seven spellings were added in production for Graf's names: .44
    Remington Magnum, .44 S&W Russian, .41 Long Colt, .338 Lapua Magnum,
    .56-50 Spencer, 8x57mm Mauser, 8x58mmR Danish Krag.
  * Coverage: 95 of the 282 calibers for sale have new brass. Most of the
    rest are gauges, rimfire, bare bores (".45") and cartridges Graf does
    not sell.
* **Primers** (138 products): the cheapest per primer of each kind: small
  or large pistol or rifle, each standard or magnum; 209 shotshell; .50
  BMG. Counts are read from "Box of 1000", "Case of 5000" and "5000/CS".
  Muzzleloader 209s are left out.
* **The primer a cartridge takes** comes from the infobox's `primer=`.
  * The first size named wins: "Large pistol LP (some makers are now using
    small pistol SP)" is a large pistol.
  * A Boxer size beats Berdan: "Berdan or boxer large rifle" is a large
    rifle, since new brass takes Boxer primers.
  * "Magnum" is kept as part of the kind.
  * A primer set by hand is never read over. Clearing it hands it back to
    the article.
  * Migration 0076 marks every article to be read again, since all of them
    were read before the primer was asked for.
* **Powders** (smokeless and black, 396 products): named as Graf writes them
  ("Hodgdon CFE 223", "Winchester StaBall HD"). A title written all in
  capitals is re-cased, keeping its acronyms ("IMR 4064", "Hodgdon HS6").
  Each powder keeps its cheapest price per pound across 8 oz to 8 lb
  containers. A powder that goes out of stock stays in the dropdown, marked
  so, and its charge is not priced.
* **The Ammunition information panel** adds New brass, Primer (with whether
  it came from the article or was set by hand), Powder, and Reloaded round:
  the sum and its four parts. It shows "not known until all four parts are"
  until they are. The bullet is the load's weight where that is priced,
  otherwise the caliber's average.
* Site settings' "Update reloading bullets" is now "Update reloading
  prices". The export file carries a caliber's typed load and a primer set
  by hand under `reloading`. Prices never travel in the file.
* Also, so the shipped file keeps passing its checks: proposals from the maker-site reader
  now state a kind (from their product names, where they agree) and the
  maker's country, as every modern row must. The nineteen Smith & Wesson
  proposals waiting in production were given theirs by hand.

### Every gun's barrel: its length, and whether it is threaded — **Shipped** 2026-10-13

Asked for: "barrel length in inches" and "is the barrel threaded?", "derived
dynamically from the description and any other metadata", searchable "in a
range or with a specific number that can be a decimal", and then used "to
tighten up the MSRP display of variants".

* **Read for every firearm** (`services/barrels.py`), from the title and the
  description, with the vendor's words kept beside each answer
  (`Item.barrel_quotes`) as the collector traits keep theirs. Until then the
  length came only from the titles of models in production: 315 of
  production's 16,535 firearms. Tested against all 16,535 that day: **5,085
  lengths (30.8%)**, and 309 of the 315 old readings agree -- the other six
  were the old rule's errors (a Brigade's '8" U-Rail' read as its barrel, a
  Vaquero's "4 & 5/8 INCH" not read at all). 152 threaded, 13 stated not.
* **A length is read only where it is tied to the barrel** -- beside the word
  ('24" round barrel', '33" round rifled .577 caliber barrel'), or under a
  label ("Barrel Length: 600 mm (24 in)", "Barrel Lenght: 19"", "Barrel: 37")
  -- or bare in a handgun's or modern gun's title, the shops' convention.
  Each exclusion is a listing it misread on the way: an overall length stated
  first, "shortened by 3/4"", "4 ¾" from the muzzle", a trigger pull, a ramrod,
  a barrel band, '1" LIGHT SCRATCH ON THE BARREL', a quoted stamp '“2” ON TOP
  OF BARREL', a spec table's "Magazine Count : 2.00". A barrel "shortened to"
  a length is that length.
* **Threaded means the muzzle**: "threaded barrel", "the muzzle is threaded
  5/8x24", '4.5" THREADED', a pitch (1/2x28, 14x1 LH, ½ x 28), a thread
  protector. Not an M1's "barrel threads" (where it screws into the
  receiver), choke tubes, a ramrod's threaded end, or a spare barrel; "W/O
  Threaded Barrel", "non-threaded" and "Threaded Barrel: No" are a no.
* **Searched from the Inventory rail**: a Barrel section taking "4.5", "4-5",
  "16+" or "-5", and Any / Threaded / Not threaded. One length matches within
  0.05", so 4.5 finds a Glock 17's 4.49 and not a P226's 4.4. `barrel_min`,
  `barrel_max` and `threaded` on the list, the export (two new columns) and
  saved searches.
* **The listing page** shows Barrel and Threaded with their quotes.
* **Migration 0074** adds the columns and reads everything stored;
  `cli.py barrels-backfill` re-reads after a rule changes, and so does Site
  settings' **Listing data → "Re-read barrel lengths and threading"** (asked
  for on 2026-10-14), a third job beside the two manufacturer reads that also
  matches modern models' listings to their versions again. A scan and
  `reclassify` read each gun's barrel in `variants.settle`.

### The versions' MSRP and street price, in a table — **Changed** 2026-10-13

Asked for: "a table for the price data to show MSRP and 'Street Price' for the
versions", the figures in the "Could be any of…" heading labeled, and a price
above the highest street price "in RED" with "(exceeds maximum street price for
new by $xxx)".

* The heading reads "Could be any of 12 versions · MSRP $699–$1,899 · Street
  price $499.99–$749.99" (or "This version"), and says when the listing's
  barrel narrowed the list: "(with its 4" barrel)". Each version is a row:
  its MSRP, and its street price -- the lowest in-stock price new on gun.deals,
  with the number of stores and a link, "None in stock", or a dash where it
  has not been asked.
* The barrel now read from descriptions narrows more listings to fewer
  versions: `variants.candidates` already filtered on `barrel_inches`.
* A listing priced above every version's street price shows its price in red
  and "(exceeds maximum street price for new by $…)" beside it.

### A part number's search that lands on the product — **Fixed** 2026-10-13

None of the Walther PDP's 12 variants found a gun.deals price: Walther gives
no UPCs, so each was asked by part number, and gun.deals answers a part it
knows exactly with that product's own page rather than a list of results.
`newprices._product_upc` reads that page's title ("2842475 - Walther PDP Full
Size 9mm 723364216954 | gun.deals") -- the one thing every such page has; the
`mpn` markup is missing from some, and a store's row may carry a mistyped UPC
-- and prices from the same page. Run by hand in production: 8 of the 12
priced ($499.99 to $749.99), 4 with none in stock.

### What the armory knows ran into the C&R column — **Fixed** 2026-10-13

A button never wraps, and on a listing whose facts column is narrower than
the words (a Walther PDP at 1440 pixels wide) it ran on into the column
beside it. `.detail__armory-open` wraps inside its own column.

### Models whose one caliber contradicted their listings — **Done** 2026-10-13

About 260 listings carried a derived caliber their model did not name. In
production: calibers added to 27 models, set on four that had the wrong one
(PM 9, French 1935S, P16, Swiss 1889), bare aliases ("Bulldog", "Model 1891")
replaced with their full names, 7.62x53mmR merged into 7.62x54mmR and 8x22mm
into 8mm Nambu, and 23 listings' derived calibers corrected (two .38 S&W
British revolvers put back after a wrong "fix" to .38 Special). Reclassify
then moved 44 listings; 137 remain, nearly all under generic designations
("U.S. Model 1886", "Model 1897") that cover more than one gun and need a
decision per model rather than a blind fix.

### A model correction picks the model, and reclassify keeps it — **Fixed** 2026-10-13

An original Springfield Armory 1911 (listing 3206) was matched to the modern
Springfield Inc. pistol. Correcting its model wrote the name but left
`firearm_model_id` alone, and `cli.py reclassify` never applied corrections,
so a reclassify undid them. `overrides.apply_to` now links the model named
(exact name, else `armory.match`), and reclassify applies each listing's
corrections after deriving.

### Every model still made has its manufacturer's page — **Done** 2026-10-13

39 more pages found by hand where the sitemap matcher could not (SIG Sauer,
HK, CZ, Ruger, Browning, Mossberg, BUL, Bushmaster, SCCY, Springfield, Stag,
Brigade, Smith & Wesson, Kahr), and CZ's website moved to czfirearms.com.
183 modern models now have one; the Remington 870 and 700 are left until
their pages can be confirmed. The seed file is production's export of the
same day.

### 10mm and 5.7 under Handguns on Hot deals — **Fixed** 2026-10-13

They are filed under Concealed carry, being carried at any size, and so never
showed on the Handguns tab. A deal keeps its one stored bucket, but
`hotdeals.buckets_of` also counts it under Handguns when its caliber is one of
`carry.ANY_SIZE_CALIBERS`: the tab, its count and the alerts all agree, and
the Market's handgun kind includes them too.

### Ammo.com's unmatched pages — **No change** 2026-10-13

Every unmatched page is a cartridge with no armory row and no listing; 9x18
Ultra and 9x23 Winchester are rightly not matched to 9x18 Makarov or 9x23
Largo.

### Each model's own page on its maker's site — **Shipped** 2026-10-12

Asked for: "i wasn't just looking for a button to run a google search, i had
hoped you could scan, find the appropriate manufacturer's product page, store
that link in the armory and then surface it ... inside of the 'what the armory
knows' popup dialog". Slice 1 had linked a model with no recorded page to a
Google search of its maker's site; nothing had ever filled `maker_url` (the
variant readers of slice 3 had never been run in production either).

* `services/makerpages.py` and `cli.py armory maker-pages [--maker NAME]`:
  for every model in modern production with no page, the maker's **sitemap**
  is read once -- robots.txt's `Sitemap:` lines, or `/sitemap.xml`, following
  an index into the sitemaps it names -- and the model is matched to the page
  whose address is its name: Glock's `/pistols/g19-v`, Kimber's
  `/pistols/micro-9`, Taurus's `/revolvers/taurus-judge/`, Beretta's
  `/by-gun-family/px4-storm-family`. Ruger and Walther publish no sitemap that
  can be read, so the variant readers' product-line pages stand in. Sig Sauer,
  HK and Mossberg answer with bot controls and are not read.
* Measured on production's 218 such models that day: a page for 150, 77 of
  them confident. Fixed along the way, each now a test: a run-together name
  found inside a longer number ("Model 10" took S&W's "model-103-1-handcuffs",
  "Model 64" the Model 640), reviews, announcements and safety notices
  (Kahr's "pistol-review", Taurus's "gx4safetynotice"), tag, category, parts
  and accessory sections, Beretta's sitemaps for other countries (its
  address in the armory is `/en-us`), and Glock's agency pages ahead of the
  public ones.
* **Proposed, never written**: each find is a `ReferenceProposal` with
  `field="maker_page"` (migration 0071), decided on the Armory's new **Maker
  pages** tab exactly as an article is on the Wikipedia tab -- accepting writes
  `maker_url`, and a rejection is final for the model.
* On a listing, the page is a button inside **What the armory knows**,
  beside the Wikipedia reference. The search of the maker's site is gone, and
  a model with a page shows it whether or not it is flagged as still made.

### Rejected means rejected, and the filters list everything — **Fixed** 2026-10-12

* **A Wikipedia suggestion rejected for a row is the last one for that row.**
  Rejection was per article, so each refresh proposed the search's next result:
  all 131 pending on 2026-10-12 were second guesses, nearly all wrong (".54" →
  7.62×54mmR, ".36" → "Cartridge (firearms)"). After a no, the row's article is
  set by hand on its edit form, if it has one. Calibers named by a bare size
  (".44", "6mm", ".30 Caliber"; `armory.is_vague_caliber`, shared with the
  Ammo.com matching) are never asked about. The 131 were rejected in
  production.
* **One article for several calibers** needs nothing new: the same address can
  be typed into each caliber's "Wikipedia article" field, and calibers that are
  the same cartridge are better merged, which keeps every spelling as an alias
  of the one row that carries the article.
* **Scans propose fewer non-models.** The 311 models pending in production were
  all already switched off -- which is how a row is kept from being proposed
  again; a deleted one comes back -- but they showed what the designation rule
  let through: "IN 357", "SIDE 12", "PUMP 16", "MAY 15", "SET 28", and nine
  dealer stock codes like "AMAV427". Those words, the months and the weekdays
  joined `_NOT_A_DESIGNATION`, and four letters run into three digits is read
  as a stock code.
* **Every value in the browse filters, not the top 40.** 10mm Auto had 32
  listings, 58th of 301 calibers, so the Caliber filter -- which sent the 40
  most common -- could not find it, by scrolling or by its search box; nor could
  most of the 272 makers or 1,201 models. The page already shows the top few
  and searches the rest; it now has the rest to search.

### The Wikipedia suggestions get a tab of their own — **Changed** 2026-10-12

Asked for: the suggestions "under a 'wikipedia' tab next to 'manufacturers',
'Models' and 'Calibers'", with Showing having no effect on it and Search
working. They were a panel above every tab. The tab says how many are waiting
("Wikipedia (12)") and lives in the URL like the others (`#wikipedia`). Showing
is disabled there -- a suggestion has no status -- and Search narrows the list
by the row's name, the article's title or the reason given; "Accept all
confident" then accepts only the confident ones the search shows. A
caliber's suggestion now says "Caliber" rather than "Model".

### Site settings, and the caliber data a part at a time — **Shipped** 2026-10-12

Asked for: "different buttons (including a 'do all' button) for 1) updating
wikipedia calibers; 2) updating reloading bullets; 3) updating ammo prices and
put them on a new settings page not on the armory page. i'd like to keep that
clean." Then: "see if there is anything that isn't email related that could be
moved to the settings page as well."

* **Site settings** (`/site-settings`, last under Administration) gathers what
  the site does on its own schedule. Two sections: **Caliber data**, which
  left the Armory's Calibers tab, and **Hot deals** -- "How deals are found",
  its schedule, thresholds and "Look again now", which left the foot of the
  Hot deals page; that page now says where they went. Nothing else qualified:
  the Email digest page is all email now (its time zone is only the times
  printed in the mail), Backups is a page of its own with its snapshot list,
  and everything else on the reader's pages is the reader's own choice.
* **Three parts, each its own button, and "Update all"**: the calibers'
  Wikipedia facts (every article read again; new and edited ones are still
  read hourly), reloading -- Graf & Sons' bullets and Lee's dies -- and ammo
  prices from Ammo.com and Milsurp Munitions. A part reads only the sites it
  needs. Migration 0070 adds `ammo_settings.requested_parts`, `last_parts`
  and `last_full_at`; **the schedule counts from the last full update**, so
  updating one part by hand does not put the others off for another week.
  `POST /api/ammunition/refresh` takes `{"parts": [...]}`, none meaning all.

### AmmoSeek blocked the scanner, and is replaced — **Changed** 2026-10-12

About an hour into the first refresh in production, every AmmoSeek request was
redirected to `/blocked/` with a 418: their bot control saying no, so it was
not worked around. The refresh was stopped by hand. The same run found three
bugs, fixed: infobox units (".22 LR 0.0088 in", a 2,315 gr .303 bullet),
shop pages matched loosely (9mm Luger to "9mm Browning Long"), and a
manufacture year read out of a serial number or a price ("$1750").

Asked for the same day: "let's take ammoseek out of things and instead look at
ammo.com for ammo and grafs.com for reloading bullets." Measured first:

* **Ammo.com** (factory ammunition). Its terms of use say nothing about
  reading the site; its robots.txt closes the cart, account, search and AJAX
  paths, none of them read here. Category pages (`/rifle`, `/handgun`,
  `/rimfire`, `/shotgun`) link a page per caliber (`/rifle/7.62x54r-ammo`),
  which lists the in-stock boxes 40 to a page, cheapest per round first, with
  the weight in the title, the rounds beside it and a sale price where there
  is one. A refresh reads the four category pages, then each caliber's pages
  until every weight has a price or three pages are done. A gauge's boxes
  name no grain weight ("1 oz", "00 Buck"), so its cheapest round of any load
  stands in.
* **Graf & Sons** (projectiles). A Shopify store; its terms of service say
  nothing about reading the site either, and its robots.txt closes sorting,
  search and checkout, not `/collections/bullets/products.json`, which holds
  the whole bullet catalog -- about 2,900 products, 12 requests of 250. Each
  title states diameter, weight and count, written a dozen ways (".311
  Diameter Bullets 174 grain ... Bag of 50", "6.5(.264) 153g ... 500/bx",
  "105gTCFP ... 500b"); 6 of the 2,860 were not read, all capsules and
  training rounds. **A title's count under ten is a case of boxes** --
  Winchester's .308 147 gr "Box of 4" at $165.99 is four boxes of 500 -- so
  the product handle's count (`...-500bx-4cs`) is taken there. The bullets
  within .0015" of the caliber's diameter are priced as the factory figure
  is, and linked to the cheapest of them.

**The first production run (2026-10-12) found four faults, fixed:** 52 of
Ammo.com's 122 caliber pages matched nothing, mostly because it writes inch
calibers without the point and abbreviates ("300 Win Magnum"), so both
spellings are now tried; vague armory calibers ("6mm", ".22 Caliber") took
specific pages (6mm ARC) and are now never matched; a caliber with two pages
takes the one its earliest spelling names (5.56x45mm NATO the "5.56x45" page,
not "223"); and Ammo.com's "8mm" is pinned to the 8mm Mauser, which had been
priced against the rimmed 8x57 JR. A gauge is priced by its cheapest round of
any load -- the weight offered most often on a shotshell page is a slug's, and
20 gauge came out at $4 -- and a rimfire cartridge gets no projectile cost,
.22 LR having been priced against .224" centerfire bullets. And one Lee die
set often loads two cartridges ("38 Special / 357 Magnum", "44 Special/Magnum",
"40 S&W / 10MM Auto"), of which only the first was credited, so .357 Magnum,
.44 Magnum, .38 Super, .40 S&W and .32 H&R Magnum showed no dies. Three aliases
were added to the armory for Ammo.com's names: ".300 Blackout", ".22-250" and
"25-06". 72 of the 122 pages now match; most of the rest are cartridges no
listing here is in, buckshot sizes and "Surplus".

Milsurp Munitions stays the fallback for factory ammunition, and a caliber
page Ammo.com fails to serve keeps the figure it gave before. Migration 0069
clears what AmmoSeek gave, drops `calibers.ammoseek_query`, and asks for a
refresh where one has run before, so production fills in from the new
sources on the scheduler's first pass after the upgrade.

### Remove from Filter: everything but what is ticked — **Shipped** 2026-10-11

Asked for to take "the pile of $75 Rough Riders" off a page. Every facet in
the rail has a "Remove from Filter" switch at its top: on, its checkboxes turn
red and the ticked values are removed from the results instead of chosen;
switching it off turns them back into choices. The pill reads "Not model:
Rough Rider" in red. On the server it is a `not_<facet>` parameter for each
of site, category, caliber, country, manufacturer, model, form, C&R, collector
details and condition (`search.EXCLUDABLE`), taken by the list, the export and
saved searches alike. A listing with no value for the facet is kept -- removing
.22 LR does not also remove every listing whose caliber nobody could read --
unless "Unknown" is itself removed. A removed value stays in its facet's list,
counted, so it can be put back.

### Carry cartridges: 10mm, 5.7x28mm and .22 LR — **Changed** 2026-10-11

10mm Auto and 5.7x28mm count as concealed carry at any size: of 33 10mm
handguns for sale that day the size rule had admitted none, and the Five-seveN
and Ruger-57 are full-size too. Pinfires, carbines, PS90s and AR-style
"pistols" are still out. .22 LR joined the carry cartridges under the size
rule like the rest: a snub .22 revolver, a Bobcat or a .22 PPK/S counts, a
Buck Mark target pistol does not.

### Listings with no caliber, read through — **Done** 2026-10-11

777 rifles and handguns for sale had no caliber. Many are antiques, parts and
accessories with none to find; the rest were two kinds of miss, both fixed in
production that day and carried here for the next release:

* **Spellings no rule knew.** The built-in table was written for dotted
  spellings, so "22LR", "38SPL", "22 S, L, & LR", "308 Win", "6.5 Creedmor",
  "45/70", "7,65mm" and "45ACP" went unread. 23 rules in
  `caliber_designations` (migration 0068, positions 600 on, after every rule
  already there), and 8 calibers the armory lacked: .460 and .500 S&W Magnum,
  .338 Winchester Magnum, .220 Swift, .458 SOCOM, .375 H&H Magnum, .327
  Federal Magnum and .44 Special.
* **Common guns with no model.** 38 models added to the shipped armory --
  the Buck Mark, the Ruger Mark series and 22/45, LCR, Single-Six, Wrangler,
  the S&W J-frames (642, 442, 637, 37, 49), 22A, Models 460 and 500, the
  Diamondback and King Cobra, Charter Arms' Bulldog and Undercover, the
  Beretta Bobcat and Tomcat, Taurus 85 and Judge -- each with its caliber, so
  "RUGER MK III PRE OWNED" is a .22 LR. The Ballester-Molina and the Enfield
  No. 2 learned the spellings dealers use; the C96, Mini-14 and SW22 were
  given the caliber nearly all of them are.

Reclassified in production afterwards: 182 of the 777 gained a caliber (333
listings changed across the catalog, sold ones included). A model that covers
two cartridges -- the S&W .32 and .38 Single Action share one -- is given both
rather than a guess.

### Cheapest first, everywhere — **Shipped** 2026-10-09

Asked for: every list of listings opens sorted by price, low to high. The
inventory (`search.DEFAULT_SORT`, and the API's default), Hot deals
(`hotdeals.DEFAULT_SORT`, which was the deepest discount) and the wishlist
(which was newest added) all do now, and "Price: low to high" heads each sort
menu. A saved search keeps the sort it was saved with; one saved without a
sort gets this one. Hot deals' page is capped at two hundred, and the order is
applied before the cap, so a bucket with more than that shows its two hundred
cheapest deals rather than its two hundred deepest. Lists of other things --
the Market's bands, the Shops table, the armory -- keep their own orders.

The demo seed's ten-photo gallery moved with it: it goes to the cheapest
listing now, the one a screenshot lands on, as it went to the newest before.

### Bore and gauge are one measure — **Fixed** 2026-10-09

The question was whether "N bore" and "N gauge" are the same. They are: both
are the number of lead balls of the barrel's diameter that make a pound, and
production's own titles say so ("16 Bore (approximately .65 Caliber)", "20
Bore (.61 Caliber)", ".753 Caliber (12-Bore)", "54 Bore (.442 Caliber)").
.410 is the exception, a diameter in inches, and was already its own row.

What was wrong was ours. 10, 12 and 20 Bore had been merged into their gauges
by hand and the rest had not, so 8 and 16 were each two calibers, and 4, 9,
13, 17, 18, 22 and 30 existed only as "Bore" -- a 16-bore fowler and a
16-gauge double did not share a filter entry. In production: 8 Bore and 16
Bore merged into their gauges, the other seven renamed to "N Gauge" with the
bore spelling kept as an alias, and every gauge row given its "N Bore" alias.
The classifier now answers "N Gauge" for "N bore" (`_worded_bore`). The word
is not a shotgun's alone -- a 22-bore holster pistol and an 8-bore double rifle
are measured the same way -- and nothing treats a gauge caliber as making a
listing a shotgun.

### A barrel length is not a caliber — **Fixed** 2026-10-09

Found while reading the bores: an 18th-century Danish flintlock pistol was
stored as a .25 ACP, because its description gave the barrel as "approx.
12.25"". The cartridge table's `\.25\b` matched the middle of the number, and so
did `.22`, `.32`, `.38`, `.380` and `.303` -- any measurement could name a
cartridge. Every table pattern whose alternative opens on a dot now refuses a
digit before it (`classify._not_mid_number`); the metric spellings start with
their digits and are untouched. Listings already stored this way are re-read
on the next scan or `reclassify`.

### The armory, from production's unmatched guns — **Shipped** 2026-10-09

The queue after the used-handgun shops arrived was 151 models, 5 calibers and
12 makers, nearly all modern pistols from We Buy Guns, Greentop and Kittery.
Approved 88 models and 9 makers (renamed out of capitals: Kahr, Shadow Systems,
Wilson Combat), merged 24 spelling variants into existing rows (GP-100, HK45,
XD45, SP-101, CPX2, P320C, VP9B ...), and switched off 39 that were serial
numbers, Pietta catalog numbers or a maker and a year. CPO, Sig's "Certified
Pre-Owned", is not a maker.

Then from the 4,593 active firearms with no model: six models that did not
exist (the Mosin-Nagant M1891, the Swedish m/38, the U.S. Model 1816 and 1842
pistols -- which the musket rows of those years rightly refused -- the Colt
Model 1908 Pocket Hammerless, and the Model 1855 pistol-carbine), spellings
dealers use that the rows lacked (P-64, P-210, P14, K-98, Beretta 1934, Swiss
1929, Colt Model 1860, Model 1917 Eddystone), and a single original chambering
on fourteen models that had none, so they can fill a listing that states
none -- including taking 9mm off the M1911A1, which had kept 37 CMP pistols
from ever getting .45 ACP. Firearms with no caliber went from 1,062 to 962 and
with no model from 4,593 to 4,493.

### The collection — **Shipped** 2026-09-30

Everything else here is about buying; this is about having bought. A reader's
own guns at `/collection` (`collection_items`, migration 0051): what it is,
maker, caliber, their own grade, when, where from, what they paid, notes. There
is deliberately **no serial-number field**, since it is the one column that turns
a list of possessions into a record of which guns are in which house.

Each row is matched to an armory model from its title, the way a scan matches a
listing, and valued against that model's listings: **what they left the shelf
at** where there is a sample of that, **what they ask now** where there is not,
and first against those in **the same stated condition** where there are
enough. The basis is always shown beside the number. A row matched to no model
says it cannot be valued, rather than borrowing a caliber's median, because a
7.62x54R could be a $300 Mosin or a $3,000 SVT. The totals compare paid against
worth over only the rows that have both.

**I bought this** on a listing adds it with the title, model, price, shop and
today filled in. **Download** is the spreadsheet an insurer asks for.

**Show comparables** opens the listings behind a row's value: the ones that
left the shelf (last asking price, when they went, marked sold or taken down)
and the ones for sale now, cheapest first, each linking to its page, with
whichever set the number marked. They are chosen by the value's own conditions
(`market.DEPARTED` and `collection.ON_SHELF`, the same model, and the same
condition when the value was narrowed to it), so the list is what the number
was drawn from rather than a second opinion.

### The navigation, in the order it is used — **Shipped** 2026-09-30

The rail had grown to fourteen entries in the order they were built: personal
settings below six admin pages, "Email digest" last after Backups. It is four
labeled groups now (**Catalog**, **Yours**, **Account**, **Administration**),
each ordered by how often it is opened: Inventory, What changed, Hot deals,
Market; Saved searches, Watchlist, Wishlist, Collection; Email digest, Security; Sites,
Armory, Classification, Users, Audit log, Backups.

The same pass over the in-page tabs: the inventory's Type list runs guns, then
nearly-guns, then everything else (the order Hot deals already used); its sort
list leads with newest and recently reduced; the Market groups by caliber,
maker, country, finest to coarsest as the inventory's filters do; and
Classification's tabs follow the order the classifier asks its questions, part
or gun first, which is now where the page opens.

### The antique shops' guns, named — **Shipped** 2026-10-07

The ten shops added on 2026-10-06 sell what the rest of the catalog mostly does
not: Colt Dragoons, S&W top-breaks, Sharps and Burnside carbines, Remington
derringers, rolling blocks. On their first scans only 43% of their guns named
a model (the rest of the catalog: 69%), and three in four had a caliber
(elsewhere: 98 in 100).

**The armory.** Measured against every gun title in production before
shipping. Every listing whose match changed was read, not just counted, and
each spelling that caught the wrong gun was taken back:

- **Existing rows that did not know how these dealers write them.** "Colt
  Model 1911", "Eddystone Model 1917", "No.4 MkI", a bare "Garand",
  "Broomhandle", "Colt 1873 Single Action Army", "1903 Colt Pocket
  Hammerless". The M1903's "1903 Springfield" had never matched at all: it
  was stored with a stray backslash in front.
- **49 new models.** Among them: the Colt 1861 Navy, Dragoon, New Service,
  Model 1917 and Third Model Derringer; the S&W No. 1, 1½, 2 Army, Model 3,
  Safety Hammerless, Double Action and Hand Ejector; the Remington 1858, double
  derringer and rolling block; the Winchester 12, 70, 1876, 1886 and 1897;
  Sharps, Burnside, Starr, Merrill, Maynard, Smith, Gallager, Ballard and
  Rogers & Spencer; the Pattern 1853, Snider, Martini-Henry, Krag and Chilean
  1895.
- **17 new makers**, and Simeon North and Grulla Armas under names that do not
  catch "North American Arms" or a "CASED" in front.

The spellings tried and withdrawn are pinned by a test as cases that must
*not* match. A bare "Rolling Block" names Danish and Swedish rifles as
Remingtons. "S&W Russian" and "S&W American" are cartridges. "Burnside" alone
takes the Spencers Burnside built. "Standard Modell" takes Erma's .22 trainer.
"Model 1884 Trapdoor" let the 1873's row take the 1884's listings.

The result: the new shops' guns name a model 52% of the time (from 44%), and
the whole catalog 72.7% (from 69.4%).

**Calibers.** The classifier now reads the Victorian rimfires (".41 RF",
"32 Rimfire", "38 LONG RF", each to the armory's existing row). It also reads
Winchester's old centerfire names ("38 WCF" is the .38-40) and a caliber
written word first, the way Merz Antiques write every listing ("IN CALIBER
44"). Of the 618 new-shop guns with no caliber, 96 now have one. A .22 rimfire
is left alone: on a Victorian revolver it is a .22 Short more often than not.

**Production's pending queue was worked through in the same pass.**
- **Models:** 18 merged into the rows they duplicate ("TT 33", "No4 Mk I",
  "LP-08"). 9 approved (the Polish wz.29 and wz.98a, the MR73, TOZ-8, FP-45).
  208 switched off: scan artifacts ("IN 12", "SIDE 16", "JAN 21", Merz's stock
  numbers) and bare numbers that name no one gun ("MODEL 336").
- **Calibers:** 4 merged and 24 approved.
- **Makers:** 2 approved and 4 switched off.

Every action is in the audit log, and the shipped file carries the result, so
applying it changes nothing that was decided there.

**One thing the bigger file broke, and only on SQLite.** Approving rows
re-reads the listings that mention any of their spellings, in one query with
an OR per spelling. "Select all, Promote to production" on the shipped armory
is several thousand of them, and SQLite refuses an expression tree deeper than
1,000, so the end-to-end test of that button failed with "The database could
not answer that request". PostgreSQL has no such limit, so production was
never affected. The lookup is now one shared helper,
`manufacturers.items_mentioning`, that asks a few hundred spellings at a time.
The model and maker paths had each carried their own copy of the loop.

### The armory pages its tables, and its tests stop waiting on them — **Shipped** 2026-10-07

Playwright flagged `armory.spec.js` as its slowest file at 7.1 minutes. The API
was not the cost: the browser was. Every table drew all 1,294 models at once,
about two seconds each time the page loaded, and "select everything listed"
spent 17 seconds re-rendering 1,294 checkboxes. Three changes:

- **The tables page at a hundred rows**, with Previous/Next and "1–100 of
  1,294" under each one. The page resets to the first whenever the tab, the
  Showing filter, the search or the sort changes. Selecting "everything listed"
  still means every row the filter admits, not only the ones on screen.
- **The tests load the shipped armory through the API.** Nearly every test
  starts from the shipped rows and is about something else, so
  `armory-helpers.js` posts to `/api/armory/seed` the way the page does and
  reloads. The button is pressed and tested once. Tests that looked for a row
  by scrolling now search for it, as a person would on a paged table, and the
  sort test reads the names off every page.
- **The file is split.** The queue, status and URL tests stay in
  `armory.spec.js`. Sorting, expanding, adding and the table layout move to
  `armory-tables.spec.js`.

The two files now run in 2.4 minutes together, down from 7.1 for the one.

### Bare designations the search change exposed, the pending queue, and the rail — **Shipped** 2026-10-06

Reading the model's names into search made a wrong model link visible: a
Turkish Mauser M1938 turned up under "mosin nagant" because "Mosin-Nagant
M1938" carried a bare "M1938". Every listing on a Mosin model was checked, and
four were wrong -- two Turkish M1938s, an S&W Highway Patrolman "Pre-Model 28"
("Model 28" on the M28) and a Portuguese "1904/M39" Vergueiro ("M39", because a
slash is a word boundary). "Mosin-Nagant M1938" is folded into the M38, which
is the same carbine, with qualified "M1938" spellings; the Finnish M27/M28/M39
keep the bare "M27/M28/M39" Finnish dealers write, and lose "Model 27/28/39",
which is also S&W; the Turkish M1938 and the Portuguese 1904/39 know how
dealers write them and are tried first. Every Finnish listing stays put.

The pending queue on production, cleared: Yokosuka (the Imperial Navy's
arsenal) approved with its country; "M1864", "M1895", "M1935" and "M48" --
bare designations that discovery had re-proposed after they were taken off as
aliases, each naming several guns -- switched off, which is what stops a scan
proposing them again; "PVS4" and "X300", a night-vision scope and a weapon
light, switched off; the SG-43 approved with its facts and "SG43" folded in;
"PPSH 41" folded into the existing PPSH-41. Each change audited, and the
shipped file carries all of it so applying it cannot put any of it back.

The rail's four sections fold, and a reader starts with only Catalog open --
held in the shell rather than in storage, so each sign-in starts there -- and
the section of the page on screen opens itself. The Sites page's "Mark
confirmed" is offered on a red mailing-list chip too, as "Mark joined": some
lists take the address and send nothing at all until a sale.

### "Mosin Nagant" finds every Mosin-Nagant — **Shipped** 2026-10-06

A search for "91/30" or "m44" found listings that "mosin nagant" did not: a
title like "Russian 91/30 rifle" never says Mosin. Search now also reads the
name and spellings of the armory model a listing was matched to, so every
M91/30 and M44 is a Mosin-Nagant to it -- 171 listings for "mosin nagant" on
production became 209, and "k98" 314 became 339. The armory's pending-row
counts read the same way, so they still agree with the page they open. The
three Mosins that matched no model at all were an Izhevsk M38 and two
Hungarian 48.Ms; the M38 now answers to "Russian/Soviet/Izhevsk/Tula M38"
(never a bare "M38", which is also the Carcano), and the 48.M -- FEG's M91/30 --
is a spelling of the M91/30, with FEG among its makers.

### What is unidentified, and naming more of it — **Shipped** 2026-10-05

Measured on production first: of 10,085 guns for sale, 3.3% had no caliber,
9.6% no maker and **33% no model**; type was mostly right, with roughly a
hundred real firearms filed under Other. Three quarters of the guns with no
model already had a maker, so the gap was models the armory did not know or
did not know how dealers write -- measured by loading the shipped file into a
scratch database and running the real matcher over every production title.

- **Models, 33.3% → 24.4% unmatched (about 890 more guns), in two passes.** The Hi Power had a row
  ("HP 35") and no spellings at all, and Beretta M1935's bare "M1935" caught
  FN's M1935 Hi Power -- now "Hi Power", "High Power" and friends, with
  Beretta's spellings qualified. Not "P35": that is the Radom VIS. Also the KKW
  trainers, Mauser HSc, Walther HP/OSP/GSP/PPS and Models 4, 5 and 9, Star's
  A/B/BM/F/Super, Webley's Mk IV/VI/Fosbery/R.I.C. (and Webley & Scott as a
  maker -- there was none), the Thompson 1927A-1 and M1, Colt's Python,
  Detective Special, Official Police, Army Special, Woodsman, Ace, Vest Pocket,
  New Line and Government Model, S&W's numbered revolvers written as dealers
  write them ("Smith & Wesson 64-3"), the Artillery and Navy Lugers, Krieghoff,
  Simson and "Banner" Lugers, "Manurhin PP", Bernardelli Model 60, FN's
  Trombone and Auto 22. Every listing that moved from one model to another was
  checked: all corrections (FN Hi Powers off the Beretta, Inglis No. 2s off the
  Enfield revolver, Navy Lugers off the Kongsberg) bar five Manurhin .22 PPs.
  The second pass: "DWM Luger", "Mauser Luger", "Mauser Banner Luger" and
  "Mauser S/42" on the P08, which is now tried *after* every more specific
  Luger row (the dated DWMs, "BYF 42", the /06s) so it only takes what none of
  them claims; the SIG SP2022/SP2009 (a Swiss police contract), the Sportmodell
  .22s and the Wehrmanngewehr, the Sauer 38H, Lahti L-35 and Husqvarna M/40,
  Baby Nambu, Hakim, Star BS, Rock Island's 1911s, the Mannlicher-Schönauer,
  and "K-31", "Enfield #4", "Enfield No.2", "1935S". Two bare spellings went:
  "NO 2" on the Enfield revolver (it was taking Inglis No. 2 Hi Powers) and
  "M48" -- with "Yugoslavian M48" folded into "Zastava M48", the same rifle,
  because a single-maker model's spellings also name its maker and a bare
  "M48" was making an H&R Topper shotgun a Zastava.
- **A model one factory made says so.** 576 approved models named no maker;
  where one firm made them all the model now does -- the Polish wz. AKs
  (Radom), ET-97 (Gafat), M72B1 and M48 (Zastava), M63 (Cugir), AK-63F (FEG),
  HK21/VP9, Type 26 (Koishikawa), Ballester Molina (HAFDASA, and Argentine, not
  Spanish) -- with their kind, country and caliber. Genuinely multi-factory guns
  (MG42, 1871/84, PPS-43) are left to the arsenal step.
- **Makers, and the countries that come with them.** About 30 firms the listings
  name and the table did not -- Webley & Scott, Stevens, Ballard, Whitney,
  Merwin & Hulbert, Lefaucheux, Hämmerli, Burnside, Bersa, Rossi, L.C. Smith,
  Parker, Forehand & Wadsworth, Hopkins & Allen, MAPF ("Unique", whose own row
  is off because "unique" is a word) and others -- each with its country, plus
  "Smith and Wesson", "Heckler & Koch" and "Hi-Standard" as spellings, and
  countries on ten makers that had none. 147 guns for sale with no maker now
  get one from the maker rules and 27 more from their model; 100 of the 328
  with no country get one from their maker, and about 25 more from the maker
  countries the sync fix restores. Model countries were looked at and left:
  only 34 listings, one per model, mostly discovery rows that know nothing
  else either. Country *words* -- "Belgiskt", "Dansk", "Nepalese",
  "Confederate", about 18 listings -- are one-line edits on the Countries page,
  and were left for that because a country's name in a description has
  misled the table before.
- **Arsenals:** Radom, FEG and Cugir on the M44; "Waffenfabrik Brunn" on CZ.
- **eBayonet titles.** The shop's migrated listings were titled by cutting the
  first paragraph at its first full stop -- "Mle.", "Ob.", "No.", "M1950?", 28
  for sale -- and the name is read from the description now.
- **Type.** "Bolt action", "belt fed" and a barrel described by a word no longer
  read as parts; curio-and-relic sections count as firearms sections. Twelve
  real firearms out of Other. Some belt-feds whose titles also list "Tripod",
  "Loader" or "Cans" are still there.
- **Police surplus said in the title**, for vendors without a trade-in section:
  17 more, all real trade-ins.
- **Applying it timed out, and worked.** On production the apply re-matched
  1,993 listings inside the request -- 35 seconds -- and the proxy answered 504
  at thirty while the work finished and committed behind it. The page now
  commits the armory and its audit trail, answers, and re-matches the listings
  on a thread of its own; a failure there is logged. `armory sync` on the
  command line still does both in one go.
- **And a sync bug:** the armory sync neither compared nor wrote a maker's
  country, so the 28 makers the last apply created arrived without one, and
  nothing reported it. Fixed, and the countries are back in the file.

### The M1917 is a .30-06 — **Fixed** 2026-10-04

The M1917 and the P14 are one rifle in two cartridges, and the classifier's
last resort read "Enfield" as .303 British -- so "CMP M1917 Enfield Service
Grade" was stored as a .303, four listings on production. Now the M1917
(Model of 1917, P17, American Enfield) is .30-06 and the P14 (Pattern 1914)
.303 British, settled ahead of the designation table like the Carcano because
each one's history names the other: the one mentioned first decides. Each
also needs Enfield or Eddystone, Remington or Winchester in the listing --
an M1917 is also a .45 revolver and a P14 a Para-Ordnance pistol -- and an
M1917 that says revolver is not read as the rifle.

Migration 0058 corrects what was stored: a .303 on a listing whose model
states only .30-06, or whose title reads as an M1917, and the reverse -- only
where the caliber was a guess and the title states none. A read-only dry run
against production changed exactly the four M1917s and nothing else. One of
them (a stripped M1917 stock) quotes the P14's ".303-inch" in its
description, so a forced `reclassify recompute=1` would read it as .303
again; a scan never would.

Measured and not done: letting a model's only caliber overrule any guessed
caliber it contradicts would have fixed 17 listings on production and broken
9, nearly all listings filed under the wrong model. And reading designations
from the title before the description would have changed 24 listings for no
net gain.

### Which arsenal made it — **Shipped** 2026-10-04

A model's makers are its arsenals, and a listing that names one now gets it:
after the model is matched, its title and description are searched for that
model's makers and their **marks** -- a new field on the maker, codes like `SA`,
`SG`, `byf`, `bcd` that mean a factory only on the models it is linked to.
Title before description, a firm over the pattern's own name, a mark over a
name, earliest, longest; a mention followed by a part word, and a description
listing several factories, are passed over. Only a rules- or armory-supplied
maker is replaced. Runs on scan and reclassify; `cli.py armory arsenals`
backfills.

The shipped armory gained 28 arsenals (Sestroryetsk, Gustloff, Kokura,
Nagoya, Long Branch, Fazakerley, Ishapore, Terni, Remington Rand, Singer and
others), marks on eleven existing makers, arsenal links on 27 models, Izhmash
merged into Izhevsk, and the design-only makers (Mosin-Nagant, Arisaka,
Carcano) unlinked from the 18 models they stood in for. A dry run against
production, read-only: of 1,688 listings on linked models, 162 change maker
(M91/30s to Izhevsk and Tula, Type 99s mostly to Nagoya, No. 4s to Savage) and
131 are left alone because a vendor or a person set their maker. Writing it
against real listings found the three exceptions above -- nine M1903s sent to
Rock Island by a description's disclaimer, scope-mount makers, and a
Yugoslav rework's list of possible factories. What remains is a description
naming only a part's maker when the title names none.

A second pass measured which makers production's listings name on models
they were not linked to, and found two kinds of gap. Missing arsenals:
Eddystone and Winchester on the Model of 1917, Tula and Izhevsk on the SVT-40
and SKS, Nagoya, Kokura and Koishikawa on the Type 14 Nambu, Krieghoff and
Simson on the P08, Walther and Berlin-Lübecker on the G43, Manurhin on the PP
and PPK, Springfield and Harpers Ferry on the Model 1816, Izhevsk and Zastava
on the AK-47 (65 Russian Type 3 kits name the Izhevsk arrow), the three French
arsenals on the Gras, Terni, Brescia and Torino on the 1870/87; and the marks
`ac` (Walther) and `cyq` (Spreewerk). And design names still linked as makers,
which is worse than none: the SVT-40's only maker was "Mosin-Nagant" and the
K31's "Schmidt-Rubin", so every listing of either was labeled with it --
replaced with the real factories, and `AKM`, `Luger`, `Vetterli`, `Fusil Gras`
and a `Mannlicher` on the Spanish 1893 (a Mauser) unlinked; a test now holds
the shipped file to it. Marks also match run into a two-digit year, "AC41",
"BYF45" -- 19 production titles wrote them that way -- but not a serial.

The M1 Carbine, measured on its own: of production's 139 listings the
arsenal step named a maker on 128. Of the rest, "I.B.M." was not a spelling
of IBM; Auto-Ordnance and Universal, which made commercial carbines, were not
linked (Iver Johnson and Plainfield, which did too, were added beside them);
and the bare alias `M1A1` filed a full-auto Thompson SMG and an M14 parts
listing as carbines -- it is now "M1A1 Carbine" and "M1A1 Paratrooper".
"Inland Mfg" had been an alias of Inland, the General Motors division that
made the carbines in the war, but it is Inland Manufacturing of Dayton, which
makes reproductions today -- now a maker of its own, so a 2015 ILM150 is not
priced beside a 1944 Inland. 134 of 139 now name their maker; the five left
are two Thompson-branded .45 carbines, which keep "Thompson", a parts kit
naming none, and the Thompson SMG and the M14 listing the alias change sends
elsewhere.

Not makers, and left for their own pass: the gap count also surfaced model
aliases too broad to be safe -- an FN Hi Power filed as a Beretta M1935, a
Swedish m/96 as a U.S. Model 1896, a Finnish Mosin as an Argentine 1891, an
Allin trapdoor as a Winchester 1866 -- and duplicate model rows (Model of 1917
and M1917 Enfield; P08 and PO8; three Swedish m/96s; two Argentine 1909s).

### The shipped armory: applied from the page, and every load audited — **Shipped** 2026-10-04

*Load shipped armory* only adds missing rows, awaiting approval, and leaves
every existing row alone -- so production's own cleaned-up export, copied into
the tree, would have changed nothing on production. *Apply shipped armory…*
runs the sync from the page: the plan first (rows to add, fields to change),
then the change on confirmation, never a deletion, and the listings its
spellings touch re-matched. And every load -- that, the existing button, and
`armory seed` / `armory sync` on the command line -- now records one created,
edited or deleted audit event per row, with what an edited row held, so each
change is in the log and can be undone from it; before, a load wrote one line
and a sync none.

Writing the tests found a sync bug: on a database where a maker was new, the
model naming it was written without it (the session does not autoflush, and
the maker lookup ran before the new maker was flushed), and every later sync
reported the same difference without settling it.

The armory file itself, from production's 2026-10-04 export, was cleaned up
before shipping: `.52`, `.56`, `.60`, `.65`, `.70` and `.72` existed both bare
and as "`.NN Caliber`", both approved, splitting each size's listings between
two calibers -- the bare ones are merged into "`.NN Caliber`", the convention
the recent cleanup chose; `10 Bore` into `10 Gauge`, as `12 Bore` and `20
Bore` already were; three merged spellings that matched nothing (`.22`, `.32
Cal`, `6.35`) made aliases of the rows they mean; the Enfield No. 2 Mk I's
three approved duplicates made one row holding every spelling; a disabled
duplicate `Model 320` marked merged; a bare `M1864` taken off the two
different carbines that both claimed it; the maker `MAC` merged into
Châtellerault, whose mark it is; and `Izhevsk` and `Tula` removed as aliases
of "Mosin-Nagant", which is a design and not a maker, and which -- tried first
-- was crediting every Tula-marked gun to itself. The file has no spelling
claimed by two live rows. The Carcano M91 Cavalry Carbine, never synced to
production, was kept, and the Police Positive given its country.

### Faster where it was measured to be slow — **Shipped** 2026-10-03

Measured first, from production's own nginx log (22,154 requests over ten
days, each with its time) and Postgres's table statistics. The data is small
-- 13,000 listings -- and the API mostly fast (inventory: 71 ms median); the
slowness was in three specific places.

- **Photos were downloaded again on every page view.** 5,484 photo responses
  in a week, every one a full 200 and not one from cache: the header said
  `no-cache`, and Starlette's `FileResponse` does not answer a conditional
  request with a 304, so every revalidation was the whole image. A photo
  asked for by its current version (`?v=`, derived from the file, which the
  API's URLs always carry) is now `private, max-age=31536000, immutable`; an
  unversioned or stale one is still checked every time.
- **The armory's models list** (0.48 s median, 1.7 s p95) spent 246 of its
  279 ms reading all 13,000 descriptions into Python to count mentions of the
  pending names, and the other armory requests the page makes at the same
  moment queued behind it (`/api/manufacturers`: 60 ms alone, 1.6 s p95).
  The counts are cached, keyed on a 5 ms stamp of the listings table so a
  cached answer is never a stale one. The manufacturers list also took one
  query per maker for its model counts; it takes one grouped count now.
- **Postgres**: a partial index on the photos still waiting to download
  (migration 0056) -- 226 of 109,777 rows, which the download queue had found
  by 71,871 full scans of the table. Its statistics had been reset (it believed
  `item_photos` held 3,173 rows) and were rebuilt with `VACUUM (ANALYZE)`. And
  the server is tuned: `shared_buffers` 160 MB to 1.5 GB, `jit` off,
  `random_page_cost` 1.1 for the SSD, `pg_stat_statements` on. See README,
  *Running on PostgreSQL*.

**Not done: splitting scans into a process of their own.** The worry was that
scans, parsing HTML on the same interpreter, starve page loads. Measured
against every scan's start and end since 22 September, they do not: API
latency during scans was 51 ms median / 101 ms p99, against 49 / 1,505 ms with
no scan running -- the slow tail is the armory, fixed above. The split would
have moved scan start, cancel, progress and the double-scan guard across a
process boundary for no measured gain.

### Production hardening review — **Shipped** 2026-10-03

A read-only review of production from outside and on the VM. Already right:
only SSH and nginx reachable, Postgres local with SCRAM, the firewall admitting
port 80 only from the host, keys-only SSH, unattended upgrades, application
code not writable by the service account, systemd exposure "3.4 OK", every
security header present, API docs off, TLS 1.0/1.1 refused. Changed:

- **Chrome's sandbox is on.** It had run `--no-sandbox` because the unit's
  `RestrictNamespaces=true` denied the user namespaces the sandbox needs. The
  scan and canary units now allow user, PID and network namespaces and add
  `chroot` to the syscall filter -- found by testing on the VM under
  `systemd-run` copies of the unit: without namespaces Chrome aborts, with them
  but without `chroot` its zygote dies, and the whole `@mount` group is not
  needed. Verified with a real Selenium session on production's own Python and
  Chrome: renderers in their own user and PID namespaces. New setting
  `scraping.selenium.sandbox` (default on); a clear error names the unit
  settings when Chrome cannot build its sandbox.
- **SSH on the VM**: X11 forwarding off, `MaxAuthTries 3`, recorded in
  `deploy/ssh/`. fail2ban was not installed: every SSH client reaches the VM
  as the host's bridge address, so it could only ban everyone or no one.
  Thirty days of logs showed no failed or invalid-user attempts at all.
- **Selenium Manager no longer reports to plausible.io.** It sends usage
  statistics on every run by default, which showed up on production
  (2026-10-04) as "Error sending stats to Plausible" during a sandbox check.
  Every browser start now sets Selenium's own `SE_AVOID_STATS=true` (unless an
  administrator set it otherwise); rerun on production with it set, the
  message is gone.
- **Found, for the proxy**: TLS ends at HAProxy on the pfSense router, not on
  the host, and it was sending no HSTS header and still accepting CBC cipher
  suites on TLS 1.2. Both are pfSense settings; see README, *Deployment*.

### MITRE's "Lucky 13", checked on every push — **Shipped** 2026-10-02

`backend/tests/test_lucky13.py`: one test class for each of the thirteen
"unforgivable vulnerabilities" in Christey's 2007 MITRE paper, each doing the
five-minute test the paper describes against this application -- long strings
of "A", a SCRIPT tag, a quote in the login, `../..`, an `authenticated=1`
cookie, every route asked anonymously and every admin route asked by an
ordinary account. The C- and Windows-specific items test the nearest thing
this code can get wrong. Runs in CI, in `make security`, and as `make lucky13`;
see README, "MITRE's Lucky 13".

It found four, all fixed:

- **Item 8, grow-your-own crypto.** Two-factor secrets were sealed with an
  HMAC-SHA256 keystream and tag built in `totp.py`, justified as avoiding a
  dependency that web push had since added anyway. New rows are AES-256-GCM
  (`v3:`); `v1:`/`v2:` rows still open and are re-sealed by the next sign-in
  that proves their code.
- **Item 2, XSS.** The scan-alert email put the shop's name, which an
  administrator can edit, into HTML unescaped.
- **Item 10, symlink race.** `scripts/lint.sh` copied eslint's output to a
  fixed `/tmp/milsurp-eslint.log` that nothing read.
- **Item 1, a long string of "A"s** -- found by CI, on Python 3.12 and 3.13
  only. A 5,000-character name under `/assets/` made `os.stat` raise
  ENAMETOOLONG, which the Starlette resolved there did not catch (1.6, on
  3.14, does), so the request crashed; `Path.is_file` in the page fallback
  raised the same way before 3.14. The static files now go through a subclass
  that answers 404, and the fallback refuses an over-long segment before
  asking the filesystem.

The first draft also passed item 7 having asked nothing: FastAPI 0.141 keeps
an included router as one lazy entry in `app.routes`, so a walk of it found no
routes. The test now walks the effective routes and fails if it asks fewer
than a hundred.

### More than one caliber, maker or model at a time — **Fixed** 2026-10-01

The inventory's facets are checkboxes, and the API always took several values
of each, but ticking one caliber left only that caliber in the list: every
facet was counted over the results, which its own filter had already
narrowed. Each facet is now counted over every filter *but its own*, as Type,
C&R and the price histogram already were, so the ticked value stays beside the
others and its count says what adding each would show. Trait groups combine
the same way they filter, either within a group and both across groups. A
ticked value is always listed, even when a long facet ranks it past the forty
it shows.

### Checkpoint Charlie's, read through its Store API — **Fixed** 2026-10-01

Their CDN refused the category pages most days, even at one request every five
minutes, and in a month of scans only 72 of their roughly 430 listings ever
reached the catalog. The shop's WooCommerce Store API, which its robots.txt
permits, answers the same sections a hundred listings a request with prices,
descriptions and galleries included: the C&R tag's 158 listings are two
requests rather than eight pages and their detail batches, and the whole shop is
about fourteen. `WooCommerceScraper.store_api_catalog` turns this on per shop;
the listings keep their `post-N` keys, so nothing is de-listed or duplicated by
the switch. A section the API cannot answer as JSON is read as pages, as before.

### The wishlist — **Shipped** 2026-10-01

**Add to wishlist** on any listing puts it on a new **Wishlist** page (under
Yours, between Watchlist and Collection), which is a buying plan added up. Each
line is the shelf price, the shop's stated shipping and the reader's dealer
transfer fee, totaled; against it, what a gun of that model in that condition
is worth (the collection's valuation, with the listing itself left out of its
own yardstick), and the profit or loss between them. Grand totals for cost,
worth and profit sit above the table. See `app/services/wishlist.py`
(migration 0054).

- **The fee follows the license.** "I hold a C&R license" sits beside the fee
  on the page (`users.has_cr_license`); with it ticked, a C&R-eligible gun
  carries no fee. A gun whose eligibility is unknown is charged it.
- **Nothing is made up.** Missing shipping or an unset fee makes a total "at
  least", never free; a model the market cannot price has no worth and no
  profit; profit is summed only over the guns that have both.
- **Worth is an asking price.** What the model was asking when it left the
  shelf, or asks now -- the market's price, not what a dealer would pay, and
  the page says so.
- **Sold or delisted guns stay listed, dimmed,** and drop out of the totals.
- **Alerts, opt-in.** "Email and notify me the moment one sells or changes
  price" emails and pushes on the scheduler's next tick when a wishlist
  listing sells, comes down, comes back, or moves in price. Each entry
  remembers what it last said, and switching alerts on starts from now, so the
  backlog is not mailed. Readers with alerts on have their wishlists re-read
  by the watch poll, so an alert does not wait for the daily scan.
- **In the digest,** an "On your wishlist" section with the same news on the
  digest's own clock, for every reader with a wishlist; a listing also on the
  watchlist is reported once.
- **A cart on every browse card and row** adds or removes without opening the
  listing. **Sortable** by listing, price, total, worth and profit. **Bought
  it** moves a gun to the collection at its delivered total and off the list.
  Each line shows how far its price has moved **since it was added**. An
  optional **budget** shows what is left, or how far over. **Export CSV** gives
  every line and its figures (cells that start with a formula character are
  quoted, since titles come from vendors' pages).

### The armory's audit trail, complete — **Fixed** 2026-10-01

A Colt Police Positive was added to the armory and approved, and the audit
log said nothing. It was not broken: it had only ever recorded edits,
deletions and reverts. Adding a row, approving it, sending it back, merging,
un-merging, choosing a primary name and loading the shipped armory left no
line at all, and nothing done to a manufacturer was recorded either. Every one
is recorded now, by whom, with what it touched, and the audit page names each.
Manufacturer edits and deletions carry the same snapshot model and caliber
ones do, so they can be undone from the log. Approving or sending back records
only the rows that actually moved, and loading the shipped armory is one line
rather than a thousand.

### The collection's form searches the armory — **Shipped** 2026-10-01

Model, Maker and Caliber on the collection's Add and Edit form all offer the
armory's own names as you type, matched by name or by any spelling: "carcano"
finds 6.5x52mm Carcano, "terni" finds Terni Arsenal. Model is chosen outright.
Maker and caliber are suggestions over free text, because the armory does not
know every maker, but its caliber spelling is what the catalog files ammunition
under, so a gun given it finds its cartridges under "For your guns" directly.

### For your guns, worth over time, shops, "will it drop?", the market report — **Shipped** 2026-10-01

Five readings of data the catalog already held, each checked against
production before it was written down, and each with the rule that keeps it
honest.

- **For your guns** (`services/foryourguns.py`, a tab on the Collection page
  and a section in the digest). Ammunition and clips in the owned guns'
  calibers, and parts and accessories that name their models. The model match
  uses the armory's own spellings and then its full precedence, so a Mosin
  bayonet is not offered to the owner of a Carcano because "M91" is in both. A
  magazine saying "30 round" is an accessory, not ammunition. The owner's
  caliber is read the way a listing's is: "6.5mm Carcano" through the
  normalizer came out as the bare "6.5mm" and matched nothing, and through the
  listing reader it is 6.5x52mm Carcano, the six Mannlicher clips for sale.
- **Worth over time** (`collection_valuations`, migration 0052). Each reader's
  whole collection is valued on the same day once a week, so the totals line up
  by date, and a gun added on a snapshot day joins that day's snapshot. It is
  charted above the collection, and one point is said in words, not drawn.
- **Shops** (`services/scorecards.py`, a new page under Catalog). For each
  shop: guns for sale, new this week, which weekday stock lands, price against
  the market, how fast stock sells, and its price-cut habit, all measured since
  its first scan. **Price against the market is against the other shops**: the
  first version included a shop's own listings in the medians, and Simpson
  (half the catalog) came out at exactly 1.0. Against everyone else's listings
  of the same models it is 22% below; Legacy is 30% above.
- **Will it drop?** A shop's habit, on each of its listings: how many it has
  cut, typically by how much and around which day, beside how long this one has
  been up. Stated only for a shop with ten cuts or more. On production that is
  four: Simpson (about 10% around day 18), Legacy (9%, day 8), Joe Salter and
  IMA.
- **The monthly market report** (`services/marketreport.py`, opt-in on the
  Email digest page, migration 0053). What got cheaper, dearer and scarcer, and
  what sold fastest. The shelf of a month ago is rebuilt from price history,
  over the window the data covers (eighteen days on 1 October 2026, since
  history began on 5 September). Two guards came from production's own numbers.
  A listing marked sold with no date of sale is left out of "then": Centerfire
  keeps sold guns up, and 137 of its K98ks otherwise read as for sale then and
  gone now, doubling the model's median. And a model whose count more than
  halved or doubled is not reported as cheaper or dearer, because its median
  moved with the mix of guns, not with prices.

### Everything on screen: dialogs, tables and phones — **Fixed** 2026-10-01

An audit of every page and dialog at 1024, 1280 and 1440 wide, and on a phone,
after dialogs were reported carrying their buttons off the bottom of the
screen. Five things, each now held by a test:

- **Dialogs** were one scrolling box capped at 92% of the window, with the
  Save button inside the scroll, so a tall one (the collection's Add, an
  armory model) hid its actions below the fold with nothing to say they were
  there. The head and footer are pinned now and only the body scrolls. The
  armory's forms bring their own button row rather than using the footer;
  that row is pinned to the bottom of the body the same way.
  `dialogs.spec.js` opens the tallest of them in a 1280×560 window and fails
  on the old CSS.
- **Phones** sized dialogs, the sign-in page and the shell to `100vh`, which on
  a phone is the height *without* the browser's toolbars, so a bottom sheet sat
  partly under the toolbar. They use `dvh`, with `vh` kept as the fallback, and
  the footer clears the home indicator.
- **The armory's empty and loading rows** carried `loading-row`, whose
  `display: flex` turns a `<td>` into a plain box. The browser then ignored its
  colSpan, put it in the first column and widened that column to fit the
  sentence. The other eight headings were squeezed to their narrowest, which
  broke every one of them mid-word ("NAM E", "LISTIN GS"). The visual baseline
  had captured exactly that.
- **Hot deals' category tabs** did not wrap, and on a phone the page scrolled
  sideways to reach "Police surplus".
- **The Security page's session list** was the one table not in a scrolling
  wrapper, so on a phone the Sign out buttons were past the panel's edge,
  unreachable. It scrolls like the others now, and its button column is pinned.

`responsive.spec.js` now checks that no page is wider than the phone.

### Reporting

- **Shipped** — Market view. `app/services/market.py`, `GET /api/market?by=`,
  and a page at `/market` open to every signed-in user: what each kind of gun
  is being asked for across every shop at once, by caliber, country or maker.
  The detail page answers "is this a good deal?" for one listing by placing it
  among others of the same model; this is the same question one level up, which
  is the one somebody has *before* they have a listing in front of them.

  **Four decisions, each of which the naive version gets wrong.**

  * **The median, not the mean.** One dealer listing two hundred parts kits at
    forty dollars drags a mean and leaves a median where it was.
  * **Firearms only, by default.** A caliber's listings mix six-hundred-dollar
    rifles with forty-dollar bayonets, magazines and parts kits, and a median
    across those describes nothing that exists.
  * **The tenth to ninetieth percentile, not the range.** A single mislabeled
    $750,000 Gatling gun sets the maximum for .45-70 and says nothing about the
    .45-70s anybody will buy.
  * **A minimum sample**, reported rather than silently applied: 60 bands shown
    out of 161, with the 101 too thin and the 184 listings in them counted on
    the page. Below a handful a median is an anecdote with a decimal point.

  **The finding came out of building it: most bands are one dealer.** ".22
  Caliber" is a single shop, 6.5x55mm Swedish 98% one shop, 7.5x55mm Swiss 93%,
  Switzerland 92%, Sweden 96%. A median from one shelf is that shop's pricing
  and not the market's, so every band carries the number of shops behind it and
  the share held by the largest, and anything at or above 70% is marked. A page
  that did not say so would be inviting exactly the wrong conclusion.

  **No line chart, and the roadmap line that asked for one was wrong about the
  data.** A `price_history` row is written only when a price *changes* — the
  right storage, since a row per scan would be eleven thousand duplicates a day
  — so a series has to be reconstructed rather than read. That is
  straightforward and is not the problem: there are 10,968 price points across
  10,910 listings over eight days, which is 1.005 points each. There is no
  series to reconstruct yet.

  The obvious substitute — comparing what is on the shelf against what has left
  it — was built, measured and removed. Across the whole catalog at most three
  calibers have both a live and a sold sample worth the name, and their gaps
  run from −39% to +33%: noise wearing a percent sign. The unweighted version
  looked far better and was worse, reporting an 85% gap for 9mm Luger that was
  entirely a difference in *which dealers* turn over stock.
- **Shipped** — Hot deals. `app/services/hotdeals.py`, `GET /api/hot-deals`,
  and a page at `/hot-deals` open to every signed-in user: of everything on
  every shelf, which listings are well under the going rate. The Market view
  above says what a gun is worth and the item page's spectrum says where one
  listing sits; this is those two pointed at the whole catalog at once, which
  is the question somebody has when they do not yet know what they are looking
  for.

  **A scheduled pass, not a query.** Placing a listing means finding its peers,
  sorting them and reading off a rank; a listing at a time that is a query
  each, against nine thousand listings. Loading the pool once and grouping it
  in memory is **0.47s for the whole catalog**, so it runs on a cadence (8
  hours by default), writes a cache table, and the page is a plain indexed
  read. `test_hotdeals.py` holds the grouped pass to the same answer
  `pricing.position()` gives listing by listing, because two implementations of
  one rule is a thing that drifts.

  **The finding came out of building it, and it is the same shape as the
  Market's.** Ranking by how far below its peers a listing sits produces a page
  of misclassified parts: the top of that list was a $25 `GERMAN LUGER P.08
  PISTOL SEAR` at 99% below the median, a sear sitting in a group of complete
  Lugers, followed by a ZFK-55 bolt, a P.08 magazine, a bare 1911A1 frame and a
  non-firing miniature Colt. None is *mispriced* — they are **mismatched**, and
  no threshold on price separates the two. Except the size of the gap: sampled
  by band, 20–35% below the median is real bargains, 35–65% is real, and past
  about 65% it is parts and replicas. So there is a **ceiling** on the discount
  as well as a floor, and the ceiling is the load-bearing half.

  The other two numbers: a floor, because in a group whose prices sit within a
  few dollars the cheapest undercuts all of them and is not a deal; and a
  minimum vendor count, because one dealer's shelf is that dealer's pricing
  rather than a market — the `concentrated` finding above, applied. All four are
  administrator settings rather than constants, since they are policy.

  **Identical offers collapse.** Dealers buy surplus by the crate and list it a
  rifle at a time; 216 qualifying listings were 163 distinct offers, so a
  quarter of the page was nine identical K11s at $295. Same gun, same shop,
  same price is one row with a count on it.

  **The alert's watermark is a price, not a timestamp**, which is the precedent
  `WatchedItem.alerted_price` set and the same reasoning: a timestamp answers
  "have I mentioned this listing", and a rifle that drops again after we
  mentioned it is news. Everybody is subscribed to all three categories by
  default, and the default lives in the *absence* of a preference row — which
  is what gave every existing account the feature without a backfill.
- **Fixed** — *Unknown timezone 'America/Indianapolis'* when saving the digest
  settings on production. Debian 12 and Ubuntu 23.04 moved the IANA
  backward-compatibility links into a separate `tzdata-legacy` package that
  nothing installs by default; every development machine had it and production
  did not. The settings page offers the device's own zone as its first option
  and `Intl.DateTimeFormat()` still reports the legacy alias on some systems,
  so for that person the page simply could not be saved.

  Fixed by depending on the `tzdata` package, which carries the links whatever
  the host has — `zoneinfo` searches `TZPATH` first and falls back to it, so a
  host with a more current database keeps using its own. The regression tests
  run with `TZPATH` pointed at an empty directory: without that they pass on
  any developer's machine whatever the fix is, which is what let this reach
  production in the first place.
- **Shipped** 2026-10-28 — Price bands over time. Each band on the Market page
  has a Trend: its median week by week over the tenth-to-ninetieth band,
  reconstructed from `price_history` (`market.history`, `GET
  /api/market/history`). A row there is written only when a price changes,
  so a listing's price at a week's end is its last recorded price before it,
  counted only while it was for sale; a week under five listings is left out.
  Eight weeks of history when it shipped; on production, Mauser's median went
  from $2,395 to $1,995 over them.
- **Shipped** 2026-11-13 — A listing's price against its model, over time.
  The price history panel on a listing's page was a sparkline: its points
  evenly spaced whatever the dates between them, and nothing to compare it
  with. It is now a chart on a real time axis (`PriceHistoryChart` in
  `ItemDetail.jsx`). The listing is a step line, because a price holds until
  the next `price_history` row and a straight line between two rows would
  draw prices nobody asked. It runs to today, or to the day the listing sold or
  went. Behind it is the weekly median and tenth-to-ninetieth band of guns
  like this one, from `market.history_for` and `GET
  /api/items/{id}/market-history`. "Like this one" means what
  `departures_for` means by it: the same armory model, keyed by id so a
  rename keeps the series, or the same caliber without one, and firearms
  only. The Market Trend's reconstruction is shared rather than copied
  (`market._weekly`), with the same five-listing floor a week. A listing with
  one observation now gets a chart too when its model has a band, since a
  flat line against a moving market says something. Two smaller changes came
  with it. The series reaches back 26 weeks instead of 12, still skipping
  weeks before the first observation. And the weeks are sent with their "Z"
  (`MarketHistoryPointOut` is a `UTCModel`), because the browser read a naive
  week as local time, hours off the listing's own timestamps on the same axis.
- **Shipped** — CSV / JSON export of a filtered result set. `GET
  /api/items/export` takes the same query parameters as the list endpoint, so a
  browse URL becomes an export by changing the path — which is the only way the
  promise "what you are looking at" can be kept, and there is a test asserting
  the exported row count equals what the list endpoint reports for the same
  query.

  No pagination: an export is the whole answer or it is not an export. Bounded
  at 25,000 rows instead, and it **refuses rather than truncating** — a file
  that quietly stops looks complete and is not.

  The buttons are plain links, and that only works because of the session-cookie
  change above: a bearer token in `sessionStorage` could not authenticate a
  navigation, so this would have needed fetching as a blob and handing back to
  the page. The browser attaches the cookie itself.

  The filter arguments are spelled out twice rather than shared through a dict.
  A dataclass dependency was tried first and is not a FastAPI idiom — it bound
  the filter object as the response — and a shared `**kwargs` dict defeats
  mypy's check on fifteen arguments, which is a worse trade than repeating
  them.
- **Shipped** — "What changed" across all sites, distinct from the per-user
  email. `app/services/changes.py`, `GET /api/changes?days=`, and a page at
  `/changes` open to every signed-in user.

  **It is a page rather than a message, and that is the distinction.** The
  email digest is a shopping list: each person's sites, each person's price
  floor, capped per site so it fits in a preview pane. This is the other
  question — *what happened to the catalog* — and it has the same answer for
  everybody, so mailing it to each user separately would be sending the same
  page twenty times.

  Three things in it are not in the digest, and they are the reason it exists:

  * **What left.** A digest is about arrivals, so a listing that sold or was
    taken down is invisible in it. Half of what happens in a week is
    departures, and until now nothing counted them.
  * **Which shops were quiet.** Every *enabled* site is in the per-site table
    whether or not it had news, because a shop that reported nothing all week
    is either a slow vendor or a broken scraper, and nothing else in the
    application puts those two next to each other and makes you look. Failed
    scans in the window are counted in the same row, which is what tells them
    apart. A *disabled* site appears only if it had activity — a shop switched
    off on Wednesday still had a Monday, and the headline numbers count those
    rows, so the table has to as well.
  * **What the catalog learned.** Calibers, countries and makers whose
    *earliest* listing anywhere is inside the window. Asked that way round
    deliberately: "a recent listing carries this value" would name every
    caliber in the catalog every week. Usually it is new stock; sometimes it is
    a classification rule that has started matching something it should not,
    which is the other reason to look.

  **The window is closed at both ends**, because "since a week ago" moves while
  you read it and double-counts against a page somebody reloads. Bounded at 90
  days: the queries are unbounded scans over `items` and the page is reachable
  by every signed-in user, and a year of this is a report, not a page.

  Arrivals are ranked by price rather than by recency — "newest" is what the
  browse view already answers, and answers better. A reduction under $5 is not
  news: the catalog is full of rounding and shipping recalculations. The
  reduction test matches what the digest means by a price drop, so the two
  never disagree in front of somebody comparing them.
- **Shipped** — Hot deals filtered by a reader's saved searches. A switch on
  the Hot deals page, "Only deals that match one of my saved searches", off by
  default (`HotDealPreference.match_saved_searches`, migration `0038`). The
  category switches still apply on top of it.

  Evaluated **server-side against the stored query**, as planned: each saved
  search goes through `search.parse_query` and `search.apply_filters`, limited
  to the current deals, in `hotdeals.matching_saved_searches`. There is no
  second reading of a query string to drift from the browse page. A reader with
  five saved searches still gets one email, grouped per reader as before, and
  the price watermark is untouched. A stored query that no longer parses is
  skipped and logged rather than costing the reader every other search.
- **Shipped** — How long a gun takes to sell, by model and by caliber. A
  "How fast they sell" section on the Market page, from
  `market.time_to_sell` and `GET /api/market/time-to-sell?by=model|caliber`:
  the median days on the shelf, the quickest and slowest quarter, how many
  sales, and the share from the largest shop.

  **Both warnings in the plan held, and both shaped it:**

  * **The sold timestamp was not there**, so it is now: `items.sold_at`
    (migration 0039), stamped by the scan or watchlist poll that first sees a
    listing sold and cleared if the shop restocks. Not backfilled — stamping a
    thousand old sales with today's date would invent them. A listing has
    left the shelf at whichever comes first of `sold_at` and `delisted_at`,
    because most shops take a sold gun down rather than mark it.
  * **`first_seen_at` is a floor for anything already on the shelf** when we
    first scanned its shop, so those listings are counted as `floors` and kept
    out of every figure. So is a listing already sold when first seen.

  It starts thin, and says so: on the dev database 31 sales were watched from
  start to finish, and two calibers clear the five-sale minimum. It fills in
  as sales are seen.

---

## 4. Platform and operations

- **Shipped** — PostgreSQL as an alternative backend, and the rule that keeps
  it working. See the section below.
- **Shipped** — Database snapshots, taken by the application itself: SQLite's
  online backup API or `pg_dump -Fc`, `backups/` gitignored. Taken by the
  scheduler on the age of the newest snapshot rather than on a timer, so a
  restart does not skip a day.
- **Shipped** — **The schedule is an administrator's, not a file's.** Whether
  snapshots are taken, how often, and how many to keep moved out of
  `config.yaml` into a settings row (migration 0015, seeded from the file) and
  onto a Backups page: a switch, two dropdowns, a **Back up now** button, and
  the list of what is on disk with sizes and ages. The outcome of the last run
  is recorded on the row, so a backup failing quietly for a week is visible
  where the setting is rather than only in a log.

  What did *not* move is `backups.directory`. Where files land is a fact about
  the machine, and a text box that can point the writer at any path on the
  server is a worse idea than a default nobody can change from a browser.

  It also retired the rule that development never backs up. That was right when
  the only way to change the setting was to edit the server's config — a
  scratch database should not fill a working tree with copies of itself — and
  wrong once it is a switch on a page. The prompt was this installation:
  development mode, PostgreSQL, real price history, and no backups at all. The
  upgrade seeds the switch off in development so nothing starts writing files
  nobody asked for.
- **Shipped** — **Stop is heard while a scan is waiting.** Pressing Stop on
  Checkpoint Charlie's appeared to do nothing for minutes at a time. The flag
  was set the moment the button was pressed; the run was not looking at it. A
  scan spends most of its life asleep — the politeness delay between requests,
  which reaches five minutes on a host that has refused at every slower pace,
  and the backoff between retries of a failed request — and both were a plain
  `time.sleep`, which is deaf. Every wait in a scrape now goes through
  `ScrapeContext.sleep`, which wakes four times a second to look at the flag
  and raises `ScrapeCanceled` as soon as it is set. The photo loop had the same
  shape and got the same treatment: a host pacing photographs a minute apart
  leaves that batch asleep almost all of the time.
- **Shipped** — **A warning is for something that changed.** Two conditions
  were making sites permanently PARTIAL over facts nobody could act on, and a
  site that is always PARTIAL teaches whoever reads the scan list that PARTIAL
  means nothing. A photograph that had already run out of retries was re-warned
  every scan: Classic Firearms' four recorded runs were four PARTIALs, all of
  them one BM-59 photograph whose file their own CDN has 404'd since 7
  September while their product page still links it — the other eleven are
  here. And a product page a shop refuses was warned about every scan: one
  Bowman Arms parts kit sits in a category restricted to signed-in customers,
  and their server says so in as many words. Both are now *said* rather than
  warned; both still warn on the run where they first happen, a run of refusals
  still stops a walk, and a 500 or a 429 is still a fault worth reporting.
  `ScrapeError` carries the HTTP status so the distinction is made on a number
  rather than on the text of a message.
- **Shipped** — A photo URL that does not serve a picture is dropped rather
  than queued forever. DuPage Trading's theme lazy-loads behind a BigCommerce
  Stencil placeholder, `…/img/loading.svg`, so 23 listings each carried a row
  pointing at that one URL; it answers `image/svg+xml`, and every scan
  re-counted them into "23 photo(s) have failed 3 times — run
  `make photos-retry`", which cannot work: retrying re-queues the same dead URL
  for the same answer. The scrape-time filter now drops the placeholder, and
  `FetchResult.discard` drops a row whose URL is provably not a photograph.
  Distinct from `permanent`, which is about the retry budget — a 404 may come
  back and an over-sized image really is a photograph the shop published, so
  both keep warning. All 23 listings had their real photograph throughout.
- **Shipped** — The photo SSRF guard tells a private address from a resolver
  that gave up. Both used to be reported as "not a public HTTP(S) URL" and both
  counted against a photograph's retry budget; one SARCO scan refused 151
  perfectly good CDN images that way, because the guard resolved every photo URL
  separately and the resolver buckled under four hundred lookups of one name.
  Resolutions are cached per host, and only successes are cached.
- **Shipped** — The restore drill, done rather than described. A backup nobody
  has restored is not a backup; the snapshots above had been opened by the
  tests and never put back into service. So one was: the newest bundle pulled
  off the NAS, restored into a clean PostgreSQL 18, migrated forward, and then
  driven by the application. 20 tables, 11,093 listings, 77,754 photo rows, 28
  sites; `armory.match` compiled 808 rules from the restored table and still
  answered `Mosin-Nagant M91/30`. `deploy/RESTORE.md` is what was actually run.

  **Two things only a real attempt finds.** The first restore produced 218
  errors from `permission denied for schema public`, because the obvious
  `--role=milsurp` switches to a role that PostgreSQL 15 and later no longer
  grant `CREATE` on `public` — so every `CREATE TABLE` failed and the two
  hundred errors after it were constraints for tables that were never made.
  Restoring as the superuser and letting the dump carry its own ownership
  works. Worse than the error is its manners: `pg_restore` prints the failures
  and **still exits 0**, so a restore that created nothing looks from the shell
  like a restore that worked. The runbook counts tables afterward for that
  reason.

  The second: the bundle was dumped at Alembic `0024` and the code wanted
  `0026`. That is not a mistake, it is the normal case — backups are older than
  deployments — and it means `scripts/dbupdate.py` is part of restoring rather
  than a step after it. The quick recipe in `deploy/cron/README.md` had omitted
  it and would have left whoever followed it with a database the application
  refuses to start against.

  Still unproven, and recorded as such: the GPG-encrypted variant, a rebuild of
  a bare machine rather than a container, and reading the image mirror back.
- **Shipped** — Off-machine copies of those snapshots. Ten backups on the same
  disk as the database survive a bad UPDATE, which is what they were written
  for, but not a lost disk — and production is one VM in a house.

  `scripts/offsite-backup.sh` runs nightly as the `milsurp` account, takes a
  fresh snapshot, bundles it **with `config.yaml`**, sends it over ssh and
  verifies the byte count on the far side before pruning to ten.
  `scripts/offsite-images.sh` mirrors the photo store weekly with rsync.
  `deploy/cron/README.md` is the runbook.

  **The config travels with the dump, and that is the point.**
  `security.password_pepper` is HMAC'd into every password and now also
  derives the key that decrypts the TOTP secrets, and it is stored nowhere but
  that file. A database restored without it has no working logins, including
  the administrator's. A database-only backup looks complete and is not.

  **It says when it stops.** A cron job that quietly fails announces itself on
  the day the backup is needed, so the script writes a stamp beside the
  snapshots after its own byte-count check passes, and `milsurp canary` reports
  the age of it — two days, which is two missed nights, because complaining
  about one would teach whoever reads that email to skim it. The stamp is read
  rather than the far side: asking the application to check a NAS would mean
  giving it credentials for the one place a compromised application must not
  reach. A deployment that never set the job up is not nagged about a choice it
  made.

  It runs as `milsurp` rather than root or a login account: the snapshot
  directory is 0700 and `config.yaml` is 0600, both owned by it, so any other
  account would need those loosened. The key lives in `/etc/milsurp` rather
  than the account's home, which is `/opt/milsurp` — dpkg owns that and an
  upgrade rewrites it.

  **Three bugs surfaced in the ten minutes between writing it and trusting
  it**, and every one would have failed silently at 03:10 with the first sign
  being an empty directory on the day it was needed:

  * a default `NAS_PATH` of `/volume1/backups/milsurp` — a Synology-shaped
    guess about somebody else's filesystem, which a mistyped variable fell back
    to. Now required, like `NAS_TARGET`;
  * "cannot reach *host*" reported about a machine that had just answered:
    reaching the far side and being able to write there were one check, and are
    now two with two messages;
  * `-p` for the port, which means that to `ssh` and *preserve times* to
    `scp` — so scp read the port number as a filename. Now `-o Port=`, which
    means the same to both.

  That is the argument for running a backup by hand, and then once under cron,
  before believing in it.
- **Shipped** — `milsurp catch-up`, run from the postinst on every upgrade, so
  a rule change reaches rows already stored without anybody remembering to do
  it. A release changes how text is read, and nothing re-reads the catalog on
  its own: a scan only re-derives what it touches, so a fix reached the shelf a
  vendor happened to restock and no further. That left every upgrade depending
  on a manual pass, on every machine — the kind of step that gets skipped and
  then looks exactly like the fix never working.

  Every step is idempotent, which is what lets it run unattended: 11s for a
  first pass over 11,038 listings, under a second for a second pass. That is a
  property each step has to *keep*, not a hope — `reclassify` without
  `--recompute` only fills blanks, and `armory qualify` matches on the name it
  is about to change. Ordered, too: the armory is renamed before the listings
  are re-read, so the pass that reads them sees the finished table.

  Safe in the postinst for three reasons. The service is stopped for the
  duration — `dh_installsystemd`'s preinst does that on upgrade — so no scan is
  competing for the rows. Only a current schema gets there at all. And it is
  never fatal: a data pass that fails is a reason to look, not a reason to
  leave dpkg half-configured, which is the same argument the migration block
  beside it already makes.
- **Shipped** — Image store housekeeping on a schedule. `milsurp-prune.timer`
  runs `prune-images` nightly at 04:20 with jitter and `Persistent=true`, so a
  machine that was off at the hour catches up rather than skipping a day.

  The packaging holds the trap worth remembering: a unit belonging to package
  `milsurp` but *not named after it* must be installed as
  `debian/milsurp.<unit>.service`. Named `debian/milsurp-prune.service`,
  debhelper reads it as belonging to a package called `milsurp-prune`, finds
  none, and ships nothing — silently. Three attempts went into fixing the
  *enablement* before anyone checked whether the files were in the package.
- **Fixed** — Searching the armory answered 429. Every keystroke in the
  armory's search box reloaded the whole page: nine requests, six of them lists
  the search does not filter. Typing "Mauser" sent over fifty in a couple of
  seconds, past nginx's per-visitor API limit (120 a minute, burst 40), and the
  rest came back 429 in production. The search now waits 300 ms after the last
  keystroke, and a search or filter change fetches only the three lists it
  filters; the other six load on arrival and after a write. Typing "Mauser" is
  three requests. An e2e test counts them.

### PostgreSQL, and the rule that keeps both engines working — **Shipped**

SQLite is right for one machine and stops being right the moment more than one
process wants to write. It is not being retired: it is what a development
checkout uses, what the test suite builds on every run, and what a small
deployment should keep. So the engine is one block in `config.yaml`, and above
the ORM there is no second code path.

**The rule, which is the part that matters more than the port:** every schema
change works on both engines, and every migration is idempotent. Written up in
README.md under "Two engines, one schema", and checked rather than
remembered — `backend/tests/test_database_portability.py` scans
every migration file for the dialect-specific mistake, round-trips the whole
chain up/down/up on SQLite everywhere and on a real PostgreSQL when
`MILSURP_TEST_POSTGRES_URL` names one, and CI's **Migrations** job is now a
matrix over both.

Writing that test found four things that were already wrong, three of which
only PostgreSQL would ever have complained about:

* `server_default=sa.text("0")` on three boolean columns (`0008`, `0011`,
  `0014`). SQLite has no boolean and takes it; PostgreSQL answers *column is of
  type boolean but default expression is of type integer* and the chain stops
  at revision 8.
* `Item.title.like(...)` in the browse search. SQLite's `LIKE` ignores ASCII
  case and PostgreSQL's does not, so a search for "enfield" would have silently
  stopped matching "ENFIELD SMLE" — which is how most of these vendors write a
  title. Now `ilike`, which means the same thing on both.
* `price_changed_at.desc()` for the "Price reduced" sort. The two engines
  disagree about where a NULL goes in a descending sort — SQLite last,
  PostgreSQL first — so that sort would have led with every listing whose price
  has never moved. Now `.nulls_last()`.
* And one that was broken on **SQLite**, found only because the test runs both
  ways: `0011`'s downgrade dropped `manufacturers.status` and
  `merged_into_id` without dropping their indexes, and Alembic's batch mode
  rebuilds a table from what it reflects — so it recreated an index over a
  column that had just gone and the downgrade failed. A down-then-up of the
  chain could not complete.

Also fixed while in there: `alembic/env.py` unconditionally overwrote
`sqlalchemy.url` with the application's own, so anything trying to point the
chain at a throwaway database went to the real one instead. It did exactly that
once, to the development database, while this work was being written. A URL set
by the caller now wins.

**The move itself is two steps, because a migration cannot be one.** Nothing in
`alembic/versions/` can carry rows from one server to another — a migration only
ever changes the database it is connected to. So `scripts/dbupdate.py` builds
the PostgreSQL schema from the same chain that built the SQLite one, and
`scripts/sqlite-to-postgres.py` (`make db-import`) copies the rows. It reads
both databases through the same SQLAlchemy table definitions, which is what
makes the conversions right, refuses to run unless both are at the same
revision and the target is empty, compares every table's count afterwards, and
winds each sequence past the ids it carried over.

Measured on the development database: **39,299 rows in 1.1 seconds**, every
count matching. The application then ran on it — browse, facets, keyword
search, item detail with photos and price history, the armory with its merges,
saved searches, `cli.py sites`, `cli.py passwd` — and `pg_dump` produced a
4.1 MB snapshot.

One thing the move does not fix on its own: the scheduler still runs scans
in-process. PostgreSQL removes the single-writer ceiling, but running scans on
more than one machine still wants the queue below.

### SQLAlchemy 2.1 — **Shipped**

SQLAlchemy 2.1.0 came out in September 2026. `requirements.txt` allowed
anything below 3.0, so CI picked it up the same day and failed twice. mypy
failed in 22 places across nine files. The backend suite had 27 failures and
104 errors, from two causes:
- 87 came from `Result.tuples()`, which 2.1 deprecates; the suite runs with
  warnings as errors, so every call to it fails.
- 39 were "database is locked", which disappeared once the `.tuples()` calls
  were fixed, so they were knock-on failures from the first cause.

For a day the requirement was capped at `<2.1`. The migration:

- **The three `.tuples()` calls** (two in hot deals, one in market turnover)
  now pass the rows straight to `dict()`. A 2.1 `Row` is a real typed tuple,
  which is what `.tuples()` only pretended to give.
- **Keeping the row type through helpers.** `search.apply_filters` and
  `armory.filter_by_view` took and returned a bare `Select`, or `Any`, which
  2.1's stubs cannot see through, so every caller's results lost their type.
  Both are now generic in the statement, `def apply_filters[S: Select](stmt: S,
  ...) -> S`, and `similar._base` says it selects `Item`.
- **Nullable columns, handled explicitly.** Queries that filter `IS NOT NULL`
  now also skip `None` in Python where the result is used as a key: caliber,
  country and price. The type checker cannot read a WHERE clause, and the
  guard costs nothing.
- **One name meaning two things.** In `market.time_to_sell`, `days` was
  first a float (one listing's time on the shelf), then reused as a list (one
  model's durations). It was not a bug, since the two loops never overlap, but
  2.1's types made mypy see both uses. The float is now `elapsed`.

The requirement is now `>=2.1.0,<3.0`, since the code relies on 2.1's typed
rows. On 2.1.1, lint is clean and all 3,870 tests pass: 3,787 on SQLite and 83
on PostgreSQL.

---

## 5. Security and compliance

- **Fixed** 2026-09-29 — the security headers never reached the app's own
  page. nginx inherits `add_header` into a `location` only when that location
  declares none of its own, and `location /` and `location /assets/` each set
  `Cache-Control`. So the HTML and the JavaScript bundle were served with no
  Content-Security-Policy, no `X-Frame-Options` and no `nosniff`, while every
  `/api/` response had them all. That is the wrong way round: the CSP and the
  frame protection matter most on the page a browser renders. Both shipped
  configs, `milsurp.conf` and `milsurp-behind-proxy.conf`, now repeat the
  headers in those two locations, with a comment saying why. Both pass
  `nginx -t`.

- **Fixed** 2026-09-29 — PyJWT, which signs and checks every session token,
  was held at 2.13.0 in development and CI, and Snyk failed the security job
  on it: seven advisories, six critical (signature-verification bypasses and
  an open redirect, fixed in 2.14.0) and one high (fixed in 2.15.0). The hold
  was for semgrep, which pins `pyjwt[crypto]~=2.13.0` and shared the
  application's virtualenv; its latest release still does. **Production was
  not affected**: the package installs only `requirements.txt`, whose floor had
  already resolved 2.15.1 there. semgrep now has a virtualenv of its own,
  `.venv-semgrep` from `backend/requirements-semgrep.txt`, created by `make
  install-dev` and by the CI security job, and the floor is `PyJWT>=2.15.1`
  so nothing can resolve a vulnerable release again.

- **Fixed** — The sign-in throttle could be used to exhaust the machine's
  memory, without credentials and without tripping anything.

  Failed sign-ins are counted in memory per `(username, address)`, which is the
  right key: it stops one attacker locking a real user out by guessing at their
  name from elsewhere. But the username half is a string the *attacker* writes,
  and the register was a plain dict that only ever pruned the key being looked
  at — writing the pruned list back even when it was empty:

  ```python
  recent = [t for t in _attempts.get(key, []) if now - t < LOCKOUT_SECONDS]
  _attempts[key] = recent          # an empty list, kept forever
  ```

  So a guess against a name nobody would guess twice stranded an entry that
  nothing would ever revisit, and nothing swept. Varying the username also
  means the per-key lockout never fires, so the counting worked perfectly while
  the structure doing it grew without limit. Measured at **171 bytes an entry**:
  2 MiB a day from a single address at nginx's own ceiling of ten sign-ins a
  minute, and **2.3 GiB a day from a thousand addresses** — an unremarkable
  botnet — with nothing in the logs but failed sign-ins.

  `app/ratelimit.py` now holds the invariant both call sites kept getting
  wrong: the register never exceeds `max_keys`, 50,000 by default, about 8 MiB.
  Stale keys are swept when it grows; if a sweep cannot get under the ceiling —
  that many *live* attackers at once — the least recently touched are evicted
  and **the eviction is logged**, because being at the ceiling is itself the
  thing worth knowing. Evicting weakens throttling for one key, which is the
  right way round: unbounded growth takes the site down for everybody.

  The access-request register had the identical bug and is on the same class.
  It is keyed by address alone, so a flood costs an attacker an address per
  entry rather than a keystroke — the same defect, one order of magnitude less
  cheap to exploit.

  **The first version of the fix was worse than the bug.** Evicting exactly one
  key per insert ran an `O(n log n)` sort on *every request* once the register
  was full — a CPU cost paid under precisely the flood it defended against.
  Cutting back to a low-water mark instead amortizes it: 18x on the suite, and
  `test_a_full_register_does_not_pay_a_sort_per_insert` pins it, because that
  is not a regression anything else would notice.
- **Fixed** — The migration chain could switch off the application's own
  logging. `alembic/env.py` called `logging.config.fileConfig`, which defaults
  to `disable_existing_loggers=True` and so disables every logger that already
  exists and is not named in `alembic.ini`. That file names three; the
  application has twenty-six `milsurp.*` loggers, all created when their modules
  import.

  It was not happening on a production boot — that was checked directly rather
  than assumed — but it *was* happening in the test suite, which migrates a
  throwaway database through the same chain. The same footgun landing somewhere
  harmless, and the distance between harmless and not is one import moving.

  Worth a fix and a test of its own because of how it fails: nothing raises and
  nothing is missing. The loggers still exist and still accept every call, and
  discard them. A failed sign-in would be recorded exactly as carefully as
  before and land nowhere — and the first you would know is going looking for
  an attack in a log that had been empty for months. Found by a test that kept
  passing alone and failing in company, which is usually a flaky test and this
  time was the test being right.

- **Shipped** — Two-factor authentication (TOTP). The admin sign-in is
  reachable from the internet through haproxy and a password was the only thing
  in front of it.

  **Written against the standard library rather than adding `pyotp`**, because
  the Debian package vendors every wheel it ships and this one would not have
  earned the build machinery. That trade is only defensible if the arithmetic
  is right, so it is tested against all six of RFC 6238's published vectors: if
  those pass, every authenticator app on every phone agrees with it.

  **The secret is encrypted at rest**, keyed from `security.password_pepper` —
  the same secret that is already HMAC'd into every password and lives in the
  config file rather than the database. A stolen dump that handed over both
  factors at once would make the second one decorative.

  Three decisions are about locking the owner out rather than keeping an
  attacker out, which is the likelier failure for a self-hosted thing:

  * **Enrollment is two steps.** The secret is issued and shown; only a code
    typed back from the phone turns it on. Collapsing them means a mistyped
    secret or a closed tab locks the account out.
  * **Ten recovery codes**, Argon2-hashed because one of them alone is the
    whole second factor, and with no I, O, 0 or 1 because they are read off
    paper by somebody already having a bad day. Accepted at the same prompt as
    a TOTP code, not behind a second link.
  * **`milsurp twofactor NAME --disable`** for when the phone and the codes are
    both gone. It bumps `token_version` too: somebody who lost control of a
    phone may have lost a session with it.

  Signing in is two exchanges. An account with two-factor gets a **200** saying
  `two_factor_required`, not a 401 — nothing has gone wrong, and a 401 would be
  indistinguishable from a wrong password to the page and to the logs. The
  throttle counter is deliberately left alone at that point: counting "the
  password was right and I have not asked yet" as a failure would lock somebody
  out halfway through their own sign-in. The code is checked only after the
  password is known good, so the response cannot be used to discover which
  accounts have it turned on.
- **Shipped** — One-time password reset links, sent by an administrator. This
  entry used to sit below as *deliberately not built*: self-service reset needs
  an unauthenticated endpoint that issues tokens to anybody who names an
  address. Admin-initiated keeps the **issuing** side authenticated, which was
  the whole of that objection, and leaves only redeeming open — which needs
  thirty-two random bytes.

  It is not new power. An admin could already set another account's password
  outright through `PATCH /api/users/{id}`; what changes is that the admin
  never learns the new one. The old flow's failure mode was "set it and tell
  them what it is", after which two people know it and it has been said aloud
  over whatever channel was to hand.

  Single use, an hour long, superseded by the next one issued for the account —
  an admin who presses the button twice because the first mail did not arrive
  must not leave two live credentials in a mailbox, the older being the one
  nobody is watching for. Hashed with Argon2, because while it is live the
  token *is* the password. Redeeming signs out every open session.

  **It does not walk past two-factor.** An account with an authenticator still
  needs it afterwards; a reset link that skipped the second factor would make a
  compromised mailbox enough to defeat it.

  When mail cannot be sent the link is handed back to the admin instead, so a
  deployment without SMTP has a working button rather than one that silently
  does nothing.
- **Shipped** — Audit log of administrative actions. User creation, edits and
  deletion, role changes, reset links issued, sites enabled and disabled, and
  sessions revoked — readable at **Audit log** in the admin navigation, with a
  filter that offers only the actions that have actually happened.

  **Three properties make it a record rather than a decoration.** It is
  append-only: nothing in the application edits or deletes a row, because a log
  somebody can tidy answers a different question from the one it appears to.
  The actor is kept twice, as an id and as a name, and the foreign key is `SET
  NULL` — deleting an account cannot erase what it did, and the row most worth
  reading is usually the one written by somebody who is no longer here. And
  recording can never break what it records: `audit.record` swallows its own
  failures, because an audit write that raised would turn "the log is full"
  into "nobody can create a user".

  A role change gets its own action so it can be filtered for, and the detail
  says `role normal -> admin` rather than "role changed" — noted before the
  edit, since afterwards there is nothing left to compare against.
- **Shipped** — Session management. Where this account is signed in, on the
  Security settings page, with per-session revoke and "sign out everywhere
  else".

  It needed the stateless token to grow a row. `token_version` retires *every*
  token at once — right for a password change, useless for closing the laptop
  you left at work without also signing yourself out of your phone — and
  nothing could answer "where am I signed in?" because nothing was written
  down. A login now writes a `user_sessions` row and the token carries its id;
  the cost is one primary-key lookup per request, beside the one already
  loading the user.

  Which session is *this* browser is labeled, because it is the first thing
  anybody looks for and signing yourself out by accident is the obvious
  mistake. "Sign out everywhere else" deliberately keeps the one asking:
  logging yourself out as a side effect of securing your account reads as the
  button having gone wrong.

  A token with no session id stays valid — one minted by a script, or issued
  before this existed. It was valid when it was handed out, and
  `token_version` is still what retires those.
- **Shipped** — The session is an `HttpOnly`/`Secure`/`SameSite=Strict` cookie
  with a double-submit CSRF token, instead of a bearer token in
  `sessionStorage` that any script on the page could read.

  The CSRF defense is the price, exactly as predicted, and it is checked in
  `get_current_user` where every authenticated route already passes. A request
  carrying an `Authorization` header is exempt, which is the same argument in
  reverse: a header has to be set deliberately and a forged request cannot set
  one. The header also wins when both arrive — explicit beats ambient, and
  anything with a cookie jar (`requests.Session`, the test client) ends up
  sending both.

  **Not "entirely" out of reach, and the difference is worth stating.** The
  login response still carries the raw token, because nothing else can obtain
  one and both scripts and the test suite need to. An XSS already running and
  able to intercept the sign-in can read that. What the cookie ends is the far
  larger exposure: a token sitting in storage for the whole session, readable
  at any moment.

  `Secure` is off in development, because it means HTTPS-only and development
  runs on plain http — a Secure cookie there is set and never sent back, which
  looks exactly like being signed out at random.

  Two things fell out of it. Signing out needs a server round trip now, so
  `POST /api/auth/logout` exists; the old sign-out only made the page forget a
  string, which a cookie ignores. And the armory's eye links navigate in the
  current tab for a reason that has now expired — `sessionStorage` was per-tab
  and a new tab landed on the sign-in screen; cookies are shared across tabs,
  so that is a preference now rather than a constraint, and the comment says
  so.

---

## 6. Testing and tooling

- **Shipped** — Recorded HTTP fixtures, so a parser can be tested against the
  markup it parses without asking the vendor. **25 of the 28 shops**, replayed
  by `backend/tests/test_recorded_scrapers.py`; the other three are listed in
  `NOT_RECORDABLE` with their reasons, and a scraper added without either fails
  the suite rather than quietly never being exercised.

  Recording happens at `ScrapeContext.get_text`, the single door every scraper
  goes through, so `scripts/record-fixtures.py` captures a whole scan without
  any scraper knowing about it. It runs the real context — robots.txt, the
  cooldown register and the politeness delay all apply — and stops through the
  application's own cancellation. It is the only thing in the repository that
  deliberately fetches from a vendor, and it is a target an operator runs.

  **The tests assert shape, never contents.** A recording is a photograph of a
  shop on one day; asserting it still sells a particular Mosin is a test that
  fails when somebody buys it. What is pinned is that listings come back, that
  each carries the key the database matches on, that no two share one, and that
  a price is absent or positive. Verified by breaking a parser on purpose: a
  one-character change to eBayonet's stock-number pattern turned four of these
  red.

  Royal Tiger is the exception that proves the seam: its catalog is drawn by
  JavaScript, so no server response contains it. Its fixture is one page the
  browser built, captured once and parsed directly by `test_royal_tiger.py`.
  Two independent guards keep it out of the replay set — the manifest's `kind`
  and the scraper's own `requires_browser` — because the first version trusted
  the label alone and the suite went off to open Chrome and fetch from the
  shop, which is precisely what these tests exist to stop.

  **It found something on the first run.** Two shops publish `$0.00` for a
  listing nobody has priced — a restricted launcher sold on enquiry, a Walther
  frame marked unavailable — and the scan stored the zero. Nothing rejected it,
  and zero is not a price: it reaches the deal comparison and the watchlist as
  the best offer anyone ever made. Fixing it took two edits, because there are
  two `parse_price` functions matching different patterns and BigCommerce
  reaches for the other one — which is itself the kind of thing only a test
  against real markup finds.
- **Shipped** — The browser is found where Ubuntu actually puts it. `apt
  install chromium-browser` reports success, installs a working browser, and
  leaves Selenium reporting "Unable to obtain driver for chrome" — because on
  Ubuntu that deb is a transitional shim for a **snap**, and the binary lands
  at `/snap/bin/chromium`, which Selenium Manager never tries. It looks for
  "chrome" and "google-chrome", and the machine has neither.

  The old message said "Install Google Chrome", which sends whoever reads it to
  reinstall the thing they already have — and did, on the production VM the
  first night the canary ran there. `browser.py` now tries a list of real
  paths, real Chrome first and the snap after, and says what it looked for when
  it finds nothing. The configuration still wins where it is set: an install
  that names its own paths has made a decision. `debian/control` recommends
  `chromium-driver` rather than the shim.
- **Shipped** 2026-09-27 — A full disk can no longer take the database down
  quietly. That evening, photographs filled the production VM's root
  filesystem (48 of its 59 GB were images, 28 of them Simpson Ltd's; the new
  WW2 Collectibles galleries were the last 1.3 GB). PostgreSQL shares that
  filesystem, could not write a checkpoint, and crash-looped for about four
  minutes. The root volume had been using only half of the 128 GB disk the
  installer gave the VM, so `lvextend -r` grew it online to 124 GB.
  PostgreSQL recovered by itself with nothing lost. Two guards came of it:
  - **Photo downloads pause** while the images' filesystem has less than
    `scraping.min_free_disk_gb` free (default 5, 0 turns it off). A photo
    that meets the floor is "resting", not failed, so no retry is spent, and
    the batch stops there. Generated images (Hunter's Lodge's flyer crops) are
    held back the same way.
  - **The canary reports low disk space** on every filesystem the application
    writes to (photographs, backups, and the database: the SQLite file, or a
    local PostgreSQL's `/var/lib/postgresql`), once per filesystem. It warns
    under 10% free or under twice the photo floor, whichever is more room, so
    the warning comes while photographs are still downloading. It leads the
    report, the subject says "the disk is nearly full", and the run exits 1.

  Found on the way: `scraping.max_photo_downloads_per_scan` was documented in
  the sample config and never read, so setting it did nothing. It is read now.
- **Shipped** 2026-09-27 — Chrome and its driver stay in step through
  `apt upgrade`. Chrome updates from Google's apt repository; a chromedriver
  unpacked into /usr/local/bin by hand does not, so every Chrome release left
  the two a major version apart. Discovery already noticed that, rejected the
  stale driver and handed the job to Selenium Manager, but Selenium Manager
  prefers a driver on PATH, even a stale one. On the production VM it kept
  using the 153 driver with Chrome 154, and every canary journal carried its
  "might not be compatible" warning instead of a download.
  `_prepare_selenium_manager` now sets `SE_SKIP_DRIVER_IN_PATH`, so Selenium
  Manager downloads the matching driver into `/etc/milsurp/selenium` once per
  Chrome release and reuses it after that. Checked on the VM: 153 from PATH
  without it, 154 downloaded with it. The hand-installed driver can stay; it
  is simply not used while it lags.
- **Shipped** 2026-09-27 — Two more false alarms, and one real cost behind
  them. The canary exited failed every morning, for two shops:
  - **Checkpoint Charlie's, "resting", every day.** Its CDN allows a few
    photographs an hour, and 306 of its 829 were still queued. Each hour the
    photo worker fetched one to three, got three 429s, and paused *the whole
    host* for an hour: 40 refusals on record. So the shop was nearly always
    resting. The canary saw it, and its evening scans began in a cooldown and
    ended partial. A single request with our agent got a 200 from the same
    address, so it was never a block, only a low limit. A refused photograph now
    pauses only that host's photo lane (the register row `<host> (photos)`). A
    refused page still pauses everything, photographs included, and clearing a
    host lifts both.
  - **GunPrime, "timeout", 96.6s against 90.** Its scraper walks both tags
    before its first listing arrives (47s in the last scan), so the probe
    cannot stop early. Like the browser shops, it now names its own clock:
    `canary_budget = 240` on the scraper.

  And the canary itself was made harder to set off:
  - **Resting is news only when the listings go stale.** A resting shop passes,
    with a note, while its last scan that read anything (partial included) is
    within three of its scan intervals or three days, whichever is longer.
    After that it fails, saying when it was last read (`excuse_resting`).
  - **A timeout or an error gets a second try**, after every other shop. One
    that answers passes with a note saying what the first try gave; one that
    fails twice is reported with both. Refusals, empty parses and rests are not
    retried: they are a policy, our parser and our own register, and none of
    them changes in a few minutes. `--no-retry` turns it off.
  - Notes are listed apart from failures in the report, under "Passed, with a
    note", so a clean morning stays clean and exits 0.
- **Shipped** — The canary stops blaming a vendor for our own politeness. A
  host the cooldown register is pacing gets a gap of up to a minute between
  requests, so two requests cannot fit in a ninety-second budget and never
  will: checkpointcharlies.com, on a 60s gap after refusing a run of photo
  fetches, was reported as a **timeout** on the first production sweep. The
  budget now grows by that gap, and a timeout on a paced host says whose
  waiting it was.

  Both of that night's failures were the same shape — the canary reporting our
  own side as a vendor fault. A monitor whose false alarms all point outward is
  one you learn to ignore, which is the failure that matters most for something
  meant to be read once a night.
- **Shipped** — A nightly canary against every enabled site, which fails loudly
  when a vendor stops answering *or* when its markup moves. `milsurp canary`,
  `make canary`, and `milsurp-canary.timer` at 10:10 UTC (06:10 until 2026-11-16).

  The probe is the real scrape, stopped after three listings. A scraper is a
  generator, so consuming three and breaking closes it where it stands — which
  exercises robots.txt, the session's identity, the politeness delay, the
  catalog fetch and the parser for about a page of work per shop. Twenty-seven
  shops took 100 seconds. It writes nothing: a canary that stored listings
  would be a scan, and an abandoned scan de-lists everything it never reached.

  The early stop only helps a scraper that yields as it reads. Royal Tiger
  drives all of its sections through Chrome and collects them into a dict
  *before* its first yield, so a probe there cannot reach listing one until the
  whole grid pass is done — 507s measured, against real scans of 512–572s. It
  gets its own 720s budget and the unit gets 2G rather than 768M, because a
  canary killed by its own stopwatch or its own cgroup reports a working site
  as broken, and nothing teaches somebody to ignore an alarm faster.

  Five verdicts rather than one "failed", because the repairs are different
  files. `REFUSED` is a conversation with the vendor — an address, an identity,
  a rate. `EMPTY` is our parser being wrong about their page. `RESTING` is our
  own cooldown register. `TIMEOUT` and `BROKE` are the rest.

  Why it earns a place at all: the failure is silent. A vendor that starts
  refusing us and a vendor whose markup moved both end in a scan that stores
  nothing, and that is indistinguishable from a shop with empty shelves. Six of
  the twenty-eight answer 403 to a request they dislike, and one datacenter IP
  earned it from all six at once.

  The first sweep found two real problems nothing else had reported, both since
  fixed:

  **The cooldown sawtooth.** `checkpoint-charlies` had failed three days
  running, at `refusals=8` where every refusal sets the one-hour ceiling. The
  cause was that a success *deleted* the register row outright, so eight
  refusals of accumulated evidence were erased by one photograph arriving — and
  the pace learned from a 429 lived in a per-process dict, so the next
  `fetch-photos` opened at full speed and was refused within the second. Now a
  success decays the count by one and lifts only the pause, and `pace_for()`
  turns whatever is left into a gap every fetcher honors, across processes.
  That is the half of "the pace a scan learns used to die with the process"
  that the original stop/go register never covered. Recovery went from never to
  about a minute.

  **robots.txt answering 403.** `hunters-lodge` keeps its whole catalog in one
  flyer image on `static.wixstatic.com`, which answers 403 to `/robots.txt`
  permanently — so the flyer could never be fetched, masked only because the
  unchanged-flyer short circuit returned before trying. 401 and 403 now mean
  "no readable rules, so none to honor", per RFC 9309 §2.3.1.3, instead of "off
  limits for now". This is the second time that reading cost listings: one
  Cloudflare 403 on J&G Sales had already de-listed 64 of them.

  After both, 26 of 27 answer, and the 27th recovers on its own inside a minute.
- **Fixed** — `scripts/security.sh` reporting a network outage as a
  vulnerability. `npm audit` exits non-zero both for "you have vulnerabilities"
  and for "I could not reach the registry", and the script read the second as
  the first — failing the scan with *"npm audit found vulnerable packages"*
  over a report file that said `audit endpoint returned an error` in as many
  words. Told apart on the message now, and reported as skipped, which is what
  the script's own header already promises for a tool it cannot run. A scan
  that cannot reach its data has not found anything, and saying it has teaches
  people to ignore the real ones.
- **Fixed** — A browser failure on production that diagnosed itself as the
  wrong thing. Royal Tiger reported *"Service /snap/bin/chromium.chromedriver
  unexpectedly exited. Status code was: 46"*, and the message that followed
  named six search paths and two config keys — every one of which was already
  correct. The browser was found and correctly paired with the only driver that
  can drive it.

  A snap is not an ordinary executable: `snap-confine` builds the sandbox
  first, using privileges it takes from file capabilities, and
  `NoNewPrivileges=true` in the shipped unit is precisely a promise that no
  executable ever will. `RestrictNamespaces=true` denies the mount namespace
  the sandbox is made of, and `SystemCallFilter=@system-service` covers neither
  `mount` nor `pivot_root`. Three independent directives, any one of them
  fatal.

  So the two cannot both be right, and the hardening is the half worth keeping
  — a scraper runs a stranger's JavaScript and is the last process on the
  machine that should be able to escalate. The fix is a non-snap browser, which
  needs no configuration at all. What shipped is the *diagnosis*: the process
  reads `NoNewPrivs` from `/proc/self/status`, and when the only browser found
  is under `/snap/` it says so, names the directives, and says plainly that
  nothing in `config.yaml` can bridge it.
- **Fixed** — The same afternoon lost twice, to the same file. With the snap
  ruled out and Google Chrome installed from its `.deb`, Royal Tiger still
  broke: *"Service /usr/bin/chromedriver unexpectedly exited. Status code was:
  1"*, with a real driver sitting unused at `/usr/local/bin/chromedriver`.

  On Ubuntu `/usr/bin/chromedriver` is a shim for the snap — **which the
  module's own comment had said for months** while the preference list below it
  still reached for that path first. The knowledge was in the prose and not in
  the code.

  Two fixes, because the ordering alone would only have moved the trap. The
  packaged Chromes now try `/usr/local/bin/chromedriver` first: that is where an
  administrator puts something on purpose, and on this question their deliberate
  act outranks whatever apt left behind. And a snap driver is skipped outright
  for a browser that is not itself a snap — `is_snap_driver` resolves symlinks
  into `/snap/` and reads the small wrapper scripts that exec it, stating the
  module's founding invariant once in code rather than trusting it to the order
  of a dictionary. Anything unreadable or large is taken at face value, since a
  false "this is a snap" would hide a working driver, which is the worse
  mistake of the two.
- **Shipped** — Email when a *scan* fails, not only when the nightly canary
  does. `app/services/scanalerts.py`, hooked into the one place every run is
  closed out, after the commit — a message describing a scan that was then
  rolled back would be worse than no message.

  The canary probes every shop at 06:10 and mails what it finds, which covers a
  vendor changing its markup. It is a separate probe, though, and that left two
  gaps: a scan dying at 02:00 waited four hours to be noticed, and the canary
  stops after three listings, so a failure on page nine — a pagination change, a
  detail page that started 404ing — passed it while every real scan failed.

  **A change of state, never a standing condition**, which is the whole
  discipline and the reason it is worth having. A site broken for a fortnight
  must not mail every night for a fortnight: by the third night it is a rule in
  somebody's mail client and by the fifth the next real failure lands in the
  same folder unread. So the question asked is not "did this scan fail?" but
  "is this different from last time?" Recovery is reported for the same reason
  failure is — somebody told a shop went quiet is owed the sentence saying it
  came back.

  Three verdicts that deliberately say nothing. `PARTIAL` is some pages or
  images failing while the catalog came through, which is a warning on the
  scan's own record and not a vendor gone quiet. `CANCELED` is an administrator
  pressing stop, and it does not count as the previous verdict either — or a
  cancel between two failures would make the second look like news. And a
  first-ever scan that *works* is not news: nobody needs telling that a thing
  did what it was installed to do.

  Never raises. Alerting that can break a scan turns every mail outage into a
  scraping outage, and the failure it reports is its own.

  **A failure has to last before it is mailed** (2026-10-01). Checkpoint
  Charlie's rate limit refused a scan most days and the retry an hour later
  worked, so the change-of-state rule mailed "stopped scraping" and "scraping
  again" in pairs nearly every day — the same noise it exists to prevent. A
  failed scan now only records when the shop started failing
  (`sites.scan_failing_since`, migration 0055). The scheduler mails "stopped"
  once that has lasted `scheduler.scan_alert_grace_minutes` (default 180) and
  the shop is still failing, saying how many scans failed and quoting the last
  error. A healthy scan clears it, and says "scraping again" only to people who
  were told it stopped. A blip that recovers inside the grace says nothing at
  all, and a disabled shop is not reported.
- **Fixed** — CodeQL #41, *clear-text logging of sensitive information*, High,
  `services/audit.py:98`. The line is `log.exception("Could not record audit
  event %s", action)`, and the "sensitive information" was the action name —
  because one of them was `USER_PASSWORD_RESET = "user.password_reset_sent"`.

  **The third tool to read that constant as a credential.** Ruff's S105 and
  bandit's B105 had both flagged it, and both had been suppressed inline for
  months; CodeQL simply found the same name by the same heuristic and followed
  it to a logging call. No password was within reach of any of them: the value
  is the name of something that happened.

  So the constant is renamed to `USER_RESET_LINK_SENT` / `user.reset_link_sent`
  — named for what it is, a link being mailed, rather than for the thing the
  link eventually lets somebody change. **Verified locally rather than
  assumed**: with the two suppressions deleted and the old name restored, ruff
  and bandit each flag it again; with the new name and no suppressions, both
  fall silent. That is the heuristic identified directly, which is as close to
  running CodeQL as this machine gets. Migration 0033 rewrites the rows already
  written so the action has one spelling, and the audit page keeps a label for
  the old string for a database restored from an older snapshot.

  A test now walks every upper-case string constant in the module and fails on
  any that reads as a credential, so the next action somebody adds cannot
  quietly bring the problem back.

  The same pass removed a flag argument that put a password-named value on the
  path into the audit log: `_what_changed(..., password_set: bool)` used it
  only to append a constant string, so the caller appends it instead. A boolean
  is not a secret, but a static analyzer is right to look twice at that shape.
- **Shipped** — Visual regression tests: `make test-visual`, and a `visual` job
  in CI. Ten pages on desktop and three on a phone are compared with baselines
  under `frontend/tests/visual/baselines/`. They are the same kind of pages
  `make screenshots` takes, but in their own suite: the README images are
  retina marketing shots that change whenever someone wants a better picture,
  and a baseline has to change only when the page does.

  Two things make the comparison stable enough to trust:
  - **The browser runs in the official Playwright container**, pinned to the
    installed version, so a laptop and CI render the same fonts.
  - **Every date is fixed.** The sample data is dated back from a fixed moment
    (`seed_demo_data.py --now 2026-09-01T15:00:00Z`) and the browser clock is
    set to match. The moment is in the past on purpose: the server's clock is
    not frozen, and anything it works out from the real date only moves one
    way.

  Measured before shipping: two back-to-back runs came out identical. A 1px
  letter-spacing change on card titles failed the two inventory pages (1-2% of
  pixels against a 0.2% allowance) and nothing else.

- **Shipped** — Raise the coverage floors. **Backend 65% → 83%** against a
  measured 88.0%, **frontend 65% → 76%** statements and 77% lines against
  81.2% and 81.9%, with branches 50% → 70% and functions 55% → 73%.

  **Raised again, September 2026, after a push to 80% on every frontend
  axis:** statements 88.8%, lines 89.5%, functions 86.1%, branches 80.4%,
  reached with new end-to-end tests for Security, Email digest, Request
  access, Saved searches, Backups, the Sites cadence and the price slider --
  which turned up a real bug, a slider bound that rounded back to the floor
  and could not be cleared. Floors are now statements 85, lines 86, functions
  83, and branches **80 exactly**: that one is held at the goal rather than
  under it, so a change that adds untested branches fails until it is tested.

  The suite had been sitting twenty-three points above its own gate, which
  means a floor that number could not fail anything short of deleting a
  module. Each is now set a few points under the measured figure: far enough
  not to fail a new module that is honestly thinner than the average, close
  enough that a real regression cannot pass. A gate two dozen points below
  reality is not a gate.
