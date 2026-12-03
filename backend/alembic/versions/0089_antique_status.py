"""Antique status (made in 1898 or earlier), read the way C&R is.

One column on ``items``, ``antique_stated``: the shop's own word, True, False
or None. The verdict is derived at read time from it and the year evidence the
C&R work already stores; see ``app.services.antique``. The backfill reads the
text already stored, so the filter answers from the first page load. It is
re-runnable through ``cli.py antique-backfill``.

Idempotent, like every migration here.

Revision ID: 0089
Revises: 0088
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.migration_utils import add_column_if_missing, drop_column_if_present

revision: str = "0089"
down_revision: str | None = "0088"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

log = logging.getLogger("alembic.runtime.migration")


def upgrade() -> None:
    add_column_if_missing("items", sa.Column("antique_stated", sa.Boolean(), nullable=True))

    from app.services import antique

    counts = antique.backfill(op.get_bind(), only_missing=True)
    log.info(
        "Antique backfill: examined %s listing(s) — %s said antique, %s said not.",
        counts.get("examined", 0),
        counts.get("antique", 0),
        counts.get("not_antique", 0),
    )


def downgrade() -> None:
    drop_column_if_present("items", "antique_stated")
