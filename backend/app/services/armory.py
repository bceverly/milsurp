"""The canonical list of models, calibers and who made what.

Everything else in this application reads a listing and *guesses*. This module
is the opposite: a table of things somebody who knows the trade has stated, and
which the guesses defer to.

Two jobs, and the second is the reason for the first.

**Saying the same cartridge once.** A dealer writes ".32 ACP" and another
writes "7.65mm Browning"; one writes ".30-06" and another "7.62x63mm". Those
are the same round, and until they are one row a filter on either shows half
the listings. :func:`canonical_caliber` maps any spelling to the one this
application uses.

**Filling in what a listing does not say.** "RUSSIAN M44 CARBINES" names no
maker and no cartridge, and is a Mosin-Nagant in 7.62x54R. Matching the model
supplies both, and also what kind of gun it is -- which is the only way to tell
a flintlock pistol from a percussion revolver, both of which the browse filter
calls a handgun and neither of which the title has to spell out.

Nothing here invents anything. A name that nothing in the table explains is
written down *once* as a pending row for an admin to rule on, and a pending row
takes no part in matching until they do. That is the whole of the discovery
mechanism: the question gets asked once and then waits somewhere it can be
answered, rather than being asked on every scan and answered by nobody.
"""

from __future__ import annotations

import enum
import functools
import json
import logging
import re
import threading
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

import yaml
from sqlalchemy import Select, and_, delete, func, select, update
from sqlalchemy.orm import Session, selectinload

from ..models import (
    ArmoryStatus,
    Caliber,
    FirearmKind,
    FirearmModel,
    Item,
    Manufacturer,
    ModelVariant,
    ReferenceProposal,
    SerialRange,
    firearm_model_manufacturers,
)
from . import arsenals, classify, manufacturers, refgen

log = logging.getLogger(__name__)

#: How many listing titles to keep on a pending row. Enough to judge it by,
#: and not so many that the column becomes a log.
MAX_SIGHTINGS = 5


@dataclass(frozen=True)
class Match:
    """What the table was able to say about a listing."""

    model: str | None = None
    #: The armory row this came from, so a listing can point back at it rather
    #: than carry a copy of its name that drifts when the row is renamed.
    model_id: int | None = None
    kind: FirearmKind | None = None
    caliber: str | None = None
    manufacturer: str | None = None
    #: Where the pattern comes from. Unlike the maker, this is never a choice:
    #: nine firms built the M1 Carbine and all nine of them built an American
    #: rifle, so the model can state it even when it cannot name a maker.
    country: str | None = None

    def __bool__(self) -> bool:
        return any((self.model, self.kind, self.caliber, self.manufacturer, self.country))


# ---------------------------------------------------------------------------
# Calibers
# ---------------------------------------------------------------------------
class CaliberRegistry:
    """Every spelling of every cartridge, longest first.

    Longest first matters more here than anywhere else in the application.
    "7.62x54R" contains "7.62", "9x19mm" contains "9x19", and ".30-06
    Springfield" contains ".30-06" -- and every one of those shorter strings is
    also a real spelling of something. Trying the longest first is what stops
    "7.62x54R" being read as a bare "7.62".
    """

    def __init__(
        self,
        rules: list[tuple[str, re.Pattern[str]]],
        exact: dict[str, str] | None = None,
    ) -> None:
        self.rules = rules
        #: Every spelling as written, lowercased, to the row it belongs to.
        self.exact = exact or {}

    def __len__(self) -> int:
        return len(self.rules)

    def canonical(self, text: str | None) -> str | None:
        if not text:
            return None
        # A string that *is* one of a row's spellings belongs to that row,
        # before any forgiving search gets a say. The search forgives spacing,
        # so ".32 ACP"'s "7.65mm" also reads "7.65 MM" -- which is a row of its
        # own, kept apart because 7.65mm alone does not say which 7.65.
        written = self.exact.get(" ".join(text.split()).lower())
        if written:
            return written
        for name, pattern in self.rules:
            if pattern.search(text):
                return name
        return None


def _caliber_spelling(text: str) -> str:
    """One caliber spelling as a pattern that forgives how dealers space it.

    Stricter than nothing and looser than a literal, because a cartridge is
    written a dozen ways that are all the same string to a reader: "10mm" and
    "10 mm", "45ACP" and "45 ACP", ".357 Mag" and "357 Mag". The armory used to
    need an alias for every one of those, and was missing most of them -- a
    vendor's "10 MM" found nothing until somebody typed that exact alias in.

    * Where a number meets letters, the space between them is optional, and so
      is one that was not written.
    * A leading dot is optional when the number is followed by a name: ".357
      Mag" also matches "357 Mag". Not on a bare number -- ".45" and ".40" need
      their dots, because without them they are a price or a year.
    """
    stripped = text.strip()
    named = bool(re.search(r"[A-Za-z]", stripped))
    optional_dot = named and len(stripped) > 1 and stripped[0] == "." and stripped[1].isdigit()
    body = stripped[1:] if optional_dot else stripped
    pieces: list[str] = []
    previous = ""
    for part in re.findall(r"\s+|\S", body):
        if part.isspace():
            pieces.append("\\s*" if previous.isdigit() or previous.isalpha() else "\\s+")
            previous = " "
            continue
        if previous and (
            (previous.isdigit() and part.isalpha()) or (previous.isalpha() and part.isdigit())
        ):
            pieces.append("\\s*")
        pieces.append(re.escape(part))
        previous = part
    return ("\\.?" if optional_dot else "") + "".join(pieces)


def caliber_pattern(spellings: list[str]) -> re.Pattern[str]:
    """Every spelling of one cartridge, as one pattern. See _caliber_spelling."""
    alternatives = sorted((s for s in spellings if s.strip()), key=len, reverse=True)
    if not alternatives:
        return re.compile(r"(?!)")  # matches nothing
    body = "|".join(_caliber_spelling(text) for text in alternatives)
    return manufacturers.compiled(rf"(?<![\w.])(?:{body})(?!\w)", re.IGNORECASE)


def _caliber_rules(
    session: Session,
) -> tuple[list[tuple[str, re.Pattern[str]]], dict[str, str]]:
    rows = (
        session.execute(
            select(Caliber)
            .where(
                Caliber.status == ArmoryStatus.APPROVED,
                # Added with the column in migration 0018, and the reason the
                # column exists: a cartridge switched off is one somebody has
                # ruled on, and it must stop matching without being deleted --
                # deleting is not a rejection here, because a surviving row is
                # what stops a scan proposing the name again.
                Caliber.enabled.is_(True),
            )
            .order_by(Caliber.name)
        )
        .scalars()
        .all()
    )
    # Sorted by the longest spelling each row has, so a row whose *name* is
    # short but which owns a long alias is still tried before a row that only
    # has short ones.
    ordered = sorted(rows, key=lambda row: max((len(s) for s in row.spellings), default=0))
    exact: dict[str, str] = {}
    # Longest-spelling rows last, so where two rows share a spelling the one
    # the search would also have chosen keeps it.
    for row in ordered:
        for spelling in row.spellings:
            exact[" ".join(spelling.split()).lower()] = row.name
    return [(row.name, caliber_pattern(row.spellings)) for row in reversed(ordered)], exact


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class _Rule:
    """One model's matching rule, and what may disqualify it.

    ``rivals`` and ``own`` are the maker discriminator and are None on all but
    a handful of rows -- they are built only where two models genuinely compete
    for the same designation. See :func:`_maker_guard`.
    """

    pattern: re.Pattern[str]
    found: Match
    #: Makers that belong to a *different* row claiming this designation.
    rivals: re.Pattern[str] | None = None
    #: Makers on this row. None when it lists none.
    own: re.Pattern[str] | None = None
    #: ``pattern`` with letters allowed after a closing digit, for the last
    #: pass of :meth:`ModelRegistry.match`. See :func:`_with_suffix`.
    suffixed: re.Pattern[str] | None = None
    #: The spellings the last passes may loosen, and each one's letters and
    #: digits run together ("XD-40" -> "xd40"), which a title must contain for
    #: the rule to be tried there. See :func:`_spaced_spellings`.
    spaced: tuple[str, ...] = ()
    spaced_keys: tuple[str, ...] = ()


class ModelRegistry:
    """The model rules, in the order the admin put them in."""

    def __init__(self, rules: list[_Rule]) -> None:
        self.rules = rules

    def __len__(self) -> int:
        return len(self.rules)

    def match(
        self,
        title: str,
        description: str | None = None,  # noqa: ARG002
        stated_kind: str | None = None,
    ) -> Match:
        """The model named in a listing's *title*. The description is not read.

        This is stricter than the maker lookup beside it, which does fall back
        to the description, and the difference is deliberate. A maker's name in
        the prose is usually still the maker. A model designation in the prose
        is very often a *comparison*: a CZ vz.50 is described as a Walther PP
        copy, an East German P1001 as a Walther PP copy, and a box of .32 ACP
        ammunition lists the pistols it suits. Reading those gave sixty-three
        listings the Walther PP as their model, of which a third were CZs and
        one was ammunition -- and each of them would then have taken the PP's
        caliber and kind.

        A dealer selling a gun puts its designation in the title. Where they
        have not, the honest answer is that the armory does not know.

        The ``description`` argument is kept so callers need not care, and so
        that the reason it is ignored has somewhere to live.
        """
        found = self._first(title, stated_kind)
        if found:
            return found
        # The two fallbacks below only ever fill a blank: a title the plain
        # reading matched never reaches them, so no match that works today
        # can change. See loosened and _with_suffix for what each forgives.
        plain = loosened(title)
        if plain != title:
            found = self._first(plain, stated_kind)
            if found:
                return found
        found = self._first(plain, stated_kind, suffixed=True)
        if found:
            return found
        # Last, the gap between letters and number: "KEL P15" for the P-15,
        # "Security9" for the Security-9. See _spaced_pattern.
        for text in dict.fromkeys((title, plain)):
            found = self._first(text, stated_kind, spaced=True)
            if found:
                return found
        return self._first(plain, stated_kind, suffixed=True, spaced=True)

    def _first(
        self,
        title: str,
        stated_kind: str | None,
        *,
        suffixed: bool = False,
        spaced: bool = False,
    ) -> Match:
        squashed = _squash(title) if spaced else ""
        for rule in self.rules:
            if spaced:
                # Compiled only for a rule whose letters and number are in the
                # title at all, which is a handful; see _spaced_compiled.
                if not any(key in squashed for key in rule.spaced_keys):
                    continue
                pattern = _spaced_compiled(rule.spaced)[1 if suffixed else 0]
            else:
                pattern = rule.suffixed if suffixed else rule.pattern
            if pattern is None or not pattern.search(title or ""):
                continue
            if _contradicted(title, rule.found, stated_kind):
                continue
            if _outvoted_by_maker(title, rule, pattern):
                continue
            return rule.found
        return Match()


# ---------------------------------------------------------------------------
# The wholesale feeds' spelling
# ---------------------------------------------------------------------------
# DeLeon, Locked & Loaded, Florida Guns, Frisco and G4G title their new guns
# from their distributors' catalogs, which spell a gun as a buyer's code would:
# "GLK 17CG5V 9MM PST 17RD FS TL", "Chiappa Firearms 340285 Rhino 30DS",
# "Smith & Wesson 150712 686 Plus Deluxe". The armory knows a Glock 17 and a
# Smith & Wesson 686, and matched neither, because the maker was abbreviated, a
# stock number sat between maker and model, or letters were run onto the
# model number. Their 19,500 listings arrived in October 2026 and took the
# share of guns matched to a model from 83% to 61%.

#: A maker as the wholesale feeds abbreviate it, when it is a title's first
#: word. First word only, because that is where the feeds put the maker, and a
#: bare "CA" or "BRN" anywhere else is as likely to be something else.
_FEED_MAKERS = {
    "BER": "Beretta",
    "BRN": "Browning",
    "CA": "Charter Arms",
    "CENT": "Century Arms",
    "CIM": "Cimarron",
    "CLT": "Colt",
    "GLK": "Glock",
    "HK": "Heckler & Koch",
    "H&K": "Heckler & Koch",
    "KIM": "Kimber",
    "NAA": "North American Arms",
    "RMARTIN": "Rost Martin",
    "RUG": "Ruger",
    "S&W": "Smith & Wesson",
    "SPG": "Springfield Armory",
    "SPGFLD": "Springfield Armory",
    "TAU": "Taurus",
    "WAL": "Walther",
}
_FIRST_WORD = re.compile(r"^\s*([A-Za-z][A-Za-z&]*)(?=\s)")
#: The company words a feed puts after the maker -- "Colt Mfg", "Chiappa
#: Firearms", "Kimber Mfg.,inc" -- which keep the maker from standing next to
#: the model, as every "Colt Python" spelling expects. Within the first three
#: words only.
_COMPANY_WORD = re.compile(
    r"^((?:\S+\s+){0,2}?\S+?)\s+"
    r"(?:Firearms|Mfg\.?,?\s*inc\.?|Mfg\.?|Manufacturing|Repeating\s+Arms|Inc\.?)(?=\s)",
    re.I,
)


def _is_stock_number(word: str) -> bool:
    """A distributor's code: "150712", "O1082RGCCU", "2942031UL". Five or more
    characters with at least four digits -- so a model number such as
    "P365XL", "M&P9" or "1911" is never mistaken for one."""
    word = word.strip(",")
    return len(word) >= 5 and sum(ch.isdigit() for ch in word) >= 4


def loosened(title: str | None) -> str:
    """A title as the armory's spellings expect it, for the fallback pass.

    Expands a feed's abbreviated maker, drops the company word after it, and
    drops the first stock number among the first four words. Returns the
    title unchanged when there was nothing to forgive.
    """
    text = title or ""
    lead = _FIRST_WORD.match(text)
    if lead and lead.group(1).upper() in _FEED_MAKERS:
        text = _FEED_MAKERS[lead.group(1).upper()] + text[lead.end() :]
    text = _COMPANY_WORD.sub(r"\1", text, count=1)
    words = text.split()
    for position, word in enumerate(words[:4]):
        if position and _is_stock_number(word):
            del words[position]
            return " ".join(words)
    return text


