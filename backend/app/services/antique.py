"""Antique status -- made in 1898 or earlier -- read the way C&R is.

Federal law treats a firearm manufactured in or before 1898 as an antique:
not a "firearm" for the Gun Control Act, so it ships to a buyer's door
without a dealer. Collectors ask for "pre-1899" or "pre-98" as a matter of
course, and the Year made filter could only answer it for listings with a
year. This adds the shop's own word and a verdict of its own beside C&R.

**One date, unlike C&R's.** The cut-off does not roll, so a stored verdict
would not go stale -- but it is still derived at read time rather than stored,
because its evidence is the same year evidence C&R uses (the year made, a
published serial table, the C&R reader's year, the year a serial places), and
those are re-read independently. Deriving it means a better year reaches this
answer without a backfill. Python for one listing, a SQL expression for the
filter, held to the same answer by ``test_antique.py``.

**Three states, as for C&R**: antique, not antique, and unknown. Only for a
firearm (:func:`app.services.curio.applies`). The other legal route to
"antique" -- a replica that takes no fixed ammunition, which is how a modern
muzzleloader ships without a dealer -- is not this question: the owner asked
for pre-1899 manufacture (2026-12-03), and a reproduction is read as saying
nothing.

**What counts as the shop saying so.** Measured on production 2026-12-03:
1,282 active firearm listings use the word, and in descriptions most uses are
not a claim -- "very good antique condition", "Flayderman's Guide to Antique
American Firearms", "a receipt from ... a well known antique dealer", "NRA
antique/surplus standards", "looks very near original antique". The claims
read differently: "Antique, No FFL Required", "considered Antique and
therefore do not require any FFL", "Federal Classification: Pre-1899
Antique", and Joe Salter's bare "Antique" closing a description. So:

* **in a title**, the word is the shop's label -- "Antique Colt ...",
  "... PISTOL, ANTIQUE", "PRE98 ANTIQUE" -- except where it names a finish
  ("Antique Finish", "Antique Silver");
* **in a description**, only a status phrase: beside "no FFL", after
  "considered", "classified" or "federal", "pre-1899" and its spellings, set
  off as a label ("- Antique", "~ Antique"), or standing alone at the end;
* **a denial** -- "not an antique", "non-antique" -- is read first, because it
  contains the claim.

**Which wins.** A strong year outranks the shop's word, and the shop's word
outranks a loose one. Shops are sometimes wrong: "Antique Colt Single Action
Army Revolver - 1915 Production" is a 1915 gun. A strong year is one the
listing says the gun was made in, or one a published serial table gives. A
loose year is any year the C&R reader took -- even one it found written as a
date, which was tried as strong and lost: "Finnish M39 Mosin-Nagant on Antique
1895 Receiver, 1942 Sako Barrel" is an antique by its receiver, and a cased
underhammer "dated" 1984 was dated by something else -- or one a serial places
among other listings. Measured on production 2026-12-03, the shop's word
against a loose year was right nearly every time. A span counts by its later
end (:func:`app.services.curio.judged_year`), so "circa 1890s" is not an
antique.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import and_ as sa_and
from sqlalchemy import or_ as sa_or

from . import curio
from .reproductions import is_reproduction

#: The newest year of manufacture that is an antique.
CUTOFF_YEAR = 1898

ANTIQUE = "antique"
NOT_ANTIQUE = "not_antique"
UNKNOWN = "unknown"

#: The three states, in the order a filter offers them.
STATES: tuple[str, ...] = (ANTIQUE, NOT_ANTIQUE, UNKNOWN)

#: What each is called on the page and in the rail.
LABELS = {ANTIQUE: "Antique (pre-1899)", NOT_ANTIQUE: "Not antique", UNKNOWN: "Not known"}

#: Where the answer came from, beyond curio's year sources.
BY_VENDOR = "vendor"

_WORD = r"antiques?"

#: "Pre-1899", "pre 1898", "pre-98", "pre-'99", "PRE98", "made before 1899",
#: "prior to 1898". Before 1898 is a stricter claim and still an antique one.
_PRE_DATE = re.compile(
    r"\bpre[\s\-]*(?:18|')?9[89]\b|\b(?:before|prior\s+to)\s+(?:january\s+1,?\s+)?18(?:9[89])\b",
    re.I,
)

#: A finish or a color, which is what "antique" is in "Antique Silver".
_FINISH_AFTER = re.compile(
    r"\s*(?:finish|silver|brown|bronze|brass|nickel|gold|copper|white|ivory|color|colour"
    r"|style|look|replica|reproduction|arms\b)",
    re.I,
)

#: The denial, read before any claim because it contains one.
_DENIES = re.compile(
    r"\b(?:not|non)[\s\-]*(?:an?\s+)?" + _WORD + r"\b|\bnot\s+(?:considered|classified)\s+"
    r"(?:as\s+)?(?:an?\s+)?" + _WORD + r"\b",
    re.I,
)

#: The claims a description makes. Each is the word in a statement of status,
#: never the word on its own: see the module docstring for what it is
#: otherwise used for.
_DESCRIPTION_CLAIMS = (
    # Beside the consequence: "Antique, No FFL Required", "Antique so no ffl
    # needed", "No FFL required - antique".
    re.compile(r"\b" + _WORD + r"\b[^.\n]{0,40}\bno\s+f\.?f\.?l\b", re.I),
    re.compile(r"\bno\s+f\.?f\.?l\b[^.\n]{0,40}\b" + _WORD + r"\b", re.I),
    # A classification: "considered Antique", "classified as an antique",
    # "Federal Classification: Pre-1899 Antique", "federally antique".
    re.compile(
        r"\b(?:considered|classified|classed|qualifies|federally|legally|atf)\s+(?:as\s+)?"
        r"(?:an?\s+)?(?:pre[\s\-]*\d+\s+)?" + _WORD + r"\b",
        re.I,
    ),
    # Set off as a label: "- Antique", "- 1910 - Antique", "~ Antique", or an en or em dash.
    re.compile("[-\u2013\u2014~|]\\s*" + _WORD + r"\b", re.I),
    # Standing alone at the end: Joe Salter closes every antique's write-up
    # with the one word.
    re.compile(r"(?:^|[.!\n])\s*" + _WORD + r"\.?\s*$", re.I),
)


@dataclass(frozen=True)
class Reading:
    """What the shop said: True antique, False not, None silent."""

    stated: bool | None = None


def read(title: str, description: str | None = None) -> Reading:
    """The shop's own word on antique status. Never raises."""
    title = title or ""
    text = "\n".join(part for part in (title, description) if part)
    if not text.strip():
        return Reading()
    # A copy of an old pattern is not as old as the pattern, and a modern
    # replica's "antique" is a finish or a style. Read as silence, as C&R does.
    if is_reproduction(text):
        return Reading()
    if _DENIES.search(text):
        return Reading(stated=False)
    if _PRE_DATE.search(text) or _title_says(title):
        return Reading(stated=True)
    if description and any(claim.search(description) for claim in _DESCRIPTION_CLAIMS):
        return Reading(stated=True)
    return Reading()


