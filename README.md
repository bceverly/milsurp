<div align="center">

<img src="marketing/images/logo.svg" alt="Milsurp Monitor" width="88" height="88">

# Milsurp Monitor

**Track military surplus firearm listings and price history across every vendor
site, from one place.**

[![Backend coverage](marketing/images/coverage-backend.svg)](#testing)
[![Frontend coverage](marketing/images/coverage-frontend.svg)](#testing)
[![License: BSD 3-Clause](https://img.shields.io/badge/license-BSD--3--Clause-1B4B8F.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14-0A2240.svg)](https://www.python.org/)
[![React 18](https://img.shields.io/badge/react-18-0A2240.svg)](https://react.dev/)

</div>

---

Collector-grade surplus turns up on a dozen different dealer sites, each with
its own layout, its own idea of pagination, and no notification when something
new appears or a price drops. Milsurp Monitor crawls them all on a schedule,
keeps a full price history for every listing, and emails you a digest of what
changed — filtered to the sites you care about and capped so it stays readable.

## Contents

- [What it does](#what-it-does)
- [Screenshots](#screenshots)
- [How it works](#how-it-works)
- [Quick start (development)](#quick-start-development)
- [Production install](#production-install)
- [Configuration](#configuration)
- [Make targets](#make-targets)
- [Adding a vendor site](#adding-a-vendor-site)
- [Testing](#testing)
- [Security](#security)
- [Project layout](#project-layout)
- [Roadmap](#roadmap)

---

## What it does

### Crawling

- **Pluggable scrapers.** Each vendor is one class; scheduling, admin controls,
  price history, images and digests are all site-agnostic.
- **Handles hostile pagination.** The Royal Tiger scraper copes with infinite
  scroll, "Load More" buttons that are absent from the DOM until scrolled near,
  and classic `page/2/` URLs — sometimes three of them on the same site.
- **Reads vendors that publish no catalog at all.** Hunter's Lodge advertises
  in a magazine and posts a scan of the page; every product it sells that month
  is inside one picture. That site is read by OCR — the page is cut into panels
  along its own printed rules, each panel is read separately, and every listing
  carries a crop of the flyer it came from. It checks whether the flyer has
  changed before doing any of that, so an unchanged month costs one request —
  which is why it is checked daily. **A new flyer is mailed the day it is
  read**: every reader gets one email listing the whole ad, once per flyer
  (`app/services/flyer_alert.py`), unless their digest settings leave the site
  out. **A price the OCR was unsure of is not recorded**: below confidence 80
  it is withheld, the listing reads "call for price", and the scan finishes
  PARTIAL with the figure it read, for somebody to check against the flyer.
- **Parts kits, not parts.** Three vendors are read for their kits rather than
  their guns. A vendor section called "parts kits" is not taken at its word —
  the listing has to corroborate it — because the alternative is 465 solenoids
  and feed trays arriving as collectible firearms. See
  [If the vendor sells parts kits](#if-the-vendor-sells-parts-kits).
- **Police surplus is its own Type.** Departments trade their duty weapons in by
  the lot and dealers sell them as a named section — Glock 22s, 870 Police
  Magnums, AR-15 patrol rifles. It is not military surplus and it is the same
  question, so it gets its own bucket rather than being scattered through
  Rifles and Handguns. A listing earns it from the vendor saying so — in a
  trade-in section, or in its own title ("Police Trade In Glock 22", "LE
  Trade-In", "Police Turn-In", "Police Surplus") for a vendor without one — and
  never from a police *marking*, which a Swiss police Luger or a Colt Police
  Positive carries without having been traded in by anybody. A PD Trade Glock 22
  is mechanically the same object as any other Glock 22. The underlying
  `is_pistol` still says handgun, because it is one — only the filter's bucket
  changes.
- **A background scheduler** runs each site on its own cadence. An admin can
  disable a site, change its frequency, start a scan immediately, or cancel one
  mid-flight. **Scan now** and **Stop** are both on every site card at all
  times, disabled rather than absent when they do not apply: they used to swap
  places, which made Stop unfindable the moment a scan was not running and let
  the next button along inherit its position.
- **The Sites page also says what is *not* here yet.** Under the working
  vendors is a **Coming soon** list, from `app/scrapers/planned.py`, and each
  card names what is standing in the way — a platform nothing here speaks, a
  catalog with no entry URL, a door that will not open. Registry rows, not
  database rows: nothing on that list has an id, a history or a schedule, so it
  cannot land in a count or a scheduler pass. A vendor that was measured and
  turned down is not on it, because refusing one is a decision and listing it
  as "coming soon" would quietly reverse it.
- **Idempotent by design.** A re-scrape updates rows in place rather than
  duplicating them, keyed on a stable per-site identifier.

### Data

- **Price history in its own table.** Prices are not a column that gets
  overwritten — every change is an observation, so you can see a listing's whole
  price arc. A row is written only when the price actually moves, so the table
  stays proportional to real changes rather than to scan count. The listing
  page charts that arc on a time axis against guns like it: the same model's
  (or caliber's) weekly median and tenth-to-ninetieth band.
- **Structured fields inferred from prose.** Caliber, country of origin,
  manufacturer, bore condition and rifle-vs-handgun are derived from listing
  text with rules built by watching real vendor listings.
- **De-listing is tracked**, not deleted: an item that disappears is marked
  inactive with a timestamp, and reappears with its original "first seen" date
  intact.

### Photos

- **Two resolutions, generated locally** during the scan: the original plus a
  640px thumbnail (typically a 10x size reduction). Grids request the thumbnail,
  the detail view requests the full image.
- **Full galleries**, not just the grid thumbnail — a firearm usually has
  several photos and they only exist on the product page.
- **Stored outside the web root**, mode 0700, served only through an
  authenticated endpoint.

### People

- **Two roles.** *Admin* can do everything including managing accounts; *normal*
  can browse listings and configure their own digest.
- **Argon2id password hashing** with a server-side pepper; a password change
  revokes every issued session token.
- **Per-user email digests**: choose the frequency, which sites, whether to
  include new listings and/or price reductions, and a **required per-site cap**
  so one big scan cannot produce a hundred-item email. Saved searches ride in
  the same email, each with its own cap.

### Browsing

- Keyword search across titles **and** captured descriptions, with multi-term
  matching and quoted phrases — **substring** matching, so "1911" finds an
  M1911A1 and "303" finds a .303 British. Backed by a trigram index on both
  engines (`pg_trgm` on PostgreSQL, FTS5's trigram tokenizer on SQLite), which
  makes it 4.5-6x faster overall without moving a single answer.
- Faceted filters: site, category, caliber, country, manufacturer, type,
  availability, "reduced only". Each facet can also **remove** what is ticked
  instead of choosing it: "Remove from Filter" at the top of the facet turns
  its checkboxes red, the results become everything *but* those values, and
  the pill above the results reads "Not model: Rough Rider" in red. A listing
  with no value for that facet is kept unless "Unknown" is among the removed.
- **Concealed carry**: compact and subcompact handguns in 9mm, .40 S&W,
  .45 ACP, .380 ACP, .32 ACP, .25 ACP and .22 LR, and the small revolvers;
  **10mm Auto and 5.7x28mm count at any size**, since nearly every gun in
  either is full-size.
- **Collector details: import marks, matching numbers, the finish, and the
  stated condition.** For surplus these set the price more than the model does,
  and the vendors say which is which in prose. Each is read out of the
  listing's own words (`app/services/traits.py`), filtered on in the rail under
  **Condition** and **Collector details**, and shown on the listing page with
  the vendor's sentence quoted under it — "All matching" read out of "matching
  numbers except the bolt" would be a claim they never made, and the quote is
  how a reader can tell. Denials ("not import marked"), hedges ("may have been
  refinished"), prose about the model rather than this gun, and a refinished
  *stock* are all left unread rather than misread. The condition grade comes
  from a sentence about the whole gun — "overall condition is very good" —
  never from the `condition` column, which holds bore grades. Measured over
  9,970 active firearms: 2,684 import-mark readings, 3,557 on the numbers,
  1,947 on the finish, 1,858 overall grades.
- **Price range as a shape, not two boxes.** A log-scaled histogram of what the
  current results cost, with two handles over it and the number boxes kept
  beside them. Logarithmic because the catalog runs from a $2 clip pouch to a
  $750,000 Gatling gun, and on a linear axis every listing but a handful is in
  the first column. The histogram deliberately ignores the price filter itself
  — shaped by its own setting it would redraw as the slice you chose, leaving
  nothing to widen back towards.
- Filter state lives in the URL, so a view can be bookmarked and shared.
- **Saved searches.** Name the filters you have set, run them again from a list,
  and optionally have their results mailed with your digest — capped at a number
  you choose per search, in the sort order the search was saved with, linking to
  the item page rather than straight out to the vendor. The saved query *is* the
  browse URL, so running one is a link and there is no second search
  implementation to drift. **Send now** mails one search on demand, without
  disturbing the daily digest's schedule or its watermark.
- **Want lists.** A saved search with **"Alert me the moment one appears"** on:
  its price ceiling is the target, and each listing that comes to match it —
  newly listed, reduced into range, or back in stock — is emailed and pushed on
  the scheduler's next tick, once per listing. Switching it on does not mail
  the backlog: only what changes from then on is news. See
  `app/services/wantlist.py`.
- **Wishlist.** Add a listing to see what it would cost delivered to your
  dealer — price, the shop's shipping, and your transfer fee unless it is
  C&R-eligible and you hold a C&R license — against what the same model is
  worth, with a profit or loss on each gun and grand totals for the list. Add
  from the cart on any browse card; sort the list, set a budget, export it as
  CSV, and move a gun to your collection with "Bought it". Optional alerts
  email and push the moment a wishlist gun sells, comes back, or changes
  price, and the digest carries the same news. See
  `app/services/wishlist.py`.
- **Watchlist.** Star a listing to hear when its price moves or it sells, and
  optionally name the price you would pay. A target is a promise to stay quiet:
  with one set, only a price at or below it is mailed — a rifle drifting $900 →
  $925 says nothing to somebody waiting for $700 — while a sale is always worth
  hearing, because that is about whether there is still a rifle. What counts as
  news is defined once and used by both the digest and the page, so the two
  cannot disagree about whether something happened.
  A watch can also ask to be **emailed as soon as a scan finds** its target
  reached, rather than waiting for the next digest — opt-in, and only where a
  target is named. Watched listings are also re-read **every two hours** from
  their own product page, well ahead of their site's daily catalog scan, so the
  price the alert reads is a recent one. Twenty-two of the twenty-eight shops
  publish a price this can read — schema.org, Open Graph, Shopify's per-product
  JSON or WooCommerce's own markup — and the rest are skipped rather than
  guessed at, keeping the freshness their scan gives them.
  That alert keeps its own watermark, and it is the *price* it last reported
  rather than a timestamp: it fires between digests, so without a memory of its
  own it would repeat itself on every scheduler tick, and remembering a price
  means a vendor who reverts and re-drops has genuinely done something worth a
  second email.
- **Market.** What each kind of gun is being asked for across every shop at
  once, by caliber, country or maker, at `/market`. The detail page answers "is
  this a good deal?" for one listing; this answers it before you have a listing
  in front of you. The typical price is a **median** (one dealer with two
  hundred cheap parts kits drags a mean), the spread is the **tenth to
  ninetieth percentile** (one mislabeled $750,000 Gatling gun sets the maximum
  for .45-70 and says nothing about the ones anybody will buy), and it is
  **firearms only** by default, because a caliber's listings mix $600 rifles
  with $40 bayonets. Every band says how many shops it came from and what share
  the largest holds — most of them are one dealer, and a median from one shelf
  is that shop's pricing rather than the market's.
  Below the prices, **how fast they sell**: median days on the shelf by model
  or caliber, from listings we watched both arrive and leave (sold, or taken
  down). One already listed when its shop was first scanned is left out,
  because its time there is only an "at least". Sale dates are recorded from
  migration 0039 on, so this starts thin and fills in.
  Between the two, **what they left the shelf at**: the last asking price of
  guns a shop marked sold or took down, by model or caliber, with the same
  sample floor and one-shop warning. It is labeled an asking price because it
  is one — no shop publishes what a gun went for — but it is better evidence
  of where the market clears than the shelf, which over-represents whatever has
  not sold. A listing's page carries its model's figure under the price
  spectrum.
- **What it costs delivered.** A firearm's page shows its price plus the shop's
  firearm shipping plus your dealer's transfer fee, and a card or row shows the
  sum. The shipping is the shop's own figure, read off its policy page and
  declared on its scraper with that page's address; an administrator can
  override it on the site's page. Only nine of thirty-nine shops state a flat
  firearm charge (surveyed 2026-09-30) — the rest calculate it at checkout —
  so a total missing a part says "at least" and names the part, rather than
  treating shipping as free. The transfer fee is the lowest among your FFL
  dealers, and the listing names which dealer it is.
- **The maker's page.** A listing of a gun still in production carries one
  more button beside the shop's: the model's own page on its maker's site, or
  a search of that site for it when nobody has recorded the page yet. Which
  models count as still made, and each maker's website, are kept in the
  armory.
- **Which version it is, and what it costs new.** A gun still in production
  is narrowed from its title — caliber, then barrel length, then finish — to
  the version of the model it is, or the few it could be, each with the
  maker's MSRP where the armory has it. Where gun.deals lists that exact
  product (by UPC or part number, never by name), the listing adds the lowest
  in-stock new price, how many stores have it, how far under new this one
  is, and a link to the page the price came from. Asked hourly, at most once
  a day per version, and only for versions with a listing for sale.
- **Capacity and frame size.** A gun's capacity, as the listing states it or
  as its model's standard capacity (the full magazine, not the restricted
  ten), and a handgun's frame size, both on the listing page and searchable
  from the Inventory rail.
- **When it was made.** A listing shows its serial number, where the
  listing labels one, and the year the gun was made: as the listing states it,
  quoted; or from a published serial table, naming its source; or else placed
  by its serial between this model and maker's listings that state theirs,
  shown as "about 1943–1944" with the two it fell between. A model whose
  serials restart every year is never placed. The tables are edited on the
  Armory's Serial tables tab and shipped in the armory file. The Inventory
  rail searches by **Year made** ("1943", "1940-1945", "pre-1899"), and the
  C&R line goes by the year made where the shop says nothing.
- **Antique (pre-1899).** Every firearm listing says whether it was made in
  1898 or earlier, beside its C&R line: from the year it was made or a
  published serial table first, then the shop's own word ("Antique, no FFL
  required", "Pre-1899 Antique"), then any other year. The browse rail
  filters on it, saved searches included. See `app/services/antique.py`;
  `cli.py antique-backfill --recompute` re-reads stored listings after the
  rules change.
- **Wikipedia.** A small link beside the maker's and the model's names on a
  listing, when the armory has an article for either. Articles are proposed
  by `cli.py armory wikipedia` and accepted or rejected on the Armory page.
- **What it costs to shoot.** "Ammunition information" on every caliber in
  the Armory and beside a listing's caliber: the bullet's diameter and
  weights (from the cartridge's Wikipedia article), what a round of factory
  ammunition costs — the cheapest box at each weight, box price over rounds,
  from Ammo.com or, for the cartridges nobody else loads, Milsurp Munitions —
  whether Lee Precision makes dies for it, and what it costs to reload one
  round: a bullet at the caliber's diameter, a new case, a primer of the size
  its article names and a charge of the powder entered for it on the
  caliber's dialog, each from Graf & Sons. Refreshed
  daily, weekly or every two weeks (an administrator's choice on Site
  settings, weekly by default), where there is also a button for each part —
  the Wikipedia facts, the reloading prices and the ammo prices — and one to
  update all of them.
- **FFL dealers.** The dealers who will receive a gun for you, at `/dealers`:
  name, address, website and transfer fee, each entered by hand. Every
  delivered price — on a listing and on the wishlist — uses the lowest fee on
  the list, and the table marks that dealer.
- **Collection.** What you own, what you paid, and what each is worth now, at
  `/collection`. Each gun is matched to an armory model from its title and
  valued against that model's listings — what they left the shelf at where
  there is a sample, what they ask now where there is not — and against those in
  the same condition where there are enough. A gun matched to no model says it
  cannot be valued rather than borrowing a caliber's median. **I bought this**
  on a listing adds it filled in; **Download** gives the spreadsheet an insurer
  asks for. There is deliberately no serial-number field.
  **For your guns** lists ammunition, clips, parts and accessories for sale that
  fit what you own, and the digest carries the new ones. The collection's
  **worth is charted week by week**.
- **Shops.** How each dealer behaves, at `/shops`: guns for sale, which day new
  stock lands, price against the *other* shops' listings of the same models,
  how fast stock sells, and whether it cuts prices. A listing at a shop with a
  habit of cutting says so: "**usually by about 10% around day 18; this one is
  on day 12**".
- **Monthly market report.** Opt-in on the Email digest page: which models got
  cheaper, dearer or scarcer, and which sold fastest, over the last month.
- **Hot deals.** The Market's answer applied to the shelves, at `/hot-deals`:
  the listings priced well below what the same gun usually sells for, split
  into Rifles, Handguns and Police surplus. A pass over the whole catalog runs
  every 8 hours (an administrator sets the cadence and the thresholds on Site
  settings) and every row carries its own evidence — what the gun usually costs, how many are
  listed, across how many shops — because a discount with nothing behind it is
  a marketing claim. The rule has a **ceiling** on the discount as well as a
  floor, and that is the part that matters: past about two thirds below the
  median a listing has stopped being the same object as its peers, and without
  the ceiling the page opens with a $25 Luger sear. Every reader is subscribed
  to all three categories by default and is mailed what they have not seen, with
  the **price** they were told as the watermark, so a listing that drops again
  comes back round. See [Hot deals](#hot-deals).
- **"What changed".** A week in review of the whole catalog, at `/changes` and
  open to every signed-in user — and deliberately not the email digest. That
  one is a shopping list: your sites, your price floor, capped so it fits in a
  preview pane. This is the other question, *what happened*, and it has the
  same answer for everybody. It carries the three things the digest cannot:
  **what left** (a digest is about arrivals, so a listing that sold or was
  taken down is invisible in it, and that is half of a week), **which shops
  were quiet** (every enabled site is in the table whether or not it had news,
  because a shop that reported nothing is either a slow vendor or a broken
  scraper and nothing else puts those two side by side), and **what the catalog
  learned** — calibers, countries and makers whose earliest listing anywhere is
  inside the window, which is new stock, or a classification rule that has
  started matching something it should not.
- **Notifications on a device**, as an alternative to email for a watch alert —
  the one thing this application sends that is worth interrupting somebody for.
  Per device, not per account: the same person on a phone and a desktop turns it
  on twice. Push runs alongside the email rather than replacing it, and **either
  channel counts as delivered**, which is what lets an installation with no SMTP
  be told about a price at all. Written against RFC 8291 and RFC 8292 with
  `cryptography`, rather than adding `pywebpush` for the Debian package to
  vendor — and cross-checked in the tests against `http_ece`, an independent
  implementation, because a round trip against ourselves would agree with
  whatever we had misread.
- **Two-factor authentication.** Optional per account, TOTP, so an attacker
  with the password still does not have the six digits. Ten single-use recovery
  codes are shown once when it is turned on, and
  `milsurp twofactor NAME --disable` is the way back in when the phone and the
  codes are both gone. Implemented against RFC 6238 in the standard library —
  checked against the RFC's own test vectors — rather than adding a dependency
  the Debian package would have to vendor.
- **One-time password reset links.** An admin sends one from the Users page;
  the person follows it and chooses their own password, which the admin never
  learns. Single use, expires in an hour, superseded by the next one, and it
  does not bypass two-factor.
- **Responsive**: a two-column grid and a slide-in drawer on a phone, a fixed
  sidebar and multi-column grid on a desktop.
- **All times stored UTC**, rendered in the viewer's own timezone.

## Screenshots

> Regenerate these at any time with `make screenshots`.

| | |
|---|---|
| ![Inventory](marketing/images/screenshot-inventory.png) | ![Item detail](marketing/images/screenshot-item-detail.png) |
| **Inventory** — faceted search across every site | **Item detail** — gallery, structured facts, price history |
| ![Sites](marketing/images/screenshot-sites.png) | ![Mobile](marketing/images/screenshot-mobile.png) |
| **Sites** — status, cadence, scan-now, drill-down | **Mobile** — the same app on a phone |

## How it works

```
          ┌──────────────┐   scheduler tick        ┌──────────────────┐
          │  Scheduler   │────────────────────────▶│  Scraper (per    │
          │  (thread)    │                         │  vendor site)    │
          └──────┬───────┘                         └────────┬─────────┘
                 │ digests due                              │ listings
                 ▼                                          ▼
          ┌──────────────┐                          ┌──────────────────┐
          │  Digest      │                          │  Scan service    │
          │  (SMTP)      │                          │  upsert · prices │
          └──────────────┘                          │  de-list · photos│
                                                    └────────┬─────────┘
                                                             ▼
   React SPA  ◀──── FastAPI (JWT) ◀────────────────  SQLite + image store
```

- **Backend** — FastAPI, SQLAlchemy 2.0, Alembic, uvicorn. One process: the
  scheduler runs on a background thread, scans on a small worker pool.
- **Frontend** — React 18 + Vite, no UI framework. Served by the Python app in
  production; Vite's dev server proxies to it in development.
- **Database** — SQLite in WAL mode. Right for one machine and a dozen sites;
  PostgreSQL is on the roadmap for when that stops being true. WAL lets readers
  work while a scan writes, but SQLite still has only one writer, so a scan
  commits at least every couple of seconds and never holds the write lock across
  a network wait. If a request loses the race anyway it is answered **503 with a
  `Retry-After`**, not 500: nothing is broken and it will work a moment later.
- **Schema** — created and evolved **only** by Alembic, including on a brand new
  install, so a fresh database and an upgraded one are built by the same steps.

## Quick start (development)

**Requirements:** Ubuntu/Debian (or macOS), Python 3.12+, Node 20+, Tesseract
(for the one vendor whose catalog is a scanned image; the rest work without
it), and Google
Chrome or Chromium if you want the browser-driven scrapers.

```bash
git clone https://github.com/bceverly/milsurp.git
cd milsurp

# Installs system packages (prompts for sudo), creates .venv, installs Python
# and npm dependencies, installs the security scanners (semgrep, pip-audit,
# gitleaks, snyk), downloads the Playwright browser, generates config.yaml with
# fresh secrets, and installs the git hooks.
make install-dev
```

Then set an admin password and start it:

```bash
$EDITOR config.yaml        # set admin.password (12+ characters)
make init                  # create the database, seed sites and the admin account
make start                 # builds the UI and prints the URL
```

`make start` prints something like:

```
  ▲ Milsurp Monitor is running
    http://localhost:8730
    PID 12345 · logs: server.log · stop: make stop
```

The port is chosen dynamically — if 8730 is busy it takes the next free one in
the configured range, so a busy port never blocks a start.

```bash
make start         # also stops a running instance first, so it is a restart
make stop          # stop it
make status        # is it running, and where
make logs          # follow the log
```

`make start` rebuilds the frontend when its sources have changed, and only
prints the URL once `/api/health` actually answers — so a successful line means
the app is genuinely ready, not merely launched.

### Getting some data

**Scanning is off by default** so a fresh install does not start crawling vendor
sites the moment it boots. Run one by hand:

```bash
make scan site=empire-arms     # a fast, HTTP-only site — good first run
make scan                      # every enabled site
make sites                     # what is registered, and when it last ran
```

Turn the scheduler on in `config.yaml` (`scheduler.enabled: true`) when you are
ready for it to run on its own.

### Hot reload

```bash
make dev     # API with --reload plus the Vite dev server; open :5173
```

## Production install

Tested on **Ubuntu 26.04 LTS**. The installer creates a dedicated service
account, lays out `/etc/milsurp`, installs to `/opt/milsurp`, builds the
frontend, and registers an nginx site and a systemd unit.

```bash
git clone https://github.com/bceverly/milsurp.git
cd milsurp
sudo scripts/install-production.sh
```

Then:

```bash
# 1. Set admin.password, your SMTP details and public_url.
sudo -e /etc/milsurp/config.yaml

# 2. Seed the database.
sudo -u milsurp env MILSURP_ENV=production \
  /opt/milsurp/.venv/bin/python /opt/milsurp/backend/cli.py init

# 3. Point DNS at the machine, then get a certificate.
sudo scripts/setup-letsencrypt.sh

# 4. Start it.
sudo systemctl start milsurp
sudo systemctl status milsurp
sudo journalctl -u milsurp -f
```

**What you end up with**

| | |
|---|---|
| App | `127.0.0.1:8730`, loopback only |
| nginx | TLS on **443**, port **80** → 301 → 443 |
| TLS | Let's Encrypt, auto-renewing via `certbot.timer` |
| Database | `/etc/milsurp/milsurp.db` (mode 0640) |
| Photos | `/etc/milsurp/images` (mode 0700) |
| Service | `milsurp`, hardened systemd unit, restarts on failure |
| Timers | `milsurp-prune.timer` 04:20 (orphaned images), `milsurp-canary.timer` 10:10 UTC (shops still answering) |
| Logs | `journalctl -u milsurp` |

The nginx config ships with TLS 1.2/1.3 only, HSTS, a strict CSP, OCSP stapling
and rate limits on the sign-in and access-request endpoints. Upgrades re-run
`scripts/install-production.sh`, which is safe to run repeatedly; migrations are
applied by `scripts/dbupdate.py`.

**Behind a proxy on a VM** (how the production instance runs: HAProxy on the
host terminates TLS and forwards to nginx on port 80 of a KVM guest), use
`deploy/nginx/milsurp-behind-proxy.conf` and close everything else at the
guest's firewall:

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp                                          # ssh, keys only
sudo ufw allow from 192.168.122.0/24 to any port 80 proto tcp  # the host's HAProxy
sudo ufw enable
```

`192.168.122.0/24` is libvirt's default network; use whatever subnet the host
reaches the guest on. The chromium snap the browser-backed scrapers use pulls in
the `cups` snap, whose print server listens on every interface. Nothing here
prints, so switch it off: `sudo snap stop --disable cups`. Disabled rather than
removed, because snapd reinstalls it the next time chromium refreshes.

### Database migrations

One script, used identically in both environments:

```bash
make migrate                  # development
scripts/dbupdate.py           # production (run it directly)
scripts/dbupdate.py --status  # current vs head revision
scripts/dbupdate.py --check   # exit 1 if anything is outstanding (for CI)
```

It resolves the database exactly as the app does, creates the file and its
parent directory with correct permissions if needed (SQLite), and applies the
Alembic chain. Every migration is written to be idempotent, so re-running is a
no-op.

### Two engines, one schema

**This project supports SQLite and PostgreSQL, and every schema change has to
work on both. This is a rule, not a preference.**

SQLite is not going away: it is what a development checkout uses, what the test
suite builds 1,800 times a run, and what a small deployment should keep using.
PostgreSQL is for a deployment that has outgrown one writer. Which one is in
use is a `config.yaml` setting and nothing else — no different package set, no
build flag, no second code path above the ORM.

So, two rules for anyone changing the schema:

1. **Every migration works on both engines.** Do not write a default, a type or
   a constraint that only one of them accepts.
2. **Every migration is idempotent.** Running it twice is running it once. The
   application calls `upgrade()` on every start, `make migrate` gets run by hand
   whenever anybody is unsure, and a production box gets both — so a revision
   that finds its own work already done shrugs rather than raises.

What that means in practice:

| Do | Not | Because |
|---|---|---|
| `server_default=sa.false()` | `server_default=sa.text("0")` | PostgreSQL: *column is of type boolean but default expression is of type integer*. `sa.false()` is rendered by the dialect. |
| `VALUES (..., TRUE)` in raw SQL | `VALUES (..., 1)` | Same reason. SQLite has accepted `TRUE` since 3.23. |
| `.ilike(pattern)` | `.like(pattern)` | SQLite's `LIKE` ignores ASCII case and PostgreSQL's does not, so `like` silently makes a search case-sensitive on one engine only. |
| `.desc().nulls_last()` on a nullable column | `.desc()` | They disagree about where a NULL goes: SQLite puts it last, PostgreSQL first. |
| Drop an index inside the same `batch_alter_table` that drops its column | Drop the column and leave the index | SQLite's batch mode rebuilds the table from what it reflects, and recreates the index over a column that has just gone. |
| Ask the database what exists first (`app.migration_utils`) | Assume the previous revision left things as written | Idempotency. `0013` and `0014` are the patterns to copy. |
| Insert self-referencing rows with the pointer NULL, then `UPDATE` | Rely on insert order | PostgreSQL checks a foreign key the instant the row lands; SQLite does not enforce them at all by default. |

None of this is left to memory. `backend/tests/test_database_portability.py`
checks the boolean-default rule statically over every migration file, runs the
whole chain up/down/up on SQLite everywhere, and does the same against a real
PostgreSQL server when `MILSURP_TEST_POSTGRES_URL` names one. CI's **Migrations**
job runs as a matrix over both engines.

### Running on PostgreSQL

Three steps: make the database, point `config.yaml` at it, copy the rows over.

**1. Create the role and the database.** These are the only commands that need
a superuser, and they are deliberately not something the application can do —
the credentials in `config.yaml` cannot create or drop a database. Run them
yourself as the `postgres` role:

```bash
# Pick a real password:
#   python3 -c "import secrets; print(secrets.token_urlsafe(32))"

sudo -u postgres psql <<'SQL'
CREATE ROLE milsurp WITH LOGIN PASSWORD 'PUT-A-LONG-RANDOM-PASSWORD-HERE';
CREATE DATABASE milsurp WITH OWNER = milsurp ENCODING = 'UTF8';

-- Nobody but this role gets in. PostgreSQL grants CONNECT to PUBLIC on a new
-- database by default, which on a shared server means every other role on it.
REVOKE ALL ON DATABASE milsurp FROM PUBLIC;
GRANT CONNECT ON DATABASE milsurp TO milsurp;
SQL

# On PostgreSQL 14 and older the database owner does not automatically own the
# public schema, so grant it explicitly. Harmless to run on 15+.
sudo -u postgres psql -d milsurp -c 'GRANT ALL ON SCHEMA public TO milsurp;'
```

That is the whole grant list. The role needs no `SUPERUSER`, no `CREATEDB` and
no `CREATEROLE`: it owns one database and creates its own tables inside it,
which is what the migration chain needs and nothing more.

If the database is on another machine, also allow the connection in
`pg_hba.conf` (`hostssl milsurp milsurp <app-ip>/32 scram-sha-256`) and set
`sslmode: require` in the config block below.

**2. Point `config.yaml` at it.** Replace the `database:` block:

```yaml
database:
  engine: postgresql
  host: localhost
  port: 5432
  name: milsurp
  user: milsurp
  password: "PUT-A-LONG-RANDOM-PASSWORD-HERE"
  # sslmode: require        # for anything crossing a network
  # pool_size: 5
  # max_overflow: 10

  # Add the PostgreSQL keys above; leave whatever `path:` line you already
  # had exactly as it was, and if you never had one, do not add one. It still
  # names the SQLite file — which is where the importer reads from — and the
  # default for your run mode already points at the right file. Writing a
  # path here that is not the database you have been using is the one way to
  # make step 3 look for a file that is not there.
```

**Which run mode you are in matters here**, because it decides the defaults for
everything you leave unset. `MILSURP_ENV=dev` puts the SQLite file and the image
store inside the repository; anything else means production and puts them under
`/etc/milsurp`. `make migrate` sets `dev` for you; running `scripts/dbupdate.py`
bare does not, so on a development checkout run it as
`MILSURP_ENV=dev scripts/dbupdate.py` (or just `make migrate`). It prints the
mode, the database and the image path before it does anything — check those
three lines say what you expect.

`config.yaml` now holds a database password as well as your SMTP credentials
and signing secrets, so it stays mode 600 — `sudo chmod 600
/etc/milsurp/config.yaml`. Naming `host`/`name`/`user` is enough on its own;
`engine: postgresql` is there to be explicit. A `database:` block with only a
`path:` still means SQLite, so an existing deployment does not change meaning.

**3. Build the schema and copy the rows.**

```bash
# Stop the app first: nothing should be writing to the SQLite file mid-copy.
make stop

# Builds the schema on PostgreSQL from the same migration chain that built the
# SQLite one, so the two cannot drift apart. Prefix with MILSURP_ENV=dev on a
# development checkout; `make migrate` is the same thing with that set.
scripts/dbupdate.py

# What would move, without moving it. Check the "From:" line names the SQLite
# file you have actually been using before going any further.
scripts/sqlite-to-postgres.py --dry-run

# Do it. --from overrides which SQLite file is read, when the configured path
# is not the one you want.
scripts/sqlite-to-postgres.py          # or: make db-import

make start
```

The importer reads both databases through the same SQLAlchemy table
definitions, which is what makes the conversions right — SQLite has no boolean
and no datetime type, and reading its `0`/`1` and its
`"2026-09-09 04:15:00.123456"` back through the column definitions turns them
into `True` and a `datetime` before PostgreSQL ever sees them. It refuses to run
unless both databases are at the same Alembic revision and the target is empty
(`--force` empties it first), compares every table's row count afterwards, and
winds each sequence past the ids it carried over — ids come across unchanged,
because they are in URLs, in saved searches and in emails that have already gone
out.

**Keep the SQLite file** until you have clicked around the running application.
Nothing deletes it, and going back is a one-line edit to `config.yaml`.

Two things change once you are on PostgreSQL:

- `make backup` shells out to `pg_dump -Fc` and writes a `.dump` rather than a
  `.db`. Restore one with `pg_restore --clean --if-exists -d milsurp <file>`.
  `pg_dump` has to be on `PATH`: it ships in `postgresql-client`, not the server
  package.

  The `.db` snapshots already in `backups/` stay exactly as they are, and they
  are still SQLite files: `pg_restore` will refuse them. The backups page reads
  each snapshot's engine from its own suffix and says so per row for this
  reason — after a cutover the directory holds both kinds, and only the newest
  is the sort the running configuration describes.
- `make checkpoint` and everything else about the write-ahead log stop applying;
  they are SQLite's.

**Tune the server once it holds real data.** A stock install is sized for a
small machine. Production (2 vCPUs, 7.4 GB RAM, an SSD-backed disk) runs with
these, set with `ALTER SYSTEM` and a restart:

```sql
ALTER SYSTEM SET shared_buffers = '1536MB';        -- stock is 128 MB
ALTER SYSTEM SET jit = off;                         -- compiles short web queries for nothing
ALTER SYSTEM SET random_page_cost = 1.1;            -- an SSD, not a spinning disk
ALTER SYSTEM SET shared_preload_libraries = 'pg_stat_statements';
-- then: systemctl restart postgresql, and in the milsurp database:
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
```

`pg_stat_statements` is what answers "which query is slow?" with a number
rather than a guess: `SELECT calls, mean_exec_time, query FROM
pg_stat_statements ORDER BY total_exec_time DESC LIMIT 20;`. And if Postgres
ever shuts down uncleanly it discards its table statistics, so the planner
works from stale row counts until enough rows change; `VACUUM (ANALYZE);`
rebuilds them in a second or two. The application reconnects on its own after
a database restart (`pool_pre_ping`).

## Configuration

Searched for in this order; first hit wins:

1. `$MILSURP_CONFIG` — explicit override
2. `<repo root>/config.yaml` — development
3. `/etc/milsurp/config.yaml` — production

`config.yaml.sample` is fully commented; copy it with `make config`. The file
holds SMTP credentials and signing secrets, so keep it mode 600. The repo-root
copy is gitignored.

Everything is optional — anything omitted falls back to a documented default.

| Section | What it controls |
|---|---|
| `database.path` | Dev: `<repo>/milsurp.db`. Production: `/etc/milsurp/milsurp.db` |
| `images.path` | Photo store. Dev: `<repo>/data/images`. Production: `/etc/milsurp/images` |
| `security` | `password_pepper`, `jwt_secret`, token lifetime, Argon2 cost, password policy |
| `admin` | The initial account, created once on first start |
| `email` | SMTP host/port/security, credentials, `support_email` |
| `server.dev` | Bind address, preferred port, port range |
| `server.production` | App port, public TLS port, HTTP redirect port, `public_url` |
| `scheduler` | On/off, tick interval, concurrency, scan timeout |
| `scraping` | User agent, timeouts, politeness delay, page ceilings, Selenium |
| `recaptcha` | Site/secret keys for the public access-request form |

Generate real secrets with:

```bash
make secrets
```

It writes them straight into `config.yaml` and sets the file to mode 600. It
does not print them: a credential echoed to a terminal is a credential in a
scrollback buffer, a shell log, and any screenshot of either. It refuses to
overwrite secrets that are already set, because rotating them is destructive
and silently so — changing `password_pepper` stops every existing password
verifying, and changing `jwt_secret` signs everyone out. `make secrets
FORCE=1` overrides that, and says what it has just cost you.

### Password policy

The rules are configuration, not code. Each character-class requirement applies
only when switched on, and the complexity rules in force are **derived** from
whichever are true — including the guidance shown in the UI, which the server
sends, so the message and the enforcement can never disagree.

```yaml
security:
  min_password_length: 12    # length is the main lever
  require_uppercase: true
  require_lowercase: true
  require_numeric: true
  require_special: true      # anything that is not a letter or a digit
```

Read fresh at every start, so changing a rule and restarting takes effect
without a rebuild. Existing passwords are not re-checked; the policy applies
when a password is set or changed.

### Email

Digests are sent over SMTP from the account in the config file. **For Gmail this
must be an App Password**, not the account password — Google blocks plain
password SMTP on accounts with 2-Step Verification, and an app password can be
revoked on its own.

```yaml
email:
  enabled: true
  smtp_host: smtp.gmail.com
  smtp_port: 587
  smtp_security: starttls
  username: you@gmail.com
  password: "abcd efgh ijkl mnop"   # the 16-character app password
  from_address: you@gmail.com
  from_name: "Milsurp Monitor"
  support_email: you@gmail.com      # where access requests are delivered
```

Verify it without sending anything from **Admin → test connection**, or send
yourself a digest immediately from **Email digest → Send one now**.

**Timezones come from the `tzdata` package, not from the host.** Debian 12 and
Ubuntu 23.04 moved the backward-compatibility *links* out of `tzdata` into a
separate `tzdata-legacy` package that nothing installs by default, and a
browser still reporting a legacy alias — `Intl.DateTimeFormat()` says
`America/Indianapolis` on some systems rather than
`America/Indiana/Indianapolis` — then produced a zone the server could not
resolve. Saving the digest settings failed with *Unknown timezone*, and since
the settings page offers the device's own zone as its first option, for that
person the page could not be saved at all. It worked on every development
machine, all of which had `tzdata-legacy`.

`zoneinfo` searches `TZPATH` first and falls back to the packaged database for
a name the system does not carry, so the dependency fixes the aliases without
overriding a host's own, more current, copy. `backend/tests/test_timezones.py`
holds it, and holds it honestly: the tests run with `TZPATH` pointed at an
empty directory, because on a developer's machine they would otherwise pass
whatever the fix was.

**A snap browser cannot run under the hardened unit, and that is not a bug to
tune around.** Royal Tiger is one of the sites that needs a real browser, and on
a machine whose only Chromium is the snap it failed with *"Service
/snap/bin/chromium.chromedriver unexpectedly exited. Status code was: 46"* —
every path in that message correct, the browser found, the matching driver
chosen, and none of it the problem.

`snap-confine` builds the sandbox before the browser starts, using privileges it
picks up from file capabilities (`cap_sys_admin` and `cap_sys_chroot` among
them). `NoNewPrivileges=true` is exactly a promise that no executable will ever
pick those up. The unit forbids it twice more: `RestrictNamespaces=true` denies
the mount namespace the sandbox is made of, and `SystemCallFilter=@system-service`
covers neither `mount` nor `pivot_root`.

**Install a non-snap browser** — Google Chrome's `.deb`, or chromium from a PPA
— and the scraper finds it at `/usr/bin/google-chrome` with no configuration at
all. Loosening the unit is the other way to make it start, and it un-hardens the
one process on the machine that runs a stranger's JavaScript. The error says all
of this now rather than offering config keys that were already right.

**A driver has to match its browser's *version*, and `apt upgrade` breaks
that.** Chrome and ChromeDriver ship together, and a driver only drives the
major version it was built for. Chrome updates itself through apt; a driver an
administrator unpacked into `/usr/local/bin` by hand does not. So an ordinary
`sudo apt update && sudo apt upgrade` leaves the two a version apart, Chrome
exits the moment the driver speaks to it, and Selenium reports its least helpful
sentence: *"session not created: Chrome instance exited. Examine ChromeDriver
verbose log to determine the cause."* Every path in that message is correct and
none of them is the problem. The canary reported Royal Tiger broken that way on
a machine where Chrome works perfectly well.

So discovery reads what both binaries print and ignores a driver whose major
version has fallen behind the browser's, which leaves the driver reported as
*absent* — and absent is the condition Selenium Manager repairs, by downloading
the matching one. An unknown version is treated as a match: a false mismatch
would throw away a working driver, which is the worse mistake.

**Selenium Manager is told to skip the driver on `PATH`** (`SE_SKIP_DRIVER_IN_PATH`,
unless an administrator has set it). Left to itself it prefers a driver on
`PATH` to a download, even a stale one: on the production VM it kept using the
153 driver in `/usr/local/bin` with Chrome 154 and only logged a warning. By
the time it is asked, discovery has already rejected that driver, so the
download is the right answer. It happens once per Chrome release; after that
the driver is in the cache. The hand-installed driver can stay where it is.

That recovery needs somewhere to put what it downloads, and under the hardened
unit almost nowhere is: Selenium Manager's default is `~/.cache/selenium`,
`ProtectHome=true` hides it, and `ProtectSystem=strict` makes the rest of the
filesystem read-only. So `scraping.selenium.driver_cache` defaults to
`/etc/milsurp/selenium`, which `ReadWritePaths=` already grants, and is exported
as `SE_CACHE_PATH` unless an administrator has set one. Without it the download
fails on a machine with a working browser, a network and Selenium, and the
message blames Chrome.

**In dev it is `data/selenium`, not the repository root**, for the same reason
the image store is not `images/` — and this one bites harder than a tidiness
argument suggests. A directory named `selenium` beside `pyproject.toml` is not
inert: ruff's isort decides what is first-party by looking for a matching
directory under its `src` roots, so creating the cache reclassified the real
`selenium` package and reordered every `from selenium import …` block in the
tree. Locally that is a lint failure in a file nobody edited; in CI, which has
no such directory, it is the opposite failure in the file that was "fixed" to
satisfy it. Any directory sharing a name with a third-party package does the
same, so the rule is the general one: **runtime state does not go in the
repository root.**

**A path you name in `config.yaml` is still never second-guessed.** Naming
`chromedriver_path` is a decision, so a pinned driver is used even when it does
not match. It will fail — but the message now names both versions and says an
upgrade that left the driver behind is the usual cause, rather than offering
config keys that were already right.

### Backups

The scheduler snapshots the database on a schedule an administrator sets, and
keeps a fixed number of the most recent, in `backups/` beside the database
(`/etc/milsurp/backups` by default).

**The schedule lives on the Backups page**, in the admin navigation: a switch,
how often, how many to keep, a **Back up now** button, and the list of what is
actually on disk with its sizes. It reports what happened last time, so a backup
that has been failing quietly for a week is visible where the setting is rather
than only in a log.

Those three settings used to be in `config.yaml` and moved into the database in
migration 0015, seeded from whatever the file said, because they are policy —
and an administrator should not have to edit a file on the server and restart
the service to change a retention window. `backend/cli.py backup --force` still
takes one from the command line.

What stays in `config.yaml` is where the files land, because that is a fact
about the machine rather than a policy, and a text box that can point the writer
at any path is a worse idea than a default nobody can change from a browser:

```yaml
backups:
  directory: /etc/milsurp/backups   # relative paths resolve against the state directory
```

**Development no longer means "never".** It used to: a scratch database should
not fill a working tree with copies of itself, and when the only way to change
the setting was to edit the server's config that was the right default. It is
the wrong rule once it is a switch on a page — a development-mode installation
can hold real data, which is exactly the case that prompted this. The upgrade
seeds the switch *off* in development, so nothing starts writing files nobody
asked for; turning it on is one click.

Under SQLite, snapshots are taken through the online backup API rather than by
copying the file: a copy taken while the application is writing can catch a
transaction halfway through, and under write-ahead logging the file on disk is
not the whole database. Each one is a complete `.db` that opens on its own, so
restoring is stopping the service and moving the file into place.

Under PostgreSQL the same job is `pg_dump -Fc`, and a snapshot is a `.dump`
restored with `pg_restore --clean --if-exists -d milsurp <file>`. The server
handles the consistent-snapshot part, so the hazard above does not arise.
`pg_dump` must be on `PATH` — it is in `postgresql-client`, not the server
package — and the password is passed to it in the environment rather than on
the command line, where every account on the box could read it.

#### Getting one back

**[deploy/RESTORE.md](deploy/RESTORE.md) is the restore runbook.** It has been
walked end to end against a real bundle: pulled off the NAS, restored into a
clean PostgreSQL 18, migrated from the revision it was dumped at up to the one
the code wanted, and then driven by the application to prove the data was
usable rather than merely present.

Three things in it are worth knowing before you need them.

`config.yaml` belongs in the backup next to the dump, and the offsite bundle
puts it there. It holds `security.password_pepper`, which is mixed into every
password hash and derives the key that decrypts the two-factor secrets, and it
is stored nowhere else. A database restored without that exact file comes back
with a full user table and no working logins.

**Restore as the superuser and let the dump carry its own ownership** — no
`--role`, no `--no-owner`. Since PostgreSQL 15 the `public` schema does not
grant `CREATE` to everyone, so switching roles mid-restore makes every
`CREATE TABLE` fail. That failure is quiet in the way that matters:
`pg_restore` reports the errors and still exits 0, so a restore that built
nothing at all looks from the shell like one that worked. Count the tables
afterward.

**Run `scripts/dbupdate.py` after restoring.** A backup is nearly always behind
the code — the drill's was three migrations back — and nothing brings the
schema forward on its own.

Also: the photographs are not in the database backup. They come from the weekly
image mirror, or are re-fetched from URLs the database still holds.

### Makers

The names the scanner looks for when it works out who made a listing live in a
table, editable from **Makers** in the admin navigation. Rules are tried in
order and the first match wins, so a name that contains another — "Mosin-Nagant"
and "Nagant" — has to come first. Alternative spellings are matched as literal
text on whole words, never as patterns. Saving re-files every listing the change
reaches and tells you how many moved.

## Make targets

Run `make` on its own for the full list with descriptions.

| | |
|---|---|
| **Setup** | `install-dev` · `install` · `secrets` · `config` |
| **Database** | `migrate` · `migrate-status` · `migration` · `db-import` · `init` · `passwd` |
| **Run** | `start` · `stop` · `restart` · `status` · `logs` · `dev` · `build-frontend` |
| **Scraping** | `scan` · `sites` · `digest` · `reclassify` · `refetch-details` · `photos` |
| **Quality** | `lint` · `lint-fix` · `test` · `test-backend` · `test-frontend` · `test-postgres` · `coverage` · `security` · `install-hooks` |
| **Docs** | `screenshots` |
| **Release** | `release` |
| **Housekeeping** | `clean` · `clean-data` |

## Adding a vendor site

Two steps. Everything else — scheduling, admin controls, price history, images,
de-listing, digests — is site-agnostic and needs no change.

**1.** Write the scraper in `backend/app/scrapers/`:

```python
from .base import ScrapeContext, ScrapedItem, SiteScraper

class MyVendorScraper(SiteScraper):
    slug = "my-vendor"                 # stable; binds the DB row to this class
    name = "My Vendor"
    base_url = "https://myvendor.example/"
    description = "What this site sells."
    requires_browser = False           # True if the catalog needs JavaScript
    default_interval_minutes = 720
    newsletter_url = "https://myvendor.example/"  # their mailing-list signup, or None
    newsletter_note = "Newsletter form in the home page footer"

    def scrape(self, ctx: ScrapeContext) -> list[ScrapedItem]:
        html = ctx.get_text(f"{self.base_url}surplus")
        return [
            ScrapedItem(
                external_key=...,      # stable per-site id; drives upserts
                url=...,
                title=...,
                price=...,
                image_urls=[...],
            )
        ]
```

**2.** Register it in `backend/app/scrapers/__init__.py`:

```python
SCRAPER_CLASSES = (RoyalTigerScraper, EmpireArmsScraper, MyVendorScraper)
```

Restart; the site row is seeded automatically. **Try it first with
`make scan site=my-vendor dry=1`** (add `limit=25` for more): it reads the first
listings through the same context a scan uses and prints each one's price, key,
photo count, category and the bucket the classifier files it in, plus any
warning that would make the scan PARTIAL — and stores nothing. When that looks
right, `make scan site=my-vendor`.

**Find their mailing-list signup while you are on the site.** Every scraper
declares `newsletter_url`, even as `None`, and `test_newsletter_signup.py` fails
if one does not. Look for it on the shop's own pages: often a newsletter form in
the home page footer, sometimes a `/mailing-list` page, a Mailchimp or Constant
Contact signup page, or a Klaviyo or Privy popup. `newsletter_note` says how to
sign up there, or why there is no list. The Sites card links it, red until mail
from that shop reaches the notification account and green after, so an
administrator can see which lists are still to join.

If the scraper ever hands over the vendor's own caliber, country or maker, set
`states_facts = True` on it. `test_states_facts.py` reads each scraper's source
and fails if one sets those fields without saying so.

A few things worth knowing:

- `scrape()` must return the **complete** current inventory — anything omitted
  is treated as de-listed.
- Raise `ScrapeError` to fail the run; call `ctx.warn()` for problems that
  should downgrade it to PARTIAL instead.
- `ctx.needs_detail(key)` tells you whether a listing has already been fully
  fetched, so detail-page requests are paid for once rather than every scan.
- `ctx.not_read(category)` declares that a section was never opened, so its
  listings are treated as a gap rather than as withdrawn. A scraper that reads
  part of a catalog **must** say so, or the reconcile de-lists the rest.
- `ctx.holds_category(name)` answers "have we ever read this section?", which
  is the question to ask before skipping one on the vendor's word that it has
  not changed. Those are different claims: a section nobody opens never changes
  either, so skipping on "unchanged" alone skips it forever. Collectors
  Firearms lost 132 listings to exactly that.
- For a JavaScript catalog, set `requires_browser = True` and use the helpers in
  `scrapers/browser.py` (`scroll_until_stable`, `load_more_until_stable`).
- `services/classify.enrich()` derives caliber, country, manufacturer, condition
  and the rifle/pistol split from the title and description.

### If the vendor runs Shopify

The cheapest case, and worth checking for first: Shopify publishes every
collection as JSON at `/collections/<handle>/products.json`, carrying the
product id, title, price, availability, SKU, full gallery and description. A
subclass is a slug, a name and a list of collections — there is no markup to
parse and **no per-listing detail fetch**, which is where every other scraper
spends its time.

```python
from .shopify import ShopifyScraper

class MyVendorScraper(ShopifyScraper):
    slug = "my-vendor"
    name = "My Vendor"
    base_url = "https://myvendor.com/"
    sources = (
        {"category": "Curio & Relic", "url": "https://myvendor.com/collections/c-r"},
    )
```

Two things to check. Pagination is `?limit=250&page=N`, so a shop that
disallows query strings in robots.txt cannot be read this way — the walk asks
first and stops with a warning rather than failing. And **scope it to
collections**: a general retailer's top-level feed is their whole shop,
ammunition and modern rifles included.

Cookies identify the platform: `_shopify_y` or `_shopify_essential`.

### If the vendor runs Magento

`MagentoScraper` covers `li.product-item` grids and `?p=N` pagination — but
Magento is themed harder than the other platforms, and the shops using it here
share almost no CSS class, so treat the selectors as defaults to override.
Apex Gun Parts runs on the stock ones unchanged; Classic Firearms replaces
every one of them:

```python
class MyVendorScraper(MagentoScraper):
    slug = "my-vendor"
    name = "My Vendor"
    base_url = "https://myvendor.com/"
    card_selector = ".products-grid .item"      # theirs, not the default
    sources = ({"category": "Surplus", "url": "https://myvendor.com/surplus/"},)
```

**Read the product page's structured data before its markup.** Magento emits
schema.org `Product` JSON-LD, and where a shop has left it on it carries the
name, SKU, description, price, availability and original-resolution images —
everything the markup has, from a shape a theme cannot rearrange. The base class
prefers it and falls back to selectors, which is the opposite of the other three
and is the right way round wherever a shop publishes it.

**When a shop bars its own pagination, look at its facets.** Magento's layered
navigation is a set of facet groups — caliber, manufacturer, action — and each
group partitions the category. Where the values are rendered as *paths* rather
than query strings, they are reachable even when `?p=2` is not, so
`follow_facets = True` reads a section one facet at a time.

The group is chosen by measuring, not by name: it qualifies only when every one
of its values holds no more listings than a single page shows — otherwise
walking it hits the same wall — and among those, fewest values wins, because
each value costs a request. On the shop this was written for that picks
Caliber/Gauge (19 values, largest 19, covering all 122) over Manufacturer (38
values, same coverage), and rejects Action (largest 60) and Price (largest 48).
It is paid for only when there is a next page being refused.

Five things to check, each of which cost something here:

- **Take the category URLs from the site's own navigation.** Guessing produced
  two 404s on a shop whose real sections were one click away.
- **Not every id on a card is the product's.** One shop's only `data-product-id`
  sits on a financing widget shown for in-stock products and not for sold-out
  ones — keying on it would make a rifle selling out look like a de-listing plus
  a new arrival. Only `product-item-info_<n>` is Magento's own.
- **Cents may live in their own element.** `$1599<span
  class="decimal">99</span>` reads as "$1599 99" and parses to $1599.00, which
  then disagrees with the product page forever. Remove that element from the
  tree, not its text from the string — `"$1599 99"` minus the first `"99"` is
  `"$15 9"`.
- **Structured data can be escaped where the markup is not.** Apex Gun Parts
  publish `1911 Pistol Parts Kit, 5&quot; Barrel` in their JSON-LD and the
  correct `5" Barrel` in the `<h1>` beside it. JSON is not HTML, so nothing
  decodes that on the way in — the entity would be stored, shown to the reader
  and handed to the classifier. The base class runs the name through
  `html.unescape`; the description goes through `flatten_html`, which decodes
  as a side effect of flattening.
- **A shop's `description` may not be a description.** Magento fills that field
  from the *meta* description, and on a Page Builder page the meta description
  is generated from the layout — so Apex's is the opening of their own
  stylesheet, truncated at 120 characters, on every product they sell:
  `#html-body [data-pb-style=I4K3LY4]{justify-content:flex-start;…`. There is
  no `<style>` element to drop; the field simply is not prose. So the base
  class tests it with `is_prose()` and falls back to the markup selectors when
  it fails, keeping everything else the structured data gave. 85 listings were
  stored with a stylesheet where their description should be before this
  existed.

Cookies do not identify Magento; look for `X-Magento-Vary`, `mage.` in the
markup, or a `/media/catalog/product/` image path.

**A shop can be on a supported platform and still not be worth reading.**
Century Arms is Magento, their Surplus Corner parses cleanly, and the scraper
was written, run against the live site and then removed. Their prices are
dealer-only: seventeen of the first twenty listings say "DEALER LOGIN REQUIRED
TO PURCHASE" where a price would be, and the element that would hold one is
rendered `display: none`. A price watcher gets nothing from that. The catalog
is also mostly modern commercial stock — Antonio Zoli over-unders, an Armalite
M15, a row of Arminius .38 revolvers — so the three genuinely old listings came
at the cost of importing a gun shop's shelf.

That is the fourth time this has come up (Arms Unlimited, Edelweiss Arms,
Century Arms, Impact Guns), so it is worth stating as a rule: **before writing
the subclass, read twenty cards and count how many carry a price and how many
are surplus.** "It is on a platform we already support" is a statement about
cost, not value.

**Count how many are in stock, too.** Edelweiss Arms was refused on a sample of
nine products across three sections: every one `OutOfStock`, every one with no
price anywhere, and their *New Arrivals* page twelve sold items. A catalog of
past sales cannot answer either question this application exists to answer —
what is it asking, and has that moved. And Recoil Gun Works, which *was* taken,
has 222 of its 229 sold: worth having for the price record, but its catalog
count is not its coverage. Availability is part of the twenty-card check.

### If the vendor runs BigCommerce

`BigCommerceScraper` is the same idea for Stencil themes: `article.card` per
product, `.card-title`, `.price--withoutTax`, a `rel="next"` link. Two things
differ from WooCommerce and are worth knowing:

- **The key.** WordPress puts a post id in every card; Stencil themes are
  inconsistent, so `data-entity-id` is used where it exists, the same id on an
  element *inside* the card (a quickview button) where the card itself has
  none, and the product's URL path only when neither is there. Prefer the id: a
  rename changes the URL, and a path key reads that as one listing de-listed
  and another appearing.
- **Changing a key does not orphan anything.** A card read by id also names the
  path key it replaces (`ScrapedItem.replaces_keys`), and the scan renames the
  stored row instead of importing a new one. That is how four shops moved off
  path keys on an ordinary scan, with their price history intact. Any scraper
  that learns a better key can do the same.
- **Pagination is a query string** (`?page=2`), not a path. A shop may disallow
  those in robots.txt, so the walk asks before each page and stops that section
  rather than failing the scan.
- **Open every parent category before judging it.** On some shops a parent
  renders a page of sub-category *tiles* with no products on it at all, so a
  section in the nav can be a menu. Collectors Firearms hid five military and
  antique leaves that way — 473 listings against the 218 being read — and CO
  Gun Sales' parts-kit section is behind the same trap.
- **Check whether sections overlap before assuming one contains another.**
  Ancestry Guns publish `/curio-relic/`, `/handguns/` and `/longguns/`, twelve
  listings each and **no product in common**: reading the C&R section alone was
  a third of their catalog. Fetch both and compare the keys.
- **Read the catalog, not a new-arrivals feed.** A feed de-lists everything
  that ages off it, and that is indistinguishable from a withdrawal: reading
  Legacy Collectibles' `/new-firearms/` de-listed 142 listings in one day, of
  which a sample of 24 found five genuinely sold. It also hid how much was
  being missed — their `/hand-guns` and `/rifles` are 976 listings against the
  127 three narrow sections were reaching. Take the sections a shop's own
  navigation calls its catalog.
- **A sold listing says so on the product page and nowhere else.** Its card in
  the grid looks exactly like an in-stock one, so this platform read every
  listing as available until `sold_out()` existed — and Legacy Collectibles,
  who rename a sold listing `SOLD - ...` and go on showing it at its price, had
  a $1,095 Winchester sitting in Available. Two signals, because the shops
  split evenly on which they publish: schema.org `availability` (Legacy 15 of
  15, Bowman Arms 4 of 4) and Stencil's `.alertBox--error` banner (Arms of
  America, who publish no structured data at all). **Scope the banner check to
  that element.** "Out of stock" also appears in the theme's JSON config, in
  the option list of a product whose *variants* differ in stock, and on every
  related-product card in the footer — an in-stock PPSh-41 kit at $599.99 has
  the phrase on its page five times over. Measured over 52 product pages with
  both signals in place: 14 listings move to sold and none the other way.
- **The grid says it too, and says it every scan.** A product page is fetched
  once, so a listing that sells afterwards would stay available for as long as
  it stayed in the catalog. `sold_from_card()` reads
  `a.card-figcaption-button` — "Add to Cart" in stock, swapped for "Out of
  stock" or "SOLD" when not — for free, on every pass. It caught 12 more, one
  of them a listing whose product page answers 403 to every retry and is never
  read at all. Scope it to that element: a card carries its own title, and
  "Sold as a Set" is how Apex describe most of their kits.
- **Their custom fields may be the whole listing.** BigCommerce lets a shop
  define its own product fields and renders them as
  `table.productView-custom-fields`. Legacy Collectibles write no prose
  description at all and put everything there instead — `Year: 1911-15  Maker:
  Mauser  Type: C96  Caliber: 7.63mm Mauser  Bore: 9/10  Condition: ~94-95%`,
  on all 258 of their listings.

  A subclass says which of its shop's field names mean something here:

  ```python
  custom_field_map = (("caliber", "caliber"), ("maker", "manufacturer"), ("bore", "condition"))
  ```

  Only `caliber`, `country`, `manufacturer` and `condition` may be set that
  way — the four a vendor can state about a firearm — and a shop that maps
  nothing has nothing read. **Name the field; do not pour the table into the
  description.** Fed to the classifier as prose, a Magnum Research Desert Eagle
  reported its manufacturer as "Luger", out of "Caliber: 9mm Luger". Measured
  on forty of their listings, naming the fields gained 17 calibers, 13 makers
  and 40 bore grades, and corrected 13 calibers and 13 makers, with nothing
  reclassified and nothing lost.

### One query, two callers

`services/search.py` owns the filters, the six sort orders, and the parsing of
a stored query string. It came out of `api/items.py`, which owned all of it and
was the only caller until saved searches arrived.

The move was not tidying. A saved search is stored as **the browse page's own
query string**, and it is run in two places — by the browse endpoint when
somebody opens it, and by the digest when it is mailed. Those two have to agree
exactly: a saved search that returned one set of listings in the browser and a
different set in the email would be worse than no saved search at all. One
implementation is the only way to be sure.

`parse_query()` also *refuses* what it cannot run — an unknown parameter, an
unknown sort, a price that is not a number. That check runs when a search is
**saved**, not when it is sent, because a saved search runs unattended and a
400 is only useful in front of the person who can fix it.

### If the vendor sells parts kits

Five of the thirty-three vendors are here for their **parts kits** rather than
their guns — Apex Gun Parts, Arms of America, Bowman Arms and What A Country — and they are the
first ones where the interesting decision was not the platform but the scope.

The standing rule is that the only non-firearm category worth ingesting is a
parts *kit*. Individual components — stocks, magazines, springs, barrels,
bayonets, slings, cleaning kits, ammunition — are out: they turn over
constantly, they swamp the listing count, and nobody is watching this
application for a price drop on a recoil spring.

Three things that rule does not decide on its own:

- **A section called "parts kits" is not automatically a section of parts
  kits.** SARCO's "Parts & Kits" is 465 solenoids, feed trays, sears and
  screws; the ampersand is doing the work. So `classify._is_a_parts_kit` does
  not believe a section heading by itself — the heading proposes, and the
  listing has to corroborate by saying "kit" somewhere of its own. A cleaning,
  service, repair, maintenance or conversion kit is disqualified by name.
- **A parts-kit section is not automatically a *surplus* parts-kit section.**
  Every Gun Part's is 177 listings of which nine name anything milsurp, and
  those nine are modern production. It was measured and refused. "It is on a
  platform we already support" is a statement about cost, not value — the same
  call that backed this list out of Arms Unlimited and Century Arms after their
  scrapers were already written.
- **A cut-up receiver is a parts kit** regardless of how the ATF categorizes
  it. `_DEMILLED` takes torch-, saw-, flame-, plasma- and acetylene-cut
  receivers, and anything "cut up", "cut apart", "demilled" or
  "demilitarized". A bare "cut receiver" was tried
  and removed: JRA build their BM-59s on a *billet* cut receiver, which is a
  manufacturing step, not a destruction.

**A kit is filterable by the model it builds.** Choose "Parts kits" in the
Browse rail and then a model. A kit is linked to the armory model its title
names — that is the gun it builds — and takes nothing else from it: the model's
caliber, maker and form describe the complete gun. A bayonet is never linked,
because the model it names is one it only fits. Discovery reads kit titles
too, so a kit naming a model the armory lacks proposes it for approval.

So the shape of the work is: read the vendor's own navigation, fetch each
candidate section, run it through `enrich()`, and count what comes out before
adding a line to `sources`. Each of the three scrapers' docstrings records that
count and, where a section was left out, why.

### If the vendor runs WooCommerce

Five vendors are read this way, and they render their catalogs the same way. Use
`WooCommerceScraper` instead and the whole scraper is usually a slug, a name and
a list of category URLs:

```python
from .woocommerce import WooCommerceScraper

class MyVendorScraper(WooCommerceScraper):
    slug = "my-vendor"
    name = "My Vendor"
    base_url = "https://myvendor.example/"
    description = "What this site sells."
    sources = (
        {"category": "Military Rifles",
         "url": "https://myvendor.example/product-category/military-rifles/"},
    )
```

It handles the product cards, the post id as a stable key, sale prices,
lazy-loaded images, gallery de-duplication and pagination. Where a theme renames
something, put the site's selector *in front of* the stock ones rather than
replacing them, so the defaults still answer if the theme changes back:

```python
    detail_description_selectors = (
        "div.single-product-description",
        *WooCommerceScraper.detail_description_selectors,
    )
```

`category` is the vendor's own section name and outranks the classification
heuristics, so it should say what the section actually holds. Take the firearm
categories and any parts-*kit* category; leave the rest of a parts tree alone.

Four things worth checking on a new WooCommerce shop, because each has already
caught one out:

- **Is it actually WordPress?** Two of the sites queued as WooCommerce were
  BigCommerce; their `li.product` markup looks similar and parses to nothing.
  If the cards have no `post-NNNN` class, it is not WooCommerce.
- **Does the catalog arrive in the HTML?** J&G Sales returns `li.product`
  elements that are empty placeholders filled in by JavaScript, so this base
  class parses their catalog into nothing. That is a reason to go looking for
  the endpoint the JavaScript reads — not a reason to reach for a browser. See
  **If the catalog is not in the HTML** below.
- **Is that page products or categories?** MCT Defense's firearms page is
  thirty category tiles with no price element anywhere on it.
- **Did the photographs come with it?** Count them, on a card and on a product
  page, before calling a shop done. A scraper whose titles and prices are right
  looks finished, and a missing gallery is invisible until somebody opens the
  site months later and asks why there are no pictures.

That last one is worth its own paragraph, because "no `<img>` on the page" turns
out not to mean "rendered by JavaScript". CO Gun Sales landed 116 listings with
titles, prices and descriptions and not one photograph, and it is entirely
static — the pictures are simply not in `<img>` tags:

- **The card's picture is a CSS background.** A page builder puts it in a
  `style="background-image:url(…)"` on the link, not in an image element.
  `background_images()` in `storefront.py` reads those, and the card path falls
  back to it only when there is no `<img>` at all, so a theme that has both
  keeps preferring the real one.
- **The gallery is JSON in an attribute.** Their gallery plugin puts all nine
  photographs into `data-wcsvi` on the `woocommerce-product-gallery` div and
  builds the gallery in the browser. `WooCommerceScraper.gallery()` falls back
  to `json_gallery_attributes` when the selectors find nothing, and prefers each
  entry's `large_image` — the original upload — over its `src`, which is the
  same photograph behind an image CDN with the resize in a query string.

Both are fallbacks, reached only when the ordinary path finds nothing, so
neither can change what a shop that renders normal markup already produces.

### A description has to be prose

Every platform here receives a description as HTML and flattens it to text, and
for a while every one of them did it the same wrong way. `get_text()` returns
the contents of a `<style>` or `<script>` element like any other text, so a
theme that puts a stylesheet inside the description block gets that stylesheet
stored as the description.

One helper answers it for all of them now — `scrapers.base.flatten_html()`,
used by Shopify's `body_html`, the WooCommerce Store API's `description`,
Searchanise's, and Magento's JSON-LD, with `text_of()` doing the same for a
description read out of a selected element. It drops `style`, `script`,
`noscript` and `template`, and it flattens **twice at most**: Classic Firearms
have one description ending `&amp;nbsp;&lt;/span&gt;&lt;/p&gt;`, where decoding
the entities once leaves literal `</span></p>` behind as text. The second pass
is guarded on the result still looking like markup, so "bore < 7.63mm" is left
alone.

`is_prose()` is the other half: a shop can hand over a `description` field that
is not one at all (see the Magento note above), and a scraper that stores it
anyway has put code in front of a reader and in front of the classifier. **No
description is better than a wrong one.**

**Fixing how a page is read does not fix the pages already read.** A scan skips
the product page of any listing it has already fetched one for, which is what
keeps a re-scan cheap. `make refetch-details` clears that mark so the next scan
reads them again — by default only the listings whose stored description fails
`is_prose()`, or `site=SLUG` for a whole site, `all=1` for everything, `dry=1`
to see the count first.

### If the catalog is not in the HTML

Three of the sites here return a category page with no products in it: sixteen
empty `li.product` elements and not one dollar sign in 394 KB (J&G Sales), zero
cards and zero prices in 236 KB (SARCO), and zero BigCommerce cards in 336 KB
(Botach). All three were filed under "needs a browser" on that evidence, and
none of them needed one.

**A grid drawn in the browser still has to get its products from somewhere**,
and that somewhere is an HTTP endpoint the page will tell you about. Look for it
before writing anything:

```bash
curl -s https://vendor.example/category/ -o page.html
grep -o 'src="[^"]*"' page.html | grep -Ei 'api|search|widget|init\.js'
curl -s https://vendor.example/wp-json/wc/store/v1/products?per_page=1 | head -c 400
```

Both cases took under an hour to find. Browser-backed fetching was estimated in
days.

**`WooStoreApiScraper`** — WooCommerce ships a public, read-only JSON API at
`/wp-json/wc/store/v1/products` carrying the product id, name, price, stock,
SKU, categories, full gallery and description. A subclass is a slug, a name and
one entry per category, named by the numeric id the endpoint filters on (they
are listed at `/wp-json/wc/store/v1/products/categories`):

```python
class MyVendorScraper(WooStoreApiScraper):
    sources = ({"category": "Military Mausers", "id": 3689},)
```

The one field that would be plausible while catastrophically wrong is the
price: **the Store API reports money in minor units**, so
`{"price": "82995", "currency_minor_unit": 2}` is $829.95, and read as a float
it is eighty-two thousand — a figure that would sit unremarked among the
four-figure listings around it.

**`SearchaniseScraper`** — Searchanise is a hosted search add-on; where a shop
installs it, the shop stops rendering its own grid and a widget fills it in from
`searchserverapi.com`. The key is in the page: `init.js?api_key=XXXXXXXXXX`.

```python
class MyVendorScraper(SearchaniseScraper):
    api_key = "XXXXXXXXXX"
    sources = (                             # specific first, catch-all last
        {"category": "Pistols"},
        {"category": "Shotgun", "label": "Shotguns"},
        {"category": "Shop All Firearms"},
    )
    exclude_categories = ("Frames", "Actions & Receivers")
    detail_description_selectors = ("#tab-description",)
```

Six things to know about it:

- **The API is on somebody else's host,** so `searchserverapi.com/robots.txt`
  is what governs the request, not the shop's. It allows everything; the walk
  asks anyway.
- **The category filter cannot contain a pipe.** `restrictBy[categories]` uses
  `|` as its own separator, so SARCO's "Rifles | Military Surplus Guns" cannot
  be asked for at all — the full name matches nothing and so does either half,
  and it returns **200 with an empty list**, which looks exactly like an empty
  shop. The walk warns when a section's first page is empty, because nothing
  else would.
- **`sources` is ordered, and the order is the classification.** A listing is
  taken by the first section that offers it, and that section's name becomes
  the `category` — which outranks the classifier's own reading of the title.
  Measured on SARCO's 283 pistols: arriving under the parent "Shop All
  Firearms", 200 read as handguns, 77 as nothing at all and 6 as rifles;
  arriving under "Pistols", 281 of 283 read as handguns. **Specific sections
  first, catch-all last.**
- **`exclude_categories` suppresses a section entirely,** read before anything
  else. SARCO files 83 bare frames and stripped receivers under firearms —
  legally correct, and components as far as this application is concerned.
  Suppression rather than filtering afterwards, because fifteen of the fifty
  frames are also in "Pistols" and that section is read first.
- **The description is truncated to 200 characters,** which is why this base
  class fetches the product page when a subclass says where to look. Bounded by
  `ctx.needs_detail()`, so it is once per listing ever, not once per scan.
- **Neither product-level stock field means what it looks like.** On SARCO,
  `quantity` was 0 on 157 of 509 live, purchasable firearms and
  `inventory_level` is an empty string on 151 of them. **Sold comes from the
  variants instead:** a listing is sold when every entry in
  `bigcommerce_variants` has `available: "0"`, which matched the product page's
  own `instock:false` on every listing checked. Searchanise does *not* drop a
  sold item from its results — it keeps returning it, and the shop's page shows
  a "notify me when in stock" form where the cart button was.

**`AlgoliaScraper`** — the same shape with a different vendor: Algolia
InstantSearch draws the grid, and the page carries the application id, a
**search-only** public key and the index name in its `algoliaConfig`. A
section is an Algolia facet filter, exactly as the widget sends it:

```python
class MyVendorScraper(AlgoliaScraper):
    app_id = "N6QOFUMLJZ"
    api_key = "5906d4bef736aeb9088dcd76a5d7424d"   # search-only, published
    index = "Botach-Main"
    sources = (
        {"category": "Used Guns",
         "facet": "categories.lvl1:Firearms > Trade-In / Used Guns"},
    )
    detail_description_selectors = ("#tab-description",)
```

- **It is a GET,** with the credentials in the query string, so every request
  goes through `ScrapeContext.get` and its robots check, pacing and retries.
  The API host serves no robots.txt at all.
- **`distinct=true` is sent explicitly.** Records are variants; without it a
  rifle in two finishes is two listings.
- **A record with `is_visible: false` is not a listing.** It is a product the
  shop has unpublished and its page is a 404 — at Botach, 29 of the 51 on the
  trade-in shelf, eight of them placeholder trade-ins at exactly $1,000.
- **`in_stock: false` is sold,** and the price is `calculated_prices`, the
  figure after any sale.
- **Override `label_for()` when a shelf is mixed.** Botach's trade-in shelf
  also holds used civilian guns, so a listing is filed as a police trade-in only
  when its own title says so.

**`HostingerStoreScraper`** — a shop built with Hostinger's website builder
(its pages load from `zyrosite.com` and print an `ecommerceStoreId`). The
builder's store answers one public JSON request with the whole catalog:
`https://api-ecommerce.hostinger.com/store/<store id>/products`, every product
with its description, photographs and variants. A subclass names the store id
and the shop's own collections to read:

```python
class MyVendorScraper(HostingerStoreScraper):
    store_id = "store_01KQDB5R29KT28P3QFQJ44NHNR"
    collections = ("Rifles", "Pistols")     # by the shop's own names
```

- **A variant's `is_available` is the stock,** and a product is sold when none
  of its variants is available. Money is in minor units; a `sale_amount`, when
  present, is the price the storefront shows.
- **A collection that cannot be found fails the scan.** A renamed section is a
  section no longer read, and its listings must not quietly de-list.
- The product page is the shop's domain and the product's `url_handle`. The API
  host's robots.txt allows `/store/*/products` and `/store/*/collections`.

**Photographs are fetched through an SSRF guard**, because an image URL comes
from third-party markup and fetching one is a server-side request driven by
untrusted input. Only http/https to a publicly routable address is allowed,
which keeps a hostile listing from making the scanner probe localhost or a
cloud metadata endpoint.

Two ways that can refuse, and they are not the same: a name that **resolves to
a private address** is a fact about the URL and permanent, while a resolver
that **gave up** is a fact about the last half-second. Both used to come back
as "not a public HTTP(S) URL" and both counted against the photograph's three
attempts. One SARCO scan lost 151 photographs to that — every one an ordinary
CDN address that resolves perfectly well — because the guard called
`getaddrinfo` once per photo URL and the resolver buckled under four hundred
lookups of the same name. Resolutions are cached per host now, and only
successes are remembered, so a host that was briefly unreachable is not written
off.

### Makers and models

Both are tables, edited together from **Makers** in the admin navigation.

A maker has **other spellings** — the same firm written differently, "S&W" for
Smith & Wesson — and **models**, which is what that firm made. They are separate
because they are different facts, and because a dealer names the model far more
often than the maker: "RUSSIAN M44 CARBINES" and "WW2 RUSSIAN 91/30 RIFLES" are
both Mosin-Nagants and neither says Mosin, or Nagant, anywhere.

Order decides ties, so a name containing another — "Mosin-Nagant" and "Nagant" —
has to come first. A model **two** makers claim identifies neither and is
dropped from matching, because picking whichever rule came first would be an
accident of ordering rather than a decision; "M38" is a Carcano as often as it
is a Mosin. Both entries are kept and the dialog says which ones cancel out.

Everything is matched as literal text on whole words, never as a pattern.
Saving re-files every listing the change reaches and reports how many moved.

**What a listing is selling is the last noun, not the first.** A dealer names
the firearm an accessory fits, first and prominently: "U.S. M1 Garand Rifle
WWII 1907 Pattern Leather Sling" is a sling. Reading whichever was mentioned
first made forty-two of IMA-USA's slings, bayonets, scabbards, handguards and
dummy cartridges into rifles — and their own sections are called "M1 Garand &
U.S. Rifles", so the vendor's category agreed.

Several rules keep that honest, and each exists because the simple version of
it broke something. Every one of them was measured against the whole stored
catalog before it was kept, which is how each of the wrong turns below was
found — a change that reads well and fixes the case in front of you will
quietly cost you thirteen listings somewhere else.

- **A part the listing comes with, or without, is removed before anything reads
  the title.** "Schmidt Rubin K31 with Matching Bayonet, Scabbard & Frog" is a
  rifle, and so is "Marlin 444S w/ Ammo". The whole chain goes, not just the
  first item: stripping only the first left ", Holster & Box" behind, and a
  holster at the end of a title looks exactly like a holster for sale.
  A *count* introduces the parts it counts and nothing further off, so "Pistol
  2 Magazines & Service Holster" is a pistol while "Mark 1 Plastic Training
  Bayonet" is a bayonet; a length is not a count, or `16" BARRELS` would read
  as a gun that comes with sixteen of them. An introducer at the very start of
  a title attaches the part to nothing — IMA-USA open every listing with
  "Original", which read the head off "Original U.S. WWII Rear Sight for the
  M1903A1" and sold a sight as a rifle.
- **Only some accessory words may be read as the head noun**, and every
  accessory word in the title is tested, not just the first. "PSYOP Chieu Hoi
  Magazine Bag" leads with "magazine", which is a specification here; testing
  only that one missed the "bag" that is the product.
- **A part word is a specification when it is describing a gun already named.**
  This is what lets barrels, stocks, grips and sights be read at all. Four
  signals say so, and a part sold on its own has none of them: a measurement
  immediately before it ("Straight Pull Rifle 30.75in Barrel"), a profile or a
  finish ("Threaded Barrel", "Fixed Stock", "Octagonal Barrel"), a dash setting
  it off from a gun already named ("Kimber Micro 9 - Laser Grips"), or simple
  distance from the firearm noun. Singular, too: a gun has one barrel, so
  `8" Barrel` is a specification and `16" Chrome Lined Barrels` is a box of
  barrels. Grips and sights accept a *model* name as the thing being described,
  because they are hardly ever sold loose here; barrels and stocks are, in
  quantity, so those need the firearm noun itself.
- **An entry in a list of features is not the head noun.** "Bolt Action,
  Bayonet, Exc Cond, Ser # M40829" is a rifle that has one — and neither is the
  *last* entry in one, which has no comma after it to give it away: "JRA
  Gallant Rifle, 5.56 NATO, 18in BBL, ..., 30 Rd Mag, Rifle Case" is a rifle
  sold with a case. Three commas are required before a title counts as a spec
  list, because "Boyle, Gamble, & McFee Bayonet Adapter" is a maker's name.
  Some vendors write the same list with dashes — "Smith & Wesson Model 30-1 –
  .32 Long – Pachmayr Grips – 4 Inch Barrel – 1969 C&R" is an $850 revolver
  whose third entry happens to be its grips — so three *spaced* dashes count
  too. Spaced, because the hyphen in "30-1" is not a separator.
- **What follows the part stops being evidence at "for", a colon or a dash.**
  Each of those introduces the gun a part *belongs to*: "Rear Sight **for** the
  M1903A1 Springfield Rifle", "Handbook**:** U.S. .30 M1 Garand", "Allin
  Conversion Sling Made from Civil War Slings **-** M1868 Trapdoor Springfield".
- **Order does not decide.** It used to: whichever of the firearm and the
  accessory came first was taken to be the product. That reads "Over & Under
  Double **Barrel** .44 Caliber Swivel Breech Percussion **Rifle**" as a barrel
  and "Matched Pair of Flintlock **Holster** **Pistols**" as a holster, because
  those dealers put the part word early as a description. The head-noun test
  reaches the same answer on the cases order was protecting — "Leather sling
  **for** a Mauser rifle" stops being evidence at "for" — and the right one on
  these.

**The vendor's category outranks all but the confident half of that.** A
category names the *section*, not the item, so a phrase that can only be a part
("parts kit", "dummy cartridges", "non-firing") and an accessory sitting in the
head-noun position both beat it. Nothing weaker does. Promoting the whole veto
above the category turned forty firearms into accessories, and the category had
been quietly rescuing them all along.

**A gun that has been made safe is still that gun.** An inert M2HB display at
$9,995, a non-firing 1903 training rifle and a 47%-scale replica revolver were
all filed under parts, by the same words — inert, dummy, non-firing, prop —
that correctly catch a box of dummy cartridges and a bare movie prop. Those
words now veto only when the title does not *name* the thing as a gun, so
"Non-Firing Training **Rifle**" and "Inert Display Machine **Gun**" come
through and "Non-Firing **Prop Gun**" does not. The same conditional treatment
covers the words that describe a gun as readily as they name a product — book,
cap, medal, patch, tripod — with one extra requirement: the gun must be named
*before* the word. That is the whole difference between "Single Action Revolver
Grouping - As Featured In … Firearms **Book**" and "Reference **book**, Mauser
rifles", which name the same two things in the opposite order.

**A dealer who deals in collectors' guns names the model and stops.** "ANIB FN
SCAR 16S - Desert Camo", "Like-New DSA SA 58 FALO", "Walther Model 4 -
Copenhagen Police", "Winchester Model 1873, .44-40 - 1882 mfg". Not one of
those contains the word rifle or pistol, so there was nothing in the title for
the rules above to read and every one of them was filed under parts and
accessories at four figures. `RIFLE_PATTERNS` and `PISTOL_PATTERNS` carry the
designations for that reason, and they are *models*, never bare makers: Colt,
Winchester, Remington, Springfield, Beretta and CZ all build both, so a maker's
name on its own decides nothing. The same list is what tells a specification
from a product in the rule above, which is why adding a maker there has a cost
— `hammerli` matched "Target Rifle – **Hammerli** Barrel" and turned a rifle
into a barrel, and now only the model does.

**On the caliber, the title outranks the description.** Both used to be pooled
into one string, which let the *order of `CALIBER_NORMALIZATIONS`* decide rather
than what the vendor called the thing: six Zastava M83s titled ".357 Magnum
Revolver" were all stored as .38 Special, because their prose notes that a .357
also chambers .38 Special and ".38 Special" sits at index 20 of that table
against ".357 Magnum" at 44. The title is where a vendor says what they are
selling — the same rule the accessory test and the model matcher already
follow. Measured over the catalog it corrected **68 listings**, among them
Browning Hi Powers filed as .40 S&W and Winchester 1873s filed as .45 Colt
instead of .44-40.

The description is still read when the title names no cartridge, which is most
of them. And `MODEL_CALIBERS` still outranks both, deliberately: making a
stated caliber beat it was measured and is a wash — it fixes the 9mm AR-15s and
the Ishapore 2As in .308, and breaks the Berthiers, where "8mm Lebel" is misread
as "8mm Mauser" by a bare `8mm` pattern, and the Lugers, where "7.65mm" is
7.65 Parabellum and not the .32 ACP that shares the number. Those two pattern
bugs are the real fault and want fixing before that precedence is revisited.

**A generic firearms section says it is a gun.** A surplus title is often a
maker, a designation and a caliber with no gun noun at all — "SAVAGE 4C .22LR",
"JARMANN 1883 10.15 x 61R" — and nothing above has anything to read. Where the
vendor's own category says "firearms" generically, that settles that it *is*
one, and the caliber decides which kind. It is consulted **last**, after every
veto and the price floor, which is the whole of its safety: it can only rescue a
listing every other rule has already declined to call anything, so it cannot
promote a sling out of a shop's "Guns" section. A curio-and-relic section ("Curio
& Relic", "C&R Eligible") counts as one: it is a firearms license's own category.

**Some words that look like parts describe the gun.** "Bolt action" names how a
rifle works, not a bolt for sale; "belt fed" says how a machine gun feeds, not a
belt; and a barrel described by a word — "C96 Short Barrel W/ Stock", "1902
American Eagle Fat Barrel" — is the gun, where "16 inch heavy barrel" at the end
of a title is still a barrel. Each was filing real firearms (a $9,500 Conehammer,
a Maxim, a Springfield 1903 prototype) under Other.

**A parts kit is not also a firearm**, and a **cut-up receiver is a parts kit**
whatever the law calls it — a torch-cut ZB37 receiver is the remains of a
machine gun. Only the destructive qualifiers count: `cut` is a minefield here,
sitting inside *conse-cut-ive*, and a "Billet Cut Receiver" is one freshly
machined from billet while a Cutaway or Cutdown rifle is a rifle.

A listing whose maker, caliber or country could not be worked out is filed under
**Unknown** in the filters — the column stays empty, and "Unknown" is only what
the filter calls it, so the fill-in-the-blanks rules keep working. It is there so
the ones the heuristics fail on are the easiest to find rather than invisible.

**Each Type carries the count it would show.** The numbers next to Rifles,
Handguns, Bayonets, Parts kits, Police surplus and Other are counted over every
other filter but deliberately *not* over the Type itself — with the Type
applied, choosing Rifles would report zero handguns and the numbers would only
ever restate the choice already made. "Anything" is the sum of the six rather
than a separate count, because they partition the set by construction and
computing it separately would let the two disagree on screen. They are also the fastest way
to see a classification change land: a shift of forty in one column after
`reclassify` is either the fix or the regression.

#### Where it shows up

A listing records **which model it matched**, as a foreign key rather than a
copy of the name, so the browse rail offers a Model filter and the detail view
names the model with its kind and a link to read about it. That filter is the
only one in the rail backed by a fact somebody vouched for; the others match
whatever a vendor happened to type.

**A model is read from the title only** — unlike the maker, which does fall
back to the description. A maker's name in the prose is usually still the
maker; a model designation in the prose is very often a comparison. A CZ vz.50
is described as a Walther PP copy and a box of .32 ACP lists the pistols it
suits, and reading those gave sixty-three listings the Walther PP as their
model, a third of them CZs and one of them ammunition — each of which would
then have taken the PP's caliber and kind.

### The classification rules are a table, not a source file

Three tabs at `/classification` in the admin pages — **Countries**, **Caliber
designations** and **Part or gun** — holding what used to be 38 country
patterns, 48 caliber patterns and three keyword lists in
`app/services/classify.py`. Teaching the application
that "Ishapore" means India, or that a Mauser ES340 is a .22 trainer, was a
code change, a review and a deploy, for a fact about rifles the person running
the site knows and the programmer does not. The maker list moved out of the
source for that reason and these followed it.

**They could not follow it exactly, and the difference is the interesting
part.** A maker is matched by `manufacturers.extract(session, …)`, called from
the scan, where a session exists. These three are matched inside
`classify.enrich`, which *scrapers* call too — and a scraper has no database
session and should not be given one: it runs against somebody else's website,
and the moment it can write to the database it is a different kind of program.
So each list is a **process-wide registry** that loads once and is dropped when
the table changes, and every write in the API calls `invalidate()`. Forgetting
that is the failure this shape of code has: the edit saves, the page shows it,
and nothing classifies differently until the process restarts, with nothing on
screen to say why. There is a test for it on all three.

Each registry has a deliberately loud fallback: a table it cannot read logs a
warning and yields to the constants it was seeded from. That path is for the
test suite, which builds a classifier with no database at all, and for the
minutes during an upgrade before the migration has run.

**Literal text, never patterns.** A regular expression typed into a form is
both a way to hang the process and a way to match something nobody meant. A
rule is a list of spellings matched on word boundaries, and the three things a
regex could say that a spelling cannot became three columns:

| Column | What it is for |
| --- | --- |
| **Also needs** (`requires`) | A second list, also literal. Eleven of the forty-eight caliber patterns were "these two things co-occur" rules written `X.*Y\|Y.*X` — this is how the table says "Mauser and 8mm in the same listing". |
| **Whole words only** | The difference between "walther pp", meant to catch a Walther PPK, and "ak", which must not catch Krakow. The original drew this line with `\b` on some rules and not others. |
| **How to match it** | `word`, `suffix` or `substring`. The accessory words were substring tests, and one was quietly wrong for every Springfield in the catalog: "spring" is inside "Springfield", so a Springfield Model 1903 was an accessory and never got a caliber — 23 of the 28 in the database. `suffix` is the one exception, for an optic, which is named by what it is on the end of. |

**Order is load-bearing on the designations and nowhere else.** They are tried
in the operator's order and the first match wins, because several are "two
words in the same listing" rules that match most of a description. Scored on
specificity instead, `swiss` + `rifle` beat `vetterli` and relabeled five
Vetterli and Peabody rifles that state their own caliber in their titles. The
accessory words do not compete — they compile to one alternation — so that tab
has no position column at all.

**Seeded from the constants and measured against them.** The countries table is
equivalent: *11,038 listings compared, 0 differences*, which took three tries.
Seeding each country's own name as a spelling looks obviously right and moved
38 listings, because the pattern it replaced for Finland was `\bFinn(?:ish)?\b`
and never matched the word "Finland". The seed carries the spellings the code
had and no more — adding "Finland" is now a one-line edit on a page, which is
the whole feature.

The caliber table is **not** equivalent, and the migration says exactly where
it is not. Measured end to end through `extract_caliber` over all 11,038
listings, **23 change and every one goes from wrong or absent to right**:
eleven W+F Bern Swiss rifles and a Chatellerault Gras that `swiss.*rifle` could
not reach because they write "Swiss" after the word "rifle", and twelve .22
rimfire trainers — a Mauser ES340, a Model 410, a Mauser 107, a 625B, a Tikka
M91 — that the `mauser` + `8mm` rule was filing as centerfire. Nothing loses a
caliber it had, and the part-or-gun verdict is identical on all 11,038.

**The "Part or gun" tab holds three lists, because their order is the rule.** A
gun sold *with* an accessory is a gun — "Mosin-Nagant w/ free bayonet" is a
rifle. A title that names a gun is a gun whatever else it mentions. Only when
neither veto fires do the accessory words decide. Split across three tabs
somebody could edit half of a rule, so they are one tab that states the order
on the page, one table, and one registry that applies it. The two veto lists
are still substring matches, faithfully: "gun" reaching "shotgun" and "handgun"
is the point of writing it that way, and narrowing them is a change somebody
should make on purpose and measure.

**Nothing on this page rewrites the catalog.** A rule change reaches stored
listings on the next scan, or immediately through `make reclassify recompute=1
fields=…` — scoped, because an unscoped recompute also clears the makers the
vendors supplied. An edit that silently touched eleven thousand rows is not
something to find out about afterwards. Deleting a rule is the same bargain:
it removes the thing that *assigns* an answer, not the answer, and the dialog
says so and points at the on/off switch instead.

### Searching without changing what search means

The browse search is "every term must appear somewhere in the listing", matched
as a **substring** across six columns. No index can serve a leading wildcard, so
every search read the whole catalog: 43-190ms at 11,038 listings, growing
linearly.

**The obvious fix is a word index, and it is the wrong one here.** PostgreSQL's
`tsvector` tokenizes, and this catalog tokenizes badly — measured before
anything was built:

| Query | Substring (today) | `tsvector` | Why |
| --- | --- | --- | --- |
| `1911` | 361 | 275 | `M1911A1` is one token |
| `k98` | 289 | 230 | `K98k` is one token |
| `8mm` | 694 | 586 | same |
| `s&w` | 211 | **1,736** | `S&W` reduces to the token `w` |

Token search cannot match inside a word, and matching inside a word is what
this search box has always promised.

**So: trigram indexes, which make the existing semantics fast rather than
replacing them.** Both engines have one natively — PostgreSQL's `gin_trgm_ops`
serves `ILIKE '%x%'` directly, and SQLite's FTS5 has a `trigram` tokenizer that
does the same for substrings. The dialects differ in how the index is asked and
never in what it answers, which is the one-schema-two-engines rule applied to
the one feature where the engines have nothing in common.

The six fields are concatenated into a generated `search_document` column and
indexed once, **joined by a newline**. That is what makes it equivalent rather
than similar: a space would let the phrase "germany rifle" match a listing whose
country is Germany and whose category is Rifle, when neither field contains the
phrase. A newline cannot be typed into a search box.

**Two-character terms deliberately take the old path.** A trigram index cannot
serve them; PostgreSQL will *try*, scan the index, narrow nothing and recheck
every row — 91ms against 47ms for the plain scan — and SQLite's FTS5 indexes
nothing shorter than a trigram, so a two-character MATCH returns nothing at all.

It degrades rather than breaks. A database between installing a release and
running its migration, or a PostgreSQL whose role may not `CREATE EXTENSION
pg_trgm`, falls back to the original six-column scan: the old behavior exactly,
which is why it is something to land on rather than something to raise about.

**A listing includes what the armory knows it is.** A term is found in the
listing's own six columns *or* in the name and spellings of the armory model
it was matched to. "Russian 91/30 rifle" never says Mosin; its model,
"Mosin-Nagant M91/30", does — and a search for "mosin nagant" was missing 14 of
the 82 listings "91/30" found. Every term still has to be found, each in either
place. On PostgreSQL the model half is written `= ANY(ARRAY(...))` rather than
`IN (...)`, which lets the planner combine the model index with the trigram one
instead of reading the whole table: 4-9ms rather than 99.

`backend/tests/test_search_index.py` holds the claim the whole change rests on
— 28 queries chosen for the ways they can go wrong, each asserted identical
between the index and the scan it replaced, including a check that the test is
exercising the index at all rather than comparing the scan with itself.

### The write-ahead log

*SQLite only — none of this section applies on PostgreSQL.*

SQLite runs in WAL mode here, so writes append to a `milsurp.db-wal` sidecar and
are folded back on a checkpoint. The automatic checkpoints are PASSIVE: they
copy the pages across but leave the file at its high-water mark to be reused —
the right trade while the application is running, and the wrong one for a 36MB
log sitting against a 17MB database because one large scan grew it once.

A large WAL is not corruption and nothing in it is at risk. `make checkpoint`
folds it in and empties the file, `make start` does it automatically while the
app is stopped (when it can do the most), and `scripts/checkpoint-wal.sh` is
written to be run from cron in production:

```
17 4 * * *  cd /opt/milsurp && scripts/checkpoint-wal.sh
```

One hazard is worth knowing: **while a WAL exists, copying `milsurp.db` on its
own is not a backup.** The copy silently lacks everything not yet folded in,
which is exactly how a copy of this database turned up missing its newest
tables. Take `-wal` and `-shm` with it, or use `make backup`.

#### Three kinds of caliber evidence, and the order they are trusted in

A listing can say what it chambers three ways, and they are not equally good.
Reported from the running catalog: a Luger stored as `.30-40 Krag` (its
description read `Condition: ~30-40%`), twelve Italian shotguns as
`6.5x52mm Carcano`, twelve Walther P.38s — 9mm pistols — as `.38 Special`.
Each was one table outranking another for no reason but where it sat.

1. **A cartridge the listing spells.** The *longest literal match* wins, so a
   bare `8mm` cannot beat `8mm Lebel` by sitting earlier in a table. Scored in
   letters and digits rather than characters, which lets a rule allow a gap
   between two words — "Swiss Luger Model 1906/1924 Waffenfabrik Bern, 7.65mm"
   puts four words between the two that matter — without letting it win by
   reaching further.
2. **A bare metric bore**, which is a *diameter* and not a cartridge: `8mm` is
   Mauser, Lebel, Nambu or 8x56R. A designation may **refine** one — 8mm on a
   Nambu is 8mm Nambu — but never contradict it: a Colt AR-15 sold as a 9mm
   carbine is a 9mm, whatever an AR-15 usually is.
3. **What a designation implies**, in hand-written order rather than by length,
   because many of those rules are "these two words co-occur" with an unbounded
   gap. Scored on what it matched, `swiss.*rifle` beat `\bvetterli\b` and
   relabeled five Vetterli and Peabody rifles — which state .41 Swiss and
   10.4mm in their own titles — as 7.5x55 Swiss.

   Two are settled in code ahead of the table, because a table row cannot
   say what they need. Carcano is one. The M1917 and the P14 are the other:
   one rifle in two cartridges, .30-06 and .303 British, each one's history
   naming the other — so the designation mentioned *first* decides (the
   title comes first), it needs Enfield or one of its three American
   factories in the listing, and an M1917 is not read where the listing says
   revolver. Before this, "Enfield" alone meant .303 and "CMP M1917 Enfield"
   was stored as one; migration 0058 corrected the stored ones
   (`app/services/enfields.py`), only where the caliber was a guess and the
   title states none.

The title is exhausted before the description at every step. **Percentages come
out of the text first**: the trade writes "90% blue" and "30-40% original
finish" constantly, and `\b` is satisfied by the `%` that follows.

**Getting a rule change onto the stored rows.** `make reclassify` fills blanks
only — a value the vendor stated is theirs — so it corrects nothing that is
already wrong. `recompute=1` overwrites, and used to overwrite *everything*:
correcting 172 calibers cost 138 listings their manufacturer, because a maker
the vendor supplied cannot be re-derived from the text and returns only on that
site's next scan. So `fields=` scopes it:

```
make reclassify                          # fill blanks only
make reclassify recompute=1              # overwrite caliber, country, condition, maker
make reclassify recompute=1 fields=caliber   # overwrite just the one a fix affected
```

A field left out of `fields=` keeps the fill-blanks behavior rather than being
skipped: a blank is not a value somebody stated, so filling it overrules nobody.

**`recompute=1` used to be a blunt instrument even scoped to one field.**
Scoped to nothing but the caliber, over 11,038 stored listings, it changed
**3,187 of them**: 2,251 lost their caliber outright and 935 got a different
one, and most of those were losses rather than corrections — a Carl Gustafs
1896 stated as 6.5x55mm Swedish came back 8mm Mauser, a DWM P.08 stated as .30
Luger came back 9mm Luger, and a Carcano carbine whose own title reads "6.5X52"
came back 7.35x51mm Carcano.

The cause is in the flag's own design, documented at its call site: under
`--recompute` the stored value is deliberately withheld from `classify.enrich`
*and* from `armory.fill_in`, because passing it in is what made an earlier
version of the flag change nothing at all. That is right for a value the rules
derived and wrong for one a **vendor stated** — and nothing recorded which of
the two a stored value was.

**Something does now**, and the section below describes it. Each of the four
rebuildable fields carries a source beside it, and a rebuild declines anything
marked `vendor` or `override`, and anything unmarked. The same command that
changed 3,187 listings now changes none of them and says why:

```
Reclassified 0 of 11038 listing(s).
  left alone, stated by the vendor or of unknown origin — caliber: 11038
```

That number falls as each site's next scan records where its values came from.
Until it does, a wrong answer on a stored listing is corrected **through the
override on its detail page** — which is what that feature is for, survives
re-scrapes, and now says so on the page.

### Where a stored value came from

Everything beyond a vendor's own words is derived, and the pipeline is built to
be recomputed — that is what lets one rule fix reach eleven thousand listings.
It had one thing missing from the start, and the paragraph above is what that
cost. Four columns on `items` now answer it, written beside the value by
whichever step set it (`app/services/provenance.py`):

| Source | Who said it | May a rebuild change it? |
| --- | --- | --- |
| `vendor` | The shop published it as a structured field on their own page. | **No.** Sixty years of surplus is full of rebarreled and rechambered guns and the dealer has the thing in their hand. |
| `derived` | `classify` read it out of the title or description. | Yes — this is what a rule fix is for. |
| `catalog` | The armory filled it from the model the listing names. | Yes. The armory is not the vendor; a better rule may fill it better. |
| `override` | A person corrected it, knowing what the rules said. | **No.** |
| *(none)* | Nobody recorded it — every row written before this existed. | **No.** |

Two properties carry the design. **A spelling is not a source**: the armory
normalizes ".32 ACP" and "7.65mm Browning" into one answer and the maker table
spells "S&W" as "Smith & Wesson", and neither is a new opinion about the gun,
so both go through `respell`, which changes the value and leaves the source
alone. Recording them as the catalog's would hand a rebuild permission over the
vendor's own fields, which is the original bug wearing a hat. And **unknown is
protected**: guessing about provenance is the mistake being corrected, so
guessing again in the other direction is not an improvement.

The `override` source closes a hole that predates all of this. `reclassify`
never read the override table at all, so a rebuild quietly undid a person's
correction until the next scan put it back.

**It is deliberately not backfilled**, which means it earns nothing on the day
it ships. A backfill would have to guess which stored values were the vendor's,
and that guess is the thing being fixed. It fills in instead as scans see the
values again — but only because a scan now **adopts** a stored value of unknown
origin when it re-derives *the same value* (`provenance.fill(adopt=True)`), and
only for a vendor whose scraper states no caliber, country or maker itself
(`states_facts`). Before that, a filled field never gained a source at all, and
11,039 of 11,041 dev listings were still of unknown origin weeks later.
`catch-up` runs the gated recompute on every upgrade, so its reach grows with
each scan.

Measured over 4,566 active listings, 140 change. This reversed a precedence
this file had deliberately deferred: the note on it said flipping it was a wash
until two pattern bugs were fixed — the Berthiers, where `8mm Lebel` was misread
by a bare `8mm`, and the Lugers, where 7.65mm means 7.65 Parabellum and not the
.32 ACP that shares the number. Both are fixed, so the decision was taken.

### Is this a good deal?

The question the catalog exists to ask, and the armory is what makes it
answerable. A listing matched to a model and carrying a maker and a cartridge
has **peers** — 123 such groups cover 1,220 active listings, the largest being
169 Karabiner 98ks across eight vendors — and the item page draws where this
one sits among them: a bar from cheapest to dearest, graduations at the
quarter, half and three-quarter marks, a marker under it, and a sentence.

**Peers are the same model and cartridge — and the same maker only where the
maker tells two guns apart.** The armory already knows which that is: a model
row names every firm known to have built it, and the same rule the rest of the
catalog runs on applies. `M1 Carbine` names nine firms and an Inland is not a
Winchester, so those are different groups. `Karabiner 98k` names one, so the
maker is settled by the model and asking the listings to agree adds nothing.
`M57` names none, so the maker on a listing is a *derivation* — and requiring
agreement compares derivations instead of guns. That last case is what the rule
is for: seven Yugoslav M57 Tokarevs, all in 7.62x25mm across six vendors, split
into groups of two and three because three vendors' titles read as Zastava (who
built them) and two as Tokarev (who designed the pattern), so the page showed
nothing at all for a gun six dealers were selling.

The cartridge is always required, because a model built in two of them is two
guns to a buyer: an 8x50mmR Steyr M95 is not an 8x56mmR one. Below three peers
nothing is drawn — a marker halfway between two listings says nothing.

**Where the marker goes is not the same number as the statistic beneath it.**
The dearest of five listings undercuts four of them, which is 80%, and a marker
at 80% of a bar whose right end carries this listing's own price is simply
wrong. So the marker is placed by rank across the whole bar — cheapest hard
left, dearest hard right, ties sharing the middle of their own block — and
"cheaper than 80% of them" is left to the sentence.

**The bar is scaled by rank, not by dollars, and that is the whole design.**
Surplus prices are skewed hard, and not in one shape:

| | n | min | Q1 | median | Q3 | max |
| --- | --- | --- | --- | --- | --- | --- |
| Walther PP | 95 | $280 | $375 | $600 | $2,245 | $11,995 |
| Karabiner 98k | 169 | $125 | $750 | $850 | $950 | $6,995 |
| M1 Garand | 48 | $6 | $74 | $1,800 | $3,070 | $6,000 |

A dollar axis from cheapest to dearest puts nine listings in ten inside its
leftmost tenth: one collector-grade rifle decides the scale. Clipping to the
5th and 95th percentiles was tried and measured and does not rescue it either —
the Walther PP's 95th is $4,788 against a median of $600, so a $350 pistol
still lands one percent along. Scaled by rank, every distribution above draws
legibly, the median is always the middle of the bar (one reading to learn), and
the marker's position *is* the sentence beneath it. The ends still carry the
true cheapest and dearest, so nothing about the range is hidden by the choice,
and the page says the spacing is by rank.

What it does **not** do is adjust for condition, and on antiques condition and
rarity dominate price. A $6,995 K98k is not the same object as a $125 one. The
spectrum says where a price sits among listings of the same pattern; it does
not say the guns are interchangeable.

### Hot deals

The price spectrum answers "is this a good deal" about a listing you are
already looking at. **Hot deals asks it the other way round**: of everything on
every shelf, which listings are well under the going rate right now. That is a
different question and it needed a different mechanism, because answering it
means placing *every* listing rather than one.

A pass runs on a schedule — every 8 hours by default, set by an administrator —
and writes what it finds to a table the page reads. It is not a query run per
page load: placing a listing means finding its peers, sorting them and reading
off a rank, and done a listing at a time that is a query each against a catalog
of nine thousand. Done by loading the pool once and grouping it in memory it is
**half a second for the whole catalog**, so it is a scheduled job writing a
cache and the page is a plain indexed read.

**The rule is four numbers, and only one of them is obvious.**

Ranking listings purely by how far below their peers they sit produces a page
of misclassified parts. Measured on the live catalog, the top of that list was
a $25 `GERMAN LUGER P.08 PISTOL SEAR` reading as 99% below the median — a sear
matched to the Luger P.08 model, sitting in a group of complete Lugers. Below
it: a ZFK-55 bolt, a P.08 magazine, a set of grips, a bare 1911A1 frame, a
non-firing miniature Colt.

None of those is *mispriced*. They are **mismatched**, and no threshold on
price separates a mismatch from a bargain — except, it turns out, the size of
the gap:

| below median | what is actually there |
| --- | --- |
| 20–35% | real guns, real bargains — an FN 150 Match at $395 against a $595 median |
| 35–50% | real — a Walther PPK at $1,750 against $2,750 |
| 50–65% | real, shading into condition: sporters, "gunsmith specials" |
| 65–80% | mixed; mostly wrecks and sporterized rifles |
| 80%+ | magazines, bolts, grips, frames, replicas |

So there is a **ceiling** on the discount as well as a floor, and the ceiling is
the one doing the work. The floor keeps out the merely-slightly-cheaper — in a
group whose prices sit within a few dollars the cheapest undercuts every one of
them and is not a deal. The fourth number is the vendor count: one dealer's
shelf is that dealer's pricing rather than a market, which is the same finding
the Market page reports as `concentrated`, so a listing undercutting only its
own shop's other copies is an internal price spread. All four are settings
rather than constants, because they are policy and the person who should change
them is an administrator with a browser.

**Identical offers collapse.** Dealers buy surplus by the crate and list it one
rifle at a time, and a shop with nine W+F Bern K11s at $295 has nine genuinely
cheap rifles and exactly one thing to tell somebody. Same gun, same shop, same
price is one row carrying a count — measured on the live catalog, 216 qualifying
listings are 163 distinct offers, so a quarter of the page was repetition. Two
K11s at $295 and $325 stay two rows: the price is the thing being reported, so
a difference in it is a difference that matters.

**Peers are exactly the ones the listing page draws**, sold listings included,
so a reader who clicks through does not meet a different number under the same
words. What is narrowed is the pool of *candidates*: a sold listing is never
itself offered as a deal, because the buying opportunity is over.

The three filters — Rifles, Handguns, Police surplus — are the browse page's own
buckets under its own names, read from the same table, so a police trade-in
Glock lands in one place on both pages. Police surplus is a small corner of any
catalog and is often empty; the tab stays and carries its count anyway, because
a tab that vanished when it was empty would read as a missing feature.

**The alert's watermark is a price, not a timestamp.** Everybody is subscribed
to all three categories until they say otherwise — the *absence* of a
preference row is the default, which is what gives every existing account the
feature without a backfill and every new one without a signup step. After each
pass, every subscriber is mailed the deals they have not been told about, and
what is remembered per reader is the **price they were told**. A timestamp
answers "have I mentioned this listing", which is the wrong question: a rifle
that drops again after we mentioned it is news, and a timestamp says it is not.
A price answers "have I mentioned this *number*", which is the right one, and it
is the same reasoning — and the same shape — as `WatchedItem.alerted_price`.
Marking happens only after the send returns, so a failed email is retried on the
next pass rather than recorded as delivered.

**A reader can narrow the email to their saved searches.** "Only deals that
match one of my saved searches" is a switch beside the categories, off by
default. With it on, a deal goes out only if at least one of the reader's saved
searches matches it, and the categories still apply on top. Each stored query
is run through `search.parse_query` and `search.apply_filters` — the same two
calls the browse page and the saved-search email make — limited to the current
deals, so "matches your search" means exactly what clicking that search shows.
A search that no longer parses is skipped and logged, not fatal, and a reader
with no saved searches and the switch on is sent nothing, which the page warns
about.

### The armory

Everything above reads a listing and *guesses*. The catalog is the opposite: a
table of things somebody who knows the trade has stated, which the guesses
defer to. Three tabs at `/armory` in the admin pages — Manufacturers, Models and Calibers.
One page, because they are three views of one body of knowledge: the makers used
to be a page of their own where each firm carried a flat textbox of model names
that nothing else could see, and that split is what the join tables removed.

**Calibers, and every way the trade writes one.** ".32 ACP" and "7.65mm
Browning" are the same round; so are ".30-06" and "7.62x63mm", "7.62x54R" and
"7,62x54R", "7.5x55mm Swiss" and "GP11". Until they are one row a filter on
either shows half the listings, and a missing caliber cannot be filled in from
anything. The longest spelling is tried first, which is what stops "7.62x54R"
being read as a bare "7.62".

**Models, with their makers, their calibers and what kind of gun they are.**
Both of those are lists, and for different reasons.

A model has *several makers*: the M1 Carbine was built by Inland, Winchester,
Rock-Ola, IBM, Underwood, Quality Hardware, National Postal Meter, Standard
Products and Saginaw, and a listing may name any of them or none. That is a
join table rather than a column because the relationship runs both ways —
Winchester also made the Model 1873 and the Model 94. It is one row per model,
never one per maker, so the kind is stated once and there is nothing to keep in
sync.

A model also has *several calibers*, because one built across decades is often
chambered in more than one round. A Steyr M95 is 8x50mmR or 8x56mmR depending
on when it was rebarreled, and both are correct for a rifle sold today as "an
M95".

Both lists follow the same rule when the catalog is asked to fill in a blank:
**with exactly one it is a fact, with several it says nothing.** A title naming
none of the nine makers does not tell us which built it, and "Steyr M95" does
not say which cartridge this particular rifle takes. A guess dressed as a fact
is worse than a blank.

**A model also says where its pattern comes from.** The classifier reads a
country out of a title — "RUSSIAN M44 CARBINES" is Russia, "SWEDISH MAUSER M96"
is Sweden — and a great many titles name none at all. "M1 Garand, EXC, all
matching" is one, and until the armory carried this those listings simply had
no country and the browse page's filter had no opinion about them.

Origin of the *pattern*, not provenance of the gun: a Mosin-Nagant is Russian
however many of them Finland captured and rebuilt, and a K98k assembled in Brno
after the war is a German pattern made in Czechoslovakia. So the fill is
one-directional, like the maker and unlike the caliber's normalization — a
listing that states a country keeps what it states, because whoever wrote it
was looking at the gun. This only ever answers a blank.

Unlike the maker, it is never a choice. All nine firms that built the M1
Carbine built an American carbine, so the model can state the country even
where it cannot name a maker. The spellings are suggested from the
classifier's own list, and for a reason worth stating: both answers land in the
same `items.country` column, and a model recorded as "USSR" against listings
read as "Russia" would split one country into two filters that each show half
the rifles.

The kind is finer than the browse filter's rifle/handgun split, because the
ignition system is half of what a muzzleloader is: rifle, carbine, shotgun,
pistol and revolver, each also in flintlock and percussion. A **carbine is not
a short rifle** — a Trapdoor Carbine and a Trapdoor Rifle are different guns,
priced and collected separately. Variants within a model, the years and the
arsenals and the marks, are aliases rather than kinds.

**Which arsenal made it.** For many of these guns the factory moves the price
more than the model does: an International Harvester Garand against a
Springfield, a Rock-Ola carbine against an Inland, a Tula hex-receiver Mosin, a
`bcd` K98k. The listings usually say -- measured on production, 95% of Garands,
93% of carbines and 70% of Mosins name an arsenal somewhere -- but a model
with several makers fills in none of them, and the maker field read
"Mosin-Nagant" on every M91/30. So after a listing is matched to a model, the
arsenal step (`app/services/arsenals.py`) looks for the model's own makers in
its title and description, and only those: that is what makes a short mark
safe to read. Each maker carries **marks** (the *Marks* field in its dialog,
one per line) -- `SA` for Springfield, `SG` for Saginaw, `byf` for Mauser,
`bcd` for Gustloff -- which are matched only among the makers of a model that
maker is linked to, never anywhere else.

When several are named the title beats the description (a description names
the makers of parts, and quotes disclaimers), a firm that is not the pattern's
own name beats one that is ("Lee Enfield No.4 ... by Savage" is a Savage), a
mark beats a name, then the earlier mention, then the longer ("Remington Rand",
not "Remington"). A mention followed by a part word ("duv mount", "Underwood
barrel") is not counted, and a description naming two or more of the model's
factories is a list and is not read at all. A mark may run straight into a
two-digit year ("AC41", "byf43") but not into a serial ("SG3276"). Design
names that were never factories -- Mosin-Nagant, Arisaka, Carcano,
Schmidt-Rubin, Fusil Gras, Vetterli, Luger, AKM -- are not linked to models as
makers: as a model's only maker one labels every listing of it, which is how
every SVT-40 came to say "Mosin-Nagant" and every K31 "Schmidt-Rubin". A test
holds the shipped file to that. The step replaces only a maker the rules or the armory supplied, never
a vendor's own field or a person's correction. It runs on every scan and every
reclassify; `cli.py armory arsenals` applies it to the listings already filed,
after an armory change adds makers or marks.

**It is not a milsurp-only table.** Four vendors here sell a police trade-in
shelf beside the surplus, so the armory carries the modern service guns too:
Glock 17 through 48 one row per number, the Sig P-series, S&W's M&P line and
service revolvers, the Remington 870 and 700, Mossberg 500/590, Beretta's
92FS/PX4/APX, the AR-15 and AR-10 platforms. Before those rows the armory could
name none of that shelf — Officer Store 0 of 14 listings, Recoil Gun Works 8 of
229, AIM Surplus 11 of 180.

The hazard in a mixed catalog is not scope, it is **collision**: a bare `G43`
alias on the Glock 43 matches a Walther Gewehr 43 and a bare `G36` matches a
Heckler & Koch G36, both of which are on these shelves. So every bare
`G<number>` is qualified as `Glock G<number>`, which still catches
"Glock G23 Gen 4". Both collisions were found by measuring what each alias hit
that was not a Glock, and neither would have been caught by reading the list.

**Showing is not the row's status, and "Disabled" is why.** Three of the four
settings do name a status, so for a long time the filter simply compared one —
and two manufacturers switched off by hand went on appearing under *Awaiting
approval* forever, keeping the nav badge lit at 2. Turning a row off **is**
ruling on it: it matches nothing afterwards, exactly like a pending row. So
*Awaiting approval* means `PENDING and enabled` — nobody has looked at this yet
— *Production* means `APPROVED and enabled`, and **Disabled** is its own bucket
that gathers the ruled-out rows from both sides. They had been split across two
tabs depending on what their status happened to be, which is also why
auto-approving on disable is the wrong fix: "Production" would then mean both
"yes, use this" and "no, never".

The trap is that **merging a row away already switches it off**
(`merge_manufacturers` sets `enabled = False`), so a Disabled bucket defined as
plain "not enabled" fills with every merge ever made. It excludes them; they
have *Merged away*. One definition, `_view_clause` in `services/armory.py`,
serves the three list routes and the badge — a badge counting rows the tab it
links to does not show sends somebody hunting for manufacturers that are not
there.

**What the page is showing is in the URL** — the tab as a fragment
(`/armory#manufacturer`, `#model`, `#caliber`) and the Showing filter as a
query (`?status=approved`), so `/armory?status=approved#caliber` is a link
somebody can send. Held in component state they were invisible to the browser,
so Back from the armory did not return to the tab you came from — it left the
page entirely, and which page it landed on depended on how you had arrived. The
URL is the only copy of both, not a mirror of a `useState`, so Back and Forward
walk them. The tab is written singular because it names *the* section, and read
either way so a plural link still works; the default filter is left out
entirely, because a page with no query string should be the pending queue.

The trap, if you touch this: **the two halves live in different parts of the URL
and every writer has to carry the other.** Neither `navigate({ hash })` nor
`setSearchParams()` does — each resolves against the current path and drops what
it was not given. And a writer must read `window.location` rather than the
`location` from the last render, because two of these can happen before React
re-renders: choosing a filter straight after switching tabs sent the page back
to Models, because the filter's navigation carried a copy of the hash from
before the tab moved.

**Models say how many listings they account for**, the way makers always have.
It was the one place the number was missing, which made "is this row worth
filling in?" the question the page could not answer.

**Which spelling is the *name* is itself editable.** "IWI" and "Israel Weapon
Industries" are one firm, and the name is what gets written onto every listing
the row matches — so which of them holds that job is a real decision, and it
was one you could not make. Editing the Name field is not the same operation:
a rename drops the old spelling, so the row stops recognizing the text it was
built to recognize, and it strands every listing already stamped with the old
name under a name nothing has any more. Both halves have to happen together.

So each of the three tabs has **Primary name … Change…** at the top of its edit
dialog, offering the row's own spellings — never a new one, because inventing a
name there would be a rename in disguise and a rename has to go through the
duplicate check. Picking one promotes it, demotes the old name to an alias, and
restamps the listings carrying it, in a single step. A model has nothing to
restamp: a listing points at it by id (`items.firearm_model_id`), which is
exactly why renaming a model was always safe and renaming the other two was not.

**The spelling being promoted is very often also a row.** Aliases mostly arrive
by *merging*, and a merge leaves the source behind as a tombstone pointing at
the target — five of `.308 Winchester`'s nine spellings are merged rows of their
own. Taking such a name violates the unique index on `name`, which reached the
page as an unexplained HTTP 500 in the middle of a rename. Now the live row and
its own tombstone **swap** names: both survive, the merge pointer survives, and
afterwards the tombstone reads "`.308 Winchester` was merged into
`7.62x51 NATO`", which is what happened told in the naming that now applies. A
collision with a row that is *not* this row's tombstone is refused with a
sentence saying so — two live rows exchanging names is a merge, and that is a
different decision.

**Deleting is not how a row gets rejected, and the page now says so.** Every
`propose_*` in `services/armory.py` looks a name up **regardless of status or
enabled**, so any surviving row — disabled, pending, merged — permanently stops
that name being proposed again, and a deleted one comes back the next time a
scan meets it. *The row is the tombstone.* So the trashcan confirms first, and
when the row is one a scan proposed it offers **Disable instead** as the
primary action; delete stays for the case it is right for, which is a row
somebody created by mistake.

Calibers gained an `enabled` switch (migration 0018) so all three tables answer
that the same way. Before it, a caliber's only durable "no" was *Send back for
approval* — the same mechanism wearing a name that reads like an undo rather
than a decision.

**An armory edit writes through to the listings.** Promoting a row used to set
a status and stop, so the listings it now explained kept saying they matched
nothing until the next scan or a hand-run `reclassify` — which is how a
Smith & Wesson M&P40 came to be approved while the M&P40 listing beside it
still showed no model. Promote, send back, edit and delete now re-match, and
report how many listings moved, so a change that did nothing is visible as
nothing. Scoped rather than exhaustive: an edit can only change the answer for
a listing whose text contains one of the spellings involved, which is the same
approach the maker path has used since it existed. `make reclassify` remains
the way to force a full rebuild.

**Every row can be deleted, makers included.** That tab had only *Merge…* for
a long time, which made merging the only way to get rid of a proposal that was
simply wrong — and merging is the wrong tool for that, because it moves the
source's spelling onto the target *as a live matching rule*. Folding a
scan-proposed `PD Trade` into a real firm would have made a vendor's shelf
label match 228 titles and stamp every one of them with that firm. Merge is for
two names for one thing; delete is for a name that was never a thing. Deleting
a maker re-derives every listing that carried it, and says how many moved.

**A manufacturer is a tab here, not a page of its own.** Opening one expands to
the models the armory says that firm built, with **+ Add model** offering a new
one with the maker already ticked. A model built by nine firms appears under all
nine, and it is the *same row* — opening it from any of them edits one record,
whose caliber and kind are stated once. That is the whole reason the makers were
folded in: a flat list of model names per firm could only say "this firm made
something called M44", so a designation two firms both made had to be dropped
from maker-matching entirely. Now the same fact is expressible directly, and a
model with exactly one maker names it while a model with nine names none.

**Every column sorts, and the default is the name.** The tables arrive from
the API in the order that makes sense to the API — models and calibers by name,
makers by `position`, which is the order their matching rules are tried in and
is no way to read fifty firms — so the page sorts them itself. Clicking a
header sorts by that column; clicking the one already sorted reverses it, and
ties fall back to the name so equal counts still read alphabetically.

The comparison is `Intl.Collator` with `numeric: true`, because these names are
mostly numbers and a plain string sort reads them wrong: it puts "Model 1873"
before "Model 94", "M1903" before "M91/30", and "12 gauge" before "7.62x54R".

**Calibers get their own comparator**, because for them even numeric collation
is wrong. A caliber's leading number is not one kind of measurement:

| Written | Is | Sorted on |
| --- | --- | --- |
| `.303 British` | a fraction of an inch | 0.303 |
| `7.62x54R` | millimeters | 7.62 |
| `12 gauge` | a bore gauge, where a bigger number is a *smaller* bore | 12 |

Read as ordinals, ".303" sorts after ".45" — 303 against 45 — when as bore
diameters the .303 belongs between .30-06 and .308. So the leading number is
parsed for what it actually is, the three shapes are kept in separate blocks,
and each block is numeric within itself:

```
.22 LR · .30-06 Springfield · .303 British · .31 · .32 ACP · .38 Special ·
.38 Super · .380 ACP · .410 bore · .45 ACP · .45-70 Government · .450 ·
.455 Webley · .577 · .58 | 4.25mm · 5.56x45mm NATO · 7.62x54R · 9mm ·
10.4x38mm Swiss · 26.5mm Flare | 12 gauge · 20 gauge
```

Note `.577` before `.58`, and `.45-70` reading as 0.45 — the 70 is grains of
powder, not part of the bore. Where the bore is genuinely shared, as it is by
`.38 Special`, `.38 Super` and `.380 ACP`, the name settles the order.

The blocks are kept apart rather than converted to a common unit. Interleaving
".30-06 Springfield" with "7.62x54R" because they are the same bore would be
true, and nobody scanning a list for a cartridge reads it that way.

The **merge dialog** is always alphabetical whatever the table behind it is
sorted by, and it offers every row of that kind rather than the ones the status
filter admits. That second part was a real limitation: a merge folds a row that
is usually pending into one that is usually in production — a freshly
discovered "Mosin" into the approved "Mosin-Nagant" — and the filtered list
made exactly that impossible.

**Approving is a checkbox in the header away.** Each tab selects everything it
is currently listing — which, on the default "Awaiting approval" view, is the
whole queue for that tab — and promotes it in one go. The request is sent in
batches, because a single call is bounded and select-all on a grown armory is
exactly what outruns it.

**A maker an admin types is the one exception, and it is deliberate.** Models
and calibers arrive awaiting approval however they were created, because
filling a form in is not the same as having checked it. Saving a *maker*
re-files every listing it can reach and reports how many moved — that is the
whole point of the page — and a pending maker matches nothing, so one typed by
hand arrives in production. A maker a **scan** proposes still arrives pending,
like everything else discovery writes.

**Nothing decides anything until a person says so.** Every row is either
*awaiting approval* or *production*, and only production rows fill in a
caliber, supply a country or settle what kind of gun a listing is. That is
what would make it safe for a scan to write down every designation it does not
recognize: a proposal is inert, it is recorded once rather than re-asked on
every scan, and it waits somewhere an admin can rule on it. Promoting is
one-way and sending a row back is a separate button, because "I have checked
this" and "I no longer trust this" are different statements.

**A designation that identifies nothing is disabled, not deleted.** Discovery
proposes bare designations, and some of them are claimed by two unrelated guns:
`M16` was matching French **Berthier M16 carbines in 8mm Lebel**, `Model 60` the
H&R Reising .45 carbine *and* the Bernardelli .32 pistol, `Model 1917` the Colt
revolver *and* the Enfield rifle. A row like that is worse than no row — it
stamps a model onto a listing it knows nothing about — so it is turned off with
a note saying which guns collided, rather than removed. The row stays visible,
the note survives a re-seed, and nothing has to be re-discovered to find out it
was rejected. `DC8` and `MOS8` turned out to be Glock option codes.

The evidence for that judgment is in the listings themselves: a designation
whose own matches disagree about **rifle versus handgun** identifies nothing.
Country and caliber variation is normal by contrast — an FN-49 really was built
in Belgium for Egypt and Argentina in three chamberings.

**Every scan fills the queue.** `services/discovery.py` reads the listings a
scan just stored and writes down the cartridges, firms and designations the
armory cannot explain, as pending rows. `make armory-discover` does the same
over the whole catalog, for stock collected before this existed and after any
change to the rules below.

**The risk it is designed around is not missing things. It is junk** — a queue
nobody reads is worse than no queue, and the way to get one is to propose every
capitalized word in a title. Each rule was measured over all 2,014 stored
listings before it was kept, and each is tighter than the obvious version:

| | How a candidate is found | Measured |
| --- | --- | --- |
| **Calibers** | The classifier's own reading, which is either a name from a closed vocabulary or a well-formed cartridge like `10.35x22mm`. | 57 proposed, no junk — something already had to look like a cartridge |
| **Models** | Designation *shapes*: `Model 1873`, `Type 99`, `K98k`, `No.4 Mk.I`, `vz.24`, `M91/30`, `CZ75B`. Only from a listing that is a firearm and that the armory cannot already match. | 287 proposed, nearly all real |
| **Manufacturers** | The capitalized words immediately before a designation — `Bernardelli M1934`, `Norinco Type 56` — because a firm's name has no shape to recognize. | 20 proposed, ~4 junk |

Three things the extractors deliberately refuse, each of which reached the
queue during development:

- **Anything in parentheses.** That is where vendors put lot and SKU codes —
  `(L2026-10870)`, `(FG389)`, `(SGR110)` — and every one has a designation's
  shape.
- **A cartridge as a model.** `GP11` looks exactly like a designation and is
  the Swiss service round, so a candidate the caliber registry recognizes is
  dropped.
- **A firm seen only once.** A designation is a shape and can be trusted on
  first sight; a maker is a *position* in the title, so a candidate has to
  appear in two different listings before it is written down. A leading-capitals
  rule was tried first and measured at about half junk — it proposed "U.S.",
  "Ben's" and "Vietnam Bring-Back Chinese" as firms.

Model and maker candidates are read only from listings already classified as a
firearm. A bayonet listing names the rifle it fits, and proposing that rifle
from it teaches the armory nothing it can trust.

**Getting an admin's edits back into the repository.** The armory is curated
on a running instance and shipped from `backend/app/seed/armory.yaml`, so the
two drift the moment somebody approves a model in production. `armory export`
writes the database back out in the seed file's own shape and a stable order —
statuses included, because a row an admin promoted should arrive at the next
instance as production rather than as a demotion — and `armory sync` reads such
a file back.

**From the Armory page there are two buttons**, because an administrator using
the web pages has no shell on the server and telling them to get one is not an
answer to "how do I keep what I just curated". **Download armory** saves the
file — a plain link, which only works because the session is a cookie, the same
reason the listing export is one. **Email it to me** sends it, attached, with
what to do with it in the body. To the requesting admin's own address and no
other: this is the whole curated catalog, and a box that could send it anywhere
is a way to take it out with one stolen session.

Or from a shell, which is the same bytes:

```
sudo -u milsurp env MILSURP_ENV=production /opt/milsurp/.venv/bin/python \
  /opt/milsurp/backend/cli.py armory export --file /tmp/armory.yaml
```

Then copy that over `backend/app/seed/armory.yaml` and **read the diff before
committing** — that is the review, and it is the point of the stable ordering.
The export carries the *whole* armory, pending and merged rows included, so
what the diff usually shows is a handful of rows `discover` proposed from that
instance's listings and nobody has ruled on yet. Those are the ones to think
about; an approved model with its aliases and country is the part you are
trying to keep.

`sync` is the destructive counterpart to `seed` and therefore plans first and
applies second, and it leaves rows the file does not mention alone unless
`--prune` is given: the armory is curated in two places, and a row missing from
the file is more often unexported than unwanted. `backend/tests/test_armory.py`
pins the round trip — export then sync is a no-op.

**Taking a cleaned-up file back to an instance.** *Load shipped armory* only
adds what the database lacks, awaiting approval, and never touches a row
already there — so a file in which duplicates were merged or aliases moved
reaches nobody who already has the rows. *Apply shipped armory…* does the
`sync` from the page: it shows every row it would add and every field it would
change, and only applies on confirmation. Nothing is deleted from the page.
The listings mentioning any spelling involved, before or after, are matched
again, as an edit by hand does.

**Every load is written down, row by row.** Load, apply and both CLI commands
record one *created*, *edited* or *deleted* event per row they touch, with
what an edited row held before — so the audit log says exactly what a load
changed, and each change can be undone from the log on its own, like an edit
made by hand. A load from the page adds one summary event on top.

**And it can be put back.** Every armory edit and deletion records what the row
held beforehand, and the audit log offers an **Undo** beside it. That pairing is
deliberate: the count is what makes somebody want the undo, and until both
existed the page could tell you it had moved four hundred listings and offer no
way back.

Undoing a *delete* re-creates the row, which cannot have its old id — the
listings pointing at it were unlinked when it went. It does not need one: the
armory matches by spelling, so re-reading every listing that mentions the
restored names links them to the new row and the count returns. A revert is
itself logged and is not revertible, because undoing an undo is the same
operation on a newer event.

**An armory edit says what it cost the catalog.** Approving a model, adding an
alias to a cartridge, switching a row off or deleting one re-matches every
listing whose text mentions any of the spellings involved — which is the point
of the table, and is also several hundred listings changing while somebody
looks at one dialog. Each of those writes now reports how many were re-matched,
in the same words the maker endpoints have used since they were written: *"3
listing(s) re-matched."* The number was already being computed and thrown away
on exactly the two edits that move the most.

It covers the armory's own reach and no more — the model link and the caliber.
A listing's country, maker and kind are settled by rules that live elsewhere,
and re-deriving them from here would duplicate `_apply_catalog` in a second
place, which is a mistake this codebase has already made twice. `reclassify`
remains the way to rebuild everything.

**Merging is how the same thing said twice becomes one thing.** "Mosin" folds
into "Mosin-Nagant", "7.65mm Browning" into ".32 ACP". The source's spellings
move to the target, so nothing it used to recognize stops being recognized,
and every listing carrying the old name is restamped. The merged row stays,
marked and pointing at its target, so a wrong merge is an undo rather than an
archaeology exercise.

**Deciding a merge means looking at what each row is holding**, so every row
carries an eye alongside its merge and delete buttons: it opens the inventory
filtered to exactly the listings that row accounts for. Three things about the
link are deliberate, because each changes what comes back:

- **A model filters by id; a caliber and a maker filter by name.** That is what
  a listing stores — `items.firearm_model_id` is a real foreign key, while
  `items.caliber` and `items.manufacturer` are the text a scan read off the
  shop. Filtering a model by name would miss every listing matched to it under
  a different spelling, which is most of the interesting ones.
- **The aliases go in with the name.** The filter matches the stored string
  exactly, so a row with aliases needs one value per spelling or it shows half
  its listings — the same half-answer that makes a merge look unnecessary.
- **Everything, not just what is in stock.** A pending row usually arrived from
  a listing that has since sold, and defaulting to available would answer "no
  listings" for precisely the rows most in need of a decision.

**Where a listing is from: three answers, weakest last.** The listing's own
always wins — whoever wrote it was looking at the gun. Then the model, which
states where the *pattern* comes from and is right about it. Then, and only for
a listing that still has nothing, **the maker's own country**.

That last one is a proxy rather than a statement, and it is wrong for exactly
the cases surplus is full of: a Yugoslav-built M24/47 is a German pattern, an
Egyptian Hakim a Swedish one. It is asked anyway because it is where the blanks
were. Measured over 4,562 active listings: 1,407 had no country at all, and
**1,247 of those already carried a maker** — Glock on 143, Smith & Wesson on
132, Colt on 126, Mauser on 100. Filling from the firm took country coverage
from 69.2% to 91.5%. The order is enforced in one line of `_apply_catalog` and
pinned by `backend/tests/test_country_precedence.py`, which uses Zastava and
the M24/47 deliberately: a fixture where the model and the maker agree would
pass whatever order they were asked in.

**A cartridge named after a firm is not that firm.** A great many surplus
rounds are called after whoever designed them, and a title carrying one names
the firm without being about it. The maker rules are tried in the admin's
order and the first to match wins, so this was not even a question of which
appeared earlier in the title: `.40 S&W` on a Glock filed **34 Glocks under
Smith & Wesson**, and `7.65mm Browning` on a Walther filed **46 Walthers under
Browning**. Cartridge spellings now come out of the title and the description
before the maker rules run — and the caliber is still asked *last*, on its own,
because "7x57mm Mauser" naming a maker the listing never mentions is a real
answer and stays one. Over the stored catalog: 133 listings corrected, 8 lost a
maker, and seven of those eight were also corrections (a Hammerli, a CETME and
a Škorpion are not Remington, S&W or Browning either).

The difficulty is entirely in telling a cartridge from a pattern number, and
three rules do it: a bare four digits is a year (`Model 1909 Mauser` keeps its
maker), a number introduced by "Model"/"Type"/"Pattern" is a designation
(`TURKISH Model 38 Mauser`), and a number after a slash is the second half of
one (`Model 1909/47 Mauser`, `Model 1910/22 Browning` — missing that cost
thirteen listings their maker on the first measurement).

**What the catalog will not do is argue with a dealer.** It normalizes a
stated caliber — the two spellings are one answer — and fills in a blank one,
and stops there. Sixty years of surplus is full of rebarreled and rechambered
guns, and the vendor has the thing in their hand.

**A listing's armory match is redone on every scan**, not decided once when it
was first met. Approve a model today and tonight's scan links every listing it
reaches; rename it, disable it or send it back for approval and they let go
again. That rests on `_upsert_item` calling `_apply_catalog` for *every*
listing a scraper yields rather than only the ones whose price or text changed
— which is pinned by a test, because a scan that quietly stopped re-matching
anything unchanged would look exactly like the armory not working, on the
listings least likely to be looked at.

**And the item page shows its working.** A matched listing carries a **What the
armory knows** button on its Model line, opening a panel with the pattern's
country, what it chambers, who built it, the reference link and whether the row
has actually been approved. It is a panel rather than four more lines in the
facts list because it answers a different question: those facts describe *this
listing*, these describe the pattern, and the two are allowed to disagree. A
Steyr M95 in 8x56mmR sold by a dealer who wrote 8x50mmR is not a bug in either
place, and one list would read as though it were.

#### Getting it in and out

The knowledge is versioned in the repository, in `backend/app/seed/armory.yaml`,
rather than inside a migration. A migration runs exactly once per database and
can never be corrected afterwards, which is the wrong shape for a list meant to
grow for as long as the site does.

```
make armory-seed      # add what the shipped file has and this database does not
make armory-discover  # propose rows from every stored listing (scans do their own)
make armory-export    # write this database's armory OVER the shipped file
make armory-sync      # preview what the shipped file would change here
make armory-apply     # carry that out (prune=1 to also delete)
```

`seed` is additive and matches on the name: a row already present is left
exactly as it is, edits and approvals and all, so it is safe on every deploy
and is how a later release's additions reach a running installation. The
corollary is worth knowing before it surprises you — a row *deleted* from the
database comes back, as pending, on the next seed, because "missing" and
"deleted" look the same from there. Deleting is not how a row gets rejected;
leaving it pending or turning it off is, and both survive a re-seed.

`export` writes straight over the versioned file, because the point of keeping
it under version control is that the change arrives as a reviewable diff.
Nothing is at risk if the result is wrong: discard it.

The file lives in `backend/app/seed/`, and deliberately **not** in a directory
called `data/`. This repository's .gitignore carries an unanchored `data/`,
which matches a directory of that name at any depth — the seed file sat in
`backend/app/data/` for a while, was never committed, passed every test locally
and then failed twelve of them in CI with a `FileNotFoundError` that said
nothing about the cause. A test now asserts it is where the code expects it and
not under any ignored directory.

`export` writes what the database holds in a stable order, so a diff shows what
actually changed. Statuses go with it, so a row promoted on one instance
arrives as production on the next.

`sync` is the destructive counterpart, and therefore plans first: it prints
every add, every update with the fields that differ, and every deletion it
*would* make, and does none of it without `--apply`. Deletions need `--prune`
on top, because a catalog is curated in two places and a row missing from the
file is more often unexported than unwanted.

### What this application calls itself

`Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like
Gecko) Chrome/156.0.0.0 Safari/537.36` — current Chrome on Windows, since
2026-10-11, in the default and in production alike. The Chrome version is
pinned and ages; bump it when it falls well behind the current release
(`test_user_agent.py` holds the shape and a minimum version). A shop that needs
something else gets it through `scraping.user_agent_overrides`.

For a while the default was the application's own name,
`Mozilla/5.0 (compatible; MilsurpMonitor/1.0; +https://milsurpmonitor.com)` —
but production's config still carried the old Linux string, which is how
Checkpoint Charlie's went unscanned from 2026-10-06 until the nightly canary
flagged it. What follows is why that string must never come back.

The agent used to claim Chrome 124 on Linux, and Checkpoint Charlie's refused every uncached request for nine
days because of it. They sit behind Hostinger's CDN, and the CDN was matching
one exact pair — `X11; Linux x86_64` with `Chrome/124.0.0.0`, the stock string
of headless scraping tooling. Either half alone passed: Linux with a current
Chrome was fine, Windows with Chrome 124 was fine.

It read as a rate limit for months, and four measurements took that apart:

- **The first request was refused**, with nothing before it. No pace fixes a
  limit that starts at one.
- **The 429 had an empty body and none of the origin's headers** — no
  `x-powered-by`, no `x-litespeed-cache`, where the working pages had both. It
  was generated at the edge; their server never saw it.
- **The same URL answered 200 and 429 depending on the cache.** The catalog was
  being served from the CDN cache; everything else hit the rule.
- **Alternating agents on one URL, seconds apart**: ours 429, Firefox 200,
  ours 429, Firefox 200.

An honest name also cannot go stale the way a pinned version does — claiming
Chrome 124 two years on is what made it a recognizable signature rather than a
disguise. The change was verified against **all 28 shops** with the canary
before it was made, and `backend/tests/test_user_agent.py` pins it, including
the line in `config.yaml.sample`, which sets the value explicitly and would
otherwise override whatever the code says.

### A certificate that works in a browser and not here

"unable to verify the first certificate" from a site that shows a padlock in a
browser is almost always a server that sends its own certificate without the
intermediate linking it to a trusted root. Browsers fetch the missing one
themselves, from the address printed in the certificate; Python does not.
Clyde Armory was off the list for weeks over this.

**Do not switch verification off.** Instead, fetch the intermediate from the
certificate's "CA Issuers" address (`openssl s_client -showcerts` shows the
chain, `openssl x509 -ext authorityInfoAccess` the address), check it
completes the chain with `openssl verify -CAfile $(python -m certifi)
-untrusted intermediate.pem leaf.pem`, and add it to
`backend/app/scrapers/certs/extra-intermediates.pem` with a note saying which
site needs it. Every scrape session trusts certifi's roots plus that file
(`base.ca_bundle`), so the chain is verified end to end.

### robots.txt

Every scraper obeys it: `Disallow` rules are enforced before a request is made,
and a `Crawl-delay` becomes the floor on the politeness delay. This is real work
rather than a formality — Collectors Firearms asks for ten seconds between
requests, which makes a scan of their catalog half an hour of wall clock, and
they disallow query strings entirely, which rules out the WooCommerce Store API
their shop would otherwise serve.

A scraper can ask before it fetches, so it can choose another route rather than
fail:

```python
if ctx.allowed(url):
    ...
```

An unguarded fetch of a disallowed URL raises `Disallowed`.

**What an unreadable robots.txt means depends on how it failed**, and the split
follows RFC 9309:

| Answer | Reading | Effect |
|---|---|---|
| 5xx, 429, connection failure | "not now" — *unreachable* (§2.3.1.4) | off limits, and **not** remembered, so the next request asks again |
| 404, 410, **401, 403** | "no file here" — *unavailable* (§2.3.1.3) | nothing is restricted |

A blip therefore cannot quietly switch off a vendor's rules, and a file that
genuinely is not there cannot quietly switch off a vendor.

401 and 403 sat in the top row until they had cost listings twice. J&G Sales
are behind Cloudflare, which answered a single `/robots.txt` with 403: the whole
site was denied for the cache's full hour, every section warned "robots.txt
disallows", the scrape returned nothing and 64 listings were de-listed — and
their robots.txt allows all of it. `static.wixstatic.com` answers 403
permanently, which left Hunter's Lodge unable to fetch the flyer its entire
catalog is derived from, masked only because the unchanged-flyer short circuit
returned before trying. The reading that a 401 or 403 means "behind a login, so
private" is right for a genuinely auth-walled file and wrong for the case that
actually occurs, which is bot management in front of a file that permits
everything. A host that does not want to be crawled still has every ordinary
way of saying so, starting with refusing the requests — which this code already
honors, and which the cooldown register above is built around.
**`scraping.obey_robots: false` is almost never the right tool.** It turns
every restriction off on every site, which is a far bigger decision than the one
anybody actually wants to make. For a single vendor who has given explicit
permission there is a narrow form — one host, named path prefixes, and a stated
reason:

```yaml
scraping:
  robots_exceptions:
    - host: shop.joesalter.com
      prefixes: ["/image/"]
      reason: "vendor confirmed by email, 2026-09-11"
```

That is the whole feature. **The reason is required and a blank one is refused
at load time**, because an exception nobody explained is indistinguishable from
a mistake once the person who made it has moved on. `prefixes: ["/"]` is refused
too — that is `obey_robots: false` wearing a disguise, and one that would not be
obvious in a review. Every use is announced once per scan, in the progress log
the operator actually reads, with the reason attached; it is deliberately *not*
a warning, because doing what somebody configured on purpose is not a fault and
must not make the site PARTIAL.

Joe Salter is the case it exists for: their robots.txt disallows `/image` and
every product photograph OpenCart serves lives under it, so the choice was
pictures or nothing. **Out of the box that vendor still ships without
pictures** — the scraper asks `ctx.allowed()` and believes the answer, so a
config file is the only thing that changes it. See `RobotsException` in
`app/config.py`.

**Check a real vendor's rules with the real call**, not a scratch script:

```python
Robots.parse(text).allows(path, user_agent)   # path first
```

The argument order has bitten once. A probe written the other way round reports
"allowed" for everything, because it matches the user agent against the rules
and looks for a group named after the path — which is exactly the answer you
were hoping for, arriving for the wrong reason. `ctx.allowed(url)` is the
production path and gets it right; ad-hoc checks should go through that or copy
its call.

**A site can disallow its own pagination.** Classic Firearms carries
`Disallow: /*?p=`, which is how Magento pages a category — so their category
listings stop at page one however many products are behind them. Two things are
worth trying before writing a site off: a page-size parameter (`?limit=`,
`?product_list_limit=`) may be permitted where `?p=` is not, though it may also
be ignored by the server; and the sitemap declared in robots.txt is the
sanctioned route to a full catalog, since a sitemap exists precisely to tell a
crawler what to fetch. Both were checked on that site — the first is allowed and
ignored, the second works.

### Being told to slow down, and being refused

A 429 is an instruction about the rest of the scan, not about one request.
Collectors Firearms publishes `Crawl-delay: 10`, was crawled at exactly that
pace, and still returned 429 after sixteen minutes: their limiter counts over a
window that ten seconds a request eventually fills. So a 429 sets a *standing*
slower pace for that host — 30 seconds at least, doubling on each further
refusal, honoring `Retry-After` when it is given — and every later request in
the scan pays it, not just the retry.

That escalation is capped at five minutes a request, and the cap is where the
meaning changes. A refusal that arrives when there is no slower left to go
cannot be "you are asking too often", so it fails immediately instead of
sleeping through three more attempts at a pace already shown not to work.

**Being refused is remembered across processes.** A pace learned inside one
scan used to die when that process exited, so the scheduler, the CLI and a
`make photos` run each rediscovered the same rate limit separately — which from
the vendor's side is not one crawler being told to slow down, it is several
ignoring the same instruction.

`app/services/cooldown.py` keeps a `host_cooldowns` table, and every fetching
path consults it before making a request. Three things about it are deliberate:

- **It is published only once the in-process backoff is exhausted.** A single
  429 means "slow down" and is handled where it happens; being refused *at the
  slowest pace available* is a different statement, and that is the one worth
  sharing. Publishing on the first 429 would have a scan abandon a whole vendor
  over a hiccup.
- **It is per host, not per site.** A rate limiter counts requests to a
  hostname, and a vendor's catalog pages and their uploads directory are
  usually the same one.
- **It fails open.** A cooldown that cannot be read means "carry on", never
  "fail the fetch" — an application whose HTTP layer stops working because a
  table is missing is a worse failure than asking a vendor too often.
- **Trust comes back one step at a time, and the pace outlives the process.** A
  success used to delete the row outright, which meant eight refusals of
  evidence were erased by one photograph arriving; the next request then went
  out at full speed, because the pace learned from a 429 lived only in the
  process that learned it. checkpointcharlies.com sat in that sawtooth for
  three days — pause, lapse, full-speed burst, refusal, pause — and every scan
  in between reported FAILED for a reason that had nothing to do with the
  vendor's markup. Now a success decays the count by one and lifts only the
  pause, and `pace_for()` turns whatever count is left into a gap every fetcher
  honors. A host that refused eight times answers eight times to earn full
  speed back, which is a few minutes rather than never.

A photo skipped because its host is resting does **not** count as a failed
attempt, or a cooldown would burn a photograph's whole retry budget without a
single request being made.

**A pause ends by itself.** The wait doubles with each refusal up to an hour,
and once it is up every fetcher resumes — slowly, at the pace the refusal count
still earns — with no intervention. That is the "cooling off" the whole thing is
for. `cli.py resting` shows both states side by side, because they are
different: **PAUSED** is "do not ask at all, for this long", **PACE** is "ask,
but leave this much between requests". The Sites page shows which hosts are
resting and why, and an admin can lift one early with **Stop resting** once the
cause is known and fixed; `cli.py resting` and `cli.py resting --clear` do the
same from a terminal. Lifting it is deliberately a separate button rather than
a confirmation on Scan now: the pause exists because the vendor's server
refused us, so going back before they asked is a decision about them.

**A hosted platform can rest as a whole.** A Shopify store is not its own web
server: every one answers from Shopify's edge, and that edge counts this
address across all of them. In November 2026 it began answering 429 to the
first request of every Shopify scan, and to Shopify stores this application has
never read, while each shop's own hour-long pause kept walking back into it.
So a scraper names the hosted platform it is on (`platform` on the Shopify,
BigCommerce and Wix base classes; a WooCommerce shop runs on its own server and
names none), every 429 from such a shop is written to `platform_refusals`, and
when **two different shops on one platform answer 429 within a day**, every
shop on that platform rests for **a week** (`app/services/platform_rest.py`).
The rest is ordinary `host_cooldowns` rows marked with the platform, so
everything above applies to it, plus three things of its own: a stray success
does not end it early, the scheduler starts no scan into it (they are due the
moment it ends), and neither the canary nor the "stopped scraping" mail reports
a shop for it. The administrators get one mail when it starts and none when it
ends, because nothing needs doing then: the shops are simply fetched again. On
production's two months of scans before this existed, the rule would have fired
only once, on 2026-10-31, three days before the Shopify scans failed outright.

**When a photograph will not arrive.** The photo queue is rows with no file
yet, so a URL that can never work looks exactly like one not reached — and used
to be retried on every scan for the life of the listing, silently. Each row now
counts its `attempts` and keeps the `last_error`; the queue is read
fewest-failures-first so a dead URL drifts to the back instead of consuming the
per-scan budget ahead of photographs that would work; and after three failures
it is left alone.

**Only a failure that will still be true tomorrow counts.** A 404 or an
unsupported content type is a property of the URL and is worth giving up on; a
429, a 503 or a timeout is a property of the moment, and letting those
accumulate would strand every photograph a busy afternoon touched — which is
what the host cooldown exists to prevent, not to cause. Transient failures are
recorded and retried; bounding them is the cooldown's job. `make photos-retry` clears the counts once the cause is fixed,
which is the right thing to do by hand and the wrong thing to do on a schedule.

**When a shop refuses a page.** A page that cannot be read costs what was on
that page, and nothing more. Both storefront base classes apply that twice:

- A failed **product page** costs that listing its description and gallery. The
  card already carried the title, the price and a thumbnail, which is what price
  watching actually needs. After three refusals in a row the run stops asking
  for product pages at all, rather than walking the whole catalog one pointless
  request at a time.
- A failed **catalog page** stops that section there. Two pages read and the
  third refused is two pages of listings worth keeping. The first page is the
  exception: a section that could not be opened at all yielded nothing, and
  nothing is not a partial result.
- A section we **declined to ask for** is not the same as a section the vendor
  refused. When an earlier refusal has put the host in a cooldown, the next
  section raises `HostResting` before any request goes out; that is our own
  decision, so it costs that section and the walk goes on. A scan where *every*
  section was skipped that way still fails loudly, and says in as many words
  that nothing was read and nothing was de-listed — a silent empty scan is the
  outcome worth being afraid of, because the thing downstream of a scan is
  de-listing.

All of it goes through `ctx.warn()`, so the run reports PARTIAL and says why.

**A run that asked for nothing raises `HostResting`, not `ScrapeError`, and the
type is load-bearing.** Both were the same sentence for a while and they are not
the same event. The canary reports a resting host as `RESTING` rather than
`BROKE`, and `schedule_next()` reads the exception's `seconds` to decide when to
come back — so a shop whose thirteen sections were all skipped over a plain
`ScrapeError` was mailed out as broken every morning for a week while the
register was doing exactly what it was built to do, and the next attempt was set
for the following day.

**And `RESTING` alone no longer fails the canary.** A resting shop whose last
scan that read listings (partial counts) is within three of its scan intervals,
or three days, whichever is longer, passes with a note: "in our own cooldown;
last read 11h ago". Past that, its listings are going stale, and it fails and
says since when. A shop that times out or errors is probed once more at the end
of the sweep, and one that answers then also passes with a note.
`cli.py canary --no-retry` reports the first answer instead.

**Photographs cannot fill the disk.** They are most of what this application
stores, and on a machine where they share a filesystem with the database, a
full disk stops the database; that happened in production on 2026-09-27.
Photo downloads pause while less than `scraping.min_free_disk_gb` (default 5)
is free where images are kept, and the canary warns when any filesystem it
writes to (photographs, backups, database) drops under 10% free or twice that
floor, whichever is more room.

It is set for just after the pause instead, floored at five minutes and never
later than the site's own interval. A run like that takes under a second and
learns nothing, and the pause it walked into is an hour at the very most —
spending a whole day of a shop's listings on it is the wrong trade. The floor is
what stops a host that goes on refusing from turning a daily scan into a retry
loop: the register doubles its own pause from a minute towards an hour, and the
retry follows that pause rather than racing it.

Checkpoint Charlie's paid for these rules, and then for a larger lesson about
diagnosing from a single probe. A `curl` comparison seemed to say the answer
plainly — `/product-tag/cr/` returned 200 and `/product/…` returned 429, at any
pace and with or without browser headers — so the first fix addressed product
pages alone. The full run showed more: after an hour of refusals they stopped
answering *anything*, and the scan died on page 3 having walked 24 listings and
saved 5, reporting nothing found. Nine failed scans against one partial.

**None of it was rate limiting.** Their CDN refuses one specific user agent
string — the exact pair `X11; Linux x86_64` and `Chrome/124.0.0.0`, either half
alone being fine — and had been refusing it since the first request of every
run, which is the fact that should have ended the rate-limiting theory on day
one. What proved it: the *first* request of a cold run got a 429; the 429 was
edge-generated, with an empty body and none of the origin's headers; the same
URL returned 200 from cache and 429 cache-busted; and two requests seconds
apart with different user agents came back 429 and 200, twice. The honest bot
string in `config.yaml` fixed it, verified against all 28 shops — every one
answered, and Checkpoint Charlie's went from `RESTING` to `ok 3 in 1.3s`.

The general lesson is worth more than the fix: **a symptom that looks like
volume can be identity.** Backoff, pacing and cooldown logic all quietly assume
the vendor would say yes to a slower version of the same request, and every one
of those mechanisms behaved correctly here while making the real cause harder
to see. The question that settled it was not *how fast are we asking* but *is
there any version of this request they answer* — which one alternating-pair
experiment answers in about ten seconds.

`backend/tests/test_user_agent.py` pins the string, including in
`config.yaml.sample`, which sets it explicitly — so an installation copying the
sample gets whatever that line says, whatever the code default is.

### Detail through the WooCommerce Store API

A WooCommerce card already carries the product id: it is the `post-N` class the
external key is built from. So a whole page of listings can be filled in with
one `?include=` request to `/wp-json/wc/store/v1/products` instead of one
product page each. A scraper opts in with `store_api_details = True`, and
`WooCommerceScraper._detailed()` asks the batch first, falling back to the
product page for anything it cannot answer — a deleted product, a shop that
turns the endpoint off, a 500. The fallback is the normal path, not an error
path; it is what every shop without the flag does for all of them.

Measured against Checkpoint Charlie's, one section, the same twelve listings:

| | requests | time | median description | images |
| --- | --- | --- | --- | --- |
| product pages | 13 | 89.9s | 143 | 152 |
| **Store API** | **2** | **7.9s** | **399** | 152 |

**The description column is the part worth noticing, not the speed.** The prose
these shops write lives in WooCommerce's *short* description, and the theme
renders only part of it above the fold — so descriptions scraped from product
pages have been quietly losing most of their text. The scraper takes whichever
of the two fields is longer, because which one holds the writing is a per-shop
habit rather than a rule. Identical image totals are the check that both paths
are reading the same product.

Only Checkpoint Charlie's has the flag on today. It would apply to most of the
WooCommerce vendors here, and each one should be measured the same way before
being switched — an endpoint answering 200 is not evidence that its answer is
better than the page's.

Fifty-nine vendors are read today. Five more are queued in
[ROADMAP.md](ROADMAP.md) -- WIS Transfers, Liberty Tree Collectors, Family
Firearms & Finishes, Dixie Gun Works and Lodgewood, all waiting on a
bot-control rule that turns this application away -- grouped by
the platform they run on because one base class unlocks a whole group.

**A shop with no platform at all** -- a hand-made catalog of section pages, each
listing a card, perhaps with a product page behind it -- is a subclass of
`CatalogPagesScraper` (`backend/app/scrapers/catalog_pages.py`): it supplies the
sections and a parser for one page, and, where the product page is worth
reading, a parser for that. The walk, the de-duplication across sections,
reading each product page once, and giving up on product pages after a run of
failures rather than failing the scan are the base class's. David Condon,
OldGuns.net, Horse Soldier and Arms of America are built on it.

## Testing

```bash
make test            # both suites, both coverage gates
make test-backend    # pytest
make test-frontend   # Playwright
make test-visual     # each main page against its baseline image (needs Docker)
```

| Suite | Tool | Tests | Coverage | Gate |
|---|---|---|---|---|
| Backend | pytest | 3,870 | 89.1% | 83% |
| Frontend | Playwright | 265 | 89.6% lines | 86% lines |
| Visual | Playwright | 13 pages | — | 0.2% of pixels |

**Both suites spread over the machine's cores.** The backend runs one pytest
worker per core (pytest-xdist, `--dist=loadfile`), each on its own temporary
database: 5,672 tests in about 4 minutes 40 seconds on eight cores. The
frontend runs a Playwright worker per two cores, each against its own app
server and its own copy of the sample database, because the suite writes as it
goes: about 14 minutes on eight cores where one worker took 37. Running named
files keeps to what they need -- one process for named backend files, a worker
per named spec. `MILSURP_TEST_WORKERS` and `MILSURP_E2E_WORKERS` set the counts
(`MILSURP_TEST_WORKERS=0` runs pytest in one process).

**Visual regression.** `make test-visual` photographs ten pages on desktop and
three on a phone, and compares each with the image committed under
`frontend/tests/visual/baselines/`. It catches what the other suites cannot: a
page with every element present but in the wrong place, or the wrong color. Two
things keep the images still from one run to the next:

- **The browser runs in the official Playwright container**, at the version in
  `package.json`. Fonts render differently on every machine, and a pixel
  comparison can't tell that apart from a real change. With the container, a
  baseline made on a laptop matches CI.
- **Every date is fixed.** The sample listings are dated back from one moment
  (`seed_demo_data.py --now`), and the browser clock is set to that same
  moment. Pages read the same next month as they do today.
- **So is which shop each listing belongs to.** The seed spreads its listings
  over a fixed list of shops (`DEMO_SHOPS`), not every registered one.
  Otherwise each new shop moved every listing to a different shop and forced
  a new picture of every page showing a shop's name. A new shop now changes
  only the pages that list shops: Sites and the email digest settings.

When a test fails, the expected, actual and diff images are in
`frontend/test-results-visual/`. If the change was intended,
`make test-visual-update` rewrites the baselines. The new images go in the same
commit as the change that caused them, so a reviewer sees the change.

Each gate sits a few points under the measured figure. Far enough that a new
module which is honestly thinner than the average does not fail the build;
close enough that a real regression cannot pass. A floor two dozen points below
reality is not a gate — it is a number that has stopped meaning anything, which
is what 65% had become.

- **Warnings are errors.** A warning is a library telling you something is
  wrong; letting them scroll past defeats the point. `make lint` holds the
  linters to the same rule: a tool that exits 0 while printing `WARNING` or
  `note:` fails the run, because a finding a tool decided not to insist on is
  still a finding. Silence one at the source — fix the code, or narrow the
  tool's config — never by loosening the check.
- **A test that cannot fail is not a test.** The mobile item-detail page
  scrolled sideways by 378px for a year with a test watching it, because the
  demo seed gave every listing at most four photos and four thumbnails fit a
  phone. Where a test needs a particular condition to be meaningful, assert
  that the condition is present before asserting the behavior.
- The backend suite builds a throwaway database **through the real migration
  chain**, so it exercises the production schema rather than an approximation.

### Scrapers are tested against recorded pages

Every scraper parses markup nobody here controls, and the only thing that
proves a parser still works is running it against that markup. The suite must
not ask the vendor — it would be slow, it would fail on their bad days rather
than ours, and it would put thirty-three shops' servers in the path of
`make test`. So the pages are recorded once and replayed.

```bash
make record-fixtures              # every site — touches the network
make record-fixtures SITE=sarco   # just one
```

Recordings live in `backend/tests/fixtures/<slug>/`, gzipped because these
pages are large: Atlantic Firearms serves 1.3 MB a page and Empire Arms keeps
its whole rifle catalog in 778 KB. They are capped at a few pages each, which
is enough to cross a page boundary and reach a detail fetch — where parsers
actually break — and small enough that the repository stays clonable.

`make record-fixtures` is **the only target that fetches from a vendor**. It
runs the real `ScrapeContext`, so robots.txt, the host cooldown register and
the politeness delay all apply, and it stops through the application's own
cancellation rather than by hanging up mid-request.

**The tests assert shape, never contents.** A recording is a photograph of a
shop on one day; asserting it still sells a particular Mosin is a test that
fails when somebody buys it. What is pinned is what the rest of the application
requires of every scraper: that listings come back at all, that each carries
the key the database matches on, that no two share a key, and that a price is
either absent or positive. A stale recording is ordinary — re-record it. A
recording that no longer *parses* is the regression this exists to catch, and
the one that is otherwise invisible: a scan reports success with an empty
catalog.

Running off the end of a capped recording ends the replay rather than failing
it, so a scraper that grew an extra request looks like a short recording. What
that cannot hide is the failure being watched for — a parser that stopped
finding listings in pages it *did* record still comes back empty.
- `test_database_portability.py` holds the "Two engines, one schema" checks. It
  round-trips the whole migration chain up/down/up on SQLite everywhere, and
  does the same against a real PostgreSQL when `MILSURP_TEST_POSTGRES_URL`
  names one. **Six tests skip without it** — that is what the
  `MILSURP_TEST_POSTGRES_URL is not set` lines in a local run mean. CI always
  sets it, so they always run there.

  To run them here, create their database once — a separate one, never the
  database the application uses, because they `DROP SCHEMA public CASCADE`:

  ```bash
  sudo -u postgres psql -c "CREATE DATABASE milsurp_test OWNER milsurp;"
  sudo -u postgres psql -d milsurp_test -c "GRANT ALL ON SCHEMA public TO milsurp;"

  make test-postgres
  ```

  No URL to type: `make test-postgres` reads the role, host and password out of
  your `config.yaml` and puts `_test` on the end of the database name, then
  prints the target it settled on. Set `MILSURP_TEST_POSTGRES_URL` yourself
  only when it should go somewhere else.

  Two guards, both hard errors at collection rather than skips, because a skip
  would hide the mistake and leave you believing the PostgreSQL half had run:

  - **The database name must contain "test".** `milsurp` and `milsurp_test`
    differ by five characters, sit on the same server and answer to the same
    credentials; a typo must not be able to destroy the first one.
  - **The server must answer before any test runs.** Otherwise a wrong password
    fails six fixtures and prints six SQLAlchemy tracebacks — twelve hundred
    lines to say one thing.

  Skipping is otherwise fine: the dialect rules are *also* checked statically
  over the migration files, and that part runs everywhere.
- The frontend suite drives the real application — instrumented build, real API,
  a disposable database seeded with sample listings — and collects coverage from
  the running app via `vite-plugin-istanbul` and nyc.
- Both desktop and mobile viewports are tested; the responsive layout is a
  first-class target, not a spot check.
- `make coverage` regenerates the README badges: red below 65%, amber below 80%,
  green above. Those are the *badge* thresholds and are deliberately not the
  gate: a badge describes where the suite is, and the gate says what it may not
  fall below.

### How a scan survives being interrupted

A Royal Tiger scan is about sixteen minutes of browser work. The scan service
consumes a scraper **lazily** and commits in batches, so a restart part way
through keeps everything already reconciled instead of discarding the run.

Three facts make the next scan resume rather than repeat:

| Fact | Where it is set | Effect |
|---|---|---|
| `Item.detail_fetched_at` | only when a scraper hands over a *complete* record | a listing that never got its detail page is fetched next time; one that did is skipped |
| `ItemPhoto.filename IS NULL` | the photo download query | a photo is downloaded exactly once, however many scans see it; `scraping.max_photo_downloads_per_scan` (default 400) caps each run and the rest carries over |

A scan caps its own image downloads so a first pass over a large catalog cannot
run for hours. The **scheduler works through what is left between scans**, one
batch at a time on its own single thread (`scheduler.photo_tick_seconds`,
default 180) — never on a scan worker, so draining a backlog cannot delay a due
scan. Without it a thousand-photo backlog would drain one batch per scan, which
on a daily cadence is days of listings with no pictures. `make photos` does the
same thing on demand.
| `ScrapedItem.images_are_complete` | by the scraper | a catalog-grid preview may seed photos but may never prune a gallery it cannot see |

De-listing only happens when the scraper's iterable is exhausted normally, so a
partial scan can never mark the listings it did not reach as gone. **Nor may a
completed scan de-list more than 30% of a site's active listings at once**
(`SiteScraper.max_delist_share`, for sites of 20 or more): a normal scan removes
a few percent, and one that would remove a third has far more likely stopped
reading the catalog than watched it sell. It de-lists nothing, finishes PARTIAL,
and says so. **Scan and accept de-listing** on that site's card on the Sites
page (after a confirmation, and recorded in the audit log), or `cli.py scan
--site <slug> --accept-delist`, lets one run through when the shop really has
cleared its shelves. Hunter's Lodge is exempt, since
each new flyer replaces its whole catalog. An unchanged
gallery — same URLs in the same order — is skipped entirely, so re-scanning a
static catalog costs no image traffic. `make stop` warns before interrupting a
scan in flight; `FORCE=1` skips the prompt.
- The backend suite runs on **every supported Python** in CI — 3.12, 3.13 and
  3.14 — as three separate jobs. `requires-python` says 3.12 because 3.12 is
  the oldest version anything actually proves; a floor nobody tests is not a
  floor. Production (Ubuntu 26.04) and local development both run 3.14, which
  is what the single-version jobs use.

### Git hooks

`make install-dev` installs the hook, or run `make install-hooks` on its own.

| Hook | Runs | Blocks on |
|---|---|---|
| `pre-push` | `make lint` on a clean tree, except where it has already run: a push from `make release`, which lints once before it changes anything (or, from `make force-release`, deliberately does not -- CI checks that commit before the Release workflow publishes it), and a push of tags alone, whose commits were linted when their branch went up | any finding, including black reporting it would reformat a file; and uncommitted changes to tracked files, since the lint reads the files on disk and they must be what is pushed |

There is deliberately no `pre-commit` hook. A work-in-progress commit is nobody
else's problem; a push is. Putting the single gate at the boundary where the
code stops being yours alone means you can commit freely mid-thought and still
cannot ship something unformatted.

It does not run the test suites either. They take minutes, they would run again
for every tag push, and CI runs them on every push anyway — a hook slow enough
to be routinely bypassed protects nothing. It takes about two seconds, and
prints the full lint output when it blocks so you do not have to re-run
anything to find out why. Bypass in an emergency with `git push --no-verify`;
CI will still catch it.

### Continuous integration

Two workflows, one job per concern, so a red tick names the thing that broke.

| Workflow | Job | What it does |
|---|---|---|
| `ci.yml` | `lint` | `make lint` — black, ruff, mypy, bandit, prettier, eslint, shellcheck |
| | `test` | three jobs, one per supported Python (3.12, 3.13, 3.14): `make test-backend`, then `make test-frontend`; the frontend step runs even when the backend step fails, so one push reports both, and `fail-fast` is off so one bad interpreter does not hide the others. A PostgreSQL service runs alongside so the portability tests have a real server rather than skipping |
| | `migrations` | **two jobs, one per engine** (SQLite, PostgreSQL): builds an empty database from the Alembic chain, round-trips it down to base and back up, re-runs it to prove idempotency, and checks the models match |
| | `visual` | `make test-visual` — the visual regression tests, with the browser in the Playwright container; on failure the diff images are uploaded as an artifact |
| | `build` | production bundle, and asserts no coverage instrumentation shipped in it |
| `security.yml` | `security` | installs every scanner, then runs `make security` — the same script you run locally |
| | `codeql` | Python and JavaScript, `security-extended`; reports into the Security tab |

## Security

How the application is defended, how that is checked, and what the checks
cannot see. Every claim below is either enforced by a test or a scanner named
beside it, or is a description of code you can read. Report a vulnerability
through a **private security advisory** on the repository, not a public issue
(see `SECURITY.md`).

### Checking it yourself, and what CI checks

| Command | What it runs | In CI |
|---|---|---|
| `make security` | semgrep, Snyk, pip-audit, npm audit, gitleaks, and the local configuration checks (bandit is in `make lint` and the Lucky 13 in `make test-backend`, so neither runs twice) | `security.yml`, job **Security scan**: every push and pull request to `main`, weekly on Mondays at 06:00 UTC, and on demand |
| `make lucky13` | MITRE's "Lucky 13" check alone (`backend/tests/test_lucky13.py`, about ten seconds) | inside `make test-backend` in `ci.yml` (job **Unit tests**, on Python 3.12, 3.13 and 3.14) |
| `make test-backend` | the whole backend suite, which includes the Lucky 13 check and the tests of every defense described here | `ci.yml`, job **Unit tests** |
| `make lint` | includes bandit, and mypy and ruff with the security rules on | `ci.yml`, job **Lint**, and the pre-push hook |
| — | CodeQL, Python and JavaScript, `security-extended` queries, reporting to the Security tab | `security.yml`, job **CodeQL** |
| — | Dependabot, for pip, npm and GitHub Actions | `.github/dependabot.yml` |

The release gate (`release.yml`) waits for both workflows to pass on the
release commit, so nothing is released past a failing check.

`make install-dev` installs every scanner, because a scanner that is missing is
reported as *skipped* rather than failing — so without them a local scan passes
by checking almost nothing. pip-audit comes from
`backend/requirements-security.txt`, into `.venv` since that is the environment
it audits. semgrep comes from `backend/requirements-semgrep.txt`, into a
virtualenv of its own, `.venv-semgrep`: it pins the application's PyJWT to a
release with critical advisories, and sharing `.venv` held the app back.
gitleaks is pinned in `scripts/tool-versions.env`, which the CI workflow sources
too, so both run the same binary; it is also accepted as a container image
(`docker pull ghcr.io/gitleaks/gitleaks:latest`).

Snyk needs an account. CI has one — a `SNYK_TOKEN` repository secret, read by
the `make security` step. Locally, run `snyk auth` once or export the same
variable; until you do it is skipped and `pip-audit` / `npm audit` carry the
dependency check on their own.

**A skipped tool never reports as a clean scan.** `make security` ends with
*"clean — every tool ran"* or *"clean — but N of the tools did not run"*, and
the second is yellow. The exit code is unchanged either way, so a developer who
has not installed the scanners yet is not blocked; they are just not told they
are covered when they are not. semgrep and pip-audit once sat uninstalled here
for three days while every run said "clean". Each tool's report is written to
`.security-reports/`, and CI keeps them as an artifact for thirty days.

**Transitive dependencies are pinned where the advisory is not reachable by
upgrading what depends on them**, and each pin says why. Python's sit in
`backend/requirements.txt` with a comment each (urllib3, mako). The frontend's
are `overrides` in `frontend/package.json`, which JSON gives no room to explain,
so here: `@istanbuljs/load-nyc-config` (under nyc, the test-coverage tool) still
asks for js-yaml 3, whose argparse 1 depends on sprintf-js, and *every* release
of sprintf-js carries GHSA-hp3w-g68c-fv3c -- there is no fixed version to move
to, and `npm audit fix --force` would downgrade vite-plugin-istanbul instead. It
is overridden to js-yaml 4, whose argparse 2 has no sprintf-js at all; the one
call it makes, `yaml.load()`, is in both, and only for a `.nycrc.yaml`, which
this project does not have (it uses `.nycrc.json`).

`flat-cache` (under eslint 8, through `file-entry-cache`) asks for rimraf 3,
which brings glob 7, and glob 7 carries the advisory on absolute `ignore`
patterns being bypassed when the root path contains braces. The only upgrade
that clears it from above is eslint 10, which drops `.eslintrc` for flat config
and is past what `eslint-plugin-react-hooks` 4 supports -- a migration of its
own, not a dependency bump. So `flat-cache` is overridden to rimraf 6, which
uses a current glob. Its one call, `rimraf.sync(file, { glob: false })` to
delete a cache file, is in both versions; and this project's lint does not use
eslint's `--cache` anyway.

### MITRE's "Lucky 13"

Steve Christey's [Unforgivable Vulnerabilities](https://cwe.mitre.org/documents/unforgivable_vulns/unforgivable.pdf)
(The MITRE Corporation, Black Hat USA 2007) names thirteen kinds of
vulnerability so well documented, and so easy to find, that shipping one says
nobody looked: the kind that "could be found within five minutes of limited,
typically manual testing or code review". **This application is tested against
all thirteen**, on every push.

`backend/tests/test_lucky13.py` has one test class per item, numbered as the
paper numbers them. Each does the five-minute test for real — it sends the
long string of "A"s, the SCRIPT tag, the quote, the `../..` and the forged
cookie — and the code-review half parses the source with Python's `ast` module
rather than searching text, so a comment or a string cannot fool it either way.
Three of the items were written about C programs and Windows desktops; for
those the test checks the nearest thing this code could get wrong, and says so.

| # | The paper's item | How it is tested here |
|---|---|---|
| 1 | Buffer overflow using long strings of "A" | 100,000 "A"s as the username and password, 5,000 as a file name and as the inventory search: each is refused or answered cleanly, never a 500. And there is no C, C++ or Cython of our own to overflow. |
| 2 | XSS using well-formed SCRIPT tags | A SCRIPT tag as the username and password is not reflected, and errors are JSON, never HTML. A listing title and a shop name carrying one are escaped in the emails. The frontend has no raw-HTML sink (`dangerouslySetInnerHTML`, `innerHTML`, `document.write`, `eval`). Every nginx Content-Security-Policy forbids inline script. |
| 3 | SQL injection using `'` | `'` and `' OR '1'='1` as the username and password are refused; `1'` as an id and as a price is a validation error; `'` as search text is just text. No call to `text()`, `execute()` or `exec_driver_sql()` anywhere in the app is passed a string built with an f-string, `%`, `+` or `.format()`. |
| 4 | Remote file inclusion from direct input | No `eval`, `exec`, `compile`, `__import__`, `importlib.import_module`, `pickle`, `marshal`, `shelve`, unsafe `yaml.load` or `runpy` anywhere in the app or scripts, and the frontend imports only named modules. |
| 5 | Directory traversal using `../..` | Six spellings, plain and URL-encoded, against the static files and the static-file resolver; the photo store refuses paths outside its root, including through a symlink planted inside it; photo ids are numbers only. |
| 6 | World-writable critical files | Nothing in the application, migrations, scripts, deployment files or frontend source is world-writable; no code passes a world-writable mode to `chmod`, `mkdir` or `open`; a local `config.yaml` is private. |
| 7 | Direct requests of administrator scripts | **Every** API route — walked from the running application, so a route added tomorrow is tested tomorrow — is asked with no session and must refuse, apart from eight deliberately public ones (health, policy, sign-in, sign-out, the two password-reset steps, the access-request form and its settings). Every administrator route is asked by an ordinary account and must answer 403. The test fails if it asks fewer than a hundred routes. |
| 8 | Grow-your-own crypto | Passwords are Argon2id; two-factor secrets are AES-256-GCM; no `random` module, no direct MD5 or SHA-1, no PyCrypto or its relatives; a token claiming `alg: none` is refused. |
| 9 | Authentication bypass using `authenticated=1` | Cookies (`authenticated=1`, `admin=1`, `role=admin`, a fake session), headers (`X-Authenticated`, `X-User`, `X-Forwarded-User`, `X-Remote-User`), query fields, and a token signed with another key all get 401. |
| 10 | Turtle race condition: symlinks | No fixed `/tmp` or `/var/tmp` path in Python or shell (one reviewed exception: inside the installer test's throwaway container), and no `tempfile.mktemp()`. |
| 11 | Privilege escalation launching "Help" | Every systemd service runs as an unprivileged user with `NoNewPrivileges=true`, and nothing calls `os.system`, `os.popen` or `subprocess` with `shell=True`. |
| 12 | Hard-coded or undocumented account/password | The admin password, JWT secret and pepper have no defaults; no name that reads like a secret is assigned a literal anywhere (two reviewed exceptions: shops' *public* search keys that their own pages hand every visitor); no migration creates an account; with no admin password configured, no admin is created. |
| 13 | Unchecked length/width/height/size to `malloc()` | Every numeric size or limit a request can name (`per_page`, `limit`, `days`, ...) has a ceiling, checked across every route; `per_page=1000000000` is refused; images have a 64-megapixel decode limit; every nginx server caps the request body. |

The exceptions are listed in the test file beside the reason for each, so
adding one is a reviewed change rather than a quiet one.

**The check has found four, all fixed** (2026-10-02): two-factor secrets were
sealed with an HMAC keystream built in `totp.py` (item 8; now AES-256-GCM, and
existing rows are re-sealed by their owner's next sign-in); the scan-alert email
put a shop's name, which an administrator can edit, into HTML unescaped (item
2); `scripts/lint.sh` copied output to a fixed `/tmp` file (item 10); and —
caught by CI on Python 3.12 and 3.13, not on the 3.14 it was written on — a
5,000-character file name under `/assets/` crashed the static files with
"File name too long" instead of answering 404 (item 1). Running the suite on
all three interpreters is what found the last one.

### Against the OWASP Top 10

| Risk | How it is addressed |
|---|---|
| **A01 Broken Access Control** | Every route is authorization-checked server-side and the UI only hides controls — enforced across every route by Lucky 13 item 7. Photo requests verify the photo belongs to the item. The image store resolves paths against its root and rejects traversal and symlinks out of it. The last-admin guard cannot be used to lock everyone out. |
| **A02 Cryptographic Failures** | Argon2id (OWASP parameters) with a per-password random salt plus a server-side pepper kept out of the database. Two-factor secrets AES-256-GCM, keyed from the pepper. Password-reset tokens and recovery codes stored only as Argon2id hashes. JWTs pin their algorithm and carry a `token_version` so a password change revokes every issued token. Secrets shorter than 32 bytes are warned about at startup. TLS 1.2/1.3 with AEAD ciphers only, HSTS and OCSP stapling in the shipped nginx configuration — see *Deployment* for a proxy in front. |
| **A03 Injection** | All database access goes through SQLAlchemy parameter binding, with no SQL built from strings (Lucky 13 item 3). LIKE metacharacters in search terms are escaped. Every value in an outbound email is HTML-escaped. React escapes everything it renders and nothing bypasses it. |
| **A04 Insecure Design** | Per-site scan locking; per-user digest caps; login throttling with lockout; exactly one unauthenticated write path, and it is captcha-capable, rate-limited (three an hour per address by default) and writes nothing to the database. |
| **A05 Security Misconfiguration** | Security headers from both the app (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`) and nginx, including a strict CSP. API docs and the OpenAPI schema are off outside development. Hardened systemd units. Config 0600, photo store and backups 0700 with files 0600. Startup warns about short or placeholder secrets. |
| **A06 Vulnerable Components** | Dependabot on pip, npm and Actions. `pip-audit`, `npm audit` and Snyk in CI and in `make security`, weekly as well as per push. |
| **A07 Authentication Failures** | Per-(username, IP) throttling with a five-minute lockout; uniform failure messages and a timing equalizer so usernames cannot be enumerated; a 12-character minimum with a common-password check; optional TOTP two-factor with ten single-use recovery codes; password change ends all sessions. The session is an `HttpOnly`, `SameSite=Strict` cookie no script can read, with a double-submit CSRF token — see below. |
| **A08 Software and Data Integrity Failures** | Pinned dependency floors with lockfiles; CodeQL, semgrep and bandit in CI; a pre-push hook that blocks on any lint finding; releases gated on both workflows passing. |
| **A09 Logging and Monitoring Failures** | An append-only audit log of administrative actions (listed below), readable in the UI and surviving deletion of the account that caused it. Failed sign-ins, access requests, scan outcomes and every digest attempt are logged; scan history and email delivery history are queryable in the UI. Every attacker-supplied value is passed through `app/logsafe.scrub` first, so a newline in a username cannot forge a log record. A shop whose scans keep failing is mailed to the administrators once it has lasted three hours. |
| **A10 Server-Side Request Forgery** | Image URLs come from third-party markup, so every download validates the URL first: http/https only, and DNS resolution must not land on a private, loopback, link-local or reserved address. Cloud metadata endpoints are unreachable. |

### Signing in

**Passwords** are hashed with Argon2id at OWASP's parameters, with a random
salt each and a server-side pepper from `config.yaml` — so a stolen database
alone is not enough to start guessing. At least twelve characters, and the
obvious ones (`password`, `changeme`, the application's own name) are refused.
A wrong password and an unknown username give the same message in the same
time.

**Two-factor sign-in** is optional per account, under **Security settings**:
a standard six-digit TOTP code (RFC 6238, tested against the RFC's own
vectors), with a thirty-second grace either side for clock drift. Turning it on
takes a code from the phone, so a mistyped secret cannot lock anyone out, and
issues ten single-use recovery codes, shown once and stored only as hashes.
The secret itself is sealed with AES-256-GCM under a key derived from the
pepper, so a database dump does not hand over both factors at once.

**Password resets** are links that work once, for an hour, and are stored only
as Argon2id hashes — while it is live the link *is* the password. Changing a
password retires every session the account has.

### The session is a cookie the page cannot read

The session used to be a bearer token in `sessionStorage`. Any script running
on the page could read it, so one cross-site scripting hole — anywhere in the
frontend, or in anything it loads — handed over a working session for as long
as it lasted.

It is now an **`HttpOnly`, `SameSite=Strict` cookie**. The browser sends it and
no script can see it, so taking it requires compromising the browser rather
than finding one line of markup.

**That trade is not free, and the cost has a name.** A cookie is attached by
the browser to *every* request reaching this origin, including ones another
site caused — cross-site request forgery, which a header-based token was immune
to by construction: nobody can set an `Authorization` header on a request they
merely caused somebody else's browser to make. Two things stand where nothing
had to before:

- **`SameSite=Strict`**, so the browser will not attach the cookie to a request
  that originated anywhere but this site. This is most of the protection.
- **A double-submit CSRF token** in a second, deliberately readable cookie,
  echoed back in `X-CSRF-Token` on every unsafe method. An attacker's page can
  cause a request; the same-origin policy stops it reading our cookie to know
  what to echo. Belt and braces, because `SameSite` is enforced by the browser
  and browsers have bugs.

Both are checked in `get_current_user`, which every authenticated route already
passes through.

**A request carrying an `Authorization` header skips the CSRF check**, and that
is not a hole — it is the same argument as above, read the other way. A bearer
token has to be set deliberately, so a forged request cannot carry one. That
path stays for scripts and for the test suite, and the header wins when both
are present: explicit beats ambient.

### Sessions can be ended one at a time

A sign-in writes a `user_sessions` row and the token carries its id, so
**Security settings** can list where the account is signed in and end any one
of them. Before this the only revocation was `token_version`, which retires
every token at once — right for a password change, useless for closing the
laptop you left at work without also signing yourself out of your phone.

The session making the request is labeled, because that is the first thing
anybody looks for and signing yourself out by accident is the obvious mistake.
"Sign out everywhere else" keeps the one asking, for the same reason.

A token carrying no session id stays valid — one minted by a script, or issued
before this existed. It was valid when it was handed out, and `token_version`
still retires it.

Two consequences of the session being a cookie, worth knowing:

- **Signing out needs the server.** A cookie belongs to the browser and only a
  response can ask it to let go, so `POST /api/auth/logout` exists now. It is
  unauthenticated on purpose: somebody holding an expired session must still be
  able to get rid of it, and the worst it can do to anyone is sign them out.
- **The login response still contains the raw token**, because there is no other
  way for a script or the test suite to obtain one. That is the one place it is
  still visible to JavaScript, and it is worth being straight about: an XSS that
  is already running and able to intercept the sign-in can read it. What the
  cookie ends is the far larger exposure — a token sitting in storage for the
  whole session, readable at any moment.

### Administrative actions are written down

**Audit log** in the administration navigation records who did what: accounts
created, edited, deleted, given a new role or sent a reset link; sessions ended;
shops enabled, disabled or their newsletter confirmed; listings corrected by
hand and corrections cleared; and every change to the armory (models and
calibers added, edited, approved, sent back, merged, unmerged, renamed, deleted,
reverted, and the shipped armory loaded), the countries, caliber designations
and classifier keywords. Append-only: nothing in the application edits or
deletes a row, because a log somebody can tidy answers a different question
from the one it appears to. The actor is stored as an id *and* a name, with the
foreign key set to `SET NULL`, so deleting an account cannot erase what it did.

Recording can never break what it records: `audit.record` swallows its own
failures and reports them to the application log instead. A lost audit row is a
real loss, and it is the right way round — the alternative makes the log a
single point of failure for the features it watches.

### Secrets and configuration

Every secret lives in `config.yaml`, which is gitignored, mode 0600, and checked
for both by `make security`. `make secrets` generates fresh values and writes
them straight into `config.yaml`, never to the terminal, and refuses to replace
ones already set. None has a default in the code: with no JWT secret
nothing can sign in, with no pepper no two-factor secret can be stored, and with
no admin password no admin is created — a missing secret fails closed rather
than falling back to a known one (Lucky 13 item 12). Startup warns about any
secret shorter than 32 bytes or still carrying the sample's placeholder.
gitleaks scans the working tree for anything committed by mistake.

### Deployment

The shipped nginx configuration (`deploy/nginx/milsurp.conf`) terminates TLS
itself: TLS 1.2 and 1.3 only, AEAD cipher suites only (AES-GCM and ChaCha20 —
no CBC), HSTS with preload, OCSP stapling, session tickets off, a strict CSP,
and a 1 MB request-body cap.

**Behind another proxy** (`deploy/nginx/milsurp-behind-proxy.conf`, which is
how production runs) nginx listens on plain HTTP and the proxy in front
terminates TLS, so HSTS and the cipher list are the proxy's to set. Nothing in
this repository can check that proxy, so its TLS configuration is a deployment
responsibility. This configuration adds request rate limits (10 a minute to
sign in, 120 a minute to the API, per address) on top of the application's own
throttling.

**What the proxy must provide**, since production depends on it and nothing
here can check it: TLS 1.2 and 1.3 only, AEAD cipher suites only (no CBC), and
the HSTS header (`Strict-Transport-Security: max-age=63072000;
includeSubDomains`). Verify from outside with `curl -sI https://<host>/ | grep
-i strict-transport` and `openssl s_client -connect <host>:443 -tls1_2 -cipher
'ECDHE+AES:!AESGCM'`, which must fail to connect.

The service runs as its own unprivileged user under systemd with
`NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`, a
restricted set of address families and the `@system-service` syscall filter
plus `chroot`.

**Headless Chrome keeps its sandbox.** It is the one process that runs a
stranger's JavaScript — a shop's page — and it used to run with
`--no-sandbox`, because the unit forbade the user namespaces Chrome's sandbox
is made of. The scan and canary units now allow user, PID and network
namespaces and the `chroot` call, and nothing wider (mount, IPC, UTS and cgroup
namespaces stay forbidden; the prune unit, which never runs Chrome, allows
none). Each renderer then runs in namespaces of its own under Chrome's seccomp
policy, so a browser exploit has a sandbox to escape before it reaches the
service account. Measured on the production VM under a copy of the unit, and
pinned by `backend/tests/test_browser_sandbox.py`. `scraping.selenium.sandbox:
false` turns it off for a host that cannot provide namespaces, such as root in
a container; nothing else should need to.

**SSH** on the host is keys only, with X11 forwarding off and three
authentication attempts (`deploy/ssh/10-milsurp-hardening.conf`). fail2ban is
deliberately not used: SSH reaches the VM through the host's port forward, so
every client, attacker or not, arrives from the same bridge address, and
fail2ban could only ban that address — and everyone with it — or nothing.
The canary and prune timers' services run as the same user with
`NoNewPrivileges` and `ProtectSystem=strict` too — checked for every unit by
Lucky 13 item 11.

### Suppressed findings, and why

Seven semgrep findings are suppressed in-source, each with its reasoning beside
the code:

- **Four are the same false positive** from the credential-in-log rule, which
  matches words in a *message text* rather than anything interpolated into it.
  Two startup warnings contain "secrets" and "admin.password" while passing
  only a setting's name and a file path; two password-reset lines contain
  "Password" while passing only account names — one read off the database row
  after the token was already redeemed, the other through
  `logsafe.safe_identifier()`, which is an allowlist. No reset link or token is
  ever logged.
- **One is the CSRF cookie** being set without `HttpOnly`, which is the
  mechanism rather than a mistake: the page has to read that cookie to echo it
  back. It authenticates nothing on its own, the session beside it *is*
  `HttpOnly`, and the same-origin policy stops another site reading it.
- **Two are in web push**, where the insecure-random rule flags an HKDF salt.
  RFC 8291 section 3.3 names the browser's auth secret as that salt, so a
  random one would derive a key the browser cannot.

In-source `# codeql[...]` comments turned out not to be honored by GitHub code
scanning, which was mostly the right outcome: nearly every alert was a real
weakness once looked at properly rather than argued with.

**Two CodeQL alerts are dismissed as false positives**, in the Security tab
because that is the only place GitHub accepts it: "use of a broken or weak
cryptographic hashing algorithm on sensitive data" on `backend/app/totp.py`,
the two lines that derive the key encrypting stored TOTP secrets. The rule
follows anything *named* like a password -- the setting is
`security.password_pepper` -- into any hash, and accepts only a deliberately
slow password hash (Argon2, PBKDF2) as the destination. That slowness exists
to make guessing a *person's* password expensive; the pepper is a random
value from `make secrets`, which no one guesses -- the server warns at startup
when it is shorter than `MIN_SECRET_BYTES` (32) or still the sample -- and the
derivation is an HMAC (the extract step of HKDF) for that reason. Neither line
can change without locking out anyone who enrolled: one reads the oldest
sealed rows, and the other derives the key today's AES-GCM rows are sealed
with. If the line numbers move, GitHub opens them again as new alerts, and
they are dismissed again the same way. See `_keys()` in `totp.py`.
`make secrets` no longer prints secrets at all. Failed sign-ins put the
submitted username through an **allowlist** rather than an escape, and read the
client address from the connection instead of slicing it back out of the
throttle key, which had been carrying the username along with it. And the
startup secret check no longer keeps a setting's name in the same tuple as its
value — a taint tracker follows the container, not the slot, so logging the
name read as logging the secret.

### What this does not cover

Being exact about the edges is part of being exact about the rest:

- **The proxy in front of production** — its TLS settings, and anything it
  logs — is outside this repository and these checks.
- **The scrapers read other people's websites.** Their responses are treated as
  untrusted text (escaped on output, never executed, and images are fetched
  only after the SSRF check), but a vendor serving something malicious is a
  risk the scanners above cannot see ahead of time.
- **The Lucky 13 are a floor, not a ceiling.** Christey's own paper says they
  are "not necessarily comprehensive"; they catch the mistakes that should
  never ship, not every mistake that could.
- **There is no third-party penetration test.** The checks here are automated,
  and an automated check finds what it was written to look for.
## Project layout

```
backend/
  app/
    api/            HTTP routers (auth, users, sites, scans, items, …)
    scrapers/       registry, base class, browser helper, one file per vendor
    services/       scan engine, image store, classification, search, digests, mail
    models.py       ORM — every datetime is UTC
    config.py       YAML loading and defaults
    security.py     Argon2id hashing and JWTs
  alembic/          migrations (idempotent, and SQLite + PostgreSQL both)
  tests/            pytest suite
  cli.py            administration CLI
  run.py            server entry point
frontend/
  src/              React app: pages, components, API client
  tests/            Playwright suite
deploy/
  nginx/            production and bootstrap site configs
  systemd/          hardened service unit and the two scheduled jobs
scripts/            install, migrate, sqlite-to-postgres, lint, test, security,
                    screenshots, brand
marketing/images/   logo, favicon, coverage badges, screenshots
```

### CLI

```bash
backend/cli.py init             # schema + seed sites and admin
backend/cli.py secrets          # generate config secrets
backend/cli.py sites            # list sites and schedules
backend/cli.py scan --site X    # scan one site
backend/cli.py users            # list accounts
backend/cli.py adduser NAME EMAIL [--admin]
backend/cli.py passwd NAME
backend/cli.py digest [--user NAME]
backend/cli.py prune-images     # delete image files nothing references
backend/cli.py canary           # check every enabled shop still answers; exit 1 if not
backend/cli.py catch-up         # re-apply this version's rules to stored rows (idempotent)
backend/cli.py rebuild-thumbnails  # regenerate thumbnails from stored originals
backend/cli.py reclassify       # re-derive kind/caliber/country/maker from stored text
backend/cli.py reclassify --recompute   # ...overwriting what is there, not only filling blanks
backend/cli.py refetch-details  # re-read product pages next scan (default: descriptions that are not prose)
backend/cli.py refetch-details --site apex-gun-parts --dry-run
backend/cli.py armory discover  # propose armory rows from every stored listing
backend/cli.py armory qualify   # rename bare designations to name their maker (--apply)
backend/cli.py armory tidy      # fill blanks from a row's own listings; retire silent rows (--apply)
backend/cli.py armory export    # write this database's armory to a committable file
backend/cli.py armory sync      # reconcile this database with such a file (--apply, --prune)
backend/cli.py armory arsenals  # read the arsenal off listings already filed
backend/cli.py armory wikipedia # propose Wikipedia articles for makers and models (--limit, --only)
backend/cli.py armory makers    # read makers' sites for pending variants and MSRPs (--maker)
backend/cli.py armory new-prices  # ask gun.deals what due variants cost new (--limit)
backend/cli.py armory ammunition  # refresh the caliber data now (--articles-only)
backend/cli.py fetch-photos     # drain the photo queue without re-scraping
backend/cli.py running-scans    # list in-flight scans; exit 1 if any
backend/cli.py infer            # fill blank caliber/country/maker from other vendors
backend/cli.py backup           # snapshot the database now, and prune old ones
```

## Roadmap

[ROADMAP.md](ROADMAP.md) tracks planned and shipped work: the vendor sites
measured, built, blocked or refused, the Debian packages and Launchpad PPA
driven by `v1.2.3.4` git tags, and the application's features.

[TODO.md](TODO.md) is the working checklist for the current build.

## License

BSD 3-Clause — see [LICENSE](LICENSE).