#: What may *not* follow a model number in the suffix pass: units and
#: cartridges written against the number, so "DUTY 9" does not take "Duty
#: 9mm" and "GOVT 45" does not take "45ACP".
_NOT_A_SUFFIX = (
    r"(?:mm|rds?|rnds?|r|ga|gauge|in|cal|x|lr|acp|mag|spl|wmr|hmr|auto|sw|s&w|"
    r"win|rem|lc|nato|luger)(?!\w)"
)


def _with_suffix(pattern: re.Pattern[str]) -> re.Pattern[str] | None:
    """``pattern`` with letters let in after a closing digit.

    "AP5SD", "TP9SC", "VP9A1X" and "GLK 17CG5V" are the AP5, the TP9, the VP9
    and the Glock 17 with a variant code run onto the number. Used only after
    the exact pass has failed, which is what makes it safe: "Glock 19X" is a
    model of its own and, where the armory has it, matches exactly first.
    """
    source = pattern.pattern
    tail = r"(?!\w)"
    if not source.endswith(tail):  # pragma: no cover - every rule comes from pattern_for
        return None
    return manufacturers.compiled(
        source[: -len(tail)] + rf"(?:(?<=\d)(?!{_NOT_A_SUFFIX})[A-Za-z][A-Za-z0-9]*)?" + tail,
        pattern.flags,
    )


#: Where a designation's letters meet its number, with the hyphen or space
#: between them if there is one: "XD|-|40", "P|15", "Security|9".
_LETTER_NUMBER = re.compile(r"(?<=[A-Za-z])[-\s]?(?=\d)|(?<=\d)[-\s]?(?=[A-Za-z])")

#: Letters too generic to loosen. Each was caught on production's titles
#: (2026-11-05): "XD-S MOD2" took "U.S. MOD 2", "Colt GRIZZLY-SP4RTS" took
#: "SP 4", "S&W MP 5.7" took the MP5, "Mauser Mod98" a Zastava, "Girsan MC
#: 9X19" the MC9, "Grand Power K22" the S&W K-22. A spelling that starts with
#: one of these keeps its exact spacing.
_GENERIC_LETTERS = frozenset({"k", "mc", "mk", "mod", "mp", "no", "sp", "vz"})


#: A lone letter and a year -- "M1867", "M-1849" -- is a pattern year that
#: several nations' rifles share: "DANISH M-1867 ROLLING BLOCK" is not the
#: Remington M1867 (pinned in test_armory). Those keep their exact spacing.
_LETTER_AND_YEAR = re.compile(r"[A-Za-z][-\s]?\d{4}")


def _squash(text: str | None) -> str:
    """Letters and digits only, lowercased: what a spaced spelling needs a
    title to contain, whatever its hyphens, spaces and dots."""
    return _NOT_ALNUM.sub("", (text or "").lower())


_NOT_ALNUM = re.compile(r"[^a-z0-9]+")


def _spaced_spellings(spellings: Iterable[str]) -> tuple[str, ...]:
    """The spellings the gap between letters and number may be loosened in.

    "XD-40", "XD40" and "XD 40" are one pistol, and the armory's spelling is
    whichever an admin happened to type. Measured on production's 7,894
    unmatched guns (2026-11-05): 144 matched this way, 44 of them the feeds'
    "KEL P15", against about five doubtful. It runs after every other pass,
    so a title that matches today cannot change.

    Three guards. A spelling whose letters are generic (:data:`_GENERIC_LETTERS`)
    is left out, and so is a lone letter and a year (:data:`_LETTER_AND_YEAR`).
    And the number may not run on into a cartridge (see :func:`_spaced_compiled`):
    "MP5" must not take "MP 5.7", nor "MC9" "MC 9X19".
    """
    kept = []
    for text in sorted({s.strip() for s in spellings if s.strip()}, key=len, reverse=True):
        letters = re.match(r"[A-Za-z]+", text)
        if letters and letters.group().lower() in _GENERIC_LETTERS:
            continue
        if _LETTER_AND_YEAR.fullmatch(text) or not _LETTER_NUMBER.search(text):
            continue
        kept.append(text)
    return tuple(kept)


@functools.lru_cache(maxsize=8192)
def _spaced_compiled(
    spellings: tuple[str, ...],
) -> tuple[re.Pattern[str] | None, re.Pattern[str] | None]:
    """The spaced pattern for these spellings, and it with the suffix allowed.

    **Compiled on first use and kept across rebuilds.** Built eagerly with
    the rest of a rule, these two doubled the cost of rebuilding the
    registry -- 0.66s to 1.35s on the e2e armory -- and every armory edit
    rebuilds it: approving the shipped file's pending queue is 17 batches,
    and the Playwright test doing it went from 24s to 37s and timed out on
    CI (2026-11-06). Almost every title matches before this pass, and of
    those that reach it only a few rules' letters and digits are in the
    title at all, so few of these are ever compiled.
    """
    if not spellings:
        return None, None
    body = "|".join(
        r"[-\s]?".join(manufacturers.spelling_body(c) for c in _LETTER_NUMBER.split(text))
        + r"(?![.,x\u00d7]\d)"
        for text in spellings
    )
    pattern = re.compile(rf"(?<!\w)(?:{body})(?!\w)", re.IGNORECASE)
    return pattern, _with_suffix(pattern)


def _spaced_pattern(spellings: Iterable[str]) -> re.Pattern[str] | None:
    """The spaced pattern for a row's spellings; None when none can loosen."""
    return _spaced_compiled(_spaced_spellings(spellings))[0]


def _contradicted(title: str, found: Match, stated_kind: str | None = None) -> bool:
    """Whether the listing plainly says something else than this model does.

    A designation is not unique. "Model 1911" is a Colt automatic and a
    Schmidt-Rubin rifle; "Model 1917" is a Colt revolver and an Enfield rifle;
    "Model 1873" is a Winchester and a Colt. So a title reading "COLT MODEL
    1917 REVOLVER" matched the Enfield and would have filed a revolver under
    rifles, in .30-06, made by Winchester.

    The whole match is discarded rather than just its kind, because a model
    that is wrong about what kind of gun this is was not this gun: its caliber
    and its maker are wrong too. Matching continues down the list, so a
    genuinely better row further along still gets its turn.

    **Two sources, and the vendor's is the better one.** The title is read
    first because every listing has one, but it only helps when the seller
    wrote a type word: "Swiss K1911 Carbine Straight Pull *Rifle*" was caught
    this way and a bare "SWISS M1911" was not, so 28 Swiss straight-pulls were
    filed as Colt automatics. ``stated_kind`` is what the vendor said about
    *this* listing -- see Item.stated_kind -- and all 28 carried "Rifle".
    """
    if found.kind is None:
        return False
    wanted = "handgun" if found.kind.is_long_gun else "rifle"
    if _says(stated_kind) == wanted:
        return True
    stated = classify.stated_kind(title)
    return stated is not None and stated == wanted


def _outvoted_by_maker(title: str, rule: _Rule, pattern: re.Pattern[str] | None = None) -> bool:
    """Whether another row claiming this same designation fits the title better.

    The second discriminator, and the companion to :func:`_contradicted`. That
    one settles "Model 1917 is a Colt revolver and an Enfield rifle" by asking
    what *kind* the listing says it is. This one settles the case the kind
    cannot -- two rows of the same kind sharing a designation, told apart only
    by who built them.

    **It does nothing unless the designation is genuinely contested.** ``rivals``
    is built only from makers on *other* rows claiming the same spelling, so on
    a row nobody competes with it is None and this returns immediately. That
    restraint is the whole design, because a maker named in a title is a far
    noisier signal than a type word:

    * The name may be a *cartridge*. "Astra Model 900 7.63x25mm **Mauser**" is
      an Astra, and the maker registry reads Mauser out of the caliber.
    * A model row may simply not list the firm that built it yet. Seventeen of
      the twenty listings this was measured against were that -- "Mauser Bolo
      Model 1921" really is a Mauser, and the row had not been told.

    Either of those, turned into a veto on its own, would lose matches that
    work today. So the test is comparative, and it is decided by *distance*:
    the firm a title means to attach to a designation is the one standing next
    to it, and the cartridge is somewhere else in the sentence.

        Astra Model 900 7.63x25mm Mauser   -> Astra:  its own maker is nearer
        FN Model 1910 in 7.65mm Mauser     -> FN:     likewise

    Both read the same way round, and a rule that only asked *whether* each
    name appears cannot separate them -- each title names a rival and its own,
    so neither row is vetoed and whichever sorts first wins. Half of those
    answers would be wrong.
    """
    if rule.rivals is None:
        return False
    designation = (pattern or rule.pattern).search(title or "")
    if designation is None:  # pragma: no cover - the caller has just matched it
        return False
    theirs = _nearest(rule.rivals, title, designation.span())
    if theirs is None:
        return False
    ours = _nearest(rule.own, title, designation.span()) if rule.own else None
    return ours is None or theirs < ours


def _nearest(pattern: re.Pattern[str] | None, title: str, span: tuple[int, int]) -> int | None:
    """How far the closest occurrence of ``pattern`` sits from ``span``.

    Zero when they touch or overlap. None when the pattern is absent.
    """
    if pattern is None:
        return None
    start, end = span
    gaps = [
        (
            0
            if found.start() < end and found.end() > start
            else min(abs(found.start() - end), abs(start - found.end()))
        )
        for found in pattern.finditer(title or "")
    ]
    return min(gaps) if gaps else None


def _says(stated_kind: str | None) -> str | None:
    """A vendor's own word for the type, in the two terms _contradicted uses."""
    if not stated_kind:
        return None
    kind = classify.kind_from_category(stated_kind)
    if kind is None:
        return None
    is_rifle, _is_pistol = kind
    return "rifle" if is_rifle else "handgun"


def _facts_known(row: FirearmModel) -> int:
    """How much this row can tell a caller, for breaking ties between rows."""
    return sum(
        1
        for fact in (row.kind, row.calibers, row.wikipedia_url, row.manufacturers, row.country)
        if fact
    )


def _model_rules(session: Session) -> list[_Rule]:
    rows = (
        session.execute(
            select(FirearmModel)
            .options(selectinload(FirearmModel.manufacturers), selectinload(FirearmModel.calibers))
            .where(
                FirearmModel.enabled.is_(True),
                FirearmModel.status == ArmoryStatus.APPROVED,
            )
            .order_by(FirearmModel.position, FirearmModel.id)
        )
        .scalars()
        .all()
    )
    # Between two rows that both match, the one that can say more wins.
    #
    # "RUSSIAN M44 CARBINES" matches a bare "M44" carried over from the old
    # one-maker-per-model table and also "Mosin-Nagant M44", which knows it is
    # a carbine in 7.62x54R. Returning the first because its id is lower is an
    # accident of history, and the answer is strictly worse. Position still
    # decides first, so an admin who wants a particular order still gets it.
    rows = sorted(rows, key=lambda row: (row.position, -_facts_known(row), row.id))
    contested = _contested_designations(rows)
    return [_rule_for(row, contested) for row in rows]


def _rule_for(row: FirearmModel, contested: dict[str, list[FirearmModel]]) -> _Rule:
    pattern = manufacturers.pattern_for(row.spellings)
    spaced = _spaced_spellings(row.spellings)
    rivals, own = _maker_guard(row, contested)
    return _Rule(
        pattern,
        Match(
            model=row.name,
            model_id=row.id,
            kind=row.kind,
            # Only when there is exactly one and so no choice to make. An
            # M95 may be 8x50mmR or 8x56mmR, and the model does not say
            # which this one is -- see FirearmModel.only_caliber.
            caliber=row.only_caliber,
            # Only when the answer is not a choice. Nine firms built the
            # M1 Carbine, and a title naming none of them does not tell us
            # which -- so the model says nothing about the maker rather
            # than picking one. With a single maker on the row there is
            # nothing to pick and the fact is simply true.
            manufacturer=(row.manufacturers[0].name if len(row.manufacturers) == 1 else None),
            country=row.country,
        ),
        rivals,
        own,
        _with_suffix(pattern),
        spaced,
        tuple(_squash(text) for text in spaced),
    )


def _contested_designations(rows: list[FirearmModel]) -> dict[str, list[FirearmModel]]:
    """Every spelling claimed by more than one row, and who claims it.

    Measured when this was written: three, and all three were the *same gun
    under two names* -- "M44" beside "Mosin-Nagant M44", "M91/30" beside
    "Mosin-Nagant M91/30". Those are duplicates to merge, not ambiguity, so
    the guard below currently fires on nothing at all.

    That is the intended state. 219 approved rows are named by a bare
    designation -- "Model 1910", "Type 53", "Model 1" -- and discovery keeps
    proposing more, so the collision is a question of when. Building the
    discriminator before it is needed costs one pass over the rows at cache
    build time; building it afterwards means first noticing that a listing
    quietly took the wrong model's caliber, kind and country.
    """
    claims: dict[str, list[FirearmModel]] = {}
    for row in rows:
        for spelling in row.spellings:
            claims.setdefault(spelling.strip().lower(), []).append(row)
    return {spelling: owners for spelling, owners in claims.items() if len(owners) > 1}


def _maker_guard(
    row: FirearmModel, contested: dict[str, list[FirearmModel]]
) -> tuple[re.Pattern[str] | None, re.Pattern[str] | None]:
    """The two maker patterns for one row, or (None, None) for most of them.

    A row nobody competes with gets no guard, which is what keeps this from
    touching the overwhelming majority of matches. See _outvoted_by_maker.
    """
    rivals: set[str] = set()
    for spelling in row.spellings:
        for other in contested.get(spelling.strip().lower(), ()):
            if other.id != row.id:
                rivals.update(name for firm in other.manufacturers for name in firm.spellings)
    own = {name for firm in row.manufacturers for name in firm.spellings}
    # A firm on both rows tells the two apart not at all.
    rivals -= own
    if not rivals:
        return None, None
    return (
        manufacturers.pattern_for(sorted(rivals)),
        manufacturers.pattern_for(sorted(own)) if own else None,
    )


# ---------------------------------------------------------------------------
# Caching
# ---------------------------------------------------------------------------
# Compiling every rule for every listing of a two-hundred-listing scan is
# wasted work, so both registries are built once and dropped when the tables
# change. Any writer outside this module must call invalidate().
_lock = threading.Lock()
_calibers: CaliberRegistry | None = None
_models: ModelRegistry | None = None


