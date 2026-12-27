"""Arms of America's listings keyed by product path, as its new site allows.

The shop left BigCommerce in December 2026. Most of its stored listings were
keyed by the BigCommerce product id (``bc-4428``), which the new site does not
show anywhere, so the rewritten scraper keys each product by its path
(``path-<slug>``), as the BigCommerce base class already did when it had no id.
Left alone, every ``bc-`` row would be de-listed and its product stored again
under a new key, cutting the listing off from its price history and watchers.

So each row is renamed here to the key the new scraper builds from the URL
already stored. The new site serves the old paths lowercased, with dots as
hyphens and a stray trailing hyphen dropped (``/5.45-WBP-Kit/`` is now
``/5-45-wbp-kit/``), and the same rule is applied here. Measured 2026-12-27:
52 of the 54 stored rows map onto a product still on the site.

Four products were stored twice, under a ``path-`` key and a ``bc-`` key, by an
earlier change of key. The active row takes the path key; an inactive
duplicate holding it is renamed aside to ``<key>~<id>``, which no scraper
builds.

Idempotent, like every migration here: a row already under its path key is
left as it is.

Revision ID: 0090
Revises: 0089
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from urllib.parse import urlparse

import sqlalchemy as sa
from alembic import op

revision: str = "0090"
down_revision: str | None = "0089"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")

SLUG = "arms-of-america"


def path_key(url: str) -> str | None:
    """The key the new scraper builds for the product at this stored URL."""
    path = urlparse(url or "").path.strip("/").lower().replace(".", "-")
    path = re.sub(r"-{2,}", "-", path).strip("-")
    return f"path-{path}" if path else None


def upgrade() -> None:
    bind = op.get_bind()
    site = bind.execute(sa.text("SELECT id FROM sites WHERE slug = :slug"), {"slug": SLUG}).first()
    if site is None:
        return
    rows = bind.execute(
        sa.text("SELECT id, external_key, url, is_active FROM items WHERE site_id = :site"),
        {"site": site.id},
    ).fetchall()
    holder = {row.external_key: row for row in rows}
    # Active rows first, so an active row wins a key both rows map to.
    renamed = 0
    for row in sorted(rows, key=lambda r: (not r.is_active, r.id)):
        key = path_key(row.url)
        if key is None or key == row.external_key:
            continue
        current = holder.get(key)
        if current is not None and current.id != row.id:
            if current.is_active or not row.is_active:
                # The key already belongs to the row worth keeping.
                continue
            aside = f"{key}~{current.id}"
            bind.execute(
                sa.text("UPDATE items SET external_key = :key WHERE id = :id"),
                {"key": aside, "id": current.id},
            )
            holder.pop(key)
        bind.execute(
            sa.text("UPDATE items SET external_key = :key WHERE id = :id"),
            {"key": key, "id": row.id},
        )
        holder.pop(row.external_key, None)
        holder[key] = row
        renamed += 1
    log.info("Arms of America: %s listing(s) renamed to their path keys.", renamed)


def downgrade() -> None:
    # The BigCommerce ids are not recoverable from anything the new site
    # publishes, and the old scraper cannot read the new site either.
    pass
