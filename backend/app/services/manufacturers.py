"""The maker list, as data rather than as code.

:mod:`app.services.classify` still carries a built-in list, and it is still the
one used by the tests and by anything that has no database to hand. What this
module adds is that a deployment can edit it: the table is seeded from those
built-ins the first time it is empty, and from then on it is the table that
decides.

Two decisions are worth spelling out.

**Aliases are literal text, not patterns.** They arrive from a form on the
admin pages. A regular expression from a form is a way to hang the process on a
pathological backtrack and a way to match things nobody intended, and neither
is a fair thing to hand somebody who only wanted to write "S&W". Each spelling
is escaped and wrapped in word boundaries, with runs of whitespace allowed to
vary so "Smith & Wesson" still matches "Smith  &  Wesson".

**Order is part of the data.** The rules are tried in ``position`` order and
the first match wins, which is what keeps "Mosin-Nagant" from being filed under
"Nagant". Adding a maker whose name contains another maker's therefore means
placing it, not just naming it.
"""

from __future__ import annotations

import functools
import logging
import re
import threading
from collections.abc import Iterable

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..models import ArmoryStatus, FirearmModel, Item, Manufacturer
from . import arsenals, classify, provenance, refgen

log = logging.getLogger("milsurp.manufacturers")

#: A compiled rule: the canonical name, and what matches it.
Rule = tuple[str, re.Pattern[str]]


@functools.lru_cache(maxsize=32_768)
def compiled(source: str, flags: int = 0) -> re.Pattern[str]:
    """``re.compile``, remembered across rebuilds of the rule caches.

    Every armory edit throws the model rules away and the next match compiles
    them all again: about 8,600 patterns for production's armory, two to a
    model. ``re`` keeps only 512, so none of them survived, and compiling was
    four fifths of the rebuild. Promoting a whole queue in batches of 200 paid
    it once a batch, more each time as the approved side grew: 12 seconds on a
    developer's machine and over a minute on a loaded CI runner (2026-12-28).
    A row nobody edited spells the same pattern it did, so it is found here.
    """
    return re.compile(source, flags)


def spelling_body(text: str) -> str:
    """One spelling as a regular expression, without the word boundaries
    :func:`pattern_for` puts round the whole: escaped, its spaces allowed to
    stretch, and an ampersand forgiving the spaces dealers put round it."""
    return r"\s+".join(
        r"\s*&\s*".join(re.escape(piece) for piece in part.split("&"))
        for part in re.sub(r"\s*&\s*", "&", text).split()
    )


def pattern_for(spellings: list[str]) -> re.Pattern[str]:
    """One case-insensitive pattern matching any of these spellings.

    Every spelling is escaped, so what the admin types is what is looked for.
    Whitespace inside a spelling is allowed to stretch, because OCR and vendors
    both space a name however they like.
    """
    alternatives = sorted((s for s in spellings if s.strip()), key=len, reverse=True)
    if not alternatives:
        return re.compile(r"(?!)")  # matches nothing
    # Split on whitespace and rejoin with \s+, rather than escaping the whole
    # string and then substituting: re.escape may or may not put a backslash in
    # front of a space depending on the version, and rewriting the space
    # afterwards turned "Smith & Wesson" into a pattern looking for a literal
    # backslash.
    # And an ampersand forgives the spaces dealers put round it: "S & W M1917",
    # "H & K USP" and "M & P" were matching nothing (2026-10-12), because a
    # spelling written "S&W" is one word and the title's "S & W" is three.
    body = "|".join(spelling_body(text) for text in alternatives)
    # \b does not do anything useful next to "&" or ".", so the boundary is
    # asserted only where the spelling actually starts or ends with a word
    # character -- otherwise "S&W" would never match at all.
    return compiled(rf"(?<!\w)(?:{body})(?!\w)", re.IGNORECASE)


#: Firms that also have a cartridge named after them. A title carrying one of
#: those cartridges names the firm without being about it: ".40 S&W" on a Glock
#: filed 34 Glocks under Smith & Wesson, and "7.65mm Browning" on a Walther
#: filed 46 Walthers under Browning. The rules are tried in the admin's order
#: and whichever matches first wins, so it is not even a question of which
#: appears earlier in the title.
_EPONYM = (
    r"S&W|Smith\s*&\s*Wesson|Browning|Win(?:chester)?|Rem(?:ington)?|Mauser|"
    r"Luger|Colt|Sig|Springfield|Weatherby|Norma|Lapua|Creedmoor|Nagant"
)