def invalidate() -> None:
    """Forget the compiled rules; the next read rebuilds them.

    The maker registry goes with them, and must. Its rules are built partly
    from this table now -- a model with exactly one maker names that maker --
    so promoting a model, editing its makers, or approving a firm all change
    what the maker matcher will say. Leaving that cache alone meant promoting
    "Inland" and then finding that "Inland M1 Carbine" still had no maker,
    with nothing on screen to explain it.
    """
    global _calibers, _models
    with _lock:
        _calibers = None
        _models = None
    manufacturers.invalidate()


def caliber_registry(session: Session) -> CaliberRegistry:
    global _calibers
    refgen.check(session)
    with _lock:
        if _calibers is None:
            _calibers = CaliberRegistry(*_caliber_rules(session))
        return _calibers


def model_registry(session: Session) -> ModelRegistry:
    global _models
    refgen.check(session)
    with _lock:
        if _models is None:
            _models = ModelRegistry(_model_rules(session))
        return _models


# ---------------------------------------------------------------------------
# What the rest of the application asks
# ---------------------------------------------------------------------------
#: A caliber named by a bare size -- "8mm", ".44", ".22 Caliber", "6.5mm" --
#: which says too little to be one cartridge. Such a row is never priced from a
#: shop's caliber page ("6mm" took Ammo.com's 6mm ARC) nor given a Wikipedia
#: article ("Cartridge (firearms)" for ".36", "7.62x54mmR" for ".54"), both
#: measured on 2026-10-12.
_VAGUE_CALIBER = re.compile(r"^\s*\.?\d+(?:\.\d+)?\s*(?:mm|cal(?:iber)?)?\s*$", re.I)


def is_vague_caliber(name: str | None) -> bool:
    return bool(_VAGUE_CALIBER.match(name or ""))


def canonical_caliber(session: Session, text: str | None) -> str | None:
    """The spelling this application uses for whatever cartridge that names.

    Returns None when nothing in the table recognizes it, which is not the
    same as "there is no cartridge here" -- it means nobody has told us about
    this one yet. Callers keep what they had.
    """
    return caliber_registry(session).canonical(text)


def match(
    session: Session,
    title: str,
    description: str | None = None,
    stated_kind: str | None = None,
) -> Match:
    """Everything the table can say about this listing."""
    return model_registry(session).match(title, description, stated_kind)


def fill_in(
    session: Session,
    title: str,
    description: str | None = None,
    caliber: str | None = None,
    stated_kind: str | None = None,
    is_firearm: bool = True,
    is_parts_kit: bool = False,
) -> Match:
    """The model's facts, with the listing's own caliber normalized and kept.

    The listing wins on caliber when it has one. A model's caliber is what it
    left the factory with, and sixty years of surplus is full of guns that were
    rebarreled, rechambered or sold as something else -- so the table fills a
    blank and never overrules a dealer who has the thing in their hand.

    It does get normalized either way. That is not overruling anybody: ".32
    ACP" and "7.65mm Browning" are the same answer written twice, and the
    filter can only offer one of them.

    **A model's facts describe a gun, so pass is_firearm=False for a listing
    that is not one and none of them are offered.** A bayonet, a parts kit or a
    magazine names the designation it *fits*: "TURKISH M1935 BAYONET" and
    "18437 M1935 bayonet with scabbard" both name the Beretta M1935, and 34
    such listings took that pistol's .32 ACP and appeared under it in the
    browse filter. This is the same rule the kind has always followed at the
    end of _apply_catalog -- the armory knows what a model is, it does not know
    whether this listing is selling one -- applied to the other four fields.
    The listing's own caliber still comes back normalized, because that is
    spelling rather than knowledge and a box of .32 ACP ammunition really is
    in .32 ACP.

    **A parts kit gets the model and nothing else.** A kit is the gun minus
    its serialized part, so the model it names is the one it *builds* -- which
    is what a reader filtering kits by model is asking -- where a bayonet names
    one it merely fits. But the model's other facts still describe the
    complete gun and are not offered: a kit's caliber is the one the dealer
    states, and it has no maker or form of its own to inherit.
    """
    stated = canonical_caliber(session, caliber) or (caliber.strip() if caliber else None)
    if not is_firearm:
        if not is_parts_kit:
            return Match(caliber=stated)
        found = match(session, title, description, stated_kind)
        return Match(model=found.model, model_id=found.model_id, caliber=stated)
    found = match(session, title, description, stated_kind)
    return Match(
        model=found.model,
        model_id=found.model_id,
        kind=found.kind,
        caliber=stated or found.caliber,
        manufacturer=found.manufacturer,
        country=found.country,
    )


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------
def _note_sighting(existing: str | None, title: str) -> str:
    """Add a title to the handful kept on a pending row, without repeats."""
    seen = [line for line in (existing or "").splitlines() if line.strip()]
    if title in seen:
        return "\n".join(seen)
    return "\n".join([*seen, title][-MAX_SIGHTINGS:])


def propose_caliber(session: Session, name: str, seen_in: str = "") -> Caliber | None:
    """Write down a cartridge spelling nothing in the table explains.

    Returns the pending row, or None when the table already knows this one --
    including when it knows it under a different name, which is the case that
    matters: a scan meeting "7.65mm Browning" for the hundredth time should not
    keep proposing it just because the canonical row is called ".32 ACP".
    """
    cleaned = " ".join((name or "").split())
    if not cleaned:
        return None
    if canonical_caliber(session, cleaned):
        return None

    row = session.execute(
        select(Caliber).where(func.lower(Caliber.name) == cleaned.lower())
    ).scalar_one_or_none()
    if row is None:
        row = Caliber(name=cleaned, status=ArmoryStatus.PENDING, first_seen_in=seen_in or None)
        session.add(row)
        # Flushed immediately. This session runs with autoflush off, so
        # without it the row just added is invisible to the next lookup in the
        # same session -- and a scan proposing the same unknown cartridge from
        # forty listings would add forty identical rows and fail the commit on
        # a UNIQUE violation. Every existing test committed between calls,
        # which is exactly why nothing caught it.
        session.flush()
        invalidate()
    elif seen_in and row.status == ArmoryStatus.PENDING:
        row.first_seen_in = _note_sighting(row.first_seen_in, seen_in)
    return row


def propose_manufacturer(session: Session, name: str, seen_in: str = "") -> Manufacturer | None:
    """Write down a firm nothing in the table explains.

    Returns None when the maker registry already recognizes the name under any
    of its spellings, so a scan meeting "Norinco" for the hundredth time stops
    proposing it the moment somebody approves the row.
    """
    cleaned = " ".join((name or "").split())
    if not cleaned:
        return None
    if manufacturers.registry(session).extract(cleaned):
        return None

    row = session.execute(
        select(Manufacturer).where(func.lower(Manufacturer.name) == cleaned.lower())
    ).scalar_one_or_none()
    if row is None:
        row = Manufacturer(name=cleaned, status=ArmoryStatus.PENDING, first_seen_in=seen_in or None)
        session.add(row)
        # Flushed immediately. This session runs with autoflush off, so
        # without it the row just added is invisible to the next lookup in the
        # same session -- and a scan proposing the same unknown cartridge from
        # forty listings would add forty identical rows and fail the commit on
        # a UNIQUE violation. Every existing test committed between calls,
        # which is exactly why nothing caught it.
        session.flush()
        invalidate()
    elif seen_in and row.status == ArmoryStatus.PENDING:
        row.first_seen_in = _note_sighting(row.first_seen_in, seen_in)
    return row


def propose_model(session: Session, name: str, seen_in: str = "") -> FirearmModel | None:
    """Write down a model designation nothing in the table explains."""
    cleaned = " ".join((name or "").split())
    if not cleaned:
        return None
    if match(session, cleaned).model:
        return None

    row = session.execute(
        select(FirearmModel).where(func.lower(FirearmModel.name) == cleaned.lower())
    ).scalar_one_or_none()
    if row is None:
        row = FirearmModel(name=cleaned, status=ArmoryStatus.PENDING, first_seen_in=seen_in or None)
        session.add(row)
        # Flushed immediately. This session runs with autoflush off, so
        # without it the row just added is invisible to the next lookup in the
        # same session -- and a scan proposing the same unknown cartridge from
        # forty listings would add forty identical rows and fail the commit on
        # a UNIQUE violation. Every existing test committed between calls,
        # which is exactly why nothing caught it.
        session.flush()
        invalidate()
    elif seen_in and row.status == ArmoryStatus.PENDING:
        row.first_seen_in = _note_sighting(row.first_seen_in, seen_in)
    return row


#: The three tables that hold reference data an admin curates. Named once so
#: the pending count, the promote action and the API all agree on the list.
#:
#: Typed loosely on purpose: these are ORM classes chosen by name at runtime
#: from a fixed set, and the three share the shape this module uses -- an
#: ``id``, a ``name`` and a ``status`` -- without sharing a base class that
#: says so. A union here only moves the casts to every call site.
CURATED: dict[str, Any] = {
    "models": FirearmModel,
    "calibers": Caliber,
    "manufacturers": Manufacturer,
}


class ArmoryView(str, enum.Enum):
    """What the Showing filter on the armory can be set to.

    Deliberately *not* ``ArmoryStatus``. Status answers "has a person ruled on
    this row", and for three of the four answers that is the whole story --
    but "switched off" is a ruling that status has no value for, and reading
    the queue as "everything not yet approved" put rows somebody had already
    decided about back in front of them forever.
    """

    PENDING = "pending"
    APPROVED = "approved"
    MERGED = "merged"
    #: Ruled out. See _view_clause for why this is not simply "not enabled".
    DISABLED = "disabled"


def _view_clause(table: Any, view: ArmoryView) -> Any:
    """The rows one Showing setting means.

    Two things are worth saying out loud here.

    **Disabled is a bucket, not an overlay.** A row that is switched off is
    gone from Awaiting approval and from Production, rather than appearing in
    one of them grayed out. Somebody who turned a row off has finished with
    it, and leaving it in the queue is what this exists to stop.

    **Merging away already switches a row off** (see ``merge_manufacturers``),
    so Disabled has to exclude merged rows or it fills up with every merge
    that has ever been made -- which are not decisions about this row's own
    usefulness and already have a bucket of their own.
    """
    if view is ArmoryView.MERGED:
        return table.status == ArmoryStatus.MERGED
    if view is ArmoryView.DISABLED:
        return and_(table.enabled.is_(False), table.status != ArmoryStatus.MERGED)
    status = ArmoryStatus.PENDING if view is ArmoryView.PENDING else ArmoryStatus.APPROVED
    return and_(table.status == status, table.enabled.is_(True))


def filter_by_view[S: Select](stmt: S, table: Any, view: ArmoryView | None) -> S:
    """Apply a Showing setting to a query, or leave it alone for "Everything".

    Generic so the statement keeps its row type: returning ``Any`` left every
    caller's results untyped, which SQLAlchemy 2.1's stricter stubs reject.
    """
    return stmt if view is None else stmt.where(_view_clause(table, view))


def pending_counts(session: Session) -> dict[str, int]:
    """How many rows of each kind are waiting on somebody, for the nav badge.

    The same definition the Awaiting approval filter uses, which is the point:
    a badge that counts rows the tab it links to does not show sends somebody
    looking for two manufacturers that are not there.
    """
    return {
        name: int(
            session.execute(
                select(func.count(table.id)).where(_view_clause(table, ArmoryView.PENDING))
            ).scalar_one()
        )
        for name, table in CURATED.items()
    }


# ---------------------------------------------------------------------------
# Promotion
# ---------------------------------------------------------------------------
def promote(session: Session, table: str, ids: Iterable[int]) -> tuple[int, int]:
    """Move rows into production. Returns ``(rows moved, listings re-matched)``.

    The one gate between a name somebody typed -- or a scan guessed -- and a
    table the application treats as true. Everything on the pending side is
    inert: it fills in no caliber, decides no kind, and answers no filter. It
    exists so an admin can look at it and say yes.

    Deliberately not the reverse of anything. Sending a row back to pending is
    a separate action with a separate button, because "I have checked this"
    and "I no longer trust this" are different statements and collapsing them
    into a toggle invites the second by accident.
    """
    return _restatus(session, table, ids, ArmoryStatus.PENDING, ArmoryStatus.APPROVED)


def send_back(session: Session, table: str, ids: Iterable[int]) -> tuple[int, int]:
    """Return production rows to awaiting-approval, and stop them deciding.

    Returns ``(rows moved, listings re-matched)``, like :func:`promote`.
    """
    return _restatus(session, table, ids, ArmoryStatus.APPROVED, ArmoryStatus.PENDING)


def _restatus(
    session: Session,
    table: str,
    ids: Iterable[int],
    was: ArmoryStatus,
    now: ArmoryStatus,
) -> tuple[int, int]:
    """Move rows between two statuses and re-match what that changes.

    Returns ``(rows moved, listings re-matched)``. The second number is the
    point: this used to write a status and stop, so approving a model left
    every listing it now explains still saying it matched nothing until the
    next scan. An admin had no way to tell a working change from a no-op.
    """
    model = CURATED[table]
    rows: Sequence[Any] = (
        session.execute(select(model).where(model.id.in_(list(ids)))).scalars().all()
    )
    moved = [row for row in rows if row.status == was]
    spellings = [text for row in moved for text in row.spellings]
    for row in moved:
        row.status = now
    if not moved:
        return 0, 0
    invalidate()
    # Manufacturers have re-derived their listings since they existed; models
    # and calibers are what this brings into line. The maker path is left
    # alone rather than duplicated -- see api/manufacturers.py.
    session.flush()
    touched = reprocess(session, spellings) if table != "manufacturers" else 0
    return len(moved), touched


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------
#: libyaml's loader where it is installed, the pure-Python one where not: the
#: same safe subset, read eight times faster -- 0.12s against 1.02s for the
#: shipped file once it carried production's armory (2026-10-14), which every
#: "Load shipped armory", every sync plan and most Armory tests pay for.
_YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _read_yaml(text: str) -> Any:
    # What yaml.safe_load does, with the faster of the two safe loaders --
    # constructed here rather than handed to yaml.load, which this project
    # never calls (tests/test_lucky13.py, "no code is loaded from data").
    loader = _YAML_LOADER(text)
    try:
        return loader.get_single_data()
    finally:
        loader.dispose()


