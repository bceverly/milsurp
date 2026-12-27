"""Shared pytest fixtures.

Every test runs against a throwaway SQLite database in a temp directory, built
by the same Alembic migration chain production uses — so the suite exercises the
real schema rather than a `create_all()` approximation that could drift from it.
"""

from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))


def _tesseract_is_installed() -> bool:
    from app.scrapers import flyer

    return flyer.ocr_available()


#: For a test that reads a flyer. OCR needs the tesseract binary, which is a
#: system package rather than a Python one, so a checkout can be complete and
#: still not have it.
#:
#: Defined here rather than in each file because it is one policy, and having
#: it in only one of the two files that needed it is how six OCR tests reached
#: CI and blew up there instead of skipping: the guard was in test_flyer.py and
#: not in test_hunters_lodge.py. CI installs tesseract, so these run there.
needs_ocr = pytest.mark.skipif(not _tesseract_is_installed(), reason="tesseract is not installed")


@pytest.fixture(scope="session")
def _test_config_file(tmp_path_factory) -> Path:
    """A config file pointing every path at a temp directory."""
    root = tmp_path_factory.mktemp("milsurp")
    config_path = root / "config.yaml"
    config_path.write_text(
        f"""
database:
  path: {root / 'test.db'}
images:
  path: {root / 'images'}
security:
  # Long enough to satisfy the HMAC-SHA256 key-length guidance; the values
  # themselves are throwaway.
  password_pepper: "test-pepper-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  jwt_secret: "test-jwt-secret-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  # The lowest cost Argon2 accepts: the suite hashes a lot of passwords, and
  # the tests are about behavior, not about how slow the KDF is.
  argon2_time_cost: 1
  argon2_memory_cost: 8
  argon2_parallelism: 1
admin:
  username: admin
  # Not example.com: bootstrap reports a reserved domain as an error, because
  # the shipped sample ships one and an admin seeded from it cannot receive the
  # digests, alerts or canary reports it is then sent. A suite that seeds one on
  # every run would print that error on every run and teach everybody to skim
  # past it. `.test` is reserved for exactly this and is not one of the domains
  # that check refuses.
  email: admin@milsurp.test
  password: "test-admin-passphrase"
email:
  enabled: false
scheduler:
  # The background thread would start real scans against live vendor sites.
  enabled: false
scraping:
  request_delay: 0
  download_images: false
  # Off, so no test depends on how full the machine running it is. The guard
  # has tests of its own, with a floor they set -- see test_disk_guard.py.
  min_free_disk_gb: 0
  # The scraper tests mock a vendor's pages, not its robots.txt, and an
  # unmocked robots fetch fails closed by design. Enforcement has tests of its
  # own -- see test_robots.py and TestRobotsIsEnforced in test_scrapers_base.py.
  obey_robots: false
""",
        encoding="utf-8",
    )
    return config_path


@pytest.fixture(autouse=True, scope="session")
def _configure_environment(_test_config_file):
    os.environ["MILSURP_ENV"] = "dev"
    os.environ["MILSURP_CONFIG"] = str(_test_config_file)
    from app import config as config_module

    config_module.get_config(reload=True)
    return


@pytest.fixture(scope="session")
def app_config(_configure_environment):
    from app.config import get_config

    return get_config()


@pytest.fixture(scope="session")
def _database(app_config):
    """Build the schema once per session, via the real migration chain."""
    from app import migrations
    from app.database import reset_engine

    reset_engine()
    app_config.ensure_directories()
    migrations.upgrade(app_config)
    yield
    reset_engine()


@pytest.fixture
def session(_database):
    """A database session that rolls everything back afterward."""
    from app.database import get_session_factory

    db = get_session_factory()()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture(autouse=True)
def _forget_host_cooldowns():
    """Drop the shared "leave this host alone" register between tests.

    It is deliberately process-wide and database-backed, because its whole
    purpose is to outlive one scan and be seen by every other fetcher. That is
    also exactly what makes it leak between tests: a test that provokes a 429
    would otherwise pause a host for the tests after it, which fail with a
    message about resting rather than about themselves.
    """
    from app.services import cooldown

    cooldown._cache.clear()
    cooldown._warned = False
    yield
    cooldown._cache.clear()
    with contextlib.suppress(Exception):
        cooldown.clear()
    # And the platform's evidence (services/platform_rest), for the same
    # reason: a Shopify 429 in one test would be half a platform rest in the
    # next.
    with contextlib.suppress(Exception):
        from sqlalchemy import delete

        from app.database import session_scope
        from app.models import PlatformRefusal

        with session_scope() as session:
            session.execute(delete(PlatformRefusal))
            session.commit()


@pytest.fixture(autouse=True)
def _no_connectivity_probes():
    """Answer "online" without leaving the machine.

    A scan whose robots.txt fetch fails asks app.connectivity whether the
    internet is there, and the real answer would knock on four public sites
    from inside the test suite -- slowly, and differently on a laptop on a
    train. With no probes the check answers True, which is what every test that
    is not about being offline wants; the ones that are say so themselves.
    """
    # Saved and restored by hand, not through ``monkeypatch``: an autouse
    # fixture that asks for monkeypatch sets it up before a test module's own
    # autouse fixtures, and so tears the test's patches down after theirs --
    # test_cooldown's cleanup then ran against the broken session_scope its
    # test had installed.
    from app import connectivity

    probes = connectivity.PROBES
    connectivity.PROBES = ()
    connectivity.forget()
    yield
    connectivity.PROBES = probes
    connectivity.forget()


@pytest.fixture(autouse=True)
def _forget_compiled_manufacturers():
    """Drop the process-wide maker registry between tests.

    It is a cache over a table, and a test that changes the table would
    otherwise be read by the next one through the previous one's rules.
    """
    from app.services import manufacturers

    manufacturers.invalidate()
    yield
    manufacturers.invalidate()