def _title_says(title: str) -> bool:
    """The word in a title, as the shop's label rather than a finish."""
    for found in re.finditer(r"\b" + _WORD + r"\b", title, re.I):
        if not _FINISH_AFTER.match(title[found.end() :]):
            return True
    return False


def years(
    manufacture_year: int | None,
    made_to: int | None,
    made_source: str | None,
) -> tuple[int | None, int | None]:
    """The strong year and the loose year this listing has, either or both None.

    The same sources as :func:`app.services.curio.judged_year`, split by how
    far they can be trusted against the shop's word.
    """
    strong = made_to if made_source in ("stated", "table") and made_to is not None else None
    loose = None
    if manufacture_year is not None:
        loose = manufacture_year
    elif made_source == "serial" and made_to is not None:
        loose = made_to
    return strong, loose


def status(stated: bool | None, strong: int | None, loose: int | None) -> str:
    """Antique, not antique, or unknown."""
    if strong is not None:
        return ANTIQUE if strong <= CUTOFF_YEAR else NOT_ANTIQUE
    if stated is not None:
        return ANTIQUE if stated else NOT_ANTIQUE
    if loose is not None:
        return ANTIQUE if loose <= CUTOFF_YEAR else NOT_ANTIQUE
    return UNKNOWN


def _fields(item: object) -> tuple[bool | None, int | None, int | None]:
    strong, loose = years(
        getattr(item, "manufacture_year", None),
        getattr(item, "made_to", None),
        getattr(item, "made_source", None),
    )
    return getattr(item, "antique_stated", None), strong, loose