#: The shipped armory, versioned in the repository beside the code.
#:
#: Under ``seed/`` and deliberately not ``data/``: this repository's .gitignore
#: carries an unanchored ``data/``, which matches a directory of that name at
#: any depth. The file sat there for a while and was never committed, and the
#: first anyone knew of it was twelve tests failing in CI on a machine that
#: had only ever seen the repository.
SEED_FILE = Path(__file__).resolve().parents[1] / "seed" / "armory.yaml"


@dataclass
class LoadEvent:
    """One row a load added, changed or removed, for the audit log.

    ``before`` is the row as it stood, in the shape the per-row Undo reads
    (``armoryundo.snapshot``), so a change a load made can be put back one row
    at a time exactly like an edit made by hand. Taken before anything was
    written, which is the only moment it exists.
    """

    action: str  # "added" | "updated" | "deleted"
    target_type: str  # "manufacturer" | "caliber" | "model"
    row: Any
    label: str
    before: dict[str, Any] | None = None
    fields: list[str] = field(default_factory=list)
    #: A deleted row's id, read before the delete took it away.
    target_id: int | None = None


def _snapshot(row: Any) -> dict[str, Any]:
    # Imported here: armoryundo imports this module.
    from .armoryundo import snapshot

    return snapshot(row)


def record_load(
    session: Session,
    events: list[LoadEvent],
    *,
    actor: Any,
    source: str,
    ip_address: str | None = None,
) -> int:
    """Write one audit event per row a load touched. Returns how many.

    The same events an edit by hand writes -- created, edited, deleted -- so a
    load reads in the log like the curation it is, and each edit can be undone
    from the log on its own. ``source`` says where the change came from: the
    shipped armory, a file on the command line.
    """
    from . import audit

    if not events:
        return 0
    session.flush()  # added rows have ids from here on
    actions = {
        "added": audit.ARMORY_CREATED,
        "updated": audit.ARMORY_EDITED,
        "deleted": audit.ARMORY_DELETED,
    }
    for event in events:
        if event.action == "added":
            status = getattr(getattr(event.row, "status", None), "value", "")
            detail = f"from {source}" + (f", {status}" if status else "")
        elif event.action == "updated":
            detail = f"from {source}: " + ", ".join(event.fields)
        else:
            detail = f"from {source}: not in the file"
        audit.record(
            session,
            actor=actor,
            action=actions[event.action],
            target_type=event.target_type,
            target_id=event.target_id if event.target_id is not None else event.row.id,
            target_label=event.label,
            detail=detail,
            ip_address=ip_address,
            before=event.before,
        )
    return len(events)


def rematch_after_load(session: Session, events: list[LoadEvent]) -> int:
    """Re-match the listings mentioning any spelling a load touched.

    Before and after both: a spelling taken away has to release the listings
    it used to claim, as an edit by hand does. Makers through their own
    matcher, models and calibers through this module's. Returns how many
    listings changed.
    """
    return rematch_spellings(session, *touched_spellings(events))


def touched_spellings(events: list[LoadEvent]) -> tuple[list[str], list[str]]:
    """Every spelling a load touched, before and after: (makers', the armory's).

    Plain strings, so they outlive the session the events' rows belong to --
    which is what lets the page hand the re-match to a thread of its own. See
    api/armory.py's sync.
    """
    armory_spellings: set[str] = set()
    maker_spellings: set[str] = set()
    for event in events:
        before = event.before or {}
        spellings = [str(before.get("name") or "")]
        spellings += [line for line in str(before.get("aliases") or "").splitlines() if line]
        spellings += list(getattr(event.row, "spellings", []) or [])
        # A maker's marks name it only on its own models' listings, and those
        # are found by the marks as much as by the names.
        spellings += _mark_list(str(before.get("marks") or ""))
        spellings += _mark_list(getattr(event.row, "marks", None))
        target = maker_spellings if event.target_type == "manufacturer" else armory_spellings
        target.update(spelling for spelling in spellings if spelling)
    return sorted(maker_spellings), sorted(armory_spellings)


def rematch_spellings(
    session: Session, maker_spellings: list[str], armory_spellings: list[str]
) -> int:
    """Re-match the listings mentioning any of these spellings; how many changed."""
    from . import manufacturers

    invalidate()
    manufacturers.invalidate()
    changed = 0
    if maker_spellings:
        changed += manufacturers.reprocess(session, maker_spellings)
    if armory_spellings:
        changed += reprocess(session, armory_spellings)
    return changed


@dataclass
class SeedReport:
    manufacturers: int = 0
    calibers: int = 0
    models: int = 0
    links: int = 0
    #: Blanks filled on rows that were already here. The one thing this seeder
    #: does to an existing row, and only ever to a field holding nothing.
    countries_filled: int = 0

    @property
    def total(self) -> int:
        return self.manufacturers + self.calibers + self.models + self.countries_filled


def _lines(values: Iterable[object] | None) -> str | None:
    """A list from the seed file as the one-per-line text the columns hold."""
    return "\n".join(str(value) for value in values or []) or None


def seed(
    session: Session, path: Path | None = None, events: list[LoadEvent] | None = None
) -> SeedReport:
    """Add what the seed file has and the database does not.

    Additive, and only additive, matching on the name. A row already present
    is left exactly as it is -- edits, approvals, notes and all -- whatever the
    file now says. That makes this safe to run on every deploy, which is the
    point: it is how a later release's additions reach an installation that is
    already running, and how the armory reaches every new instance.

    One consequence to know about: a row *deleted* from the database comes back
    as pending on the next seed, because "missing" and "deleted" look the same
    from here. Deleting is therefore not how a row gets rejected. Leaving it
    pending, or turning ``enabled`` off, both keep it out of matching and both
    survive a re-seed. Honoring a deletion would need a tombstone table, which
    is a lot of machinery for a case an existing state already covers.

    Everything arrives *pending*. Nothing in the file has been checked by the
    person who runs the site, so nothing in it decides anything until they
    promote it.

    ``events``, when given, collects one :class:`LoadEvent` per row added or
    filled in, for :func:`record_load`.
    """
    data = _read_yaml((path or SEED_FILE).read_text(encoding="utf-8")) or {}
    report = SeedReport()
    calibers = _seed_calibers(session, data.get("calibers") or [], report, events)
    makers = _seed_makers(session, data.get("manufacturers") or [], report, events)
    _seed_models(session, data.get("models") or [], calibers, makers, report, events)
    restore_rejections(session, data)
    if report.total:
        invalidate()
    return report


#: The file's lists of turned-down suggestions, by table: (section, table,
#: [(key, field)]). See :func:`_rejections` and :func:`restore_rejections`.
_REJECTION_KEYS = (
    ("manufacturers", Manufacturer, "manufacturer", (("rejected_wikipedia", "wikipedia"),)),
    ("calibers", Caliber, "caliber", (("rejected_wikipedia", "wikipedia"),)),
    (
        "models",
        FirearmModel,
        "model",
        (("rejected_wikipedia", "wikipedia"), ("rejected_maker_pages", "maker_page")),
    ),
)


def restore_rejections(session: Session, data: dict[str, Any]) -> int:
    """Record the file's rejected suggestions where this database has no
    decision on them yet. Returns how many were added.

    Additive only, like :func:`seed`: an address already suggested here --
    pending, accepted or rejected -- is left as it is, so a "yes" given on this
    instance is never overruled by a "no" in the file. Called by both the seed
    and the sync, so either way of loading the shipped armory brings them.
    """
    added = 0
    for section, table, target_type, keys in _REJECTION_KEYS:
        columns: Any = table
        rows = {
            str(name).strip().lower(): row_id
            for row_id, name in session.execute(select(columns.id, columns.name)).all()
        }
        for entry in data.get(section) or []:
            row_id = rows.get(str(entry.get("name") or "").strip().lower())
            if row_id is None:
                continue
            for key, field_name in keys:
                for url in entry.get(key) or []:
                    known = session.execute(
                        select(ReferenceProposal.id).where(
                            ReferenceProposal.target_type == target_type,
                            ReferenceProposal.target_id == row_id,
                            ReferenceProposal.url == str(url),
                        )
                    ).first()
                    if known:
                        continue
                    session.add(
                        ReferenceProposal(
                            field=field_name,
                            target_type=target_type,
                            target_id=row_id,
                            url=str(url),
                            title=[part for part in str(url).split("/") if part][-1][:300],
                            status="rejected",
                            reason="rejected in the shipped armory",
                        )
                    )
                    added += 1
    if added:
        session.flush()
    return added


def _seed_calibers(
    session: Session,
    entries: list[dict[str, Any]],
    report: SeedReport,
    events: list[LoadEvent] | None,
) -> dict[str, Caliber]:
    calibers: dict[str, Caliber] = {
        found.name.lower(): found for found in session.execute(select(Caliber)).scalars()
    }
    for entry in entries:
        name = str(entry["name"]).strip()
        if name.lower() in calibers:
            continue
        cartridge = Caliber(
            name=name,
            aliases=_lines(entry.get("aliases")),
            status=ArmoryStatus.PENDING,
            enabled=bool(entry.get("enabled", True)),
            wikipedia_url=entry.get("wikipedia"),
            bullet_diameter_in=entry.get("bullet_diameter_in"),
        )
        write_reloading(cartridge, entry.get("reloading"))
        session.add(cartridge)
        calibers[name.lower()] = cartridge
        report.calibers += 1
        if events is not None:
            events.append(LoadEvent("added", "caliber", cartridge, name))

    return calibers


def _seed_makers(
    session: Session,
    entries: list[dict[str, Any]],
    report: SeedReport,
    events: list[LoadEvent] | None,
) -> dict[str, Manufacturer]:
    makers: dict[str, Manufacturer] = {
        found.name.lower(): found for found in session.execute(select(Manufacturer)).scalars()
    }
    for entry in entries:
        name = str(entry["name"]).strip()
        if name.lower() in makers:
            # The one exception to "an existing row is left exactly as it is",
            # and it is the same one-directional fill the rest of the armory
            # uses: a column holding nothing is not an answer somebody gave,
            # so writing one into it overrules nobody. Without this the country
            # column would have reached every new installation and none of the
            # running ones, where all ninety-four makers already existed.
            existing = makers[name.lower()]
            if entry.get("country") and not existing.country:
                before = _snapshot(existing) if events is not None else None
                existing.country = str(entry["country"]).strip()
                report.countries_filled += 1
                if events is not None:
                    events.append(
                        LoadEvent("updated", "manufacturer", existing, name, before, ["country"])
                    )
            continue
        firm = Manufacturer(
            name=name,
            aliases=_lines(entry.get("aliases")),
            marks=_lines(entry.get("marks")),
            status=ArmoryStatus.PENDING,
            position=int(entry.get("position") or 1000),
            country=entry.get("country"),
            website=entry.get("website"),
            wikipedia_url=entry.get("wikipedia"),
        )
        session.add(firm)
        makers[name.lower()] = firm
        report.manufacturers += 1
        if events is not None:
            events.append(LoadEvent("added", "manufacturer", firm, name))

    return makers


def _seed_models(
    session: Session,
    entries: list[dict[str, Any]],
    calibers: dict[str, Caliber],
    makers: dict[str, Manufacturer],
    report: SeedReport,
    events: list[LoadEvent] | None,
) -> None:
    seen = {name.lower() for name in session.execute(select(FirearmModel.name)).scalars()}
    for entry in entries:
        name = str(entry["name"]).strip()
        if name.lower() in seen:
            continue
        kind = entry.get("kind")
        gun = FirearmModel(
            name=name,
            aliases=_lines(entry.get("aliases")),
            kind=FirearmKind(kind) if kind else None,
            country=entry.get("country"),
            wikipedia_url=entry.get("wikipedia"),
            modern_production=bool(entry.get("modern_production")),
            maker_url=entry.get("maker_url"),
            frame_size=entry.get("frame_size"),
            capacity=entry.get("capacity"),
            status=ArmoryStatus.PENDING,
            # The order rows are tried in is part of what the file says, as it
            # is for a maker above: the Carcano cavalry carbine is placed ahead
            # of the M91 rifle whose name sits inside its titles, and seeded at
            # the default it lost that tie to the older row.
            position=int(entry.get("position") or 1000),
            notes=entry.get("notes"),
        )
        gun.calibers = [
            calibers[name.strip().lower()]
            for name in _caliber_list(entry)
            if name.strip().lower() in calibers
        ]
        _write_variants(gun, entry.get("variants") or [], calibers)
        for maker_name in entry.get("manufacturers") or []:
            key = str(maker_name).strip().lower()
            maker = makers.get(key)
            if maker is None:
                # A maker named on a model but nowhere in the file's own
                # manufacturers list. Created rather than dropped, because a
                # model losing half its makers silently is worse than a row an
                # admin has to look at -- and it arrives pending like
                # everything else, so it decides nothing until they do.
                maker = Manufacturer(name=str(maker_name).strip(), status=ArmoryStatus.PENDING)
                session.add(maker)
                makers[key] = maker
                report.manufacturers += 1
                if events is not None:
                    events.append(LoadEvent("added", "manufacturer", maker, maker.name))
            gun.manufacturers.append(maker)
        _write_serials(gun, entry.get("serials") or [], makers)
        session.add(gun)
        seen.add(name.lower())
        report.models += 1
        if events is not None:
            events.append(LoadEvent("added", "model", gun, name))
        if gun.wikipedia_url:
            report.links += 1