#: What tells a cartridge from a model year, which is the whole difficulty:
#: ".40 S&W" is a cartridge and "Model 1909 Mauser" is a rifle whose maker
#: really is Mauser. A cartridge's number carries a decimal point, an "x", a
#: leading dot or an "mm" -- or it is short. A year is a bare four digits.
#: A slash in front rules it out entirely: "Model 1909/47 Mauser" and
#: "Model 1910/22 Browning" are designations whose second half looks exactly
#: like a short cartridge number, and stripping those cost thirteen listings
#: their maker on the first measurement.
_CARTRIDGE = re.compile(
    rf"""(?<![\w/])
    (?: \.\d[\d.]*                      # .40  .30-06  .45
      | \d+\.\d+                        # 7.65
      | \d+\s*[x×]\s*\d+               # 7.62x51
      | \d{{1,3}}                         # 45, 380 -- but never 1909
    )
    \s*(?:-\d+)?\s*(?:mm|MM)?\s*
    (?:{_EPONYM})(?!\w)""",
    re.IGNORECASE | re.VERBOSE,
)


#: A word that introduces a designation. Nothing after one of these is a
#: cartridge: "TURKISH Model 38 Mauser" is a rifle, and the 38 is its pattern
#: number rather than a .38. Checked as trailing context in the replacement
#: rather than as a lookbehind, because these are not all the same length and
#: Python requires a fixed-width one.
_DESIGNATION_WORD = re.compile(
    r"(?i)(?:^|\W)(?:model|mod\.?|type|pattern|mk\.?|kar\.?|gew\.?|no\.?)\s*$"
)


def without_cartridges(text: str) -> str:
    """The text with eponymous cartridge names taken out.

    Only where the number in front of the firm reads as a cartridge rather
    than a pattern number -- see :data:`_CARTRIDGE` and :data:`_DESIGNATION_WORD`.
    "ANIB Beretta Mod 96 - .40 S&W" loses the cartridge and keeps Beretta;
    "ARGENTINE Model 1909 Mauser" and "TURKISH Model 38 Mauser" are left
    entirely alone, because there the firm is the answer.
    """

    def keep_designations(match: re.Match[str]) -> str:
        before = match.string[: match.start()]
        return match.group(0) if _DESIGNATION_WORD.search(before) else " "

    return _CARTRIDGE.sub(keep_designations, text or "")


class Registry:
    """The rules, in order, with the text they match."""

    def __init__(self, rules: list[Rule], countries: dict[str, str] | None = None) -> None:
        self.rules = rules
        #: Canonical maker name -> where that firm is. Kept beside the rules
        #: rather than inside them because it answers a different question:
        #: the rules find the maker in a title, this is looked up afterwards
        #: from a maker already known, whoever established it.
        self.countries = countries or {}

    def __len__(self) -> int:
        return len(self.rules)

    def country_of(self, name: str | None) -> str | None:
        """Where this firm is, or None when nobody has said.

        The last and weakest answer to "where is this from" -- see
        :attr:`Manufacturer.country`. Looked up by canonical name, which is
        what a listing carries once a maker has been matched onto it.
        """
        return self.countries.get(name) if name else None

    def extract(self, text: str) -> str | None:
        for name, pattern in self.rules:
            if pattern.search(text):
                return name
        return None

    def extract_from(
        self, title: str, description: str | None = None, caliber: str | None = None
    ) -> str | None:
        """The maker, preferring the title over the prose beneath it.

        A title is where a vendor says what they are selling. A description is
        where they talk about it, and on a flyer read by OCR it carries
        whatever the neighboring panel said -- which filed "CZ 50/70 PISTOL
        KITS" under Walther, because Walther is tried before CZ and the word
        appeared in text that had bled in from the next listing.

        The caliber is asked last, and answers more often than it looks like it
        should: a great many surplus cartridges are named after the firm that
        designed them, so "7x57mm Mauser" and "6.5x52mm Carcano" name a maker
        that the listing itself never mentions. "SPANISH 1916 SHORT RIFLES" is
        a Mauser and does not say so anywhere.
        """
        # The cartridges come out of the title and the prose first, and the
        # caliber is still asked *last*: "7x57mm Mauser" naming a maker the
        # listing never mentions is a real and useful answer, and it stays
        # one. What changes is that it can no longer outrank a firm the title
        # names outright -- which is what put 34 Glocks under Smith & Wesson.
        text = without_cartridges(title or "")
        prose = without_cartridges(description or "")
        return (
            self.extract(text)
            or self.extract(f"{text} {prose}")
            or (self.extract(caliber) if caliber else None)
        )