def of(item: object) -> str:
    """:func:`status` for a stored listing."""
    return status(*_fields(item))


def evidence_of(item: object) -> str | None:
    """Which source answered, in curio's vocabulary plus ``vendor``."""
    stated, strong, loose = _fields(item)
    made_source = getattr(item, "made_source", None)
    if strong is not None:
        return curio.BY_MADE if made_source == "stated" else curio.BY_TABLE
    if stated is not None:
        return BY_VENDOR
    if loose is not None:
        if getattr(item, "manufacture_year", None) is not None:
            return getattr(item, "cr_evidence", None) or curio.BY_YEAR
        return curio.BY_SERIAL
    return None


def clause(state: str):
    """:func:`status` as something a query can ask, for the browse filter."""
    from sqlalchemy import case

    from ..models import Item

    strong = case(
        (
            sa_and(Item.made_source.in_(("stated", "table")), Item.made_to.is_not(None)),
            Item.made_to,
        ),
        else_=None,
    )
    loose = case(
        (Item.manufacture_year.is_not(None), Item.manufacture_year),
        (Item.made_source == "serial", Item.made_to),
        else_=None,
    )
    no_strong = strong.is_(None)
    silent = Item.antique_stated.is_(None)
    firearm = sa_and(
        sa_or(Item.is_rifle.is_(True), Item.is_pistol.is_(True)),
        Item.is_parts_kit.is_(False),
    )
    if state == ANTIQUE:
        verdict = sa_or(
            strong <= CUTOFF_YEAR,
            sa_and(no_strong, Item.antique_stated.is_(True)),
            sa_and(no_strong, silent, loose <= CUTOFF_YEAR),
        )
    elif state == NOT_ANTIQUE:
        verdict = sa_or(
            strong > CUTOFF_YEAR,
            sa_and(no_strong, Item.antique_stated.is_(False)),
            sa_and(no_strong, silent, loose > CUTOFF_YEAR),
        )
    elif state == UNKNOWN:
        verdict = sa_and(no_strong, silent, loose.is_(None))
    else:
        raise ValueError(f"unknown antique state {state!r}")
    return sa_and(firearm, verdict)


def backfill(session: object, *, only_missing: bool = True, batch: int = 1000) -> dict[str, int]:
    """Read every stored listing's text into ``antique_stated``.

    Shared by the migration that adds the column and by ``cli.py
    antique-backfill``, as curio.backfill is. ``only_missing`` skips rows that
    already carry a reading; pass False after changing the rules, which also
    clears a reading the rules no longer give.
    """
    from sqlalchemy import select

    from ..models import Item

    counts = {"examined": 0, "antique": 0, "not_antique": 0}
    query = select(Item.id, Item.title, Item.description)
    if only_missing:
        query = query.where(Item.antique_stated.is_(None))
    pending: list[dict[str, object]] = []
    wrote = False
    for item_id, title, description in session.execute(query):  # type: ignore[attr-defined]
        counts["examined"] += 1
        found = read(title or "", description)
        if found.stated is True:
            counts["antique"] += 1
        elif found.stated is False:
            counts["not_antique"] += 1
        elif only_missing:
            continue
        pending.append({"_id": item_id, "antique_stated": found.stated})
        if len(pending) >= batch:
            _write(session, pending)
            wrote = True
            pending = []
    if pending:
        _write(session, pending)
        wrote = True
    expire = getattr(session, "expire_all", None)
    if wrote and callable(expire):
        expire()
    return counts


def _write(session: object, rows: list[dict[str, object]]) -> None:
    from typing import cast

    from sqlalchemy import Table, bindparam, update

    from ..models import Item

    # Against the table, for the reason given in curio._write.
    table = cast(Table, Item.__table__)
    session.execute(  # type: ignore[attr-defined]
        update(table).where(table.c.id == bindparam("_id")),
        rows,
    )