# ---------------------------------------------------------------------------
# The round trip: database to flat file and back
# ---------------------------------------------------------------------------
# Two directions, and they are not symmetric.
#
# The commands are `milsurp armory export` and `milsurp armory sync`. The
# header below said `catalog` for both, which is not a command this CLI has --
# anyone following the instructions in the file got "invalid choice".
#
# `export` writes what the database holds, in a stable order, into the same
# shape the seed file uses -- so a curated armory can be committed, reviewed
# as a diff, and carried to another instance. Statuses go with it: a row this
# admin has promoted is a row the next instance should get as production, and
# dropping that on the way out would make every export a demotion.
#
# `sync` reads such a file and reconciles the database with it: adding what is
# missing, correcting what differs, and -- only when explicitly asked --
# removing what the file no longer lists. It is the destructive counterpart to
# `seed`, which is why it plans first and applies second. Nobody should learn
# what a sync was going to delete by reading the result.
_EXPORT_HEADER = """\
# Exported catalog -- models, calibers, and who made what.
#
# Written by `milsurp armory export`. Safe to commit: the order is stable, so
# a diff shows what actually changed rather than how the rows happened to come
# back from the database.
#
# `milsurp armory sync --file <this>` reconciles a database with it. That
# reads statuses, so a row promoted to production here arrives as production
# there. Rows in the database and not in this file are left alone unless
# --prune is given.
#
# Getting an admin's edits on a live instance back into this repository: run
# the export there, copy the file over backend/app/seed/armory.yaml here, and
# read the diff before committing. It carries the whole armory, pending and
# merged rows included, so the diff is the review.
#
#   sudo -u milsurp env MILSURP_ENV=production /opt/milsurp/.venv/bin/python
#     /opt/milsurp/backend/cli.py armory export --file /tmp/armory.yaml
"""


def _rejections(session: Session) -> dict[tuple[str, int, str], list[str]]:
    """Every suggestion turned down, as ``(table, row id, field) -> [address]``.

    Exported with the rows they were made for (2026-10-13: "yes in all cases"),
    so the corpus the repository ships carries its "no"s as well as its links,
    and a fresh install is not offered again what was decided here.
    """
    found: dict[tuple[str, int, str], list[str]] = {}
    for proposal in session.execute(
        select(ReferenceProposal)
        .where(ReferenceProposal.status == "rejected")
        .order_by(ReferenceProposal.url)
    ).scalars():
        key = (proposal.target_type, proposal.target_id, proposal.field)
        found.setdefault(key, []).append(proposal.url)
    return found


def export_armory(session: Session) -> dict[str, Any]:
    """The armory as plain data, ordered so that diffs mean something."""
    rejected = _rejections(session)
    makers = (
        session.execute(select(Manufacturer).order_by(func.lower(Manufacturer.name)))
        .scalars()
        .all()
    )
    calibers = session.execute(select(Caliber).order_by(func.lower(Caliber.name))).scalars().all()
    models = (
        session.execute(
            select(FirearmModel)
            .options(
                selectinload(FirearmModel.manufacturers),
                selectinload(FirearmModel.calibers),
                selectinload(FirearmModel.variants),
                selectinload(FirearmModel.serial_ranges).selectinload(SerialRange.manufacturer),
            )
            .order_by(func.lower(FirearmModel.name))
        )
        .scalars()
        .all()
    )
    return {
        # The makers go out too. They were missed at first, which meant a
        # curated armory could be committed with its models and calibers and
        # silently without the firms that built them -- so a model naming a
        # maker the file never mentioned arrived somewhere else as a pending
        # row conjured from a bare name, with no aliases and no order.
        "manufacturers": [
            _without_blanks(
                {
                    "name": row.name,
                    "aliases": row.spellings[1:],
                    "marks": _mark_list(row.marks),
                    # Missed when the column was added, which is the same
                    # mistake as the makers themselves being missed above and
                    # cost the same thing: an export carried a curated armory
                    # out with every firm's country stripped, so the fill that
                    # took country coverage from 69% to 91% would have done
                    # nothing at all on the far end.
                    "country": row.country,
                    "website": row.website,
                    "wikipedia": row.wikipedia_url,
                    "rejected_wikipedia": rejected.get(("manufacturer", row.id, "wikipedia")),
                    "status": row.status.value,
                    "position": row.position if row.position != 1000 else None,
                    "enabled": None if row.enabled else False,
                    "notes": row.notes,
                }
            )
            for row in makers
        ],
        "calibers": [
            _without_blanks(
                {
                    "name": row.name,
                    "aliases": row.spellings[1:],
                    "status": row.status.value,
                    "enabled": None if row.enabled else False,
                    "notes": row.notes,
                    "wikipedia": row.wikipedia_url,
                    "rejected_wikipedia": rejected.get(("caliber", row.id, "wikipedia")),
                    "bullet_diameter_in": row.bullet_diameter_in,
                    "reloading": reloading_entry(row),
                }
            )
            for row in calibers
        ],
        "models": [
            _without_blanks(
                {
                    "name": row.name,
                    "aliases": row.spellings[1:],
                    "kind": row.kind.value if row.kind else None,
                    "country": row.country,
                    "calibers": sorted(row.caliber_names),
                    "manufacturers": sorted(row.manufacturer_names),
                    "wikipedia": row.wikipedia_url,
                    "rejected_wikipedia": rejected.get(("model", row.id, "wikipedia")),
                    "modern_production": True if row.modern_production else None,
                    "maker_url": row.maker_url,
                    "frame_size": row.frame_size,
                    "capacity": row.capacity,
                    "rejected_maker_pages": rejected.get(("model", row.id, "maker_page")),
                    "variants": _variant_entries(row),
                    "serials": _serial_entries(row),
                    "status": row.status.value,
                    "position": row.position if row.position != 1000 else None,
                    "enabled": None if row.enabled else False,
                    "notes": row.notes,
                }
            )
            for row in models
        ],
    }


#: A name that is nothing but a designation -- "Model 1910", "M44", "10/22",
#: "Type 53". Optionally a prefix word, then digits and the separators a
#: designation uses, and at most a two-letter suffix ("M1935S", "Model 62A").
#:
#: 399 of 892 approved rows were named this way when the pass was written, and
#: the trouble with all of them is the same: "Model 1910" is a Mauser, an FN
#: and a Winchester, so the name says nothing about which row you are looking
#: at -- on the page or in a match.
_BARE_DESIGNATION = re.compile(
    r"^(?:(?:model|mod\.?|type|pattern|mle|wz\.?|m)\s*)?\d[\d./-]*[a-z]{0,2}$", re.I
)


#: Words that are *part* of a firm's name and never the whole of it.
#:
#: "CO" is in the maker table as an approved firm with eight listings, read out
#: of "SPENCER REPEATING RIFLE **CO** M1865" and "Spencer **Co.** Boston". It
#: is junk, and a junk firm is survivable in a column nobody reads twice --
#: baked into a model's *name* it is not, because the name is what the page
#: shows and what the matcher compiles. So this pass refuses to use one, and
#: the row keeps its bare designation until somebody fixes the firm.
_NOT_A_FIRM = frozenset(
    {
        "co",
        "co.",
        "company",
        "corp",
        "corp.",
        "inc",
        "inc.",
        "llc",
        "ltd",
        "ltd.",
        "gmbh",
        "ag",
        "sa",
        "sarl",
        "bros",
        "bros.",
        "sons",
        "& sons",
        "and sons",
    }
)


#: The nationality word for a country, for rows that name no maker.
#:
#: Every one of these round-trips: ``classify.extract_country("Swedish Model
#: 1896 Rifle")`` returns "Sweden", which is the property that makes it safe to
#: write into a name. The classifier reads titles, and after this pass a model
#: name *is* a title it will meet -- so an adjective it does not recognize, or
#: recognizes as somewhere else, would be a row teaching the classifier the
#: wrong thing about itself. test_armory_qualify.py asserts the round-trip for
#: every entry rather than trusting the spelling.
#:
#: Deliberately not exhaustive. A country with no entry keeps its bare
#: designation, which is the same refusal a row with several makers gets: the
#: pass says nothing rather than guessing.
_COUNTRY_ADJECTIVE = {
    "Argentina": "Argentine",
    "Austria": "Austrian",
    "Belgium": "Belgian",
    "Brazil": "Brazilian",
    "Canada": "Canadian",
    "China": "Chinese",
    "Czech Republic": "Czech",
    "Egypt": "Egyptian",
    "Ethiopia": "Ethiopian",
    "Finland": "Finnish",
    "France": "French",
    "Germany": "German",
    "Israel": "Israeli",
    "Italy": "Italian",
    "Japan": "Japanese",
    "Netherlands": "Dutch",
    "Persia": "Persian",
    "Poland": "Polish",
    "Portugal": "Portuguese",
    "Russia": "Russian",
    "Spain": "Spanish",
    "Sweden": "Swedish",
    "Switzerland": "Swiss",
    "Turkey": "Turkish",
    "United Kingdom": "British",
    "United States": "U.S.",
    "Yugoslavia": "Yugoslavian",
}


@dataclass(frozen=True)
class Rename:
    """One row whose name can be made to say who built it."""

    model_id: int
    was: str
    now: str


def plan_qualify(session: Session) -> list[Rename]:
    """Bare designations that can be prefixed with the firm already on the row.

    **Only where the row names exactly one maker**, which is the whole of the
    safety argument: nothing here is inferred. The firm is already recorded and
    already vouched for, and this only moves it into the name so the page and
    the matcher can both see it. Of the 399 bare names measured, 122 qualified
    -- 178 had a country but no maker, 86 had neither, and 13 had several, and
    picking one of several would be inventing an answer. Nine firms built the
    M1 Carbine; "Inland M1 Carbine" would be a lie about the other eight.

    Approved rows only. Discovery proposes bare designations on every scan, and
    renaming a row nobody has vouched for yet would churn the pending queue
    that somebody is trying to read.

    The old name is kept as an alias by :func:`apply_qualify`, so a listing
    that says only "Model 1910" still matches. A rename can therefore only
    widen what the row answers to, never narrow it.
    """
    rows = (
        session.execute(
            select(FirearmModel)
            .options(selectinload(FirearmModel.manufacturers))
            # Enabled too, not just approved. A switched-off row has been ruled
            # on, and 56 of the bare designations were already retired that way
            # -- renaming those would be busywork that also makes the armory
            # look like it has more live problems than it does.
            .where(
                FirearmModel.status == ArmoryStatus.APPROVED,
                FirearmModel.enabled.is_(True),
            )
            .order_by(FirearmModel.name)
        )
        .scalars()
        .all()
    )
    taken = {row.name.strip().lower() for row in rows}
    plan: list[Rename] = []
    for row in rows:
        name = row.name.strip()
        if not _BARE_DESIGNATION.match(name):
            continue
        prefix = _qualifier(row)
        if prefix is None:
            continue
        proposed = f"{prefix} {name}"
        # firearm_models.name is unique, and a row already carrying the better
        # name is the good case: leave the bare one to be merged by hand.
        if proposed.strip().lower() in taken:
            continue
        plan.append(Rename(model_id=row.id, was=row.name, now=proposed))
    return plan


def _qualifier(row: FirearmModel) -> str | None:
    """What to put in front of a bare designation, or None to leave it alone.

    The firm first, because "Ruger 10/22" says more than "U.S. 10/22" -- and
    the country second, because a great many rows have one and no maker: of 280
    bare designations, 122 named exactly one firm and 178 named only a country.

    Nothing is invented in either case. Both facts are already on the row and
    already vouched for; this decides which of them to show.
    """
    if len(row.manufacturers) == 1:
        maker = row.manufacturers[0]
        # A firm nobody has vouched for, or one somebody has switched off,
        # must not get its name written into a model. "CO" was found this way:
        # approved but *disabled* -- already dealt with by hand, and still
        # attached to two models, so a pass reading only `status` would have
        # baked a retired firm into "CO M1864". Disabled is a decision about a
        # row, and this is the kind of place that has to honor it.
        usable = maker.status == ArmoryStatus.APPROVED and maker.enabled is not False
        if usable and maker.name.strip().lower() not in _NOT_A_FIRM:
            return maker.name.strip()
        # Otherwise fall through: a country is a poorer answer than a firm and
        # a better one than nothing, and a row whose only firm is unusable is
        # exactly where that trade is worth making.
    elif row.manufacturers:
        # Several. Nine firms built the M1 Carbine, and naming one of them
        # would be a lie about the other eight -- but the *country* is still a
        # fact about the pattern, so the fall-through below still applies.
        pass
    return _COUNTRY_ADJECTIVE.get((row.country or "").strip()) or None


def apply_qualify(session: Session, plan: Iterable[Rename]) -> int:
    """Carry out a :func:`plan_qualify`, keeping every old name as an alias."""
    done = 0
    for rename in plan:
        row = session.get(FirearmModel, rename.model_id)
        if row is None or row.name != rename.was:
            continue
        aliases = [line.strip() for line in (row.aliases or "").splitlines() if line.strip()]
        if rename.was not in aliases:
            aliases.insert(0, rename.was)
        row.name = rename.now
        row.aliases = "\n".join(aliases)
        done += 1
    if done:
        session.commit()
        invalidate()
    return done


@dataclass(frozen=True)
class Tidy:
    """One row that can say more, or should stop being asked."""

    model_id: int
    name: str
    #: "fill" or "retire".
    action: str
    detail: str


def plan_tidy(session: Session) -> list[Tidy]:
    """Rows to fill in from their own listings, and rows to switch off.

    Two passes over the same problem: an approved row that says nothing. 86 of
    them were bare designations with no kind, no country, no maker and no
    cartridge -- the residue of approving a discovery queue wholesale.

    **Filling** takes only the country, and only where the row's own listings
    agree on it -- the same shape as `crosscatalog.fill_gaps`, a fact carried
    from listings that state it to ones that do not. The maker is left out
    because 64 listings would have taught "CARL GUSTAF 1896" that its maker is
    Mauser, which designed the pattern and did not build the rifle, and no rule
    here separates the two. The kind is left out because the shipped file uses
    it as the marker of human judgment; see _agreed_facts.

    On the catalog this was written against it fills **nothing**, and the
    reason is the finding rather than a defect: the rows still silent are
    silent because their designation genuinely means different guns in
    different places. "M1896" holds fourteen listings across Sweden, Germany,
    Switzerland and Finland. That is the bare-designation problem itself, and
    agreeing to pick one would be inventing an answer.

    **Retiring** switches off a row that says nothing, holds no listing, and
    was proposed by a scan rather than shipped in the armory file. Disabled
    rather than deleted, because `propose_model` looks a name up regardless of
    status: a surviving row is a tombstone that stops the name coming back,
    and a deleted one returns the next time a scan meets it. The page says the
    same thing on its trashcan -- see comesBack() in Armory.jsx.

    Nothing from the shipped file is touched, and nothing with a listing on it:
    a row holding even one is answering for something.
    """
    rows = (
        session.execute(
            select(FirearmModel)
            .options(selectinload(FirearmModel.manufacturers), selectinload(FirearmModel.calibers))
            .where(FirearmModel.status == ArmoryStatus.APPROVED, FirearmModel.enabled.is_(True))
            .order_by(FirearmModel.name)
        )
        .scalars()
        .all()
    )
    by_id = {row.id: row for row in rows}
    linked: dict[int, list[Item]] = {row.id: [] for row in rows}
    for item in session.execute(select(Item).where(Item.firearm_model_id.in_(by_id))).scalars():
        if item.firearm_model_id is not None:
            linked[item.firearm_model_id].append(item)

    plan: list[Tidy] = []
    for row in rows:
        items = linked[row.id]
        if items:
            fills = _agreed_facts(row, items)
            if fills:
                said = ", ".join(f"{name}={value}" for name, value in sorted(fills.items()))
                plan.append(Tidy(row.id, row.name, "fill", said))
        elif _facts_known(row) == 0 and (row.first_seen_in or "").strip():
            plan.append(Tidy(row.id, row.name, "retire", "says nothing and matches nothing"))
    return plan