@pytest.fixture(autouse=True)
def _forget_mention_counts():
    """The armory's mention counts are cached against a stamp of the listings
    table, and an emptied table can repeat a stamp with different rows."""
    from app.services import search

    search.forget_mentions()
    yield
    search.forget_mentions()


@pytest.fixture(autouse=True)
def _forget_compiled_armory():
    """And the model and caliber registries, for exactly the same reason.

    These bite harder than the maker one, because approving a row is itself a
    table change: a test that promotes a caliber and then asks what ".30-06"
    normalizes to gets the answer from before the promotion without this.
    """
    from app.services import armory

    armory.invalidate()
    yield
    armory.invalidate()


@pytest.fixture
def ctx_factory(app_config):
    """Build a ScrapeContext with particular hooks, and close it afterwards."""
    from app.scrapers import ScrapeContext

    made = []

    def build(config=None, **kwargs):
        # `config` is overridable so a test can vary a scraping setting -- a
        # robots exception, say -- without reaching into the frozen default.
        context = ScrapeContext(config or app_config, **kwargs)
        made.append(context)
        return context

    yield build
    for context in made:
        context.close()


@pytest.fixture
def clean_db(_database):
    """Truncate every table so a test starts from a known-empty database."""
    from sqlalchemy import text

    from app.database import get_session_factory

    db = get_session_factory()()
    try:
        # Reverse dependency order so foreign keys never block a delete.
        #
        # `hot_deal_settings` is the one that needs naming rather than relying
        # on a cascade: it is a single policy row belonging to the
        # installation, so nothing deletes it when the users and items go, and
        # a test that switched the schedule off or recorded a run left that
        # sitting there for whatever ran next.
        #
        # `inbox_settings` is the same kind of row, and `vendor_emails` has to
        # go before `sites`: a check recorded in one test is otherwise the
        # Message-ID the next test's identical message is refused under.
        for table in (
            # Points at makers and models by id, with no foreign key to clear it.
            "reference_proposals",
            # One policy row, like hot_deal_settings; and the weights go before
            # their calibers.
            "ammo_settings",
            # One row per read of the manufacturers' sites, like ammo_settings.
            "manufacturer_jobs",
            # Graf & Sons' powders and primers, read by one refresh.
            "reloading_supplies",
            # The accessory stores' offers, read by one refresh (services/fitting).
            "accessory_offers",
            "caliber_bullet_weights",
            "vendor_emails",
            "inbox_settings",
            "hot_deal_notices",
            "hot_deal_preferences",
            "hot_deals",
            "hot_deal_settings",
            "email_logs",
            "email_preference_sites",
            "email_preferences",
            "price_history",
            "item_photos",
            "items",
            "scan_runs",
            "sites",
            "firearm_model_manufacturers",
            "firearm_models",
            "calibers",
            "manufacturer_models",
            "manufacturers",
            "users",
        ):
            db.execute(text(f"DELETE FROM {table}"))
        db.commit()
        yield db
    finally:
        db.close()


#: The classification tables, which `clean_db` deliberately does not empty.
#:
#: They are seeded by their migrations, not by bootstrap, and every test that
#: classifies anything depends on that seed being intact. A test that edits one
#: through the API therefore has to put it back -- the first version of this
#: did not, and one disabled country made a Swedish Mauser stop being Swedish
#: three hundred tests later, in a file that had never heard of countries.
CLASSIFICATION_TABLES = ("countries", "caliber_designations", "classifier_keywords")


@pytest.fixture
def restore_classification_rules(_database):
    """Snapshot the classification tables and put them back afterwards.

    Not autouse: it costs a few dozen rows of copying, and only the handful of
    tests that edit these tables need it. Ask for it in any test module that
    writes to one.
    """
    from sqlalchemy import text

    from app.database import get_session_factory
    from app.services import accessories, countries, designations

    db = get_session_factory()()
    snapshot = {
        table: [dict(row) for row in db.execute(text(f"SELECT * FROM {table}")).mappings()]
        for table in CLASSIFICATION_TABLES
    }
    try:
        yield
    finally:
        for table, rows in snapshot.items():
            db.execute(text(f"DELETE FROM {table}"))
            if rows:
                columns = ", ".join(rows[0])
                values = ", ".join(f":{name}" for name in rows[0])
                db.execute(text(f"INSERT INTO {table} ({columns}) VALUES ({values})"), rows)
        db.commit()
        db.close()
        for module in (countries, designations, accessories):
            module.invalidate()


@pytest.fixture
def seeded(clean_db, app_config):
    """A database with the site list and the admin account seeded."""
    from app.services import bootstrap

    bootstrap.seed_sites(clean_db)
    bootstrap.ensure_admin(clean_db, app_config)
    return clean_db


@pytest.fixture
def client(seeded):
    """A TestClient with the app's lifespan skipped.

    The lifespan would start the scheduler and re-run bootstrap; the fixtures
    above have already done the useful half of that, deterministically.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app

    return TestClient(create_app())


@pytest.fixture
def admin_token(client):
    response = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "test-admin-passphrase"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def normal_user(client, admin_headers):
    """A non-admin account, returned with its own auth headers."""
    response = client.post(
        "/api/users",
        json={
            "username": "viewer",
            "email": "viewer@example.com",
            "password": "viewer-long-passphrase",
            "role": "normal",
        },
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    login = client.post(
        "/api/auth/login",
        json={"username": "viewer", "password": "viewer-long-passphrase"},
    )
    return {
        "user": response.json(),
        "headers": {"Authorization": f"Bearer {login.json()['access_token']}"},
    }