def _rules_from(session: Session) -> list[Rule]:
    """The maker rules: each firm's own spellings, plus the models only it made.

    The models come from the armory now, not from the flat list of names that
    used to hang off a maker. That list could only ever say "this firm made
    something called M44", which meant a designation two firms both made had to
    be dropped from matching entirely -- picking whichever row came first would
    have been an accident of ordering rather than a decision.

    In the armory a model is one row with all of its makers on it, so the same
    fact is expressible directly: a model with exactly one maker names that
    maker, and a model with several names none of them. Nine firms built the M1
    Carbine, so "M1 Carbine" in a title says nothing about who built this one.

    Only models an admin has promoted take part, for the reason everything else
    in the armory works that way: a pending row is a question, not a fact.
    """
    rows = (
        session.execute(
            select(Manufacturer)
            .where(
                Manufacturer.enabled.is_(True),
                # A maker a scan proposed, or one that arrived in the shipped
                # armory file, decides nothing until somebody promotes it --
                # the same rule the models and calibers follow.
                Manufacturer.status == ArmoryStatus.APPROVED,
            )
            .order_by(Manufacturer.position, Manufacturer.id)
        )
        .scalars()
        .all()
    )
    designations = _models_by_maker(session)
    return [
        (row.name, pattern_for([*row.spellings, *designations.get(row.id, [])])) for row in rows
    ]


def _countries_from(session: Session) -> dict[str, str]:
    """Each approved maker that has said where it is, by canonical name."""
    rows = (
        session.execute(
            select(Manufacturer).where(
                Manufacturer.enabled.is_(True),
                Manufacturer.status == ArmoryStatus.APPROVED,
                Manufacturer.country.is_not(None),
            )
        )
        .scalars()
        .all()
    )
    return {row.name: row.country for row in rows if row.country}


def _models_by_maker(session: Session) -> dict[int, list[str]]:
    """Every spelling of every model that exactly one firm is known to have made."""
    found: dict[int, list[str]] = {}
    rows = (
        session.execute(
            select(FirearmModel)
            .options(selectinload(FirearmModel.manufacturers))
            .where(
                FirearmModel.enabled.is_(True),
                FirearmModel.status == ArmoryStatus.APPROVED,
            )
        )
        .scalars()
        .all()
    )
    for row in rows:
        if len(row.manufacturers) == 1:
            found.setdefault(row.manufacturers[0].id, []).extend(row.spellings)
    return found


# Compiling forty patterns on every listing of a two-hundred-listing scan is
# wasted work, so the registry is built once and rebuilt when the table
# changes. The stamp is bumped by every write in this module, and any other
# writer should call invalidate().
_lock = threading.Lock()
_cached: Registry | None = None


def invalidate() -> None:
    """Forget the compiled rules; the next read rebuilds them."""
    global _cached
    with _lock:
        _cached = None
    # The arsenals are compiled from the makers and the models they are
    # linked to, and armory.invalidate() lands here too, so this one hook
    # covers a change to either.
    arsenals.forget()


def registry(session: Session) -> Registry:
    global _cached
    refgen.check(session)
    with _lock:
        if _cached is None:
            _cached = Registry(_rules_from(session), _countries_from(session))
        return _cached


def extract(
    session: Session,
    title: str,
    description: str | None = None,
    caliber: str | None = None,
) -> str | None:
    """The maker named in a listing, or None.

    Falls back to the built-in list while the table is empty, so a database
    that has not been seeded yet behaves as it did before the table existed
    rather than losing every maker.
    """
    rules = registry(session)
    if not rules:
        return classify.extract_manufacturer(title, description)
    return rules.extract_from(title, description, caliber)