#: How many listings have to say a thing before it counts as agreement.
#:
#: Two, because one is not a consensus and the failures were all singletons.
#: "SOHN 38H" -- itself a truncation of "J.P. Sauer & Sohn 38H" -- would have
#: learned it was Swiss from one listing whose country was mis-derived through
#: "Sauer"; the firm is German. "X400" is a Surefire weaponlight, and its one
#: listing is a rifle sold *with* one, which would have taught the row it was a
#: Swiss rifle. With a single listing "they all agree" is true by construction
#: and says nothing at all.
MIN_AGREEING = 2


def _agreed_facts(row: FirearmModel, items: list[Item]) -> dict[str, object]:
    """The blanks on *row* that enough of its listings answer the same way.

    **The country and nothing else.** The kind looks equally fillable and is
    not: `TestTheShippedFileNamesItsCountries` takes a kind as the marker of a
    row somebody has actually judged -- "it cannot be guessed from a title" --
    and uses that to require a country beside it. A machine writing kinds
    falsifies the premise and trips the invariant, which is what happened the
    first time this ran: six rows gained a kind, none could gain a country, and
    the shipped file then carried six judged-looking rows that name nowhere.

    The maker is left out for its own reason -- see plan_tidy.
    """
    fills: dict[str, object] = {}
    if not row.country:
        countries = [item.country for item in items if item.country]
        if len(set(countries)) == 1 and len(countries) >= MIN_AGREEING:
            fills["country"] = countries[0]
    return fills


def apply_tidy(session: Session, plan: Iterable[Tidy]) -> tuple[int, int]:
    """Carry out a :func:`plan_tidy`. Returns (filled, retired)."""
    filled = retired = 0
    for entry in plan:
        row = session.get(FirearmModel, entry.model_id)
        if row is None or row.name != entry.name:
            continue
        if entry.action == "retire":
            row.enabled = False
            retired += 1
            continue
        items = list(session.execute(select(Item).where(Item.firearm_model_id == row.id)).scalars())
        for name, value in _agreed_facts(row, items).items():
            setattr(row, name, value)
            filled += 1
    if filled or retired:
        session.commit()
        invalidate()
    return filled, retired


def export_text(session: Session) -> tuple[str, int]:
    """The catalog as the file's own text, and how many rows are in it.

    Split out from :func:`write_export` so the same bytes can be handed to a
    browser or attached to a message without going through the filesystem.
    An admin on the web pages has no shell, and telling them to get one is not
    an answer to "how do I keep what I just curated".
    """
    data = export_armory(session)
    body = yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100)
    return _EXPORT_HEADER + "\n" + body, len(data["calibers"]) + len(data["models"])


def write_export(session: Session, path: Path) -> int:
    """Write the catalog to *path*. Returns how many rows were written."""
    text, rows = export_text(session)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return rows


def _without_blanks(row: dict[str, Any]) -> dict[str, Any]:
    """Drop the keys with nothing in them, so the file stays readable."""
    return {key: value for key, value in row.items() if value not in (None, "", [], {})}


@dataclass
class Change:
    """One difference between the file and the database."""

    name: str
    action: str  # "add" | "update" | "delete"
    #: Which fields differ, for an update. The whole point of showing a plan.
    fields: list[str] = field(default_factory=list)


@dataclass
class SyncPlan:
    manufacturers: list[Change] = field(default_factory=list)
    calibers: list[Change] = field(default_factory=list)
    models: list[Change] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.manufacturers or self.calibers or self.models)

    def counted(self) -> dict[str, int]:
        every = [*self.manufacturers, *self.calibers, *self.models]
        return {
            action: sum(1 for change in every if change.action == action)
            for action in ("add", "update", "delete")
        }


def _pair(rows: Iterable[Any], entries: list[dict[str, Any]]) -> list[Any | None]:
    """The database row each file entry stands for, or None for a new one.

    By exact name first and only then ignoring case. Case-insensitively alone,
    two rows whose names differ only in case -- production's approved "Sig
    Sauer 1911" and a disabled "SIG SAUER 1911" proposal, both in the file --
    collapsed into one: the sync then wrote the approved model's aliases onto
    the proposal, approved and enabled it, and reported the real model as
    missing from the file, for ``--prune`` to delete. Ignoring case is still
    how a case-only rename is recognized, so it stays, as the fallback, and
    only for a row the file does not name exactly.
    """
    rows = list(rows)
    named = {str(entry["name"]).strip() for entry in entries}
    exact = {row.name.strip(): row for row in rows}
    folded: dict[str, Any] = {}
    for row in rows:
        if row.name.strip() not in named:
            folded.setdefault(row.name.strip().lower(), row)
    paired: list[Any | None] = []
    for entry in entries:
        name = str(entry["name"]).strip()
        paired.append(exact.get(name) or folded.get(name.lower()))
    return paired


def plan_sync(session: Session, path: Path) -> SyncPlan:
    """What :func:`apply_sync` would do, without doing any of it."""
    data = _read_yaml(path.read_text(encoding="utf-8")) or {}
    plan = SyncPlan()

    def compare(rows, entries, differences, changes):
        rows = list(rows)
        paired = _pair(rows, entries)
        for entry, row in zip(entries, paired, strict=True):
            if row is None:
                changes.append(Change(str(entry["name"]), "add"))
            elif differing := differences(row, entry):
                changes.append(Change(row.name, "update", differing))
        matched = {id(row) for row in paired if row is not None}
        changes.extend(Change(row.name, "delete") for row in rows if id(row) not in matched)

    compare(
        session.execute(select(Manufacturer)).scalars(),
        data.get("manufacturers") or [],
        _maker_differences,
        plan.manufacturers,
    )
    compare(
        session.execute(select(Caliber)).scalars(),
        data.get("calibers") or [],
        _caliber_differences,
        plan.calibers,
    )
    compare(
        session.execute(
            select(FirearmModel).options(
                selectinload(FirearmModel.manufacturers), selectinload(FirearmModel.calibers)
            )
        ).scalars(),
        data.get("models") or [],
        _model_differences,
        plan.models,
    )

    plan.manufacturers.sort(key=lambda c: (c.action, c.name.lower()))
    plan.calibers.sort(key=lambda c: (c.action, c.name.lower()))
    plan.models.sort(key=lambda c: (c.action, c.name.lower()))
    return plan


def _maker_differences(row: Manufacturer, entry: dict[str, Any]) -> list[str]:
    return _differences(
        {
            "aliases": row.spellings[1:],
            "marks": _mark_list(row.marks),
            # Missed when the column was added, as it once was by the exporter:
            # a sync created 28 makers on production without the countries
            # the file gave them, and reported nothing to fix afterwards.
            "country": row.country,
            "website": row.website,
            "wikipedia": row.wikipedia_url,
            "status": row.status.value,
            "position": row.position,
            "enabled": row.enabled,
            "notes": row.notes,
        },
        {
            "aliases": [str(a) for a in entry.get("aliases") or []],
            "marks": [str(m) for m in entry.get("marks") or []],
            "country": entry.get("country"),
            "website": entry.get("website"),
            "wikipedia": entry.get("wikipedia"),
            "status": str(entry.get("status") or ArmoryStatus.PENDING.value),
            "position": int(entry.get("position") or 1000),
            "enabled": bool(entry.get("enabled", True)),
            "notes": entry.get("notes"),
        },
    )


def _mark_list(marks: str | None) -> list[str]:
    """A maker's marks, one per line in the column, as a list."""
    return [line.strip() for line in (marks or "").splitlines() if line.strip()]


#: A caliber's reloading facts typed by hand, as the shipped file spells them.
#: The primer travels only when it was set by hand: one read from Wikipedia is
#: read again wherever the file is loaded. Prices never travel.
_RELOADING_KEYS = (
    ("primer", "primer_size"),
    ("primer_magnum", "primer_magnum"),
    ("powder", "powder_name"),
    ("charge_gr", "powder_charge_gr"),
    ("bullet_gr", "powder_bullet_gr"),
)


class _Entry:
    """A file's ``reloading`` mapping, read as a caliber row is."""

    def __init__(self, entry: Any) -> None:
        entry = entry if isinstance(entry, dict) else {}
        self.primer_size: str | None = entry.get("primer")
        self.primer_magnum: bool | None = entry.get("primer_magnum")
        self.primer_source = "hand" if self.primer_size else None
        self.powder_name: str | None = entry.get("powder")
        self.powder_charge_gr: float | None = entry.get("charge_gr")
        self.powder_bullet_gr: float | None = entry.get("bullet_gr")


def reloading_entry(row: Any) -> dict[str, Any]:
    """The caliber's hand-entered reloading facts, for the shipped file."""
    hand = getattr(row, "primer_source", None) == "hand"
    found = {
        key: getattr(row, column, None)
        for key, column in _RELOADING_KEYS
        if hand or not column.startswith("primer")
    }
    if found.get("primer_magnum") is False:
        found["primer_magnum"] = None
    return _without_blanks(found)


def write_reloading(row: Caliber, entry: Any) -> None:
    """Put a file's hand-entered reloading facts on a caliber. A primer read
    from Wikipedia is left alone when the file names none."""
    given = _Entry(entry)
    if given.primer_size or row.primer_source == "hand":
        row.primer_size = given.primer_size
        row.primer_magnum = bool(given.primer_magnum) if given.primer_size else None
        row.primer_source = given.primer_source
    row.powder_name = given.powder_name
    row.powder_charge_gr = given.powder_charge_gr
    row.powder_bullet_gr = given.powder_bullet_gr


def _caliber_differences(row: Caliber, entry: dict[str, Any]) -> list[str]:
    return _differences(
        {
            "aliases": row.spellings[1:],
            "status": row.status.value,
            "notes": row.notes,
            "wikipedia": row.wikipedia_url,
            "bullet_diameter_in": row.bullet_diameter_in,
            "reloading": reloading_entry(row),
        },
        {
            "aliases": [str(a) for a in entry.get("aliases") or []],
            "status": str(entry.get("status") or ArmoryStatus.PENDING.value),
            "notes": entry.get("notes"),
            "wikipedia": entry.get("wikipedia"),
            "bullet_diameter_in": entry.get("bullet_diameter_in"),
            "reloading": reloading_entry(_Entry(entry.get("reloading"))),
        },
    )


def _model_differences(row: FirearmModel, entry: dict[str, Any]) -> list[str]:
    return _differences(
        {
            "aliases": row.spellings[1:],
            "kind": row.kind.value if row.kind else None,
            "country": row.country,
            "calibers": sorted(row.caliber_names),
            "manufacturers": sorted(row.manufacturer_names),
            "wikipedia": row.wikipedia_url,
            "modern_production": row.modern_production,
            "maker_url": row.maker_url,
            "frame_size": row.frame_size,
            "capacity": row.capacity,
            "variants": _variant_entries(row),
            "serials": _serial_entries(row),
            "status": row.status.value,
            "position": row.position,
            "enabled": row.enabled,
            "notes": row.notes,
        },
        {
            "aliases": [str(a) for a in entry.get("aliases") or []],
            "kind": entry.get("kind"),
            "country": entry.get("country"),
            "calibers": sorted(_caliber_list(entry)),
            "manufacturers": sorted(str(m) for m in entry.get("manufacturers") or []),
            "wikipedia": entry.get("wikipedia"),
            "modern_production": bool(entry.get("modern_production")),
            "maker_url": entry.get("maker_url"),
            "frame_size": entry.get("frame_size"),
            "capacity": entry.get("capacity"),
            "variants": [_without_blanks(dict(v)) for v in entry.get("variants") or []],
            "serials": _serial_file_entries(entry.get("serials") or []),
            "status": str(entry.get("status") or ArmoryStatus.PENDING.value),
            "position": int(entry.get("position") or 1000),
            "enabled": bool(entry.get("enabled", True)),
            "notes": entry.get("notes"),
        },
    )


def _caliber_list(entry: dict[str, Any]) -> list[str]:
    """The cartridges an entry names, however it names them.

    ``calibers:`` is the form this writes; ``caliber:`` is accepted because a
    model with one is the common case and a human editing the file by hand
    will write the singular without thinking about it.
    """
    values = entry.get("calibers")
    if values is None:
        single = entry.get("caliber")
        values = [single] if single else []
    return [str(value) for value in values]


def _differences(have: dict[str, Any], want: dict[str, Any]) -> list[str]:
    """Which fields differ, treating "empty" as one value however it is spelled.

    An empty textarea stores "", the export drops blanks, and reading the file
    back gives None -- so "" != None made a fresh export report two rows to
    update, forever, and the update never converged. Nothing distinguishes an
    empty note from an absent one, so nothing here should either.
    """
    return sorted(
        key for key, value in want.items() if _blankless(have.get(key)) != _blankless(value)
    )


def _blankless(value: Any) -> Any:
    return None if value in ("", [], {}) else value