def canonical(session: Session, name: str | None) -> str | None:
    """The table's own spelling of a maker a vendor stated, or the name back.

    A stated maker is the vendor's, and this does not argue with it -- it only
    settles *how it is written*. "S&W" and "Smith & Wesson" are the same firm
    written twice, and the browse page can only offer one of them: without this
    the Manufacturer filter listed both, 25 listings under one and 53 under the
    other, and picking either hid the rest.

    The same argument the armory already makes about calibers, where ".32 ACP"
    and "7.65mm Browning" are one cartridge and a filter has to choose. It
    collapses exactly what somebody has declared to be an alias and nothing
    else: "Springfield" and "Springfield Armory" stay apart until the armory
    says they are one firm, which is a curation question and not this
    function's to answer.

    Matched whole rather than by search, so a maker named inside a longer
    string is not silently rewritten -- this is asked about a *field*, not
    about prose.
    """
    stated = " ".join((name or "").split())
    if not stated:
        return None
    for canonical_name, pattern in registry(session).rules:
        if pattern.fullmatch(stated):
            return str(canonical_name)
    return stated


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------
def seed(session: Session) -> int:
    """Fill an empty table from the built-in list. Returns how many were added.

    Only ever adds what is missing: an admin who deletes a maker deliberately
    should not find it back the next time the process restarts, so a table with
    anything in it is left alone entirely.
    """
    if session.execute(select(func.count(Manufacturer.id))).scalar_one():
        return 0

    for position, (pattern, name) in enumerate(classify.MANUFACTURER_PATTERNS):
        session.add(
            Manufacturer(
                name=name,
                aliases="\n".join(_spellings_in(pattern, name)) or None,
                # Approved, and the only thing here that is. This list is the
                # classifier's own vocabulary moved into a table rather than
                # anybody's proposal, and a fresh install whose maker matching
                # did nothing until somebody clicked through thirty-six rows
                # would be broken on arrival. Everything else -- an admin's
                # form, a scan's proposal -- arrives pending.
                status=ArmoryStatus.APPROVED,
                position=(position + 1) * 10,
            )
        )
    session.flush()
    invalidate()
    log.info("Seeded %d manufacturers from the built-in list", len(classify.MANUFACTURER_PATTERNS))
    return len(classify.MANUFACTURER_PATTERNS)


#: The built-in list is regular expressions. The seed turns each back into the
#: plain spellings it was written to match, which is possible because they are
#: all of one shape: alternatives of literal words with the odd optional
#: character. Anything that will not come apart cleanly is left as the
#: canonical name alone, and can be given its aliases by hand.
#: A model designation is a plain string, and plenty of them contain a slash:
#: "91/30", "CZ 50/70". Without it those were dropped from the seeded aliases
#: and the table went in missing exactly the spellings a dealer actually uses.
_LITERAL = re.compile(r"^[\w&.'/ -]+$")

#: The two ways the built-ins spell "this character is optional".
_OPTIONAL_CLASS = re.compile(r"\[([^\]]*)\]\?")
_OPTIONAL_CHAR = re.compile(r"(.)\?")


def _variants(text: str) -> list[str]:
    """Every literal string an optional-character pattern stands for.

    "Mosin[- ]?Nagant" is three spellings, and a vendor uses all three.
    """
    match = _OPTIONAL_CLASS.search(text) or _OPTIONAL_CHAR.search(text)
    if not match:
        return [text]
    choices = [*match.group(1), ""] if match.re is _OPTIONAL_CLASS else [match.group(1), ""]
    found = []
    for choice in choices:
        for rest in _variants(text[: match.start()] + choice + text[match.end() :]):
            if rest not in found:
                found.append(rest)
    return found


def _spellings_in(pattern: str, name: str) -> list[str]:
    found: list[str] = []
    for branch in pattern.split("|"):
        text = branch.replace(r"\b", "").replace("\\", "")
        for candidate in _variants(text):
            spelling = candidate.strip()
            if not spelling or not _LITERAL.match(spelling):
                continue
            if spelling.lower() == name.lower() or spelling.lower() in {f.lower() for f in found}:
                continue
            found.append(spelling)
    return found


# ---------------------------------------------------------------------------
# Re-deriving the catalog after an edit
# ---------------------------------------------------------------------------
def reprocess(session: Session, spellings: list[str]) -> int:
    """Re-derive the maker on every listing that mentions one of ``spellings``.

    Re-running the whole catalog after every edit would be correct and slow.
    An edit can only change the answer for a listing whose text contains one of
    the strings involved -- the ones being added, and the ones being taken away
    -- so those are the only rows fetched.

    Returns how many listings changed. Both directions are handled: a listing
    can gain a maker, and one can lose it when the rule that gave it is
    deleted.
    """
    candidates = items_mentioning(session, spellings)
    if not candidates:
        return 0
    rules = registry(session)
    return sum(_reread(session, rules, item) for item in candidates)


#: Spellings per query in :func:`items_mentioning`. Each one is two LIKEs, and
#: SQLite parses a chain of ORs as a tree it will not let grow past a depth of
#: 1,000 -- "Expression tree is too large". Approving the whole shipped armory
#: at once is several thousand spellings, and it failed that way the day the
#: October 2026 models took the file past the limit. PostgreSQL has no such
#: ceiling, but one query per few hundred spellings costs it nothing either.
_SPELLINGS_PER_QUERY = 200