def apply_sync(
    session: Session,
    path: Path,
    prune: bool = False,
    events: list[LoadEvent] | None = None,
) -> dict[str, int]:
    """Reconcile the database with the file. Returns what it did.

    ``events``, when given, collects one :class:`LoadEvent` per row added,
    changed or deleted, for :func:`record_load` -- and through it the audit
    log and the per-row Undo.

    Deletions happen only when *prune* is set, and only for rows the file does
    not mention. An armory is curated in two places -- the file, and whatever
    instance is running -- and quietly deleting an admin's row because it has
    not been exported yet is the one mistake this must not make.
    """
    data = _read_yaml(path.read_text(encoding="utf-8")) or {}
    done = {"added": 0, "updated": 0, "deleted": 0}
    sink: list[LoadEvent] = events if events is not None else []
    _sync_makers(session, data.get("manufacturers") or [], done, prune, sink)
    calibers = _sync_calibers(session, data.get("calibers") or [], done, prune, sink)
    _sync_models(session, data.get("models") or [], calibers, done, prune, sink)
    restore_rejections(session, data)
    if any(done.values()):
        session.flush()
        # A listing linked to a variant the file no longer has. The link is
        # the application's to keep (Item.variant_id), and the next scan
        # re-matches it.
        session.execute(
            update(Item)
            .where(
                Item.variant_id.is_not(None),
                Item.variant_id.not_in(select(ModelVariant.id)),
            )
            .values(variant_id=None)
        )
        invalidate()
    return done


def _sync_makers(
    session: Session,
    entries: list[dict[str, Any]],
    done: dict[str, int],
    prune: bool,
    events: list[LoadEvent],
) -> None:
    rows = list(session.execute(select(Manufacturer)).scalars())
    paired = _pair(rows, entries)
    listed = {id(row) for row in paired if row is not None}
    # A name the file lists twice is one new row, not two.
    created: dict[str, Manufacturer] = {}
    for entry, existing in zip(entries, paired, strict=True):
        name = str(entry["name"]).strip()
        row = existing or created.get(name)
        if row is None:
            row = created[name] = Manufacturer(name=name)
            session.add(row)
            done["added"] += 1
            events.append(LoadEvent("added", "manufacturer", row, name))
        elif differing := _maker_differences(row, entry):
            done["updated"] += 1
            events.append(
                LoadEvent("updated", "manufacturer", row, row.name, _snapshot(row), differing)
            )
        else:
            continue
        row.aliases = _lines(entry.get("aliases"))
        row.marks = _lines(entry.get("marks"))
        row.country = entry.get("country")
        row.website = entry.get("website")
        row.wikipedia_url = entry.get("wikipedia")
        row.status = ArmoryStatus(str(entry.get("status") or ArmoryStatus.PENDING.value))
        row.position = int(entry.get("position") or 1000)
        row.enabled = bool(entry.get("enabled", True))
        row.notes = entry.get("notes")

    if prune:
        for row in rows:
            if id(row) not in listed:
                events.append(_deleted("manufacturer", row))
                session.delete(row)
                done["deleted"] += 1


def _deleted(target_type: str, row: Any) -> LoadEvent:
    return LoadEvent("deleted", target_type, row, row.name, _snapshot(row), target_id=row.id)


def _sync_calibers(
    session: Session,
    entries: list[dict[str, Any]],
    done: dict[str, int],
    prune: bool,
    events: list[LoadEvent],
) -> dict[str, Caliber]:
    rows = list(session.execute(select(Caliber)).scalars())
    paired = _pair(rows, entries)
    listed = {id(row) for row in paired if row is not None}
    kept = list(rows)
    # A name the file lists twice is one new row, not two.
    created: dict[str, Caliber] = {}
    for entry, existing in zip(entries, paired, strict=True):
        name = str(entry["name"]).strip()
        row = existing or created.get(name)
        if row is None:
            row = created[name] = Caliber(name=name)
            session.add(row)
            kept.append(row)
            done["added"] += 1
            events.append(LoadEvent("added", "caliber", row, name))
        elif differing := _caliber_differences(row, entry):
            done["updated"] += 1
            events.append(LoadEvent("updated", "caliber", row, row.name, _snapshot(row), differing))
        else:
            continue
        row.aliases = _lines(entry.get("aliases"))
        row.status = ArmoryStatus(str(entry.get("status") or ArmoryStatus.PENDING.value))
        row.notes = entry.get("notes")
        if row.wikipedia_url != entry.get("wikipedia"):
            # A different article has different facts: read it again.
            row.wikipedia_read_at = None
        row.wikipedia_url = entry.get("wikipedia")
        row.bullet_diameter_in = entry.get("bullet_diameter_in")
        write_reloading(row, entry.get("reloading"))

    if prune:
        for row in rows:
            if id(row) not in listed:
                events.append(_deleted("caliber", row))
                session.delete(row)
                kept.remove(row)
                done["deleted"] += 1
    return {row.name.strip().lower(): row for row in kept}


def _sync_models(
    session: Session,
    entries: list[dict[str, Any]],
    calibers: dict[str, Caliber],
    done: dict[str, int],
    prune: bool,
    events: list[LoadEvent],
) -> None:
    # The makers this same sync just added have to be in the query below, and
    # the session does not autoflush: without this a model naming a new maker
    # was written without it, and every later sync reported the same
    # difference again without ever settling it.
    session.flush()
    makers = {
        row.name.strip().lower(): row for row in session.execute(select(Manufacturer)).scalars()
    }
    rows = list(
        session.execute(
            select(FirearmModel).options(
                selectinload(FirearmModel.manufacturers), selectinload(FirearmModel.calibers)
            )
        ).scalars()
    )
    paired = _pair(rows, entries)
    listed = {id(row) for row in paired if row is not None}
    # A name the file lists twice is one new row, not two.
    created: dict[str, FirearmModel] = {}
    for entry, existing in zip(entries, paired, strict=True):
        name = str(entry["name"]).strip()
        row = existing or created.get(name)
        if row is None:
            row = created[name] = FirearmModel(name=name)
            session.add(row)
            done["added"] += 1
            events.append(LoadEvent("added", "model", row, name))
        elif differing := _model_differences(row, entry):
            done["updated"] += 1
            events.append(LoadEvent("updated", "model", row, row.name, _snapshot(row), differing))
        else:
            continue
        _write_model(row, entry, calibers, makers)

    if prune:
        for row in rows:
            if id(row) not in listed:
                events.append(_deleted("model", row))
                session.delete(row)
                done["deleted"] += 1


def _variant_entries(row: FirearmModel) -> list[dict[str, Any]]:
    """A model's variants as the file carries them, in a stable order."""
    return [
        _without_blanks(
            {
                "label": variant.label,
                "caliber": variant.caliber.name if variant.caliber else None,
                "barrel": variant.barrel_inches,
                "finish": variant.finish,
                "frame": variant.frame_size,
                "upc": variant.upc,
                "part": variant.maker_part,
                "msrp": variant.msrp,
                "maker_url": variant.maker_url,
                "source": None if variant.source == "hand" else variant.source,
                "status": variant.status.value,
                "enabled": None if variant.enabled else False,
            }
        )
        for variant in sorted(row.variants, key=lambda v: v.label.lower())
    ]


def _write_variants(
    row: FirearmModel, entries: list[dict[str, Any]], calibers: dict[str, Caliber]
) -> None:
    """Make a model's variants what the file says, matched by label.

    In place rather than replaced, so a variant the file still lists keeps its
    id -- and the listings linked to it keep the link.
    """
    by_label = {variant.label.lower(): variant for variant in row.variants}
    wanted = []
    for entry in entries:
        label = str(entry.get("label") or "").strip()
        if not label:
            continue
        variant = by_label.get(label.lower()) or ModelVariant(label=label)
        caliber = str(entry.get("caliber") or "").strip().lower()
        variant.label = label
        variant.caliber = calibers.get(caliber) if caliber else None
        variant.barrel_inches = entry.get("barrel")
        variant.finish = entry.get("finish")
        variant.frame_size = entry.get("frame")
        variant.upc = str(entry["upc"]) if entry.get("upc") else None
        variant.maker_part = entry.get("part")
        variant.msrp = entry.get("msrp")
        variant.maker_url = entry.get("maker_url")
        variant.source = str(entry.get("source") or "hand")
        variant.status = ArmoryStatus(str(entry.get("status") or ArmoryStatus.PENDING.value))
        variant.enabled = bool(entry.get("enabled", True))
        wanted.append(variant)
    row.variants = wanted


def _serial_entries(row: FirearmModel) -> list[dict[str, Any]]:
    """A model's serial ranges as the file carries them (models.SerialRange):
    by maker, prefix, suffix and number. ``to`` is left out where it is ``from``."""
    ranges = sorted(
        row.serial_ranges,
        key=lambda r: (
            (r.manufacturer.name.lower() if r.manufacturer else ""),
            r.prefix,
            r.suffix,
            r.serial_low,
        ),
    )
    return [
        _without_blanks(
            {
                "maker": r.manufacturer.name if r.manufacturer else None,
                "prefix": r.prefix or None,
                "suffix": r.suffix or None,
                "low": r.serial_low,
                "high": r.serial_high,
                "from": r.year_from,
                "to": r.year_to if r.year_to != r.year_from else None,
                "source": r.source,
                "note": r.note,
            }
        )
        for r in ranges
    ]


def _serial_file_entries(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The file's serial ranges as :func:`_serial_entries` writes them, so the
    two compare equal when nothing has changed."""
    tidy = []
    for entry in entries:
        year_from = int(entry["from"])
        year_to = int(entry.get("to") or year_from)
        tidy.append(
            _without_blanks(
                {
                    "maker": str(entry["maker"]).strip() if entry.get("maker") else None,
                    "prefix": str(entry.get("prefix") or "").strip().upper() or None,
                    "suffix": str(entry.get("suffix") or "").strip().upper() or None,
                    "low": int(entry["low"]),
                    "high": int(entry["high"]),
                    "from": year_from,
                    "to": year_to if year_to != year_from else None,
                    "source": str(entry["source"]).strip(),
                    "note": entry.get("note"),
                }
            )
        )
    return sorted(
        tidy,
        key=lambda e: (
            str(e.get("maker") or "").lower(),
            e.get("prefix") or "",
            e.get("suffix") or "",
            e["low"],
        ),
    )


def _write_serials(
    row: FirearmModel, entries: list[dict[str, Any]], makers: dict[str, Manufacturer]
) -> None:
    """Make a model's serial ranges what the file says.

    Replaced rather than matched: nothing links to a range, so keeping ids
    buys nothing. A range naming a maker the armory does not have is skipped
    rather than invented, as a model's makers are in :func:`_write_model`.
    """
    wanted = []
    for entry in _serial_file_entries(entries):
        maker = None
        if entry.get("maker"):
            maker = makers.get(entry["maker"].lower())
            if maker is None:
                log.warning(
                    "Serial range of %s skipped: no manufacturer %r.", row.name, entry["maker"]
                )
                continue
        wanted.append(
            SerialRange(
                manufacturer=maker,
                prefix=entry.get("prefix") or "",
                suffix=entry.get("suffix") or "",
                serial_low=entry["low"],
                serial_high=entry["high"],
                year_from=entry["from"],
                year_to=entry.get("to") or entry["from"],
                source=entry["source"],
                note=entry.get("note"),
            )
        )
    row.serial_ranges = wanted


def _write_model(
    row: FirearmModel,
    entry: dict[str, Any],
    calibers: dict[str, Caliber],
    makers: dict[str, Manufacturer],
) -> None:
    kind = entry.get("kind")
    row.aliases = _lines(entry.get("aliases"))
    row.kind = FirearmKind(str(kind)) if kind else None
    row.country = entry.get("country")
    row.calibers = [
        calibers[name.strip().lower()]
        for name in _caliber_list(entry)
        if name.strip().lower() in calibers
    ]
    row.wikipedia_url = entry.get("wikipedia")
    row.modern_production = bool(entry.get("modern_production"))
    row.maker_url = entry.get("maker_url")
    row.frame_size = entry.get("frame_size")
    row.capacity = entry.get("capacity")
    _write_variants(row, entry.get("variants") or [], calibers)
    _write_serials(row, entry.get("serials") or [], makers)
    row.status = ArmoryStatus(str(entry.get("status") or ArmoryStatus.PENDING.value))
    row.position = int(entry.get("position") or 1000)
    row.enabled = bool(entry.get("enabled", True))
    row.notes = entry.get("notes")
    # A maker named in the file but absent from the manufacturers table is
    # skipped rather than invented, for the same reason as in seed(): a
    # manufacturer row carries matching rules of its own.
    row.manufacturers = [
        makers[str(m).strip().lower()]
        for m in entry.get("manufacturers") or []
        if str(m).strip().lower() in makers
    ]


# ---------------------------------------------------------------------------
# Merging
# ---------------------------------------------------------------------------
class MergeError(ValueError):
    """A merge that would lose information or make no sense."""


def _restamp(session: Session, statement) -> int:
    """Run an UPDATE and report how many listings it touched."""
    return int(session.execute(statement).rowcount or 0)  # type: ignore[attr-defined]


def reprocess(session: Session, spellings: Iterable[str]) -> int:
    """Re-match every listing whose text mentions one of ``spellings``.

    **The armory's edits used to write nothing.** Promoting a model set a
    status and stopped: the listings it now explains kept saying they matched
    nothing until the next scan or a hand-run ``reclassify``, so an admin who
    approved a row and looked at a listing saw no effect and had no way to tell
    a working change from a no-op. Approving a model is the most consequential
    edit here -- it is what creates the ``firearm_model_id`` links that drive
    the model filter, the armory panel and the price spectrum -- and it was the
    one that wrote nothing at all.

    Scoped rather than exhaustive, exactly as the maker version is: an edit can
    only change the answer for a listing whose text contains one of the strings
    involved, so those are the only rows fetched. Both directions are handled,
    because disabling a row has to *remove* the links it used to make.

    Only the model link and the caliber are touched. A listing's country, maker
    and kind are settled by rules that live elsewhere, and re-deriving them
    from here would quietly duplicate ``_apply_catalog`` in a second place --
    which is the mistake this codebase has already made twice. ``reclassify``
    remains the way to rebuild everything.
    """
    candidates = manufacturers.items_mentioning(session, spellings)
    if not candidates:
        return 0
    changed = 0
    for item in candidates:
        stated = canonical_caliber(session, item.caliber) or item.caliber
        # The scan's rule, not a second one: a firearm takes the model and its
        # caliber, a parts kit the model alone, and anything else -- a bayonet
        # naming the rifle it fits -- neither. See fill_in and _apply_catalog.
        is_firearm = item.is_rifle or item.is_pistol
        if is_firearm or item.is_parts_kit:
            found = match(session, item.title, stated_kind=item.stated_kind)
            model_id = found.model_id
            caliber = stated or (found.caliber if is_firearm else None)
        else:
            model_id, caliber = None, stated
        model_changed = item.firearm_model_id != model_id or item.caliber != caliber
        item.firearm_model_id = model_id
        item.caliber = caliber
        # The arsenal follows the model: a listing that has just matched one,
        # or whose model just gained arsenals, may name its factory.
        if arsenals.apply(session, item, item.description) or model_changed:
            changed += 1
    return changed


def merge_manufacturers(session: Session, source_id: int, target_id: int) -> int:
    """Fold one maker into another: "Mosin" into "Mosin-Nagant".

    The source's spellings move to the target, so every listing the source used
    to catch is still caught -- by the right name. Its models move too, and any
    listing already stamped with the old name is restamped.

    The row itself stays, marked merged and pointing at the target. Deleting it
    would be tidier and worse: an admin who merges the wrong pair has no way
    back, and a row that says what became of it is the difference between an
    undo and an archaeology exercise.
    """
    source, target = _merge_pair(session, Manufacturer, source_id, target_id)
    _record_undo(source, target, firearm_model_ids=[m.id for m in source.firearm_models])

    target.aliases = _merged_aliases(target, source)
    for model in list(source.firearm_models):
        if model not in target.firearm_models:
            target.firearm_models.append(model)
    session.execute(
        delete(firearm_model_manufacturers).where(
            firearm_model_manufacturers.c.manufacturer_id == source.id
        )
    )
    restamped = _restamp(
        session,
        update(Item).where(Item.manufacturer == source.name).values(manufacturer=target.name),
    )

    source.status = ArmoryStatus.MERGED
    source.merged_into_id = target.id
    source.enabled = False
    invalidate()
    return restamped


def merge_calibers(session: Session, source_id: int, target_id: int) -> int:
    """Fold one cartridge into another: "7.65mm Browning" into ".32 ACP"."""
    source, target = _merge_pair(session, Caliber, source_id, target_id)
    _record_undo(source, target)

    target.aliases = _merged_aliases(target, source)
    # Every model that named the old cartridge names the new one instead,
    # without ending up naming both.
    for gun in session.execute(
        select(FirearmModel).options(selectinload(FirearmModel.calibers))
    ).scalars():
        if source in gun.calibers:
            gun.calibers.remove(source)
            if target not in gun.calibers:
                gun.calibers.append(target)
    restamped = _restamp(
        session, update(Item).where(Item.caliber == source.name).values(caliber=target.name)
    )

    source.status = ArmoryStatus.MERGED
    source.merged_into_id = target.id
    invalidate()
    return restamped


def merge_models(session: Session, source_id: int, target_id: int) -> int:
    """Fold one model into another: "M1 Garand Rifle" into "M1 Garand"."""
    source, target = _merge_pair(session, FirearmModel, source_id, target_id)
    _record_undo(
        source,
        target,
        manufacturer_ids=[m.id for m in source.manufacturers],
        caliber_ids=[c.id for c in source.calibers],
    )

    target.aliases = _merged_aliases(target, source)
    for maker in list(source.manufacturers):
        if maker not in target.manufacturers:
            target.manufacturers.append(maker)
    # A blank on the target is worth filling from the source; a value on it is
    # not worth overwriting, because the target is the row being kept.
    if target.kind is None:
        target.kind = source.kind
    # Added when the country column was, and missed here at the time: a merge
    # that dropped it on the floor lost the one fact the source row may have
    # been the only one to carry.
    if target.country is None:
        target.country = source.country
    for cartridge in list(source.calibers):
        if cartridge not in target.calibers:
            target.calibers.append(cartridge)

    source.manufacturers.clear()
    source.calibers.clear()
    source.status = ArmoryStatus.MERGED
    source.merged_into_id = target.id
    source.enabled = False
    invalidate()
    return 0


class UnmergeError(ValueError):
    """A row that cannot be un-merged, with the reason a person can act on."""


def _record_undo(source, target, **extra: Any) -> None:
    """Write down what this merge is about to take.

    Called before the mutation, because afterwards the answers are gone: the
    source's links have been moved onto the target and cleared, and the
    target's aliases already contain the source's spellings.
    """
    undo: dict[str, Any] = {
        "status": source.status.value,
        "enabled": bool(source.enabled),
        "target_id": target.id,
        "target_aliases": target.aliases,
        **extra,
    }
    source.merge_undo = json.dumps(undo)


def _undo_of(row) -> dict[str, Any] | None:
    raw = getattr(row, "merge_undo", None)
    if not raw:
        return None
    try:
        found = json.loads(raw)
    except ValueError:  # pragma: no cover - only a hand-edited row gets here
        return None
    return found if isinstance(found, dict) else None


def _without_spellings(aliases: str | None, unwanted: Iterable[str]) -> str | None:
    """The target's aliases with the source's spellings taken back out.

    The fallback for a row merged before ``merge_undo`` existed. It is the half
    of an un-merge that matters most: while the target still answers to the
    source's name, bringing the source back changes nothing -- both rows match
    the same text and the target keeps winning.
    """
    drop = {text.strip().lower() for text in unwanted if text and text.strip()}
    keep = [
        line
        for line in (aliases or "").splitlines()
        if line.strip() and line.strip().lower() not in drop
    ]
    return "\n".join(keep) or None


def unmerge(session: Session, table: str, row_id: int) -> tuple[str, int]:
    """Bring a merged-away row back. Returns ``(what was restored, listings)``.

    Exact where the merge recorded what it took, best-effort where it did not.
    The best-effort path restores the row's status and switch, clears the
    pointer, and takes the row's own spellings back out of the target's
    aliases; it cannot restore the model and caliber links the merge moved,
    because nothing left behind says which of the target's links came from
    here. Those are re-tickable on the row's own form, which is the same
    mechanism as linking any model to a maker.
    """
    model = CURATED.get(table)
    if model is None:
        raise UnmergeError(f"there is no armory table called {table!r}")
    row = session.get(model, row_id)
    if row is None:
        raise UnmergeError("no such row")
    if row.status is not ArmoryStatus.MERGED:
        raise UnmergeError(f"{row.name} has not been merged into anything")

    undo = _undo_of(row)
    target = session.get(model, (undo or {}).get("target_id") or row.merged_into_id)

    # The target gives back the spellings it took. Exactly, where the merge
    # wrote down what the target's aliases were before it; otherwise by
    # removing this row's own spellings, which is what the merge added.
    if target is not None:
        if undo is not None and "target_aliases" in undo:
            target.aliases = undo["target_aliases"]
        else:
            target.aliases = _without_spellings(target.aliases, row.spellings)

    restored: list[str] = []
    if undo is not None:
        row.status = ArmoryStatus(undo.get("status", ArmoryStatus.PENDING.value))
        row.enabled = bool(undo.get("enabled", True))
        restored.extend(_restore_links(session, row, undo))
    else:
        # Pending, not approved: the row is coming back from a decision that
        # turned out to be wrong, and the safe landing place is the queue where
        # somebody looks at it again. An approved row starts matching listings
        # the moment it is saved.
        row.status = ArmoryStatus.PENDING
        row.enabled = True

    row.merged_into_id = None
    row.merge_undo = None
    session.flush()

    invalidate()
    spellings = [*row.spellings, *(target.spellings if target is not None else [])]
    changed = reprocess(session, spellings)
    note = "exactly" if undo is not None else "as far as the record allows"
    if restored:
        note = f"{note} ({', '.join(restored)})"
    return note, changed


def _restore_links(session: Session, row, undo: dict[str, Any]) -> list[str]:
    """Put back the many-to-many links the merge moved onto the target."""
    restored: list[str] = []
    for key, model, attribute, noun in (
        ("manufacturer_ids", Manufacturer, "manufacturers", "maker"),
        ("caliber_ids", Caliber, "calibers", "caliber"),
        ("firearm_model_ids", FirearmModel, "firearm_models", "model"),
    ):
        wanted = undo.get(key)
        if wanted is None or not hasattr(row, attribute):
            continue
        found = [session.get(model, identifier) for identifier in wanted]
        kept = [one for one in found if one is not None]
        setattr(row, attribute, kept)
        restored.append(f"{len(kept)} {noun}(s)")
    return restored


class PrimaryNameError(ValueError):
    """A primary-name change that would lose a spelling or invent one."""


#: Which column on a listing carries this table's canonical name, so a change
#: of primary can restamp it. A model has none: a listing points at the row by
#: id (``items.firearm_model_id``), which is exactly why renaming one is safe
#: and renaming the other two is not.
_LABEL_COLUMN = {Caliber: Item.caliber, Manufacturer: Item.manufacturer}


def set_primary(session: Session, table, row_id: int, name: str) -> int:
    """Promote one of a row's own spellings to be its name. Returns listings moved.

    "IWI" and "Israel Weapon Industries" are the same firm, and which of them
    is the *name* decides what gets written onto every listing the row matches.
    Changing it by hand is two edits that have to happen together -- rename the
    row, then swap the alias -- and in between the row either claims a spelling
    twice or has stopped recognizing one. Doing it in one step is the whole
    point of this function.

    Three things happen and none of them is optional:

    * the chosen spelling becomes the name;
    * the old name becomes an alias, because it is what dealers wrote and what
      the row was recognizing listings by -- dropping it would silently stop
      matching the very text the row exists for;
    * every listing stamped with the old name is restamped with the new one,
      so the browse filter does not end up offering both as separate answers.
      That is the same restamp a merge does, for the same reason.

    Only a spelling the row already has may be chosen. Inventing a new name
    here would be a rename wearing a disguise, and a rename has to go through
    the duplicate check that stops two rows claiming one string.
    """
    row = session.get(table, row_id)
    if row is None:
        raise PrimaryNameError("No such row.")

    wanted = (name or "").strip()
    if not wanted:
        raise PrimaryNameError("Pick a spelling.")

    match = next((s for s in row.spellings if s.lower() == wanted.lower()), None)
    if match is None:
        raise PrimaryNameError(
            f"{wanted!r} is not one of this row's spellings. Add it as an alias first."
        )
    if match == row.name:
        return 0

    previous = row.name

    # The chosen spelling is very often *also a row* -- a tombstone left by the
    # merge that put it here in the first place. Five of ".308 Winchester"'s
    # nine aliases are merged rows pointing back at it, which makes this the
    # common case rather than an edge: aliases mostly arrive by merging. Taking
    # the name without dealing with that violates the unique index on `name`,
    # which is an unexplained 500 in the middle of a rename.
    clash = session.execute(
        select(table).where(func.lower(table.name) == match.lower(), table.id != row.id)
    ).scalar_one_or_none()
    if clash is not None and clash.merged_into_id != row.id:
        raise PrimaryNameError(
            f"{match!r} is also a row of its own, and not one that was merged into this "
            f"one. Merge it in or delete it first, then this can take its name."
        )

    if clash is not None:
        # Swap, rather than delete: the tombstone is the record that these two
        # spellings were ever unified, and afterwards it reads "the old name was
        # merged into the new one" -- which is exactly what happened, told in
        # the naming that now applies.
        #
        # Through a parking name, because both engines check the unique index
        # per statement: the two rows may not hold one name even for an instant.
        clash.name = f"__primary-swap-{row.id}-{uuid4().hex}"
        session.flush()

    row.name = match
    # The old name first: it is the spelling with the most history behind it,
    # and the order of this list is the order the rules are built in.
    keep: list[str] = [previous]
    for spelling in row.spellings[1:]:
        if spelling.lower() not in {match.lower(), *(k.lower() for k in keep)}:
            keep.append(spelling)
    row.aliases = "\n".join(keep) or None

    if clash is not None:
        session.flush()
        clash.name = previous
        session.flush()

    column = _LABEL_COLUMN.get(table)
    restamped = (
        _restamp(session, update(Item).where(column == previous).values(**{column.key: match}))
        if column is not None
        else 0
    )
    invalidate()
    return restamped


def _merge_pair(session: Session, table, source_id: int, target_id: int):
    if source_id == target_id:
        raise MergeError("A row cannot be merged into itself.")
    source = session.get(table, source_id)
    target = session.get(table, target_id)
    if source is None or target is None:
        raise MergeError("Both rows must exist.")
    if target.status == ArmoryStatus.MERGED:
        raise MergeError(f"{target.name!r} has itself been merged away; pick the row it went into.")
    return source, target


def _merged_aliases(target, source) -> str | None:
    """The target's spellings plus the source's, canonical names included.

    The source's *name* is the important one: it is what a listing said, and
    dropping it would mean the merge quietly stopped recognizing the very text
    that prompted it.
    """
    keep: list[str] = []
    for spelling in [*target.spellings[1:], *source.spellings]:
        if spelling.lower() not in {
            *(item.lower() for item in keep),
            target.name.strip().lower(),
        }:
            keep.append(spelling)
    return "\n".join(keep) or None


# ---------------------------------------------------------------------------
# Applying the catalog to what is already stored
# ---------------------------------------------------------------------------
def restate(session: Session, items: Iterable[Item]) -> dict[str, int]:
    """Fill in blanks on stored listings from the table. Returns what changed.

    Only blanks, and only normalization. This never argues with a caliber a
    dealer stated -- see :func:`fill_in` -- so running it is safe at any time
    and running it twice does nothing the second time.
    """
    changed = {"caliber": 0, "manufacturer": 0, "model": 0}
    for item in items:
        found = fill_in(session, item.title, item.description, item.caliber)
        if found.caliber and found.caliber != item.caliber:
            item.caliber = found.caliber
            changed["caliber"] += 1
        if found.manufacturer and not item.manufacturer:
            item.manufacturer = found.manufacturer
            changed["manufacturer"] += 1
        if found.model:
            changed["model"] += 1
    return changed