def items_mentioning(session: Session, spellings: Iterable[str]) -> list[Item]:
    """Every listing whose title or description contains one of ``spellings``.

    The listings an edit to a spelling can change, and the only ones the
    re-matching after an armory edit needs to read. Case-insensitive, as every
    spelling here is matched. Each listing once, however many spellings it
    mentions.
    """
    from . import search

    wanted = list(dict.fromkeys(text.strip() for text in spellings if text and text.strip()))
    # On PostgreSQL, each spelling is looked up in the search box's trigram
    # index first (2026-10-17). The title and description are in the indexed
    # `search_document` word for word, so the index finds every listing they
    # would and the ILIKEs below only recheck its few hits. Without it, every
    # Save in the Armory read the whole table: 220ms for two spellings on
    # production's 20,000 listings, 1.8ms with it, and 7 to 9 seconds for a
    # batch of two hundred.
    indexed = search.trigram_indexed()
    found: dict[int, Item] = {}
    for start in range(0, len(wanted), _SPELLINGS_PER_QUERY):
        clauses = []
        for text in wanted[start : start + _SPELLINGS_PER_QUERY]:
            pattern = f"%{_escape_like(text)}%"
            # ilike: the spellings are matched case-insensitively everywhere
            # else in this module, and SQLite's LIKE gave that for free where
            # PostgreSQL's does not.
            either = or_(
                Item.title.ilike(pattern, escape="!"),
                Item.description.ilike(pattern, escape="!"),
            )
            if indexed:
                either = and_(Item.search_document.ilike(pattern, escape="!"), either)
            clauses.append(either)
        for item in session.execute(select(Item).where(or_(*clauses))).scalars():
            found.setdefault(item.id, item)
    return list(found.values())


def _reread(session: Session, rules: Registry, item: Item) -> bool:
    """Re-derive one listing's maker, where that is ours to do. Whether it changed.

    **Only a maker the rules or the armory supplied is re-derived.** A vendor's
    own field, a person's correction and a value of unknown origin are kept --
    the rule every other rebuild here follows (see app/services/provenance.py),
    and which this one did not: it predated provenance, and any edit to a
    maker, or loading an armory, re-derived every listing that mentioned one
    of the spellings involved, whoever had written the value. Simulated on
    production on 2026-10-04, disabling seven design-name makers would have
    replaced 110 vendor-stated makers -- a shop's "Vetterli" on Vetterli parts
    with "Colt" read out of the description.

    What a protected value still follows is the table's *spelling* of it, so a
    vendor's "Izhmash" becomes "Izhevsk" once the two are merged and still
    says ``vendor``.

    The re-derived maker is the one a scan reaches (see arsenals.py): the
    rules', unless the listing names one of its model's arsenals. Without the
    arsenal step, re-deriving put "Mosin-Nagant" back on an Izhevsk the moment
    anybody edited a maker.
    """
    if item.manufacturer and not provenance.may_recompute(item, "manufacturer"):
        return provenance.respell(item, "manufacturer", canonical(session, item.manufacturer))
    arsenal = arsenals.arsenal_for(session, item.firearm_model_id, item.title, item.description)
    found = arsenal or rules.extract_from(item.title, item.description, item.caliber)
    if not found:
        if not item.manufacturer:
            return False
        item.manufacturer = None
        item.manufacturer_source = None
        return True
    return provenance.claim(
        item, "manufacturer", found, provenance.CATALOG if arsenal else provenance.DERIVED
    )


def _escape_like(text: str) -> str:
    """Make a literal safe inside a LIKE pattern, with ! as the escape."""
    return text.replace("!", "!!").replace("%", "!%").replace("_", "!_")


def reprocess_everything(session: Session) -> int:
    """Re-derive the maker on every listing. For a change of order or a reseed."""
    rules = registry(session)
    return sum(_reread(session, rules, item) for item in session.execute(select(Item)).scalars())


def country_for(session: Session, name: str | None) -> str | None:
    """Where a maker already matched onto a listing is from.

    Separate from :func:`extract` because it answers a later question: the
    maker is settled by then, whether the listing stated it, the heuristics
    read it or a model supplied it, and all this does is look up a fact about
    that firm.

    The weakest of the three country answers and deliberately the last one
    tried -- see :attr:`Manufacturer.country` and ``_apply_catalog``.
    """
    return registry(session).country_of(name)
