"""Heuristics that turn listing prose into structured fields.

Vendors publish free text, not data, so caliber / country / manufacturer and the
rifle-vs-pistol split have to be inferred. These rules are the accumulated
result of watching real listings from Royal Tiger Imports and Empire Arms, and
they are deliberately ordered most-specific-first: the first pattern that
matches wins, so a "7.35 Carcano" is not swallowed by the generic Carcano rule.

Everything here is pure and side-effect free, which keeps it cheap to test and
lets scrapers call it without a database session.
"""

from __future__ import annotations

import functools
import re
from typing import TypedDict

# ---------------------------------------------------------------------------
# Caliber
# ---------------------------------------------------------------------------
# Accessories that should never be assigned a caliber...
ACCESSORY_KEYWORDS = (
    "belt",
    "loading tool",
    "magazine catch",
    "spring",
    "stripper clip",
    "scope",
    "insert",
    "gas block",
    "handguard",
    "rail",
    "bipod",
    "ammo pouch",
    "canvas",
    "cover",
    "helmet",
    "stahlhelm",
    "binoculars",
    "en bloc clip",
    "enbloc clip",
    "bayonet",
    "certificate of authenticity",
)

#: The same words, matched whole.
#:
#: These were substring tests, and one of them was quietly wrong for every
#: Springfield in the catalog: "spring" is inside "Springfield", so a
#: Springfield Model 1903 was an accessory and never got a caliber at all —
#: 23 of the 28 in the database. "cover" inside "recovered" and "rail" inside
#: "trail" are the same trap waiting to be walked into.
#:
#: The exception, and the reason this is a rule rather than a list of words:
#: an optic is named by what it is on the end of. A telescope, a periscope and
#: a riflescope are all the same kind of thing and none of them is spelled
#: "scope", so this one keeps its prefix.
_ACCESSORY_SUFFIXES = ("scope",)

#: Longest first so a phrase is preferred to a word inside it, and the phrases
#: keep their spaces: \b works around "en bloc clip" as readily as around
#: "helmet".
_ACCESSORY_WORDS = re.compile(
    r"\b(?:"
    + "|".join(
        [rf"\w*{re.escape(k)}" for k in _ACCESSORY_SUFFIXES]
        + [
            re.escape(k)
            for k in sorted(ACCESSORY_KEYWORDS, key=len, reverse=True)
            if k not in _ACCESSORY_SUFFIXES
        ]
    )
    + r")\b"
)
# ...unless the listing is a firearm bundled *with* an accessory.
PROMOTIONAL_PHRASES = (
    "with free",
    "w/ free",
    "w/free",
    "with 1 free",
    "w/1 free",
    "with original holster",
    "with holster",
    "with sling",
)
FIREARM_WORDS = (
    "rifle",
    "pistol",
    "carbine",
    "revolver",
    "handgun",
    "firearm",
    "gun",
    "mauser",
    "mosin",
    "carcano",
    "enfield",
    "garand",
    "luger",
    "beretta",
)

# Model or family names that imply a caliber outright.
#: Cartridges the *text names outright*, contributed by what used to be one
#: table of "model calibers". These are spellings, not inferences: "7.62x39"
#: and "8mm Lebel" are the cartridge written down, and they belong with
#: CALIBER_NORMALIZATIONS rather than with the designations below.
#:
#: The split is what makes the ordering in extract_caliber mean anything. With
#: both kinds in one table consulted before anything else, a rule inferring a
#: cartridge from a *model* outranked one the vendor had written in the title:
#: a Walther PP was stored as .32 ACP over the ".22 LR" in its own title, and a
#: Colt AR-15 9mm Carbine as 5.56x45mm NATO. 295 listings were in that state.
MODEL_CARTRIDGES: tuple[tuple[str, str], ...] = (
    (r"5\.45\s*[x×]\s*39", "5.45x39mm"),
    (r"7\.62\s*[x×]\s*39", "7.62x39mm"),
    (r"7[.,]62\s*[x×]\s*54\s*r", "7.62x54R"),
    (r"7\.62\s*[x×]\s*45", "7.62x45mm"),
    (r"7\.62\s*[x×]\s*51", "7.62x51mm NATO"),
    (r"8\s*mm\s*lebel", "8mm Lebel"),
    (r"9\s*mm\s*mak(?:arov)?\b", "9x18 Makarov"),
    (r"8\s*mm\s*nambu\b", "8mm Nambu"),
    # Written out, this is a cartridge rather than the bare diameter that
    # names four of them -- so it belongs here and not among the weak bores.
    (r"8\s*mm\s*mauser\b", "8mm Mauser"),
    (r"9\s*mm\s*(?:luger|parabellum|para\b)", "9mm Luger"),
    # 7.65 is a diameter shared by two cartridges: the .32 ACP (7.65mm
    # Browning) and the 7.65 Parabellum a Luger takes. Next to "Luger" or
    # "Parabellum" it is the latter, and the two words need not be adjacent --
    # "DWM 1906 Luger 7.65mm Pistol" has them either side of a date. The gap is
    # bounded and made of non-word characters, so it adds nothing to the score.
    # The gap is measured in *words*, not characters: "Swiss Luger Model
    # 1906/1924 Waffenfabrik Bern, 7.65mm" puts four of them between the two,
    # and a character bound tight enough to be safe was too tight to match it.
    # Width costs nothing here because _longest_match scores letters and
    # digits, so a rule cannot win by reaching further.
    (
        (
            r"(?:luger|parabellum)(?:\W+\w+){0,6}\W+7\.65"
            r"|7\.65(?:\W+\w+){0,6}\W+(?:luger|parabellum)"
        ),
        "7.65 Luger",
    ),
)

#: The M1917 and the P14 are one rifle in two cartridges: the Pattern 1914
#: was designed for Britain in .303, and the American factories building it
#: rechambered it in .30-06 as the Model of 1917. "Enfield" alone means .303
#: (MAKER_CALIBERS below), so "CMP M1917 Enfield Service Grade" was filed as a
#: .303 British -- four of them on production, 2026-10-04.
#:
#: Each asks for Enfield or one of the three American factories somewhere as
#: well, because an M1917 is also the Colt and S&W .45 revolvers (so not where
#: it says revolver) and a P14 is also a Para-Ordnance pistol.
_ENFIELD_FAMILY = r"enfield|eddystone|edystone|remington|winchester"
_M1917 = re.compile(
    r"(?<!\w)(?:m\s*-?\s*1917|model\s+(?:of\s+)?1917|mod\.?\s+1917|p[.-]?17"
    r"|pattern\s+1917|american\s+enfield)(?!\w)"
)
_P14 = re.compile(r"(?<!\w)(?:p[.-]?14|p1914|pattern\s+(?:19)?14)(?!\w)")
_ENFIELD_KIN = re.compile(_ENFIELD_FAMILY)
_P14_KIN = re.compile(rf"{_ENFIELD_FAMILY}|british|\.303")


def enfield_pattern(haystack: str) -> str | None:
    """.30-06 for an M1917, .303 British for a P14, else None.

    Settled ahead of the designation table, like the Carcano, and for a reason
    the table cannot express: each rifle's history names the other ("an
    American modification of the .303 Pattern 1914"), so the one mentioned
    *first* decides -- the title comes first -- rather than whichever rule
    happens to be tried first.
    """
    m1917, p14 = _M1917.search(haystack), _P14.search(haystack)
    if m1917 and (not p14 or m1917.start() < p14.start()):
        if "revolver" not in haystack and _ENFIELD_KIN.search(haystack):
            return ".30-06"
    elif p14 and _P14_KIN.search(haystack):
        return ".303 British"
    return None


#: What a *designation* implies, which is weaker evidence than a cartridge the
#: listing states and is tried after it. A K98 is 8mm Mauser unless the seller
#: says otherwise -- and when they say otherwise, they are the one holding it.
#:
#: Every rule with an unbounded gap lives here rather than above, and not only
#: because it is an inference: :func:`_longest_match` scores on how much text a
#: pattern matched, and ``trainer.*\.22`` can span half a description and win
#: on nothing but distance.
DESIGNATION_CALIBERS: tuple[tuple[str, str], ...] = (
    (r"ar-?15", "5.56x45mm NATO"),
    (r"ak-?74|ak\s*74", "5.45x39mm"),
    (r"\bak\b(?!\d)", "7.62x39mm"),
    (r"\bpsl\b", "7.62x54R"),
    (r"m1919", "7.62x51mm NATO"),
    (r"m1\s+carbine", ".30 Carbine"),
    (r"m1\s+garand", ".30-06"),
    (r"u\.?s\.?\s+model\s+of\s+1917", ".30-06"),
    (r"k\.?98|kar\.?98", "8mm Mauser"),
    (r"m48\s+mauser", "8mm Mauser"),
    (r"gew\.?\s*(?:71|88|91|98)|kar\s*88", "8mm Mauser"),
    (r"gewehr\s+(?:71|88|98)", "8mm Mauser"),
    (r"mg\s*34", "8mm Mauser"),
    (r"zb\s*(?:26|37)", "8mm Mauser"),
    (r"lee\s*-?\s*enfield|lee\s*-?\s*speed", ".303 British"),
    (r"\bberthier\b", "8mm Lebel"),
    (r"st\.?\s*etienne\s*19(?:07|15)", "8mm Lebel"),
    # The rifle the cartridge is named after, which was the one French
    # designation missing. "French Lebel Model 1886 Rifle 8mm" read as 8mm
    # Mauser: nothing claimed the bare 8mm for Lebel, so the Mauser fallback
    # took it -- with the word "Lebel" sitting in the title.
    #
    # Safe beside Berthier for the same reason Berthier is: these are
    # designations, weighed only after a cartridge the listing spells out, and
    # the accessory rules already keep a "Lebel bayonet" from acquiring the
    # rifle's caliber. Measured: nine Lebel listings in the catalog, six
    # already correct and three bayonets that stay uncalibered.
    (r"\blebel\b", "8mm Lebel"),
    # A P.38 is 9mm, and now that ".38" cannot match inside the designation
    # this is what says so.
    (r"\bp\.?\s*38\b", "9mm Luger"),
    (r"\bmakarov\b", "9x18 Makarov"),
    (r"\bskorpion\b", ".32 ACP"),
    (r"\bvigneron\b", "9mm"),
    (r"walther\s+pp", ".32 ACP"),
    (r"(?:vz|cz)\s*[57]0", ".32 ACP"),
    (r"beretta\s+m1935", ".32 ACP"),
    (r"beretta\s+m1934", ".380 ACP"),
    (r"mas\s*49|aa\s*52", "7.5x54mm French"),
    (r"\bmannlicher\b", "8x50mmR"),
    (r"force\s+publique.*mauser|mauser.*force\s+publique", ".30-06"),
    (r"\bkropatschek\b", "11.15x58mmR Kropatschek"),
    (r"fusil\s+gras|mle.*1874.*gras|1874.*gras|st\.?\s*etienne", "11mm Gras"),
    (r"\bvetterli\b", "10.4x47mmR"),
    (r"\bsks\b", "7.62x39mm"),
    (r"\bg1911\b|swiss.*rifle", "7.5x55 Swiss"),
    (r"\barisaka\b|\btype\s*99\b", "7.7x58mm Arisaka"),
    (r"\btype\s*38\b", "6.5x50mm Arisaka"),
    (r"\bmosin\b", "7.62x54R"),
    (r"\btokarev\b|\btt-?33\b", "7.62x25mm Tokarev"),
    (r"schmidt-?rubin", "7.5x55 Swiss"),
    (r"7\.65.*luger|luger.*7\.65", "7.65 Luger"),
    (r"mannlicher.*8\s*[x×]\s*56|8\s*[x×]\s*56.*mannlicher", "8x56mmR"),
    (r"m17-38.*flare|flare.*m17-38|34\s*mm.*flare|flare.*34\s*mm", "34mm Flare"),
    (r"26\.5\s*mm.*flare|flare.*26\.5\s*mm", "26.5mm Flare"),
    (r"vetterli.*6\.5|6\.5.*vetterli", "6.5x52mm Carcano"),
    (r"swiss.*7\.5\s*[x×]\s*55|7\.5\s*[x×]\s*55.*swiss", "7.5x55 Swiss"),
    (r"mauser.*8mm|mauser\s+rifle", "8mm Mauser"),
    (r"\.22\s*long\s*rifle|trainer.*\.22|\.22.*trainer", ".22 LR"),
    (r"\bnambu\b", "8mm Nambu"),
)

#: A maker's name and nothing else. Tried last, and not at all for a handgun.
#:
#: Both of these firms made a famous rifle and a famous revolver, and the name
#: alone points at the rifle. "MAUSER C96 PISTOL KITS" came back in 8mm Mauser,
#: which is the 98's cartridge and not the C96's, and "ENFIELD NO1 MK2 PARTS
#: KITS" — a .38 revolver — came back in .303 British.
#:
#: They are also demoted below the explicit spellings, which is a fix in its
#: own right: a title reading "Spanish Mauser 7x57" was answered "8mm Mauser"
#: because the maker rule was reached first.
#: Plural, because a dealer sells lots: "1903 TURKISH CONTRACT MAUSERS".
MAKER_CALIBERS: tuple[tuple[str, str], ...] = (
    (r"\benfields?\b", ".303 British"),
    (r"\bmausers?\b", "8mm Mauser"),
)


#: The dot a cartridge's number may start with, and which a dealer drops
#: first: "357 mag", "45acp", "40 S&W". Present, it may follow anything --
#: "Hog Hunter.308win" is a .308. Absent, the number must not follow a letter,
#: a digit, a dot or a hyphen, so "M1940 S&W" is no .40 and the "30-30" of a
#: Winchester 94 is no .30 Carbine.
_DOT = r"(?:\.|(?<![\w.\-]))"

# Explicit caliber spellings, normalized to one canonical label each.
CALIBER_NORMALIZATIONS: tuple[tuple[str, str], ...] = (
    # Gauges first, so "12 ga" is not mistaken for a metric measurement.
    # "guage" is a common vendor misspelling.
    (r"12\s*(?:ga|gauge|guage)\b", "12-gauge"),
    (r"16\s*(?:ga|gauge|guage)\b", "16-gauge"),
    (r"20\s*(?:ga|gauge|guage)\b", "20-gauge"),
    (r"28\s*(?:ga|gauge|guage)\b", "28-gauge"),
    (r"\.410", ".410 bore"),
    # The hyphenated cartridge names, first of all — bore and powder charge in
    # grains, joined by a hyphen. They go above everything because the rules
    # below match their first half: ".32-20" read by the ".32" rule becomes a
    # .32 ACP, and ".44-40" read by the bare-bore rule becomes a .44. Either
    # way the half of the name that says *which* one is thrown away.
    # And the ones that share a bore with a different cartridge entirely. A
    # bare ".38" used to answer ".38 Special" for all of them, which filed a
    # Colt 1911 in .38 Super as a revolver round; ".45 Colt" and ".45 LC" are
    # not .45 ACP either.
    (r"\.?38\s*super\b", ".38 Super"),
    (r"\.?38\s*s\s*&\s*w\b|\.?38\s*smith\b", ".38 S&W"),
    # "45 (Long) Colt" is how a Henry Big Boy is sold, parentheses and all.
    (r"\.?45\s*(?:lc\b|\(?long\)?\s*colt\b|colt\b)", ".45 Colt"),
    # The British service revolver round, which is a .38 S&W.
    (rf"{_DOT}38[-/]200\b", ".38 S&W"),
    (rf"{_DOT}30\s*luger\b", ".30 Luger"),
    (r"\.?44-40\b", ".44-40 Winchester"),
    (r"\.?38-40\b", ".38-40 Winchester"),
    (r"\.?38-55\b", ".38-55 Winchester"),
    (r"\.?32-20\b", ".32-20 Winchester"),
    (r"\.?45-70\b", ".45-70 Government"),
    (r"\.?45-90\b", ".45-90 Winchester"),
    (r"\.?30-40\s*krag\b|\.?30-40\b", ".30-40 Krag"),
    (r"\.?30-30\b", ".30-30 Winchester"),
    # The same four under the name Winchester gave them first, "Winchester
    # Center Fire": a first-generation Colt SAA is sold "IN CALIBER 38 WCF".
    (rf"{_DOT}44\s*w\.?c\.?f\b", ".44-40 Winchester"),
    (rf"{_DOT}38\s*w\.?c\.?f\b", ".38-40 Winchester"),
    (rf"{_DOT}32\s*w\.?c\.?f\b", ".32-20 Winchester"),
    (rf"{_DOT}30\s*w\.?c\.?f\b", ".30-30 Winchester"),
    (rf"{_DOT}35\s*rem(?:ington)?\b", ".35 Remington"),
    # The Victorian rimfires, which the antique shops added in October 2026
    # list by the hundred -- "COLT THIRD MODEL DERRINGER IN CALIBER 41 RF",
    # "S&W No. 2 Army 32 Rimfire" -- and which nothing here read at all: a
    # dotted ".41 RF" fell through to the bare bore ".41", and "41 RF" without
    # the dot to nothing. "Long" and "Short" may sit between: "32 LONG RF".
    # Not .22, whose rimfires are their own rules below and whose "22 RF" on
    # a Victorian revolver is a .22 Short more often than not.
    (rf"{_DOT}30\s*(?:long\s+|short\s+)?(?:rf|rim\s*-?\s*fire)\b", ".30 RF"),
    (rf"{_DOT}32\s*(?:long\s+|short\s+|extra\s+long\s+)?(?:rf|rim\s*-?\s*fire)\b", ".32 RF"),
    (rf"{_DOT}38\s*(?:long\s+|short\s+)?(?:rf|rim\s*-?\s*fire)\b", ".38 RF"),
    (rf"{_DOT}41\s*(?:long\s+|short\s+)?(?:rf|rim\s*-?\s*fire)\b", ".41 RF"),
    (rf"{_DOT}44\s*(?:long\s+|short\s+)?(?:rf|rim\s*-?\s*fire)\b", ".44 RF"),
    # The leading dot is optional (see _DOT) on every cartridge spelled with a
    # word after its number -- "357 mag", "45acp", "40 S&W", "308 Win". A bare
    # number with nothing after it still needs its dot: "45" alone is a price,
    # a year or a model.
    (rf"{_DOT}40\s*s\s*&\s*w|{_DOT}40\s*sw\b", ".40 S&W"),
    (r"\b10\s*mm\s*auto\b|\b10\s*mm\b", "10mm Auto"),
    (r"9\s*[x×]\s*19", "9mm"),
    (r"9\s*[x×]\s*18", "9x18 Makarov"),
    (rf"{_DOT}38\s*special", ".38 Special"),
    (r"8\s*[x×]\s*57", "8mm Mauser"),
    # The same cartridge under its metric name, which is how a Yugoslav or
    # Czech rifle is usually described.
    (r"7\.92\s*[x×]\s*57", "8mm Mauser"),
    # Its actual name, and it matters: this table names the maker wherever the
    # cartridge does, and that is where a listing like "SPANISH 1916 SHORT
    # RIFLES 7x57" gets its maker from. Left as a bare "7x57" by the generic
    # metric fallback, it named nobody.
    (r"7\s*[x×]\s*57", "7x57mm Mauser"),
    # "mm" may sit between the number and the R: "8x56mmR" is how most
    # dealers write it, and the description of an M95/30 titled "8x56mmR"
    # says "8x50mmR" -- which won while this rule could not read the title.
    # The R itself may be left off too ("M95 STEYR MANNLICHER RIFLE 8X50"),
    # but not before an optic: 8x50 is also a binocular.
    (r"8\s*[x×]\s*56(?:\s*(?:mm\s*)?r\b|\b(?!\s*(?:scope|binoc|optic)))", "8x56mmR"),
    (r"8\s*[x×]\s*50(?:\s*(?:mm\s*)?r\b|\b(?!\s*(?:scope|binoc|optic)))", "8x50mmR"),
    (r"7\.5\s*[x×]\s*55", "7.5x55 Swiss"),
    # The 1889-1911 Swiss round. A GP90 carbine's description warns against
    # GP11 (7.5x55), and without this rule the warning was the answer.
    # Two entries, not one alternation: this table is scored on how much a
    # pattern matched, and an alternation only reports its leftmost match --
    # "gp90" coming first scored four and tied with the "7.5x55" it must beat.
    (r"7\.5\s*[x×]\s*53(?:\.5)?\b", "7.5x53.5mm"),
    (r"\bgp\s*90\b", "7.5x53.5mm"),
    (r"7\.35\s*[x×]\s*51", "7.35x51mm Carcano"),
    (r"6\.5\s*[x×]\s*52", "6.5x52mm Carcano"),
    (r"6\.5\s*[x×]\s*55", "6.5x55 Swedish"),
    (r"10\.4\s*[x×]\s*47\s*(?:mm\s*)?r", "10.4x47mmR"),
    (r"7\.7\s*[x×]\s*58", "7.7x58mm Arisaka"),
    (r"6\.5\s*[x×]\s*50", "6.5x50mm Arisaka"),
    (r"cal\.?\s*\.?303\s+british|\.303\s+british|\.303(?!\s*\d)", ".303 British"),
    # "45 Auto" is the same cartridge; "45 Auto Rim" is not.
    (rf"{_DOT}45\s*acp\b|{_DOT}45\s*auto\b(?!\s*rim)", ".45 ACP"),
    # .25 ACP is 6.35x16mm Browning; a dealer writes it either way, and often
    # both at once — "BAYARD MODEL 1908 .25ACP/6.35". No space is required
    # after the dot: that is how it is actually typed.
    # The "mm" is spelled out rather than left to a word boundary, for the same
    # reason the generic metric rule now does: there is no boundary between the
    # 35 and the mm of "6.35mm".
    # The hyphenated .25s are rifle cartridges, not the pistol's: a Ruger No.
    # 1 in ".25-06" was stored as .25 ACP, and so was every .25-20 and .25-35
    # Winchester (measured 2026-10-15). Read first, and the bare ".25" below
    # never takes the start of one.
    (r"(?<![\d.])\.?25\s*-\s*06\b", "25-06 Remington"),
    (r"(?<![\d.])\.?25\s*-\s*35\b", ".25-35 Winchester"),
    (r"(?<![\d.])\.?25\s*-\s*20\b", ".25-20 Winchester"),
    (r"\.25\s*acp|\b6\.35\s*mm\b|\b6\.35\b|\.25\b(?!\s*-\s*\d)", ".25 ACP"),
    # The dot is optional: "Rock Island BBR Standard 380acp" carries none, and
    # without a caliber _kind_from_caliber falls back to *rifle*.
    (r"\.?380\s*(?:acp|auto)|\.380\b", ".380 ACP"),
    # After .380, so the longer number is read first.
    # The bare-bore fallback, which must not answer for a cartridge that
    # merely starts with the same number. The named ones above are tried
    # first, and this refuses the rest rather than guessing.
    (
        (
            r"\.38\s*(?:special|spl)\b"
            # Not after a letter: "P.38" is a designation and its ".38" is not
            # a bore. Twelve Walther and Spreewerk P.38s -- 9mm pistols --
            # were stored as .38 Special because this matched inside the name.
            r"|(?<![a-z])\.38\b(?!\s*(?:super|s\s*&\s*w|smith|acp|auto|colt|long|short|-))"
        ),
        ".38 Special",
    ),
    (r"\.32\s*acp|\.\s*32\s*acp|\.32\b", ".32 ACP"),
    (r"7\.65\s*mm\b", ".32 ACP"),
    # The .22 rimfires, which are *not* all .22 LR. The bare ".22" rule below
    # used to take every one of them: five .22 WMRs, a .22 WRF and six .22
    # Shorts were stored as Long Rifle, and a ".22 Long" would have been too.
    #
    # These sit above it and win on their own merits -- this table is scored by
    # how much of the text a pattern matched, so ".22 WMR" beats ".22" without
    # needing the order. They are written out anyway, because the order is what
    # a reader checks first.
    (
        r"\.?22\s*(?:w\.?m\.?r|win(?:chester)?\s*mag(?:num)?|mag(?:num)?)\b",
        ".22 WMR",
    ),
    # A real cartridge of 1890 and not a misspelling of WMR: it chambers in a
    # .22 WMR rifle, but not the other way round.
    (r"\.?22\s*(?:wrf|win(?:chester)?\s*rim\s*fire)\b", ".22 WRF"),
    (r"\.?22\s*short\b", ".22 Short"),
    # ".22 Long" is its own cartridge, older and shorter than the Long Rifle.
    # The negative lookahead is the whole point of the rule.
    (r"\.?22\s*long\b(?!\s*rifle)", ".22 Long"),
    (r"\.?22\s*hornet\b", ".22 Hornet"),
    # Left last and left broad: most bare ".22" really is Long Rifle, and a
    # chamber marked "S/L/LR" takes all three.
    (r"\.22\s*lr|\.22(?!\s*\d)", ".22 LR"),
    (r"\.30-06|\b30-06\b|cal\.?\s*30-06", ".30-06"),
    (rf"{_DOT}30\s*carbine", ".30 Carbine"),
    (rf"{_DOT}308\s*win|\.308\b", ".308 Winchester"),
    (rf"{_DOT}357\s*mag", ".357 Magnum"),
    (rf"{_DOT}44\s*mag", ".44 Magnum"),
    (r"5\.56\s*[x×]\s*45|\b5\.56\b", "5.56x45mm NATO"),
    (rf"{_DOT}50\s*bmg", ".50 BMG"),
    # The two Victorian British revolver rounds nothing else names. With the
    # dot only: "442" and "476" alone are model numbers.
    (r"(?<![\w.])\.442\b", ".442 Webley"),
    (r"(?<![\w.])\.476\b", ".476 Enfield"),
    (rf"{_DOT}41\s*mag", ".41 Magnum"),
    # "577-450" and "577/450" are the Martini-Henry, not a .577 and a .450.
    (r"(?<![\d.])\.?577\s*[-/]\s*450\b", ".577/450 Martini-Henry"),
    (r"\b9\s*mm\b", "9mm"),
    # Bare "8mm", and it has to come last of all.
    #
    # A dealer writes "Yugoslavian M48 Bolt Action Rifle 8mm" and means 8x57,
    # every time — but "8mm" on its own is also how 8mm Lebel and 8mm Nambu are
    # abbreviated, so this rule is only allowed what those two, and 8x57 and
    # 7.92x57 above them, have already declined.
    (r"\b8\s*mm\b", "8mm Mauser"),
)

#: Bore diameters in inches that a dealer writes as a bare number.
#:
#: The percussion and early-cartridge end of the catalog is described this way
#: and no other: "Bacon 1st Model Excelsior Pocket Percussion Revolver - .31",
#: "Burnside Saddle Ring Carbine - .54 Burnside". The list is closed rather
#: than a pattern for any two digits because any two digits also matches the
#: cents of a price and the last two digits of a year.
#:
#: Only the ones CALIBER_NORMALIZATIONS does not already name, so this can
#: never overrule a cartridge that was actually identified.
#: The trailing (?!-\d) is the whole of what was wrong with the first version:
#: it read "Winchester Model 1873, .44-40" as a .44 and dropped the half of the
#: name that says which .44 it is. Anything hyphenated to a second number is a
#: cartridge with a proper name, and belongs in the table above.
_BARE_BORE = re.compile(
    r"(?<![\d.])\.(?:31|36|40|41|44|450|455|46|50|52|54|56|577|58|60|62|64|65|66|68|69|70|71|72|75|80"
    r"|310)\b(?!-\d)"
)

#: A metric bore written without a case length: "4.25MM SEMI AUTO PISTOL".
#: Bounded to what a small arm can be, because "50mm" is artillery and "35mm"
#: is a photograph of the rifle.
_BARE_METRIC = re.compile(r"\b(\d{1,2}(?:\.\d+)?)\s*mm\b")
_METRIC_BORE_RANGE = (4.0, 15.0)


def _looks_like_accessory(title_lower: str) -> bool:
    """Whether the title names a part rather than a gun.

    **The keywords come from the classifier_keywords table when there is one**,
    falling back to the constants above when there is not -- during an upgrade
    before the migration has run, and in the tests that build a classifier with
    no database at all. See :mod:`app.services.accessories`.
    """
    # Imported here, not at the top: this module is regular expressions and
    # measurements, importable and testable on its own, and a module-level
    # import of something that reaches the database would end that.
    from . import accessories

    # The table answers with all three lists or with none of them. It carries
    # the two vetoes as well as the accessory words, because the order they are
    # applied in *is* the rule and splitting it across two places would leave
    # somebody able to edit half of it.
    from_table = accessories.looks_like_one(title_lower)
    if from_table is not None:
        return from_table

    if any(phrase in title_lower for phrase in PROMOTIONAL_PHRASES):
        return False
    if any(word in title_lower for word in FIREARM_WORDS):
        return False
    return bool(_ACCESSORY_WORDS.search(title_lower))


#: What turns "4x32" from a cartridge into a telescopic sight. Read from the
#: few characters *after* the number, which is where it always sits.
_SCOPE_WORD = re.compile(r"\b(?:scope|sight|optic|telescop|magnif)", re.I)

#: A well-formed metric cartridge nothing else recognized. The trailing "mm" is
#: optional and *inside* the match, because it was the word boundary that broke
#: this: "10.35x22mm" has no boundary between the 22 and the mm, so a pattern
#: ending in \b matched nothing at all. Three calibers in the catalog were being
#: missed for that reason alone.
#:
#: Not after a slash: "5/8x24" and "1/2x28" are a barrel's thread pitch, and the
#: word boundary between the slash and the 8 made "8x24" a cartridge -- one a
#: scan proposed to the armory on 2026-10-11, off a G3 kit's threaded barrel.
_METRIC_CALIBER = re.compile(r"(?<![/\d.])\b\d{1,2}(?:\.\d+)?\s*[x×]\s*\d{2,3}\s*(?:r\b|mm\b|\b)")


def _metric_caliber(haystack: str) -> str | None:
    """The first metric cartridge in the text that is not a telescopic sight.

    A scope is written exactly like a metric cartridge -- magnification by
    objective -- and the descriptions are full of them: "a bushmaster 4x32
    scope mounted", "ajack 4x90 m/43 scope", "a nightforce nxs 2.5-10x32
    scope". 29 listings took one as their caliber and showed up in the browse
    filter as a cartridge nobody has ever loaded.

    Nothing in the number tells them apart -- 4x32 is the shape of a real
    cartridge, and objective diameters sit squarely in the range of case
    lengths -- so the word beside it is the evidence, and it is always right
    there. The real ones say "8x52r *cartridge*" and "7.92x94 *cartridge*".

    **The window is 12 characters and deliberately not wider.** At 20 it would
    catch two more scopes and also throw away the Siamese Mauser's 8x52mm,
    whose description reads "cartridge, rear *sight* base".

    A suppressor's thread pitch in inches -- "1.375x24" -- is not one either.
    """
    for match in _METRIC_CALIBER.finditer(haystack):
        if _SCOPE_WORD.search(haystack[match.end() : match.end() + 12]):
            continue
        # A thread pitch in inches, not a cartridge: a suppressor's mount is
        # "1.375x24" or "1.125x28" (2026-10-26), and no cartridge's bore is
        # under two millimeters.
        if float(re.split(r"\s*[x×]", match.group(0).strip())[0]) < 2:
            continue
        # Upper-cased for the "R" of a rimmed cartridge (7.62x54R), then the
        # two letters that are conventionally lower put back: "10.35x22MM" is
        # not how anybody writes it.
        normalized = re.sub(r"\s+", "", match.group(0)).replace("×", "x").upper()
        return normalized.replace("X", "x").replace("MM", "mm")
    return None


#: A percentage, which in a gun listing is a *condition* and never a cartridge.
#: "Condition: ~30-40%." was read as .30-40 Krag on a Luger whose description
#: said "Caliber: 9mm" two clauses earlier: the pattern for .30-40 accepts the
#: bare form and `\b` is satisfied by the "%" that follows. The trade writes
#: these constantly -- "90% blue", "30-40% original finish", "98%+" -- so they
#: come out of the text before any cartridge rule sees it.
_PERCENTAGE = re.compile(r"~?\d{1,3}(?:\.\d+)?\s*(?:[-\u2013]\s*\d{1,3}(?:\.\d+)?)?\s*%\+?")


def without_percentages(text: str) -> str:
    """The text with condition percentages taken out. See :data:`_PERCENTAGE`."""
    return _PERCENTAGE.sub(" ", text or "")


#: A bare metric bore is a *diameter*, not a cartridge. "8mm" is 8mm Mauser,
#: Lebel, Nambu or 8x56R; "9mm" is Luger, Makarov, Browning or Largo. Filed
#: with the spellings they outranked every designation that could have said
#: which -- "Japanese Type 14 Nambu Pistol 8mm" read as 8mm Mauser -- so they
#: are held back and weighed against the designation instead.
_AMBIGUOUS_BORES = {r"\b8\s*mm\b", r"\b9\s*mm\b"}

#: Every way a listing can *spell* a cartridge, in one table so the longest
#: match across all of them wins. Order within it no longer decides anything.
SPELLED_CARTRIDGES: tuple[tuple[str, str], ...] = tuple(
    entry for entry in CALIBER_NORMALIZATIONS + MODEL_CARTRIDGES if entry[0] not in _AMBIGUOUS_BORES
)

WEAK_BORES: tuple[tuple[str, str], ...] = tuple(
    entry for entry in CALIBER_NORMALIZATIONS if entry[0] in _AMBIGUOUS_BORES
)

_LEADING_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _same_bore(left: str | None, right: str | None) -> bool:
    """Whether two calibers start from the same diameter.

    "8mm" and "8mm Nambu" do; "9mm" and "5.56x45mm NATO" do not. This is what
    tells a designation that *refines* a bare bore from one that contradicts
    it -- and a designation may refine, never contradict. A Nambu pistol
    described as 8mm is an 8mm Nambu; a Colt AR-15 described as a 9mm carbine
    is a 9mm, whatever an AR-15 usually is.
    """
    if not left or not right:
        return False
    first, second = _LEADING_NUMBER.search(left), _LEADING_NUMBER.search(right)
    return bool(first and second and first.group(0) == second.group(0))


#: A caliber that is only a bore: ".44", "7mm", "6.5mm", "11 mm", ".40 cal".
_ONLY_A_BORE = re.compile(r"^\.?\d+(?:\.\d+)?\s*(?:mm|cal(?:iber)?)?$", re.IGNORECASE)


def is_vaguer(new: str | None, stored: str | None) -> bool:
    """Whether *new* says less than *stored* about the same cartridge.

    "7mm" against "7x57mm Mauser", ".44" against ".44 Russian", "8x50mmR"
    against "8x50mmR Lebel", ".577" against ".577/450 Martini-Henry": the same
    bore, and the stored answer is the more specific one. Re-reading a title
    often finds only the bore, where the value it would replace came from a
    richer source when the listing was scanned -- and replacing one with the
    other is a loss dressed as a rebuild. See ``reclassify --recompute``.

    A different bore is never "vaguer": ".25 ACP" to ".45 ACP" is a correction.
    """
    if not new or not stored or new == stored:
        return False
    if stored.lower().startswith(new.lower()):
        return True
    return bool(_ONLY_A_BORE.match(new.strip())) and _same_bore(new, stored)


#: Where an inch caliber's leading dot begins an alternative in a pattern:
#: at the start, after ``|``, after a lookbehind of its own (``(?<![a-z])\.38``)
#: or after an opening group -- unless a digit comes
#: just before that group, as in ``7\.5x53(?:\.5)?``, where the dot is the
#: middle of a number on purpose.
_LEADING_DOT = re.compile(r"(^|\||(?<!\d)\((?:\?:)?|\(\?<![^)]*\))\\\.(?!\?)")


@functools.cache
def _not_mid_number(pattern: str) -> re.Pattern[str]:
    """A table pattern, compiled so an inch caliber cannot start mid-number.

    ``.25`` is how a dealer writes the cartridge and ``12.25"`` is how the
    same dealer writes a barrel length, and the table's ``\\.25\\b`` matched
    both: an 18th-century Danish flintlock pistol, "approx. 12.25" round 69
    caliber barrel", was stored as a .25 ACP (2026-10-09). Every alternative
    that opens on a dot now refuses a digit before it. The metric spellings
    begin with their digits -- ``\\b6\\.35`` -- and are not touched.
    """
    return re.compile(_LEADING_DOT.sub(r"\1(?<!\\d)\\.", pattern))


def _first_match(table: tuple[tuple[str, str], ...], text: str) -> str | None:
    """The first caliber in the table whose pattern matches, or None.

    The designations keep their hand-written order rather than competing on
    length, because many of them are "these two words co-occur" rules with an
    unbounded gap -- ``swiss.*rifle``, ``mauser.*8mm`` -- and a rule like that
    matches most of a description. Scored on what it matched, ``swiss.*rifle``
    beat ``\bvetterli\b`` and relabeled five Vetterli and Peabody rifles, which
    state .41 Swiss and 10.4mm in their own titles, as 7.5x55 Swiss.

    So: length decides among the *spellings*, where every pattern is a literal
    cartridge and none can reach; order decides among the designations, where
    the author's sequence is the only thing that can express "try the specific
    firm before the general country".
    """
    for pattern, caliber in table:
        if _not_mid_number(pattern).search(text):
            return caliber
    return None


def _longest_match(table: tuple[tuple[str, str], ...], text: str) -> str | None:
    """The caliber whose pattern matches the *most text*, or None.

    Not the first that matches. These patterns overlap heavily and the shorter
    one is the less specific: a bare ``8mm`` inside "8mm Lebel", a bare ``9mm``
    inside "9mm Mak", ``7.62`` inside "7.62x54R". Taking the first match made
    the table's own order the tie-break, which is how "French Berthier M
    1907/15 - 8mm Lebel" came to be stored as 8mm Mauser.

    The armory's caliber registry has always done this, by sorting its rules
    longest-spelling-first; here the rules are regular expressions rather than
    literals, so the comparison is on what each one actually matched.
    """
    best: tuple[int, str] | None = None
    for pattern, caliber in table:
        match = _not_mid_number(pattern).search(text)
        if match is None:
            continue
        # Counted in letters and digits, not characters, so that a rule
        # allowing a gap between two words -- "Luger ... 7.65" -- scores on the
        # two words rather than on how far apart they happened to be. Scoring
        # the raw span would let a loose rule win on distance alone.
        weight = sum(character.isalnum() for character in match.group(0))
        if best is None or weight > best[0]:
            best = (weight, caliber)
    return best[1] if best else None


def states_a_cartridge(title: str) -> bool:
    """Whether a title names its cartridge outright, rather than implying one."""
    return _stated_cartridge(without_percentages((title or "").lower()), None) is not None


def _stated_cartridge(text: str, named: str | None) -> str | None:
    """The cartridge one piece of text names outright, strongest rule first."""
    found = _longest_match(SPELLED_CARTRIDGES, text)
    if found:
        return found
    hyphenated = _HYPHENATED.search(text)
    if hyphenated:
        return hyphenated.group(0)
    # A bare metric bore is a diameter, not a cartridge. A designation may
    # *refine* it -- 8mm on a Nambu is 8mm Nambu -- but never contradict
    # it: a Colt AR-15 sold as a 9mm carbine is a 9mm.
    bore = _longest_match(WEAK_BORES, text)
    if bore:
        return named if _same_bore(bore, named) else bore
    return None


def extract_caliber(  # noqa: PLR0911, PLR0912 - each branch is one rule class,
    #                     tried in order of how much it is trusted
    title: str,
    description: str | None = None,
) -> str | None:
    """Best-effort caliber for a listing, or ``None`` when there isn't one."""
    title_lower = without_percentages((title or "").lower())
    haystack = without_percentages(f"{title or ''} {description or ''}".lower())
    if not haystack.strip():
        return None

    if _looks_like_accessory(title_lower):
        return None

    # Carcano is settled ahead of everything else: its detailed descriptions
    # routinely mention other calibers in passing, and the generic rules below
    # would happily label one .30-06.
    if "carcano" in haystack:
        return _carcano(haystack)

    # Three passes over two kinds of evidence, weakest last.
    #
    # **The title first, on its own, and only then the description.** Both used
    # to be pooled into one haystack, which made the order of the table decide
    # rather than what the vendor called the thing. A Zastava M83 is titled
    # ".357 Magnum Revolver" and its description says it also chambers .38
    # Special, so all six were stored as .38 Specials with the right answer in
    # every title. A title is where a vendor says what they are selling; a
    # description is where they talk about it.
    #
    # **And a cartridge the listing states beats one a designation implies.**
    # That was the other half, and it was missing: the designation table was
    # consulted before either pass, so "Walther PP" outranked the ".22 LR" in
    # its own title and "AR-15" outranked "9mm Carbine". See MODEL_CARTRIDGES.
    # The title, then the description -- and the whole contest runs inside each
    # of them rather than across both. A bare "9mm" in a title still beats a
    # ".40 S&W" the description mentions in passing, which is the rule this
    # function has followed since the Zastava M83s were found filed under .38
    # Special with ".357 Magnum" in every title.
    # **The designations come from the caliber_designations table when there
    # is one**, and from the constants above when there is not. Same fallback,
    # same reason, as the country and accessory lists.
    from . import designations

    named = enfield_pattern(haystack) or (
        designations.match(haystack)
        if designations.available()
        else _first_match(DESIGNATION_CALIBERS, haystack)
    )
    for text in (title_lower, haystack):
        stated = _stated_cartridge(text, named)
        if stated:
            return stated

    if named:
        return named

    # An unrecognized but well-formed metric caliber -- which is also how a
    # telescopic sight is written, so see _metric_caliber.
    metric = _metric_caliber(haystack)
    if metric:
        return metric

    # A bore stated in words -- ".69 caliber", "18 bore", "10 GA" -- the title
    # first, as everywhere else.
    for text in (title_lower, haystack):
        worded = _worded_bore(text)
        if worded:
            return worded

    # A bore written on its own. Weaker than a named cartridge, so it is tried
    # only once every cartridge rule has declined — but it is still something
    # the listing actually says, which is why it comes before guessing from the
    # maker's name.
    bore = _bare_bore(haystack)
    if bore:
        return bore

    # Last of all, the maker's name — and never for a handgun, whose maker's
    # famous cartridge is not its own.
    if not _names_a_handgun(title_lower):
        for pattern, caliber in MAKER_CALIBERS:
            if re.search(pattern, haystack):
                return caliber
    return None


#: A Model 38 that is not a 91/38. The **Mod. 38** was introduced in 7.35x51mm
#: and the **M91/38** is a shortened 91 in the older 6.5x52mm, so the bare "38"
#: means different cartridges either side of that "91/". Many 7.35 rifles were
#: put back to 6.5 during the war, which is why a cartridge the listing states
#: still wins over the designation.
_CARCANO_M38 = re.compile(r"(?<!91/)(?<!91 / )\b(?:m\.?\s*38|mod(?:el|\.)?\s*38)\b")


def _carcano(haystack: str) -> str:
    """Which of the two Carcano cartridges a listing means.

    A stated cartridge first, either way. Then the designation: a Mod. 38 left
    the factory in 7.35x51mm, and reading it as 6.5x52mm because that is the
    commoner Carcano round is the kind of default that is wrong quietly.
    """
    if "7.35" in haystack:
        return "7.35x51mm Carcano"
    if "6.5" in haystack:
        return "6.5x52mm Carcano"
    return "7.35x51mm Carcano" if _CARCANO_M38.search(haystack) else "6.5x52mm Carcano"


#: A black-powder cartridge named by bore and charge -- ".40-60", ".38-56",
#: ".50-95" -- that the table above does not list by name. Read as written.
#: The leading dot is required: without it "1861-1865" is a war.
_HYPHENATED = re.compile(r"(?<![\w.])\.(\d{2,3})-(\d{2,3})(?![\d.])")

#: A bore stated in words: ".69 caliber", "50 cal", ".40cal". The number may
#: not follow a letter, digit, dot, hyphen or slash, so the "06" of "30-06
#: caliber" is not a bore.
_CALIBER_WORD = re.compile(r"(?<![\w./\-])\.?([1-9]\d{1,2})\s*-?\s*cal(?:ib(?:er|re))?\.?(?![a-z])")

#: The same, the other way round: "IN CALIBER 41", "CAL. 44". Merz Antiques
#: write every listing this way. Not before a hyphen, slash, dot or "x", which
#: would make the number the first half of a cartridge -- "caliber 30-06",
#: "cal. 7.62x39" -- that the table above names properly or not at all.
_CALIBER_WORD_FIRST = re.compile(r"\bcal(?:ib(?:er|re)|\.)?\s*\.?([1-9]\d{1,2})\b(?![\d.\-/x×])")

#: A smoothbore's size: "18 bore", "10 GA", "32 gauge". Not after a slash,
#: which is a condition grade -- "9/10 bore".
_BORE_WORD = re.compile(r"(?<![\w./\-])([4-9]|[12]\d|3[0-2])\s*-?\s*bore\b")
_GAUGE_WORD = re.compile(r"(?<![\w./\-])([1-9]\d?)\s*-?\s*(?:ga|gauge|guage)\b")


def _worded_bore(text: str) -> str | None:
    """A bore the listing states in words rather than as a cartridge's name.

    561 production rifles and pistols had no caliber on 2026-09-29, and about
    230 of them said one this way: muskets at ".69 caliber", fowling pieces at
    "18 bore", a 10-gauge Parker. Weaker than a named cartridge, so it is
    reached only once every cartridge rule has declined.
    """
    if found := _CALIBER_WORD.search(text) or _CALIBER_WORD_FIRST.search(text):
        return f".{found.group(1)}"
    # **Bore and gauge are one measure** -- how many lead balls of the barrel's
    # diameter make a pound -- and a dealer writing British says "16 bore"
    # where an American says "16 gauge": "16 Bore (approximately .65
    # Caliber)", "20 Bore (.61 Caliber)", ".753 Caliber (12-Bore)" in
    # production's own titles. So both are one caliber, named in gauge with the
    # bore spelling as its alias. Until 2026-10-09 "N Bore" was its own caliber
    # wherever nobody had merged it by hand, which split 8 and 16 in two and
    # filed fowling pieces and flintlock pistols away from guns of their size.
    # Not a shotgun-only word for all that: a 22-bore holster pistol and an
    # 8-bore double rifle are measured the same way.
    if found := _GAUGE_WORD.search(text) or _BORE_WORD.search(text):
        return f"{found.group(1)} Gauge"
    return None


def _bare_bore(haystack: str) -> str | None:
    """A bore diameter with no cartridge named after it, in inches or mm."""
    inches = _BARE_BORE.search(haystack)
    if inches:
        return inches.group(0)

    metric = _BARE_METRIC.search(haystack)
    if metric and _METRIC_BORE_RANGE[0] <= float(metric.group(1)) <= _METRIC_BORE_RANGE[1]:
        return f"{metric.group(1)}mm"
    return None


#: A blade, as the thing being sold.
#:
#: Deliberately not "the title contains the word": a third of the listings that
#: mention one are firearms that come with one. Nor is "the listing is not
#: already a rifle" enough of a guard, which is what this rule tried first —
#: "Springfield Model 1884 Trapdoor w/ Ramrod Bayonet" names no word the
#: classifier knows to be a firearm, so under one vendor's category it reads as
#: a rifle and under another's it reached this rule and came back a blade.
#:
#: What actually separates them is "with". A bayonet introduced by "with" or
#: "w/" is what comes in the box; a bayonet named without one is what is for
#: sale. Order matters: "Bayonet with scabbard" is still a bayonet, so only a
#: "with" that appears *before* the word counts.
#: The negative lookahead is not decoration: a bayonet *lug* is a fitting on
#: the rifle's barrel, and "JRA Gallant Rifle ... W/ Comp & Bayonet Lug" and
#: "BM-59 Paratrooper ... Bipod, Bayonet Lug" are both rifles.
_BAYONET = re.compile(r"\bbayonets?\b(?!\s+lugs?\b)", re.I)

#: The other collectible blades, which are filed with the bayonets rather than
#: with the slings and magazines. Surplus Defense sell an SS dagger, an SA
#: dagger and a Japanese Type 98 sword at $550 to $1,500 apiece, and "Other"
#: was the wrong place for them: they are the objects a collector is after,
#: not the kit around one.
#:
#: The lookahead keeps out what hangs off a sword rather than the sword: a
#: knot, a belt, a frog, a hanger, a sling. And like every question in this
#: bucket it is only asked of a listing that is not already a firearm.
_EDGED = re.compile(
    r"\b(?:daggers?|dirks?|swords?|sabres?|sabers?|cutlass(?:es)?)\b"
    # Not what hangs off one, and not Sabre Defence, which makes rifles and
    # whose "Complete Upper Receiver Group" was filed as a blade.
    r"(?!\s+(?:knots?|belts?|frogs?|hangers?|slings?|chains?|defen[cs]e)\b)",
    re.I,
)

#: A vendor section that is bayonets. Like the parts-kit heading, it *proposes*
#: and the listing has to corroborate -- DuPage Trading file bare M8A1
#: scabbards and a fighting knife under theirs, and none of those is a bayonet.
#:
#: What it buys is precedence, not a verdict. ``enrich`` only ever asked the
#: bayonet question about a listing that was already neither a rifle nor a
#: handgun, so a blade whose prose named the gun it fits had been made a rifle
#: before the question came up: "16003 M4 bayonet with M8A1 scabbard ... made
#: to supply to our allies using the M1 and M2 carbines" was filed under
#: Rifles, and 30 more like it. A section that says bayonets is enough to ask
#: the question first instead.
_BAYONET_SECTION = re.compile(r"(?i)\bbayonets?\b")

#: The sheath. On its own it says nothing -- see _is_a_bayonet().
_SCABBARD = re.compile(r"\bscabbards?\b", re.I)

#: The bolt, which a rifle listing names as often to say it is missing.
#: Not the bolt of "bolt action", which names how a rifle works and never a
#: bolt for sale: "RARE SPRINGFIELD 1903 30-06 Bolt Action PROTOTYPE" was filed
#: as a part.
_BOLT = re.compile(r"\bbolts?\b(?![\s-]*action)", re.I)


#: A listing saying what it does *not* come with.
#:
#: "Russian Tula SKS - No Import Marks - Numbers Matching - No Bayonet" is a
#: rifle described by what is missing, and it came back a bayonet: the word was
#: there and nothing looked at the "No" in front of it.
#:
#: The leading \b is load-bearing and not decoration. Without it this matches
#: inside "Carca-no Bayonet", and every Carcano bayonet in the catalog becomes
#: a rifle that has none.
#: Anchored to the end, so it only matches a negation that runs right up to the
#: word it negates. Unanchored, "No Import Marks - Numbers Matching - No
#: Bayonet" found the *first* "No" forty characters earlier and concluded
#: nothing, which is how the rifle that prompted all this stayed a bayonet.
_LACKING = re.compile(
    r"\b(?:no|without|w/o|less|minus|missing|sans|lack(?:s|ing)?)\s+"
    r"(?:a\s+|an\s+|the\s+|its\s+|original\s+)*$",
    re.I,
)


def _lacks(title: str, thing: re.Pattern[str]) -> bool:
    """Whether the title says this listing comes *without* the named thing."""
    return any(_LACKING.search(title[: found.start()]) for found in thing.finditer(title or ""))


#: "w/" gets no trailing \b: there is no word boundary after a slash, so
#: r"\bw/\b" matches nothing at all — which is exactly how the first version of
#: this failed, silently, on the listings it was written for.
#: A bare "w" means "with" only when a space follows it. Without that lookahead
#: it also matches the W of "W+F Bern" — Waffenfabrik Bern — and their K31
#: Pioneer Sawback Bayonet stopped being a bayonet.
_COMES_WITH = re.compile(
    r"(?<!&)\bw/|(?<!&)\bw(?=\s)|\b(?:with|and|plus|incl(?:udes|uding)?)\b", re.I
)

#: More things thrown in, written the way a listing page writes it. A part with
#: this after it is one line of a bundle, and the bundle is the firearm.
_BUNDLED_WITH_MORE = re.compile(r"[+&]|\b(?:with|plus|incl(?:udes|uding)?|free)\b", re.I)

#: Passed to _is_the_head_noun by the magazine rule alone. See the `also`
#: parameter there for why it is not in the shared vocabulary.
_MAGAZINE = re.compile(r"magazines?", re.I)

#: A parts kit, which is the one non-firearm category worth carrying: it is a
#: whole firearm minus the serialized part, and people watch for them the way
#: they watch for rifles. The vendor's own section name is the better signal
#: where there is one — Royal Tiger files them under "Parts Kit" — and the
#: title carries it otherwise.
_PARTS_KIT = re.compile(r"\bparts?\s+kits?\b", re.I)

#: Kits that are not a disassembled firearm. Removed from the text before the
#: parts-kit test rather than merely vetoing it, so "1911 Auto Repair Parts
#: Kit" is disqualified while a genuine "Parts Kit" elsewhere in the same title
#: would still count.
_NOT_THIS_KIND_OF_KIT = re.compile(
    r"\b(?:clean(?:ing)?|service|servicing|repair|maintenance|tool|spare|nipple"
    r"|care|starter|conversion|cleaning\s+rod)\s+(?:parts\s+)?kits?\b",
    re.I,
)

#: A receiver that has been cut apart, which is a parts kit whatever the law
#: calls it. The site's owner asked for this explicitly: a torch-cut ZB37
#: receiver is the remains of a machine gun, and nobody watching for a rifle
#: wants one in the results.
#:
#: Every word here is anchored, because "cut" is a minefield in this catalog.
#: It sits inside *conse-cut-ive*, which would have taken a pair of consecutive
#: serial-numbered Lugers; "CNC Billet Cut" is how a receiver was machined;
#: and a "Cutaway" or "Cutdown" rifle is a rifle -- the first a factory
#: teaching aid, the second simply shortened. \bcut\b matches none of those
#: three, and the qualifiers in front of it rule out the fourth.
#:
#: A bare "cut receiver" was tried and taken straight back out. JRA sell a
#: BM-59 and a BM-62 built on a "New Steel Billet Cut Receiver" -- a receiver
#: freshly machined out of billet, which is the opposite of a demilled one and
#: reads identically. Only the destructive qualifiers are kept.
_DEMILLED = re.compile(
    r"\b(?:torch|saw|flame|plasma|acetylene)[\s-]*cut\b"
    r"|\bcut[\s-]*(?:up|apart)\b"
    r"|\bde-?mil(?:led|itari[sz]ed)?\b",
    re.I,
)

#: A muzzleloader sold as a kit to build. It belongs with the parts kits for
#: the same reason they do: it is a whole gun that is not yet a gun, and
#: somebody watching for a finished 1861 Springfield does not want one in the
#: results.
#:
#: Muzzleloader words specifically, and not the gun nouns. "Pistol Kits" and
#: "Revolver Kits" are a surplus dealer's own way of advertising handguns --
#: "CZ 50/70 PISTOL KITS", "MAUSER C96 PISTOL KITS" -- and reading those as
#: kits to build turns three listings of handguns into boxes of parts. Nobody
#: writes "flintlock" or "sidelock" about a finished gun they are selling as a
#: gun; the words only turn up on the kits.
_MUZZLELOADER = re.compile(
    r"\b(?:flintlock|percussion|matchlock|caplock|sidelock|musket"
    r"|muzzle\s?load(?:er|ing|ers)?|black\s?powder)\b",
    re.I,
)

#: What is being sold as a kit, or a kit of something else entirely. A
#: flintlock rifle offered *with* a cleaning kit is a rifle.
_KIT = re.compile(r"\bkits?\b", re.I)
_KIT_OF_SOMETHING_ELSE = re.compile(
    r"\b(?:cleaning|clean|spare|repair|tool|nipple|maintenance|care|starter)\s+$", re.I
)


def _is_a_bayonet(title: str, description: str | None = None, filed_as_edged: bool = False) -> bool:
    found = _BAYONET.search(title or "")
    if found is None and _EDGED.search(title or "") and not _lacks(title, _EDGED):
        return True
    if found is None:
        # A scabbard is the bayonet's sheath and belongs with them -- but the
        # word alone will not do it, because a scabbard is also what a rifle
        # rides in: "U.S. WWII M1 Carbine Leather Scabbard Holster" is a case
        # for the carbine. So the listing has to say bayonet somewhere.
        #
        # The description is read here and nowhere else in this module, and it
        # is safe for one reason: enrich() only asks this about a listing that
        # is already neither a rifle nor a handgun, so prose mentioning a
        # bayonet cannot take a rifle away from the rifles.
        return bool(_SCABBARD.search(title or "") and _BAYONET.search(description or ""))
    if _lacks(title, _BAYONET):
        return False
    if filed_as_edged:
        # The _COMES_WITH guard exists to stop "rifle w/ bayonet" being read as
        # a bayonet. Inside a section that sells bayonets it reads the other
        # way round: "GERMANY K98 W/BAYONET&SHEATH" at $200 is a K98 bayonet
        # with its sheath, not a rifle.
        return True
    return _COMES_WITH.search(title[: found.start()]) is None


#: A section that says its stock is a department trade-in.
#:
#: **Read off what the vendor says, never off the gun.** Police surplus is a
#: fact about where a gun came from: a PD Trade Glock 22 is mechanically the
#: same object as any other Glock 22, and nothing distinguishes it except the
#: vendor saying so. That is the opposite of how parts kits work -- there the
#: section over-claimed and the listing has to corroborate. The section is the
#: usual place they say it; the title is the other, for a vendor with no such
#: section -- see _POLICE_SURPLUS_TITLE.
#:
#: Written to match how these sections are actually named: "Police Trade-In
#: Pistols", "Law Enforcement Trade-Ins", "PD Trade Rifles", "Agency Trade-In".
_POLICE_SURPLUS_CATEGORY = re.compile(
    r"\b(?:police|law\s+enforcement|agency|department|duty|LE|PD)\b[\s\-]*"
    r"(?:surplus|trade[\s\-]?ins?)|\btrade[\s\-]?ins?\b[\s\-]*(?:firearms?|pistols?|"
    r"rifles?|shotguns?|guns?)",
    re.I,
)


#: The same claim made in the listing's own title, which a vendor without a
#: trade-in section writes instead: Madison Guns' "Police Trade In Glock 22 Gen
#: 4", Classic Firearms' "Law Enforcement Used Turn-In". Still the vendor
#: saying where the gun came from -- which is the whole of the evidence, see
#: above -- and never a police *marking*, which a Swiss police Luger or a Colt
#: Police Positive carries without having been traded in by anybody.
_POLICE_SURPLUS_TITLE = re.compile(
    r"\b(?:police|law\s+enforcement|agency|department|LEO?|PD)\b[\s\-]*(?:used[\s\-]+)?"
    r"(?:surplus|trade[\s\-]?ins?|turn[\s\-]?ins?)\b|\bPD\s+trade\b",
    re.I,
)


def _is_police_surplus(category: str | None, *, is_firearm: bool, title: str = "") -> bool:
    """Whether this listing is a department trade-in.

    Two conditions, and the second is what keeps the bucket useful. The section
    has to say so -- see :data:`_POLICE_SURPLUS_CATEGORY` -- **and the listing
    has to be a firearm**. These sections are not pure: Officer Store shelve
    used Glock magazines among the pistols, and Recoil Gun Works file Federal
    HST and Speer Gold Dot on the parent page above theirs. A magazine from a
    police trade-in section is an accessory, and belongs where every other
    accessory in this catalog goes.
    """
    return is_firearm and bool(
        _POLICE_SURPLUS_CATEGORY.search(category or "") or _POLICE_SURPLUS_TITLE.search(title)
    )


def _is_a_parts_kit(title: str, category: str | None, description: str | None = None) -> bool:
    """A whole firearm minus its serialized part -- and nothing else.

    The vendor's section used to be enough on its own, and it is not. Measured
    against the live parts-kit sections of two shops: CO Gun Sales file a $9.99
    cleaning kit, a $24.95 service kit and a gas block under theirs, and SARCO's
    "Parts & Kits" is 465 items of solenoids, sears, extractors and springs.
    Believing the heading would import exactly the recoil springs the rule
    exists to keep out, and at a scale that swamps the firearms.

    So a section heading proposes and the listing has to corroborate: it must
    say "kit" somewhere of its own. That is what tells a Royal Tiger ZB37 parts
    kit from the M3 Tripod Mount and the Zeiss periscope filed beside it, both
    of which were parts kits until this existed.
    """
    title = title or ""
    if _DEMILLED.search(title) or _is_a_muzzleloader_kit(title):
        return True
    # A cleaning, service or repair kit is a kit and is not this one.
    without = _NOT_THIS_KIND_OF_KIT.sub(" ", title)
    if _PARTS_KIT.search(without):
        return True
    if _KIT.search(title) and not _KIT.search(without):
        # The title's only kit is one of those, and that settles it whatever
        # the section says and whatever the prose does. A "K31 Swiss Military
        # Issue Service Kit" describes itself with the word "kit" five more
        # times, and every one of them used to corroborate the heading.
        return False
    if _PARTS_KIT.search(category or ""):
        text = f"{title} {description or ''}"
        # A demilled part is a parts kit, and the prose is where a dealer says
        # so: CO Gun Sales title two FAL front ends "Front Stub w Barrel" and
        # only the description calls them de-milled. Read here rather than
        # above because the section heading is what makes it safe to.
        if _DEMILLED.search(text):
            return True
        return bool(_KIT.search(_NOT_THIS_KIND_OF_KIT.sub(" ", text)))
    return False


def _is_a_muzzleloader_kit(title: str) -> bool:
    """A muzzleloader offered as a kit to build rather than a gun to shoot."""
    if not _MUZZLELOADER.search(title):
        return False
    return any(
        not _KIT_OF_SOMETHING_ELSE.search(title[: found.start()]) for found in _KIT.finditer(title)
    )


#: The nouns that name a kind of gun outright, split the way the browse filter
#: splits them. Deliberately not the model designations: those live in
#: RIFLE_PATTERNS and PISTOL_PATTERNS and are the thing being checked.
_LONG_GUN_NOUN = re.compile(
    r"\b(?:rifles?|carbines?|muskets?|shotguns?|machine\s?guns?|combination\s+guns?)\b", re.I
)
_HANDGUN_NOUN = re.compile(r"\b(?:pistols?|revolvers?|handguns?)\b", re.I)


def stated_kind(title: str) -> str | None:
    """What the title's own words say it is: "rifle", "handgun", or nothing.

    Only when they settle it. A title naming both -- "Percussion Pistol
    Carbine" -- and a title naming neither both return None, because in
    either case the words are not an answer.

    This exists for the armory to check itself against. A model designation is
    not unique: "Model 1911" is a Colt and a Schmidt-Rubin, "Model 1917" is a
    Colt revolver and an Enfield rifle, "Model 1873" is a Winchester and a
    Colt. When a matched model disagrees with what the listing plainly says,
    the match is wrong -- not merely its kind, but its caliber and its maker
    too -- and it has to be discarded rather than trusted.
    """
    title_lower = (title or "").lower()
    # The nouns first, and they are authoritative. RIFLE_PATTERNS and
    # PISTOL_PATTERNS carry model designations as well as nouns, and a
    # designation is exactly what is in dispute here: "COLT MODEL 1917
    # REVOLVER" matches the rifle list on "model 1917" and the pistol list on
    # "revolver", which read as ambiguous and settled nothing -- when the
    # listing could hardly be plainer.
    if _HANDGUN_NOUN.search(title_lower) and not _LONG_GUN_NOUN.search(title_lower):
        return "handgun"
    if _LONG_GUN_NOUN.search(title_lower) and not _HANDGUN_NOUN.search(title_lower):
        return "rifle"

    # No noun, or both. Fall back to the full vocabulary, which still answers
    # for a title that names only a model: "Schmidt Rubin Model 1911 with
    # Matching Bayonet" says rifle by way of Schmidt-Rubin and nothing else.
    rifle_hits = [pattern for pattern in RIFLE_PATTERNS if re.search(pattern, title_lower)]
    pistol = any(re.search(pattern, title_lower) for pattern in PISTOL_PATTERNS)

    # ...but a maker who built both has not said anything, and here that
    # matters more than anywhere else. RIFLE_PATTERNS carries `\bmauser\b`
    # because on a surplus catalog the name usually is a rifle -- a useful bias
    # when the question is "what shall we call this", and the wrong one when
    # the question is "did the seller contradict the armory". 787 titles were
    # decided by that word alone with no type noun anywhere in them, and 230 of
    # those are handguns: Model 1914s, HScs, M1910s. Each one made
    # _contradicted throw away a correct model match -- not just its kind but
    # its caliber and its maker too -- so Mauser pocket pistols came back
    # carrying no model at all, or a looser row that happened to state nothing.
    #
    # _break_the_tie already refuses to let these outvote a model designation.
    # This is the same rule at the other end: unopposed is not the same as
    # decisive, and "the title does not say" is the honest answer.
    if rifle_hits and all(hit in _AMBIGUOUS_MAKERS for hit in rifle_hits):
        rifle_hits = []

    rifle = bool(rifle_hits)
    if rifle == pistol:
        return None
    return "rifle" if rifle else "handgun"


def _names_a_handgun(title_lower: str) -> bool:
    """Whether the title says outright, or by designation, that this is one."""
    known = _known_designation(title_lower)
    if known is not None:
        return known[1]
    return any(re.search(pattern, title_lower) for pattern in PISTOL_PATTERNS)


# ---------------------------------------------------------------------------
# Rifle / pistol classification
# ---------------------------------------------------------------------------
# Listings that mention a firearm but are really parts or accessories.
NON_FIREARM_PATTERNS = (
    r"holster\s+for.*pistol",
    r"\bammo\b",
    r"\bpistol\s+grip\b",
    r"\bstock\s+set\b",
    r"\bbutt\s?stocks?\b",
    # A parts kit is parts, whatever it is a kit for. The dealer files every
    # one of them under parts and accessories, including the ones priced like
    # a rifle: an Ethiopian Gafat AK kit at $449 is still a box of parts.
    # A kit named for a *handgun* -- "Revolver Kits", "Pistol Kits" -- is the
    # dealer's own way of selling a handgun, and is deliberately not caught
    # here; only the literal phrase "parts kit" is.
    r"\bparts\s*kits?\b",
    r"\bcleaning\s+kit\b",
    # A blank-firing adapter is a muzzle plug for training, never a gun:
    # Zastava Arms USA's "Zastava AK Blank Firing Adapter (Yugoslav Military
    # Surplus) For 7.62x39 AK-47 Rifles", $11.99, read as a rifle because
    # "adapter" is in no vocabulary and "Rifles" closes the title. Not when the
    # title says the gun comes with one. 2026-12-03.
    r"^(?!.*\b(?:w/|with)\s*(?:an?\s+)?blank).*\bblank[\s-]*firing\s+adapters?\b",
    # Inert rounds, sold for display and for function-checking, are handled by
    # _DEACTIVATED rather than here. That test outranks the vendor's category,
    # which this one does not, and it exempts a gun that has merely been made
    # safe -- an inert M2HB display is still an M2HB.
    r"\bwinter\s+trigger\b",
    r"\bscope\s+mount\b",
    r"\bfurniture\s+set\b",
    r"\bmonte\s+carlo\s+stock\b",
    r"\bhandguard\s+for\b",
    r"\brifle\s+bolts?\b",
    r"\bmanuals?\b",
)

# The common nouns take an optional plural. A word boundary after
# "rifle" does not match "rifles", so the singular-only patterns missed
# every title that named more than one — which on a dealer's catalog is
# most of them ("1893 SPANISH MAUSER LONG RIFLES", "10 PISTOLS").
# Model names are left singular: nobody writes "SKSs" or "C96s".
RIFLE_PATTERNS = (
    r"\brifles?\b",
    r"\bcarbines?\b",
    # The action, used as the name of the gun: "Springfield Model 1884
    # Trapdoor w/ Ramrod Bayonet" says nothing else that names a firearm, so
    # under one vendor's category it read as a rifle and under another's it
    # read as neither — and then as a bayonet.
    r"\btrap\s?door\b",
    r"\bgarand\b",
    r"\bsks\b",
    r"\bak-?\d{2}\b",
    r"\bak\b(?!\d)",
    r"\bar-?15\b",
    # Smith & Wesson's and Colt's own names for their AR-15s, which a title
    # can carry without saying rifle: "USED M&P15X 5.56 NATO 16IN TROY QUAD
    # RAIL", "Colt SPORTER LIGHTWEIGHT 16\" BBL .223, Police Trade".
    r"\bm&p\s*-?\s*15",
    r"\bcolt\s+(?:ar-?15\s+)?sporter\b",
    # Police trade-in shelves name the gun by its model and nothing else:
    # "Agency Trade-In Colt AR6721", "Sig Sauer 516 Gen 2 10.3\" SBR",
    # "Bushmaster XM15-E2S", "LRP-07 .308WIN". An SBR is a short-barreled rifle.
    r"\bsbr\b",
    r"\bxm-?15\b",
    r"\bcolt\s+(?:ar|le|cr)-?\d{4}\b",
    r"\blrp-?07\b",
    # And the shotguns the same shelves carry by name alone.
    r"\bsupernova\b",
    r"\busas-?12\b",
    r"\bk\.?98\b",
    r"\bkar\.?98\b",
    r"\benfield\b",
    r"\bmosin\b",
    r"\bcarcano\b",
    r"\bgewehr\b",
    r"\barisaka\b",
    r"\barisika\b",  # as OCR and dealers both spell it
    r"\bvetterli\b",
    r"\bschmidt.?rubin\b",
    r"\bvz\.?\s?24\b",
    r"\bgahendra\b",
    r"\bmartini\b",
    # Mauser made the C96 pistol as well, but on a surplus catalog the name
    # means a rifle unless something else in the title says otherwise — and
    # when it does, the leading-word tie-break below settles it.
    r"\bmauser\b",
    r"\bgew\s*\d+\b",
    r"\bmas\s*49\b",
    r"\bberthier\b",
    r"\bmannlicher\b",
    r"\bvetterli\b",
    r"\bkropatschek\b",
    r"\bfusil\s+gras\b",
    r"\bbreda\b",
    r"\bzb\s*\d+\b",
    r"\bm1919\b",
    r"\bmg\s*34\b",
    r"\baa\s*52\b",
    r"\bpsl\b",
    r"\barisaka\b",
    r"\bmusket\b",
    r"\bschmidt-?rubin\b",
    r"\bmodel\s+1917\b",
    r"\bg1911\b",
    r"\bshotgun\b",
    r"\bmauser\s+rifle\b",
    # --- Long guns a collector's dealer names by model alone ---------------
    #
    # Legacy Collectibles, CO Gun Sales and Centerfire Systems title a listing
    # the way the trade speaks: "ANIB FN SCAR 16S - Desert Camo", "Like-New
    # DSA SA 58 FALO", "Winchester Model 1873, .44-40 - 1882 mfg". Not one of
    # those says "rifle" anywhere, and without the model there was nothing in
    # the title to read, so every one of them was filed under parts and
    # accessories at four figures.
    #
    # Models, not makers: Colt, Winchester, Remington, Springfield, Beretta
    # and CZ all build both, so a bare maker decides nothing.
    r"\bscar\s?1[67]\w?\b",
    r"\bgalil\b",
    r"\bcetme\b",
    r"\bm1a\b",
    r"\bsp1\b",
    r"\bhbar\b",
    r"\bakm\b",
    # The Romanian SAR-1, -2 and -3, and only those: "sar-?\d" also took
    # Sarsilmaz's SAR9, a pistol, and every SAR9 listing then contradicted its
    # own model and matched nothing (2026-11-03).
    r"\bsar-?[1-3]\b",
    r"\bfalo?\b|\bsa\s?58\b",
    r"\bdraco\b",
    r"\bbren\b",
    r"\blebel\b",
    r"\bk\.?31\b|\bkar\s?31\b",
    r"\bstutzer\b",
    r"\bmas\s?mle\b",
    r"\bwinchester\s+(?:model\s+)?\d{2,4}\b",
    r"\bremington\s+(?:model\s+)?7\d{3}\b",
    r"\bmodel\s+1903\b|\b1903a\d\b",
    # A drilling and a combination gun are one gun with rifle and shotgun
    # barrels; a fowling piece and a blunderbuss are the older words for the
    # same class. All long guns, all filed here.
    # A machine gun is a long gun, and IMA sell deactivated ones at four
    # figures. There is no separate bucket for them, and "rifles" is where a
    # collector looks.
    r"\bmachine\s?guns?\b",
    r"\bdrilling\b",
    r"\bcombination\s+gun\b",
    r"\bfowling\s+piece\b",
    r"\bblunderbuss\b",
    # A gauge is a shotgun bore, and only a shotgun has one. Reached only
    # after the ammunition vetoes, so a box of shells does not come through
    # here as a firearm.
    r"\b(?:12|16|20|28|410)\s*(?:ga\b|gauge\b)",
)

PISTOL_PATTERNS = (
    r"\bpistols?\b",
    r"\brevolvers?\b",
    r"\bhandguns?\b",
    r"\bluger\b",
    r"\bmakarov\b",
    r"\bwalther\s+p\w*\b",
    r"\bberetta\s+(?:model\s+)?m?19\d{2}\b",
    # Colt's own name for their pocket automatics, and the thing that settles
    # a title like "Boxed 1921 Colt Model 1903 Pocket Hammerless". Without it
    # that reads as a *rifle*: "model 1903" is on the rifle list because the
    # Springfield is, no handgun word appears, and the vote is one-nil. The
    # armory then discards its own correct Colt match as contradicted and the
    # pistol is filed under Rifles.
    #
    # Listed as a designation rather than a noun, which is what it is -- so it
    # ties with the rifle reading rather than beating it, and a tie is
    # `stated_kind` returning None. That is the honest answer for a title
    # naming two things, and it is enough: an undecided title no longer
    # overrules the armory.
    r"\bpocket\s+hammer(?:less)?\b",
    # German for pistol, as the Wehrmacht designated what it adopted: National
    # Armory's "1941 FN Browning Hi-Power WWII German Occupation Pistole
    # 640(b) 9mm Holster" said it in no word this knew. Production's twelve
    # "Pistole" titles were all pistols already, by other words (2026-12-03).
    # "Hi-Power" itself was tried and left out: it promoted "FN / Browning P35
    # Hi Power Black Plastic Grips, Late War", $75, to a pistol.
    r"\bpistole\b",
    r"\b(?:vz|cz)\s*[57]0\b",
    r"\btokarev\b",
    # Ruger's .22 target pistols, which a title names without saying pistol --
    # and in .22 LR, which the last-resort caliber rule reads as a rifle.
    # "Ruger" right before the mark, so the M77 Mark II rifle does not match.
    r"\b22/45\b",
    # Service pistols named by model alone on police trade-in shelves: "Sig
    # Sauer P320 Full Size", "HK VP9 w/Night Sights", "M&P 9 Full Size",
    # "G43X With Trijicon RMRcc". The M&P needs its caliber after it, or the
    # M&P15 rifle would match.
    r"\bsig(?:\s+sauer)?\s+p\d{3}\b",
    r"\bvp(?:9|40)\b",
    r"\bm&p\s*(?:9|40|45)\b",
    r"\bg(?:17|19|19x|20|21|22|23|26|27|43|43x|45|47|48)\b",
    r"\brug[ae]r\s+(?:mk|mark)\s*(?:i{1,3}|iv|[1-4])\b",
    # The revolver and pocket-pistol cartridges, which were missing entirely --
    # and _kind_from_caliber falls back to *rifle*, so every one of them was
    # read as a long gun when nothing else in the title settled it. An H&R
    # Safety Hammerless in .38 S&W has no noun a pattern can use.
    r"\b\.?38\s*s&w\b",
    r"\b\.?38-200\b",
    r"\b\.?38\s*(?:long\s*)?colt\b",
    r"\b\.?32\s*s&w\b",
    r"\b\.?32\s*colt\b",
    r"\b\.?320\b",
    r"\b\.?25\s*acp\b",
    r"\b\.?30\s*(?:luger|mauser)\b",
    r"\b\.?44\s*(?:russian|colt)\b",
    r"\b\.?45[25]?\s*(?:webley|colt)\b",
    r"\b\.?45[0-9]\b",
    r"\b\.?442\b",
    r"\b\.?476\b",
    r"\b\.?41\s*(?:rf|colt)\b",
    r"\b7\.6[35]\s*mm\s*mauser\b",
    r"\bnambu\b",
    r"\bpinfire\b",
    r"\bteat-?fire\b",
    r"\btt-?33\b",
    r"\bcolt\s+1911\b",
    # Colt's Police Positive, written "Colt PP" on a dealer's flyer. Without
    # this the frames read as neither rifle nor pistol.
    r"\bcolt\s+p\.?\s?p\.?\b",
    r"\bpolice\s+positive\b",
    r"\bbroomhandle\b",
    r"\bc96\b",
    r"\bmauser\s+pistol\b",
    r"\bwebley\b",
    r"\bflare\s+pistol\b",
    r"\bskorpion\b",
    r"\bvigneron\b",
    r"\bnagant\s+revolver\b",
    # --- Handguns named by model alone, for the same reason -----------------
    r"\bglock\b",
    r"\bkimber\b",
    r"\bh&?k\s?\d+\b",
    r"\bxdm\b|\bxd-?s\b",
    r"\bwalther\s+model\s+\d+\b",
    r"\bmanurhin\b",
    r"\bintratec\b|\bab-?10\b",
    r"\btanfoglio\b|\bgt-?27\b",
    r"\bhammerli\b.{0,30}\bmodel\s+\d+\b",
    r"\bp\.?210\b",
    r"\bp\.?38\b",
    r"\bbrowning\s+m19\d\d\b",
    r"\bcz\s*(?:model\s*)?(?:27|38|46|50|52|75|82|83|85)\b",
    r"\batlas\s+gunworks\b",
    r"\bap-?5\b",
    # The German service revolvers, whose name is the word: a Reichsrevolver
    # is a revolver and nothing else is called one.
    r"\breichsrevolver\b",
    r"\bsmith\s*(?:&|and)\s*wesson\s+model\b",
    r"\bpepperbox\b",
    r"\bderringer\b",
    r"\bsingle\s+action\s+army\b|\bsaa\b",
)

# Calibers that only ever appear in handguns. Anchored so "9mm" does not match
# inside "7.62x39mm".
PISTOL_CALIBERS = (
    r"\b\.?32\s*acp\b",
    r"\b\.?380\b|\b\.?380\s*(?:acp|auto)",
    r"\b9\s*mm\b",
    r"\b9x18\b",
    r"\b9x19\b",
    r"\b\.?45\s*acp\b",
    r"\b\.?38\s*special\b",
    r"\b\.?38\s*super\b",
    r"\b\.?357\b",
    r"\b\.?44\b",
    r"\bflare\b",
    r"\bluger\b",
    r"\bmakarov\b",
    r"\btokarev\b",
)

#: Below this price a listing is a part or an accessory, whatever it is called.
#: A $25 "Mosin Nagant rifle" is a book, a toy or a mislabelled part.
MIN_FIREARM_PRICE = 70.0

#: ...with one exception. A frame or a receiver *is* the firearm — it is the
#: serialized part, and it is what the law regulates — so a cheap one is a
#: handgun or a rifle in a way that a cheap sling is not. Without this a
#: dealer's "COLT PP .38 FRAMES" at $29 came back as neither.
#: A barreled receiver is the same thing again: the serialized part with a
#: barrel on it. Dealers write it "BBL REC", "bbl action" or in full.
_FRAME_PATTERN = re.compile(
    r"\b(?:frames?|receivers?|bbl\.?\s*rec\.?|bbl\.?\s*action|barrell?ed\s+(?:receiver|action))\b",
    re.I,
)

#: A title that says outright what it is selling also outranks the floor. The
#: floor exists to keep slings and pouches out of the firearm filters, and it
#: should not be deciding against a listing headed "WW2 RUSSIAN 91/30 RIFLES" —
#: on a flyer read by OCR the *price* is the least reliable field on the page,
#: and using it to overrule the plainest statement of what something is had
#: excluded five genuine firearms from one page.
#: The words a listing uses to say outright what it is, as opposed to the
#: maker and model names that only imply it.
_RIFLE_NOUN = re.compile(r"\b(?:rifles?|carbines?|muskets?|shotguns?)\b", re.I)

#: Makers who built both, so their name alone settles nothing. A C96 is a
#: Mauser and a handgun; without this the maker outvoted the model and the
#: broomhandle came back a rifle.
#:
#: Each was measured over the catalog before being added: the count is titles
#: this word decides on its own, with no type noun anywhere and nothing on the
#: pistol list, and the handguns among them.
#:
#: ===============  ======  ========
#: word             decides handguns
#: ===============  ======  ========
#: mauser              787       230
#: enfield              61        10
#: mannlicher           27         2
#: ===============  ======  ========
#:
#: **Only Mauser is here, and Enfield and Mannlicher were tried and backed
#: out.** Both are genuinely ambiguous -- the No.2 Mk I is the British service
#: revolver, the Mannlicher M1894 a blow-forward pistol -- but adding them
#: changed not one model match in the whole catalog, because the eight
#: unmatched Enfield revolvers have no armory row to match in the first place.
#: The cost was real: `\benfield\b` is the only rifle signal in "British
#: Enfield No.4 Mk.I .303", so 51 Lee-Enfield titles stopped saying "rifle"
#: and `_contradicted` lost its guard on them. Zero benefit for a real cost is
#: not a trade. Those revolvers want a model row, not a classifier change.
_AMBIGUOUS_MAKERS = (r"\bmauser\b",)

#: "gun" on its own is deliberately absent -- a prop gun, a gun cleaning kit
#: and a gun sling are all named with it -- but the compounds that can only be
#: a firearm are here.
_NAMES_A_FIREARM = re.compile(
    r"\b(?:rifles?|carbines?|muskets?|pistols?|revolvers?|handguns?|shotguns?"
    r"|machine\s?guns?|combination\s+guns?|flintlocks?|matchlocks?|wheel\s?locks?)\b",
    re.I,
)

#: The introducers that join two names rather than attach a part to a product.
#: "Garand *and* Springfield Scabbard" is one scabbard that fits two rifles;
#: "K98 Rifle *with* Bayonet" is a rifle that comes with one.
_JOINING_INTRO = re.compile(r"(?:and|&|,|plus)", re.I)

#: ...unless the listing says it has none. "Parts kit, no frame" is precisely
#: the thing that is *not* a firearm.
_NO_FRAME_PATTERN = re.compile(
    r"\b(?:no|without|less|minus|w/?o)\s+(?:the\s+)?(?:frames?|receivers?)\b", re.I
)


#: Category names that state the firearm type outright.
# "shotguns?" belongs here and was missing. The browse filter's split is long
# gun against handgun, not rifle against everything, and FirearmKind.SHOTGUN
# reports is_long_gun -- so a dealer's "Shotguns" section was the one type
# heading the classifier could read and did nothing with. SARCO file 73 of them
# there.
_CATEGORY_RIFLE = re.compile(r"\b(?:rifles?|carbines?|muskets?|shotguns?|long\s*guns?)\b", re.I)
_CATEGORY_PISTOL = re.compile(r"\b(?:hand\s*guns?|pistols?|revolvers?|sidearms?)\b", re.I)

#: A section that says "these are guns" without saying which kind. Read only
#: as a last resort -- see the end of classify_firearm().
_CATEGORY_FIREARM = re.compile(
    # And the curio-and-relic sections, which are a firearms license's own
    # category: Joe Salter's and Checkpoint Charlie's "Curio & Relic" and
    # Centerfire's "C&R Eligible" hold guns, and an S&W Model 10-5 or an Inglis
    # Hi Power naming no gun noun fell through to accessories there.
    r"\b(?:firearms?|guns?|curio\s*(?:&|and)\s*relics?)\b|\bc\s*&\s*r\b"
    # A muzzleloading shop's sections: Muzzle-Loaders.com's "Traditional
    # Muzzleloaders", Comer's Gunworks' "Black Powder Weapons". Not a bare
    # "weapons", which is also how a shop files its knives.
    r"|\bmuzzle[\s-]?loaders?\b|\bblack[\s-]?powder\s+(?:weapons?|arms|guns?|firearms?)\b",
    re.I,
)


#: Registered and trademark signs, which shops put inside model names.
_TRADEMARKS = re.compile(r"[®™©]")

#: A category that is *only* a type word, with nothing else in it.
#:
#: The distinction this draws is between a section and a collection. SARCO's
#: "Pistols" holds pistols; IMA-USA's "M1 Garand & U.S. Rifles" holds anything
#: to do with an M1 Garand, slings and bayonets included -- which is why the
#: accessory vetoes outrank kind_from_category in general. A bare type word is
#: the case where they should not.
_CATEGORY_IS_ONLY_A_TYPE = re.compile(
    # "hand guns" spaced, the same way "long guns" already was. Legacy
    # Collectibles name their two catalog sections "Hand Guns" and "Long Guns",
    # and without the space six of their listings read as accessories on the
    # strength of a word in the title -- a Radom VIS 35 "Red Grips", a PPK rig
    # "W/ SS Mags", an M1911A1 "Documented In Clawson Book".
    r"^\s*(?:hand\s*guns?|pistols?|revolvers?|rifles?|carbines?|shotguns?|muskets?"
    r"|long\s*guns?)\s*$",
    re.I,
)


def kind_from_category(category: str | None) -> tuple[bool, bool] | None:
    """Read the firearm type off the vendor's own category, when it says one.

    A dealer who files a listing under "Handguns" has told us something no
    heuristic can reliably infer from a title like "BELGIAN Model 1910/22
    Browning" — which reads as neither a rifle nor a pistol to a pattern
    matcher, and is a pistol.

    Returns ``None`` when the category is missing, says nothing about type
    ("Antique", "Deal of the Day", "Shop All"), or contradicts itself, leaving
    the decision to the heuristics.
    """
    if not category:
        return None
    rifle = bool(_CATEGORY_RIFLE.search(category))
    pistol = bool(_CATEGORY_PISTOL.search(category))
    if rifle == pistol:
        return None
    return (rifle, pistol)


#: Things sold both on their own and bundled with a firearm. Whether the
#: listing is one or the other is decided by which is named first.
_BUNDLED_ACCESSORY = re.compile(
    # "barrel" is here rather than among the outright vetoes because whether it
    # decides anything depends on what came before it: a bare "AK47 16in
    # Chrome Lined Barrel" is a part, while a "Berthier barreled action,
    # shortened barrel" is a firearm that happens to mention its own barrel.
    # The order rule below tells the two apart. Note \bbarrels?\b does not
    # match "barreled", so a barreled action is never read as a loose barrel.
    #
    # "magazine" is spelled out in full and "mag" is deliberately not accepted:
    # ".44 Mag" is a cartridge and "Mag Fed Shotgun" is a shotgun, and both
    # would lead this rule straight past the firearm they are describing.
    r"\b(?:slings?|pouch(?:es)?|scabbards?|holsters?|bandoliers?|cleaning\s+kits?|"
    r"stripper\s+clips?|barrels?|handguards?|magazines?)\b",
    re.I,
)


#: Every way a title can name the firearm itself — the plain nouns above, and
#: the models that are used as nouns in their own right.
#:
#: Used only for the adjacency test below, never for the "which came first"
#: test. That distinction is load-bearing: teaching the order rule that "AK47"
#: names a firearm made "AK47 / AKM 16in Chrome Lined Barrels" a rifle, because
#: the AK47 is named before the barrels. It is not a rifle — it is a box of
#: barrels, and the AK47 is only saying what they fit.
_NAMES_A_FIREARM_OR_MODEL = re.compile(
    "|".join(
        [_NAMES_A_FIREARM.pattern]
        + [f"(?:{pattern})" for pattern in (*PISTOL_PATTERNS, *RIFLE_PATTERNS)]
    ),
    re.I,
)


#: Words that mark the accessory as this gun's own rather than as the product.
#:
#: A collector writes "matching" to mean the serial numbers agree, which is a
#: claim about a firearm that has the part, not an offer of the part. Anchored
#: to sit immediately before the accessory word so it cannot reach across a
#: whole title.
_BELONGS_TO_THE_GUN = re.compile(
    r"\b(?:matching|numbers[- ]matching|all[- ]matching|its|original|correct)\s+$", re.I
)


#: An accessory named at the end and then said to be included: "Trainer Rifle,
#: .22 Long Rifle, 5 round magazine included". The rifle is the product.
#: Two nouns that can only name an accessory together, whatever comes after.
#: The head-noun rule needs nothing firearm-shaped to follow, which a title
#: like "BAR Magazine Belt - Browning Automatic Rifle" defeats by glossing its
#: own acronym at the end.
_ACCESSORY_COMPOUND = re.compile(
    r"\b(?:magazine|cartridge|ammunition|ammo)\s+"
    r"(?:belts?|bags?|pouch(?:es)?|bandol[ei]{1,3}rs?|cases?|boxes|box|carriers?)\b",
    re.I,
)

_INCLUDED = re.compile(r"\s*(?:is\s+|are\s+)?(?:included|incl\.?|come[sn]?\s+with)\b", re.I)

#: "for", "fits", "to suit" — everything after names what the part goes on.
_FITS = re.compile(r"\b(?:for|fits?|to\s+suit|suits?|used\s+(?:on|in|with))\b", re.I)


#: Accessory words the head-noun rule may be applied to.
#:
#: Deliberately not all of them, and the omissions are the point. "Barrel" and
#: "magazine" end a firearm's title constantly as *specifications* — "Swiss
#: K1911 Straight Pull Rifle 7.5x55 23.3in Barrel", "CZ82 Pistol 9x18 Makarov
#: 10 Round Magazine", "Colt Single Action Army Revolver with 4 3/4 barrel" —
#: and reading those as the product turned forty genuine firearms into
#: accessories the first time this rule ran against the catalog.
#:
#: What is left is the set that a dealer writes last only when it is what they
#: are selling.
_HEAD_NOUN_ACCESSORIES = re.compile(
    r"\b(?:slings?|scabbards?|holsters?|pouch(?:es)?|bandol[ei]{1,3}rs?|bayonets?"
    r"|bags?|covers?|pads?|hangers?|oilers?|handbooks?|manuals?"
    r"|tools?|keepers?|buckles?|frogs?|straps?|cases?|belts?|grips?|cartridges?"
    r"|barrels?|stocks?|handguards?"
    r"|cleaning\s+kits?|stripper\s+clips?|handguards?"
    r"|swords?|sabers?|sabres?|cutlass(?:es)?|bayonet\s+swords?"
    r"|suppressors?|silencers?"
    # A lot of parts, matched as the whole phrase _PART_ASSORTMENT found.
    r"|(?:spare\s+)?(?:parts?|fire\s+control|rear\s+sight|front\s+end|trigger"
    r"|hardware|furniture|small\s+parts?)\s+"
    r"(?:package|set|selection|assortment|group|lot))\b",
    re.I,
)

#: Parts that end a firearm's title as a *specification* far more often than
#: they name a product: "Beretta Model 1934, .380 ACP, 3.5in Barrel, Fixed
#: Sights", "CZ75, 9MM, 16-Round Capacity, Square Sights". Reading those as the
#: product cost five pistols and two Swedish Mausers.
#:
#: They count as the head noun only in the one construction that settles it —
#: "Rear Sight **for** the M1903A1 Springfield Rifle" is a sight.
_HEAD_NOUN_IF_FITTED = re.compile(r"\b(?:sights?|clips?|springs?)\b", re.I)

#: A vocabulary word doing another job in the sentence. "Manual" in "Manual
#: Safety" is a control on a pistol; "Tool" in "by Victor Tool Company" is half
#: a maker's name. Both cost real firearms: three Classic Firearms pistols
#: whose spec list ends "Manual Safety - Surplus Good Condition".
#:
#: This has to be tested here rather than as a lookahead in the word lists
#: above, because those are matched with fullmatch() against the bare word --
#: a lookahead there only ever sees the end of the string, and always passes.
_ANOTHER_JOB = re.compile(
    r"[\s-]+(?:safet(?:y|ies)|compan(?:y|ies)|co\b|works\b|fed\b|harden)", re.I
)

#: What comes *before* the word, when that is what settles it. A presentation,
#: custom or hard case is sold with the firearm inside it -- "NIB Colt Dragoon
#: 3rd Model Signature Series - Presentation Case" is a revolver -- whereas a
#: carry case or a fleece-lined rifle case is the product.
_HOLDS_THE_FIREARM = re.compile(r"\b(?:presentation|custom|display|hard|fitted)\s+$", re.I)

#: The parts a dealer lists among a firearm's specifications.
#:
#: Two tiers, because they carry different risks. Grips and sights are hardly
#: ever sold loose here, so a model name before them is enough -- "ANIB Kimber
#: Micro 9 - Laser Grips" is a pistol. Barrels and stocks *are* sold loose, in
#: quantity, and "AK47 / AKM 16in Chrome Lined Barrels" is a box of barrels
#: however close the model name sits, so those need the firearm noun itself.
_SPECIFICATION_PART = re.compile(r"\b(?:grips?|sights?)\b", re.I)
_SPECIFICATION_PART_STRICT = re.compile(r"\b(?:barrels?|stocks?)\b", re.I)

#: A measurement immediately before the part, which is how a dealer writes a
#: specification and never how anybody names a product: "Straight Pull Rifle
#: 30.75in Barrel", "Revolver with 4 3/4in Barrel". Distance alone could not
#: tell those from "AK47 / AKM 16in Chrome Lined Barrels", where the same
#: measurement sits two adjectives further back and the barrels are the goods.
_MEASURED = re.compile(r"""[\d/.]+\s*(?:"|”|″|'|in\.?|inch(?:es)?|cm|mm)?[\s-]*$""")

#: How a dealer describes the barrel or stock a gun already has, rather than
#: one for sale on its own.
_FEATURE_QUALIFIED = re.compile(
    r"\b(?:threaded|ported|match|octagonal|octagon|bull|heavy|fluted|tapered|shrouded"
    r"|fixed|folding|fold|thumbhole|rejected|adjustable|collapsible"
    # How many barrels the gun has, which is a fact about the gun and not an
    # offer of a barrel: "KRICO SINGLE BARREL .22LR" and "HUSQVARNA SINGLE
    # BARREL .22LR" are rifles, and all three of these were filed under
    # accessories on the strength of the word "barrel".
    r"|single|double|twin|triple|over\s*/?\s*under|side\s+by\s+side)\s+$",
    re.I,
)

#: How far a part may sit from the firearm noun and still be the product.
#: "Colt Revolver Grips" is inside this; a spec list is not.
_SPEC_GAP = 6


#: Hyphen, en dash and em dash, as escapes: a dealer uses all three and they
#: are indistinguishable on the page.
_DASHES = (" - ", " \u2013 ", " \u2014 ")


def _last_dash(text: str) -> int:
    return max(text.rfind(dash) for dash in _DASHES)


def _first_dash(text: str) -> int:
    return min((at for at in (text.find(dash) for dash in _DASHES) if at != -1), default=-1)


def _is_a_specification(word: str, before: str) -> bool:
    """Whether a part word is describing a gun already named, not being sold.

    "Zastava M83 .357 Magnum Revolver 4 Inch Blued - Factory Wood Grips" is a
    revolver. A part sold on its own follows the name directly -- "Colt
    Revolver Grips" -- so what separates the two is the distance and the
    punctuation, not the order.

    Two tiers of vocabulary. For grips and sights a model name is enough,
    those being hardly ever sold loose in a surplus catalog. Barrels and
    stocks are sold loose in quantity, so those need the firearm noun itself:
    "AK47 / AKM 16in Chrome Lined Barrels" is a box of barrels, and its
    distance from "AK47" says nothing at all.
    """
    for part, vocabulary in (
        (_SPECIFICATION_PART, _NAMES_A_FIREARM_OR_MODEL),
        (_SPECIFICATION_PART_STRICT, _NAMES_A_FIREARM),
    ):
        if not part.fullmatch(word):
            continue
        # Singular only. A gun has one barrel, so "Micro Galil .223 8in
        # Barrel" is describing one; a listing selling them says "AK47 / AKM
        # 16in BARRELS" and means a box.
        if _MEASURED.search(before) and not word.endswith("s"):
            return True
        if _FEATURE_QUALIFIED.search(before):
            return True
        # A dash sets off what a dealer adds about a gun they have already
        # named: "Winchester Model 1873 - Octagonal Barrel", "Kimber Micro 9 -
        # Laser Grips", "Target Rifle - Hammerli Barrel". The model name
        # counts for both tiers here, the dash being the evidence.
        dash = _last_dash(before)
        if dash != -1 and _NAMES_A_FIREARM_OR_MODEL.search(before[:dash]):
            return True
        named = list(vocabulary.finditer(before))
        if named and len(before.rstrip()) - named[-1].end() > _SPEC_GAP:
            return True
    return False


def _what_follows(title_lower: str, found: re.Match[str]) -> str:
    """The part of the title that is still evidence about the head noun.

    A firearm named after "for" is what the part fits rather than what is on
    offer, and so is one after a colon or a dash: "Rear Sight *for* the
    M1903A1", "Handbook: U.S. .30 M1 Garand", "Allin Conversion Sling Made
    from Civil War Slings - M1868 Trapdoor Springfield". Each of those is the
    accessory, and the rest of the title says which gun it belongs to.
    """
    after = title_lower[found.end() :]
    fits = _FITS.search(after)
    if fits is not None:
        after = after[: fits.start()]
    if after.lstrip().startswith(":"):
        return ""
    tail = _first_dash(after)
    return after[:tail] if tail != -1 else after


def _is_a_list_entry(before: str, rest: str) -> bool:
    """Whether the word is one entry in a spec list rather than the head.

    "Bolt Action, Bayonet, Exc Cond, Ser # M40829" and "All Matching, Rare
    Handguard, As New" describe a rifle; an entry in a list like that is a
    comma, a word or two, the noun, and a comma. The last entry has no comma
    after it to give it away -- "JRA Gallant Rifle, 5.56 NATO, 18in BBL, ...,
    30 Rd Mag, Rifle Case" is a rifle sold with a case -- so the punctuation
    of the whole title stands in for the missing one. Three commas, not two,
    because "Boyle, Gamble, & McFee Bayonet Adapter" is a maker's name.

    Dashes make the same list, and some vendors prefer them: "Smith & Wesson
    Model 30-1 - .32 Long - Pachmayr Grips - 4 Inch Barrel - 1969 C&R" is a
    revolver whose third entry happens to be its grips. Three separators
    again, and only spaced ones, so the hyphen inside "30-1" is not one.
    """
    if _spaced_dashes(before) + _spaced_dashes(rest) >= 3:
        return True
    comma = before.rfind(",")
    if comma == -1 or len(before) - comma > _LIST_ENTRY:
        return False
    return rest.lstrip().startswith(",") or before.count(",") >= 3


def _spaced_dashes(text: str) -> int:
    return sum(text.count(dash) for dash in _DASHES)


def _is_the_head_noun(
    title_lower: str, found: re.Match[str], *, also: re.Pattern[str] | None = None
) -> bool:
    """Whether this accessory word is what the listing is actually selling.

    English puts the head noun last: "M1 Garand Rifle 1907 Pattern Leather
    Sling" is a sling, and the rifle only says what it fits. The rule that read
    whichever came *first* got this exactly backwards on nineteen IMA-USA
    slings, twenty-seven bayonets and nine boxes of dummy cartridges, all of
    which arrived as rifles — because those dealers name the firearm first as a
    matter of course.

    So: nothing that names a firearm may follow it. "Springfield Rifle Musket
    with Sling" does not reach here at all — the bundled phrase is removed
    before the vetoes read the title — and an accessory that is explicitly
    *included* is excluded here, which is what tells a rifle sold with a
    magazine from a magazine sold on its own.
    """
    word = found.group(0)
    fitted = _FITS.search(title_lower[found.end() :]) is not None
    # `also` lets one caller widen the vocabulary for its own match without
    # widening it for every other caller. "magazine" is the case: _ACCESSORY_NOUN
    # matches the word and several paths feed that match in here, so putting it
    # in the shared list turned "CZ82 9x18 Makarov - 12RD Magazine + Free
    # Accessories" -- a pistol whose title dropped the word -- into an accessory.
    if (
        not _HEAD_NOUN_ACCESSORIES.fullmatch(word)
        and not (fitted and _HEAD_NOUN_IF_FITTED.fullmatch(word))
        and not (also is not None and also.fullmatch(word))
    ):
        return False
    # One entry in a list of a rifle's features — "Bolt Action, Bayonet, Exc
    # Cond, Ser # M40829", "All Matching, Rare Handguard, As New" — rather than
    # the thing being sold. A head noun does not have a feature list after it,
    # and an entry in one is a comma, a word or two, the noun, and a comma.
    before = title_lower[: found.start()]
    if _HOLDS_THE_FIREARM.search(before):
        return False
    if _is_a_specification(word, before):
        return False
    if _is_a_list_entry(before.rstrip(), title_lower[found.end() :]):
        return False
    rest = title_lower[found.end() :]
    if _ANOTHER_JOB.match(rest) or _INCLUDED.match(rest):
        return False
    after = _what_follows(title_lower, found)
    return not (_NAMES_A_FIREARM_OR_MODEL.search(after) or _FRAME_PATTERN.search(after))


def _accessory_leads(title_lower: str) -> bool:  # noqa: PLR0911 - each return is
    #                          one way a title can name a part without selling it
    """Whether the title offers an accessory rather than a firearm with one.

    "Leather sling for a Mauser rifle" and "Mosin Nagant rifle with sling" both
    name an accessory and a firearm; the difference is the order. A listing is
    titled for the thing being sold, so whichever comes first is the thing.
    """
    accessory = _BUNDLED_ACCESSORY.search(title_lower)
    if not accessory:
        return False

    # A part the title is using to describe the gun is not the thing being
    # sold, wherever in the sentence it sits. Order is the rule here and this
    # is the exception to it: "KRICO SINGLE BARREL .22LR" is a single-barrel
    # rifle, and reading the barrel as the product because nothing precedes it
    # filed three of them under accessories.
    if _is_a_specification(accessory.group(0), title_lower[: accessory.start()]):
        return False

    # An accessory described as belonging to this particular firearm is not
    # the thing being sold — it is a fact about the thing being sold.
    #
    # "Rare 1925-Dated Simson Luger - Matching Magazine" is a $3,995 pistol
    # whose magazine carries its serial number, which is exactly why the
    # dealer mentioned it. "Erma Luger Magazine" is a $200 magazine. The two
    # titles are the same shape and only this tells them apart.
    if _BELONGS_TO_THE_GUN.search(title_lower[: accessory.start()]):
        return False

    # "Pistol holster" and "rifle sling" name one thing, not two. English puts
    # the head noun last, so when the accessory word follows the firearm word
    # immediately the accessory is the product and the firearm merely says
    # what it fits. Reading those two as "a firearm, mentioned first" made a
    # Mauser C96 holster a handgun.
    before = title_lower[: accessory.start()].rstrip()
    named = list(_NAMES_A_FIREARM_OR_MODEL.finditer(before))
    if (
        named
        and named[-1].end() == len(before)
        # ...unless a gun follows it too. "Erma Luger Magazine" is a magazine,
        # but "Matched Pair of Franco-Flemish Flintlock Holster Pistols" is a
        # pair of pistols, and only what comes after tells them apart.
        and not _NAMES_A_FIREARM_OR_MODEL.search(_what_follows(title_lower, accessory))
    ):
        return True
    # A frame or a receiver counts as the thing being sold here for the same
    # reason it survives the price floor: it is the serialized part, so a
    # listing that leads with one is selling a firearm even though it has not
    # used the word.
    # A model name counts here, not only a common noun. "Glock G23 Gen 4
    # .40cal Semi-Auto 4in Barrel Fixed Sights Factory Handgun" names its
    # barrel a third of the way in and its type at the end, and reading only
    # the noun put the barrel first and sold a handgun as a spare part.
    firearm_at = [
        match.start()
        for match in (
            _NAMES_A_FIREARM_OR_MODEL.search(title_lower),
            _FRAME_PATTERN.search(title_lower),
        )
        if match is not None
    ]
    if not firearm_at:
        return True
    # Order alone used to settle it here, on the reasoning that a listing is
    # titled for the thing being sold. That reads "Original U.S. Pennsylvania
    # Over & Under Double Barrel .44 Caliber Swivel Breech Percussion Rifle"
    # as a barrel, and "Matched Pair of Franco-Flemish Flintlock Holster
    # Pistols" as a holster, because those dealers put the part word early as
    # a description. The head-noun test below reaches the same answer on the
    # cases order was protecting -- "Leather sling for a Mauser rifle" stops
    # being evidence at "for" -- and the right one on these.
    if _FRAME_PATTERN.search(title_lower):
        # A frame, a receiver or a barreled action is the serialized part, so
        # the listing is selling a firearm however it goes on to describe it.
        # "Berthier barreled action, shortened barrel" ends in an accessory
        # word and is not an accessory.
        return False
    # Named after the firearm, but with nothing firearm-shaped after it, so it
    # is the thing on offer rather than the thing it fits.
    return _is_the_head_noun(title_lower, accessory)


#: An accessory the listing says it comes with, or says it comes without.
#:
#: Either way the words are about a part that is not the product, so they are
#: taken out of the title before the accessory vetoes read it. Two real
#: listings needed this and pull in opposite directions: "Enfield No4 Mk1 .303
#: British w Bayonet" is a rifle that includes one, and "Russian Tula SKS - No
#: Bayonet" is a rifle that does not — and both were filed as bayonets, because
#: every rule involved saw the word and none of them saw "w" or "No".
#:
#: Removing the phrase rather than special-casing each rule is what makes this
#: hold: the vetoes then simply never see a part that was never for sale.
#: The vocabulary of things that are carried, worn, fitted or read — never the
#: firearm itself. Used both for stripping a part a listing comes with and, in
#: the head-noun test below, for spotting the part it is selling.
_ACCESSORY_NOUN = re.compile(
    r"\b(?:bayonets?|scabbards?|slings?|holsters?|magazines?|mags?|pouch(?:es)?"
    r"|ammo|ammunition|cases?|boxes|box|bipods?|clips?|bags?|covers?|pads?"
    r"|hangers?|oilers?|belts?|handbooks?|manuals?|sights?|tools?|keepers?|grips?"
    r"|cartridges?"
    r"|barrels?|stocks?|handguards?|scopes?"
    # A gun's stock set, as fitted: "Police Trade-In Shotgun with Synthetic
    # Orange Furniture" (the orange marks a less-lethal 870). Sold alone it is
    # already caught as a "furniture set" by NON_FIREARM_PATTERNS.
    r"|furniture"
    # Edged weapons and muzzle devices. These were listed in
    # _HEAD_NOUN_ACCESSORIES from the start and were dead letters there: that
    # one filters a word already *found*, and nothing could find them, because
    # this is the vocabulary the search runs over. A Civil War cavalry saber
    # filed by its vendor under "M1 Garand & U.S. Rifles" was a rifle, and so
    # was a Gemtech suppressor under "Used & Collectible Firearms" -- the
    # category promoted both and the head-noun veto never got a word to veto.
    # ...but never where the word is modifying "bayonet". A saber bayonet is a
    # bayonet, which this vocabulary already covers, and the sword half must
    # not match first: "Model 1841 Mississippi Rifle ... with Saber Bayonet
    # Lug" is a rifle, and reading "saber" as its head noun cost exactly that
    # one the moment these words were added.
    r"|(?:swords?|sab(?:er|re)s?)(?!\s+bayonets?)|cutlass(?:es)?"
    r"|suppressors?|silencers?"
    r"|buckles?|frogs?|straps?|bandol[ei]{1,3}rs?)\b",
    re.I,
)

#: What joins one attached part to the next: "with Two Magazines, Holster & Box".
#: Stripping only the first left ", holster & box" behind, and a holster at the
#: end of a title looks exactly like a holster for sale.
#: A slash joins them too: "with Synthetic Orange Furniture/Pistol Grip". So
#: does a bare space, but only once a list is under way -- once an explicit
#: joiner has appeared: "w/3 Mags & Leather Pouch Black Grip" lists a grip as
#: well, and leaving it behind put a grip at the end of a pistol's title, where
#: it read as a grip for sale. Before any joiner a space is not a list: the
#: "Belt" of "Type 1 Prairie Cartridge Belt" is the product.
_ALSO = re.compile(r"^\s*(?:[,&+/]|and|plus)?\s*", re.I)

#: How far back a list entry's own comma may be: room for an adjective or two,
#: not for a clause.
_LIST_ENTRY = 26

#: What introduces a part the listing merely comes with, or without.
#: "and" is kept despite being ambiguous. It joins two things as readily as it
#: introduces one — "Garand *and* Springfield Scabbard Replacement Body" is a
#: scabbard for two rifles, and reading that "and" as an introducer strips the
#: scabbard away and leaves a Garand. Removing it costs more than it saves:
#: "New Barrel *and* Free Holster" then reads as a holster for sale, and that
#: shape is the commoner of the two. One scabbard is filed as a rifle for it.
_ATTACHED_INTRO = re.compile(
    # Not after "&": the W of "S&W" is Wesson, not "with". Read as "with" it
    # cut every S&W title off at the maker's name, and what was left decided
    # the listing: "S&W M&P15 30 Round Magazine" became a rifle.
    r"(?<!&)\b(?:with|w/|w|no|without|w/o|less|minus|missing|sans|plus|and|incl(?:udes|uding)?"
    r"|(?:numbers[\s-]?)?matching|original|correct)\b"
    # A count ("2 Mags"), but not either half of a designation: "MAS 49/56",
    # "Swiss 1906/24". Read as counts they stripped the part being sold --
    # "24 Luger Magazine" -- and left a pistol.
    r"|(?<![\d.×x/-])\b\d{1,2}\b(?![\d.×x/\"”″'])|\+",
    re.I,
)

#: How much may sit between the introducer and the part: "w / Matching # "
#: is fourteen characters of adjectives and punctuation, and enumerating those
#: adjectives is what missed "with Spike Bayonet" the first time.
_ATTACHED_GAP = 26


#: Named by their bore rather than counted. See _without_attached_parts.
_MUZZLE_DEVICE = re.compile(r"suppressors?|silencers?", re.I)


def _without_attached_parts(title_lower: str) -> str:
    """The title with "w/ bayonet" and "no bayonet" taken out of it.

    The gap between the introducer and the part may hold adjectives and
    punctuation but never a firearm noun. Without that last rule "Springfield
    Trapdoor **and** Krag **Rifle** Leather **Sling**" reads as a rifle that
    comes with a sling, when it is a sling that fits two rifles.
    """
    out, cursor = [], 0
    for part in _ACCESSORY_NOUN.finditer(title_lower):
        window = title_lower[max(cursor, part.start() - _ATTACHED_GAP) : part.start()]
        # The last introducer in the window, so "w/ Ramrod Bayonet" is found
        # past the adjective rather than only when it sits flush against it.
        # The nearest introducer that actually reaches the part, working
        # back: a count introduces the part it counts and nothing further off,
        # so "Mark 1 Plastic Training Bayonet" is a bayonet rather than a Mark
        # that comes with one -- while "Pistol 2 Magazines" is a pistol.
        intro = gap = None
        for candidate in reversed(list(_ATTACHED_INTRO.finditer(window))):
            behind = window[candidate.end() :]
            if candidate.group(0).isdigit() and len(behind.split()) > 1:
                continue
            # A muzzle device is named by the bore it is cut for, not counted:
            # "Gemtech SeaHunter 22 Suppressor" is one .22 suppressor, and
            # reading the 22 as a count stripped the only noun in the title and
            # left "Gemtech SeaHunter" to be filed as a rifle. The dotted
            # spelling was already safe -- ".30cal Suppressor" fails the
            # introducer's lookbehind -- so this is the same rule for the
            # spelling that omits the dot.
            if candidate.group(0).isdigit() and _MUZZLE_DEVICE.fullmatch(part.group(0)):
                continue
            intro, gap = candidate, behind
            break
        if intro is None or gap is None:
            continue
        # A conjunction reaching another gun is the second entry in a list of
        # what the part fits, not an attachment: "Springfield Trapdoor *and*
        # Krag Rifle Leather Sling" is a sling for both, and "Garand *and*
        # Springfield Scabbard Replacement Body" is a scabbard body -- reading
        # that one the other way left "Garand replacement body" behind and
        # sold it as a rifle.
        #
        # Conjunctions only. "w/" and "with" genuinely attach, and applying
        # this to them read "Cape Combination *Gun* with *Rifle* & Shotgun
        # Barrels" as a pair of barrels rather than the gun that has them.
        if _JOINING_INTRO.fullmatch(intro.group(0).strip()) and (
            _NAMES_A_FIREARM.search(gap) or _NAMES_A_MAKER.search(gap)
        ):
            continue
        intro_at = part.start() - (len(window) - intro.start())
        # An introducer at the very start of the title attaches the part to
        # nothing -- there is no product before it to come *with* anything.
        # IMA-USA open every listing with "Original", so this read the head
        # off "Original U.S. WWII Rear Sight for the M1903A1", left behind
        # "for the M1903A1 Springfield Rifle", and sold a sight as a rifle.
        if intro_at == 0 and cursor == 0:
            continue
        out.append(title_lower[cursor : part.start() - (len(window) - intro.start())])
        cursor = part.end()
        # And the rest of the list it heads: "Magazines, Holster & Box".
        cursor = _end_of_list(title_lower, cursor)
    out.append(title_lower[cursor:])
    return " ".join("".join(out).split())


def _end_of_list(title_lower: str, cursor: int) -> int:
    """Where a list of attached parts that starts at ``cursor`` ends.

    Each further entry is a part noun, or one adjective and a part noun ("&
    Leather Pouch"), after a joiner -- or after a bare space once an explicit
    joiner has appeared. See :data:`_ALSO`.
    """
    listed = False
    while True:
        joined = _ALSO.match(title_lower[cursor:])
        if joined is None:
            return cursor
        if joined.group(0).strip():
            listed = True
        elif not listed:
            return cursor
        rest = cursor + joined.end()
        nxt = _ACCESSORY_NOUN.match(title_lower[rest:])
        if nxt is not None:
            cursor = rest + nxt.end()
            continue
        # Allow one adjective: "& Leather Pouch".
        spaced = re.match(r"\w+\s+", title_lower[rest:])
        if spaced is None:
            return cursor
        nxt = _ACCESSORY_NOUN.match(title_lower[rest + spaced.end() :])
        if nxt is None:
            return cursor
        cursor = rest + spaced.end() + nxt.end()


def _too_cheap_to_be_one(title_lower: str, price: float | None) -> bool:
    """Below the floor, and nothing in the title says otherwise."""
    return (
        price is not None
        and price < MIN_FIREARM_PRICE
        and not _is_a_bare_frame(title_lower)
        and not _NAMES_A_FIREARM.search(title_lower)
    )


#: The phrases allowed to outrank the vendor's own category.
#:
#: A short list on purpose, and much shorter than NON_FIREARM_PATTERNS. That
#: one holds entries like `\bgrips\b`, which is fine as a tie-breaker further
#: down and is not fine here: "Colt Model 1849 Pocket Revolver - Inscribed &
#: Real Ivory Grips" and "Kimber Micro 9 - Laser Grips" are both firearms, and
#: promoting the whole list above the category turned them into accessories.
#: The category had been quietly rescuing them all along.
#:
#: Everything here names the product outright and cannot describe a firearm.
_NEVER_A_FIREARM = (
    r"\bparts\s*kits?\b",
    r"\bcleaning\s+kits?\b",
    # A set of parts for changing a gun's chambering. Not a firearm, and not a
    # parts kit either -- a Rhineland .45 ACP Mauser conversion kit came back a
    # rifle on the strength of the word "Mauser".
    r"\bconversion\s+kits?\b",
    r"\bbandoli?ers?\b",
    r"\bammo\b",
    r"\b80\s*%",
    # An AR's upper half sold on its own: "Colt 11.5\" 6933 Complete Upper
    # Receiver Group". Not a firearm, whatever gun the title names -- unlike
    # the *lower*, which is the serialized part and is the firearm (see
    # TestACheapFrameIsStillAFirearm), so lowers are deliberately left out.
    r"\b(?:complete\s+)?upper\s+(?:receiver|rec)\b",
)

#: Deactivated, inert, or made to look like a gun without being one.
#:
#: Conditional, unlike the list above, because the same words cover two very
#: different things. "Set of 8 Dummy .30-06 Cartridges in M1 Garand En-Bloc
#: Clip" is a box of cartridges. "Inert Display Machine Gun Built with
#: Original USGI Parts" is a deactivated M2HB at $9,995, and a collector
#: watching for one wants to see it under guns rather than under parts.
#:
#: So these veto only when the title is not *named* as a gun -- see
#: :func:`_is_gun_shaped`. That keeps IMA-USA's Mini-14 "Non-Firing Prop Gun"
#: out, which says prop gun and never says rifle, while letting through the
#: "Non-Firing Training Rifle" and the "Non-Firing Miniature Replica
#: Revolver" beside it.
#:
#: A *drill* rifle was never here at all. Those are real rifles with the
#: chamber welded, several vendors sell them as surplus, and somebody watching
#: for an Enfield No4 wants to see one.
_DEACTIVATED = (
    r"\bdummy\b|\binert\b|\bsnap\s*caps?\b",
    r"\bnon[- ]?firing\b|\bnonfiring\b",
    (
        r"\b(?:rubber|resin|plastic|replica|wood(?:en)?|movie|film|theatrical)"
        r"(?:\s+\w+){0,2}?\s+props?\b"
    ),
)

#: Words that name a product on their own, and describe a gun when one has
#: already been named.
#:
#: Conditional for that reason. "Single Action Revolver Grouping - As Featured
#: In The Story of Merwin, Hulbert & Co. Firearms Book" is a $8,295 revolver
#: grouping; "Flintlock Pistol with Grotesque Mask Butt Cap" is a pistol; and
#: "Inert Display Machine Gun Built with Original USGI Parts, Pintle and M3
#: Tripod" is a machine gun that comes on its tripod. A listing that names no
#: gun before the word -- "HAND WOVEN EXTRA LARGE VAQUERO BLANKETS",
#: "Reference book, Mauser rifles" -- is what these are for.
_NOT_THE_TRADE = (
    r"\btripod\b",
    r"\bblankets?\b",
    r"\bshirts?\b",
    r"\bhats?\b",
    r"\bcaps?\b",
    r"\bposters?\b",
    r"\bbooks?\b",
    r"\bpatch(?:es)?\b",
    r"\bmedals?\b",
)


def _is_other_merchandise(title_lower: str) -> bool:
    """Whether one of the :data:`_NOT_THE_TRADE` words is the thing on sale.

    The gun has to be named *before* the word, which is what separates
    "Single Action Revolver Grouping - As Featured In The Story of Merwin,
    Hulbert & Co. Firearms Book" from "Reference book, Mauser rifles". Both
    name a book and a gun; only in the first is the gun the product, and only
    in the first does it come first. The order matters here and nowhere else
    in this file because these are nouns competing to be the head, rather than
    the adjectives that :data:`_DEACTIVATED` holds.
    """
    for pattern in _NOT_THE_TRADE:
        found = re.search(pattern, title_lower)
        if found is None:
            continue
        named_first = _NAMES_A_FIREARM.search(title_lower[: found.start()]) is not None
        if not (named_first and _is_gun_shaped(title_lower)):
            return True
    return False


def _is_gun_shaped(stripped: str) -> bool:
    """Whether the title names a gun as the thing it is selling.

    A firearm noun, with no accessory sitting in the head-noun position after
    it. That is the whole of it: the point is to tell "Non-Firing Training
    *Rifle*" and "Inert Display Machine *Gun*" -- both guns, both deactivated
    -- from "Non-Firing Prop Gun" and "Dummy .30-06 *Cartridges*", which are
    not named as guns at all.
    """
    if not _NAMES_A_FIREARM.search(stripped):
        return False
    candidates = list(_ACCESSORY_NOUN.finditer(stripped))
    candidates += list(_BUNDLED_ACCESSORY.finditer(stripped))
    return not any(_is_the_head_noun(stripped, found) for found in candidates)


#: A title written as a pipe-delimited specification list rather than a phrase.
#:
#: Recoil Gun Works write every listing this way -- "PD Trade | 870 Police
#: Magnum | 12GA | Wood Stock" -- and the accessory test reads English word
#: order: the thing being sold sits last, with nothing firearm-shaped after it.
#: In a spec list that is exactly backwards. The product is the *first*
#: segment and everything after it is a specification, so "Wood Stock" turned a
#: shotgun into a stock, "Archangel Stock" turned a Mini-14 into one, and
#: "Carbon Fiber Barrel" turned an LWRCI REPR into a barrel.
#:
#: Measured before it was written: **no listing in the stored catalog of 4,121
#: uses a pipe in its title**, so narrowing the head-noun question to the first
#: segment cannot change what any existing vendor is filed as. It is one shop's
#: house style, handled where the style is recognizable.
_SPEC_LIST = re.compile(r"\s\|\s")


def _head_segment(title_lower: str) -> str:
    """The part of the title the head noun can be in.

    The whole title normally. For a pipe-delimited spec list, its first
    segment -- because that is where such a list puts the product.
    """
    if _SPEC_LIST.search(title_lower):
        return _SPEC_LIST.split(title_lower)[0].strip()
    return title_lower


def _definitely_not_a_firearm(title_lower: str) -> bool:
    """The half of the accessory test that outranks the vendor's category.

    Two signals, both about what the title *says* rather than what it merely
    mentions: a phrase that can only name a part, and an accessory sitting
    where English puts the thing being sold — last, with nothing firearm-shaped
    after it.
    """
    stripped = _without_parts_mentioned(title_lower)
    if any(re.search(pattern, stripped) for pattern in _NEVER_A_FIREARM):
        return True
    if _ACCESSORY_COMPOUND.search(stripped):
        return True
    if any(re.search(pattern, stripped) for pattern in _DEACTIVATED) and not _is_gun_shaped(
        stripped
    ):
        return True
    if _FRAME_PATTERN.search(stripped) and not _NO_FRAME_PATTERN.search(stripped):
        return False
    # Every accessory noun in the title, not just the first. "PSYOP Chieu Hoi
    # Magazine Bag" leads with "magazine", which is a specification here and
    # not the head -- and testing only that one missed the "bag" that is.
    # Only where the head noun can actually be. For an ordinary title that is
    # the whole of it; for a spec list, its first segment. See _SPEC_LIST.
    stripped = _head_segment(stripped)
    candidates = list(_ACCESSORY_NOUN.finditer(stripped))
    candidates += list(_BUNDLED_ACCESSORY.finditer(stripped))
    return any(_is_the_head_noun(stripped, found) for found in candidates)


#: A barrel's length, stated in passing: "3 ¼ inch barrel with a good bore",
#: "18 inch barrel, police trade". That is a gun being described. The
#: lookahead is the whole rule -- more description has to follow -- because a
#: title that *ends* on its barrel length is selling the barrel: "Mauser 98 24
#: inch barrel" is a part and must stay one.
_BARREL_DESCRIBED = re.compile(
    r"\b\d{1,2}(?:\.\d+)?(?:\s*[¼½¾]|\s+\d/\d)?\s*(?:inch(?:es)?|in\.?|[\"”″])\s*-?\s*"
    r"(?:barrel|bbl)\b(?=\s*(?:,|;|\.|with\b|w/|and\b))",
    re.I,
)


#: A barrel described by a word rather than a length: "Mauser C96 Short Barrel
#: W/ Stock", "DWM 1902 American Eagle Fat Barrel". With the stock stripped as
#: something that comes with it, "barrel" was the last noun left and read as
#: the thing being sold, so a $9,500 Conehammer and a 1902 Luger were filed as
#: parts. Measured on production 2026-10-05: 105 titles say one of these, and
#: every one is a gun or a kit -- none is a barrel. "Heavy" and "bull" are left
#: out, because those are what a barrel for sale is called.
_BARREL_DESCRIBED_BY_WORD = re.compile(
    r"\b(?:short|long|fat|round|octagon(?:al)?|half[\s-]+octagon(?:al)?|full[\s-]+length)"
    r"\s+(?:barrel(?:ed)?|bbl)\b",
    re.I,
)


#: How a machine gun feeds, which is not the belt it feeds from: Allegheny
#: Arsenal's $9,995 "1910 MAXIM Belt Fed ... Semi Auto" and nine more semi-auto
#: belt-feds were filed as accessories because "belt" is one.
_BELT_FED = re.compile(r"\bbelt[\s-]*fed\b", re.I)

#: A percussion gun made to take metallic cartridges: "Whitney Navy Percussion
#: Revolver Altered to Cartridge", "Colt 1860 Army Converted to Cartridge". The
#: cartridge is what the gun was changed to fire, but as the last noun in the
#: title it read as the thing for sale, and J & J Military Antiques' $1,295
#: Whitney was filed as ammunition.
_CARTRIDGE_CONVERSION = re.compile(
    r"\b(?:altered|converted|conversion|alteration)\s+(?:to|for)\s+"
    r"(?:(?:metallic|rimfire|centerfire|center\s+fire)\s+)?cartridges?\b",
    re.I,
)


#: A stock described by its wood on a muzzleloader: "Pedersoli Rocky Mountain
#: Hawken - Maple Stock .54 Cal Percussion". The stock was the last noun and
#: read as the thing for sale. Only where the title also says percussion or
#: flintlock, because "Mauser K98 Walnut Stock" is a stock and must stay one.
_STOCK_DESCRIBED = re.compile(
    r"\b(?:walnut|maple|curly\s+maple|wood(?:en)?|hardwood|beech|birch|cherry|"
    r"laminated?|synthetic)\s+stocks?\b",
    re.I,
)
_MUZZLELOADER_WORD = re.compile(r"\b(?:percussion|flint[\s-]?lock)\b", re.I)


#: "Stock" meaning inventory, where a shop says whose it was: Zastava Arms
#: USA's "Factory Refurbished Zastava Tokarev M57 7.62x25 (Serbian Law
#: Enforcement stock)". As the last noun it read as a rifle stock for sale, and
#: the pistol was filed under other. Only inside parentheses, where it is an
#: aside about provenance; "police stock" in running text could be a part.
#: No production title matched on 2026-12-03, so nothing already stored moves.
#:
#: And "new old stock", the trade's phrase for never-sold inventory, wherever
#: it stands: National Armory's "Ruger AR-556 5.56 NATO 16.1" Magpul MOE SL
#: 08515 *2018 NEW OLD STOCK*" was filed as a stock. Production's seven titles
#: saying it kept their reading (2026-12-03).
_STOCK_MEANING_INVENTORY = re.compile(
    r"\([^()]*\b(?:law\s+enforcement|police)\s+stock\s*\)|\bnew[\s-]+old[\s-]+stock\b",
    re.I,
)


def _without_parts_mentioned(title_lower: str) -> str:
    """The title less the parts it only mentions: what comes with it, a barrel
    stated in passing by its length or by a word describing it, "belt fed", a
    cartridge conversion, and a muzzleloader's stock described by its wood. Both accessory tests start from this, so they cannot
    disagree about what the title is selling."""
    stripped = _BARREL_DESCRIBED.sub(" ", _without_attached_parts(title_lower))
    stripped = _BARREL_DESCRIBED_BY_WORD.sub(" ", stripped)
    stripped = _CARTRIDGE_CONVERSION.sub(" ", stripped)
    stripped = _STOCK_MEANING_INVENTORY.sub(" ", stripped)
    if _MUZZLELOADER_WORD.search(stripped):
        stripped = _STOCK_DESCRIBED.sub(" ", stripped)
    return _BELT_FED.sub(" ", stripped)


def _is_not_a_firearm(title_lower: str) -> bool:
    r"""True when the *title* says this listing is a part or an accessory.

    Reads the title only, never the description.

    A title is where a vendor says what they are selling; a description is
    where they talk about it. The description of a genuine Vetterli rifle says
    "the rifle bolt is matching", which tripped the ``\brifle\s+bolts?\b``
    accessory veto and filed the rifle under "other". Measured against the live
    catalogs, reading the description here wrongly rejected 17 of 58 Empire
    Arms listings and 61 of 210 Royal Tiger listings — every one of them a
    firearm whose own prose happened to mention a part.
    """
    # A part the listing says it comes with — or without — is not evidence
    # about what is being sold, so it goes before every test rather than after
    # the first one. "Marlin 444S w/ Ammo" was tripping the bare `ammo` veto.
    title_lower = _without_parts_mentioned(title_lower)

    if any(re.search(pattern, title_lower) for pattern in NON_FIREARM_PATTERNS):
        return True
    if _is_other_merchandise(title_lower):
        return True

    if _is_a_standalone_part(title_lower):
        return True
    if _accessory_leads(title_lower):
        return True
    if _names_a_gun_then_its_furniture(title_lower):
        return False

    return _looks_like_accessory(title_lower)


#: A barrel length followed by the handguard, at the end of the title: "16IN
#: TROY QUAD RAIL". That is a rifle being described, not a rail being sold --
#: a rail has no barrel length of its own to state.
_FURNITURE_AFTER_BARREL = re.compile(
    r"\b\d{1,2}(?:\.\d+)?\s*(?:in\b|inch(?:es)?\b|[\"”″])\s*"
    r"(?:[\w&-]+\s+){0,3}(?:quad\s+)?(?:rails?|handguards?|m-?lok|keymod)\s*$",
    re.I,
)

#: What a title says when the barrel or half the rifle is the thing for sale.
_SOLD_AS_PART = re.compile(r"\b(?:barrels?|bbl|uppers?|lowers?|receivers?)\b", re.I)


def _names_a_gun_then_its_furniture(title_lower: str) -> bool:
    """Whether the rail at the end of this title is a feature, not the product.

    All three have to hold: the title names a gun model outright, the rail
    follows a barrel length, and nothing says a barrel or a half of the gun is
    what is for sale. "USED M&P15X 5.56 NATO 16IN TROY QUAD RAIL" is a rifle;
    "M&P15 30 Round Magazine" and "16in barrel w/ quad rail" are not.
    """
    if not _FURNITURE_AFTER_BARREL.search(title_lower) or _SOLD_AS_PART.search(title_lower):
        return False
    return any(re.search(p, title_lower) for p in RIFLE_PATTERNS + PISTOL_PATTERNS)


#: A collection of parts sold as one lot: "AK-100 Series Fire Control Package",
#: "Dominican Republic San Cristobal Carbine Spare Parts Set", "French MAS 36
#: Rifle Parts Selection, NO Barrel".
#:
#: **Parts, not a parts kit.** A kit is a whole firearm minus its serialized
#: part and belongs in the Parts kit bucket; a selection of fire-control bits
#: is neither that nor a rifle, and every one of these was arriving under
#: Rifles because the title names the gun they fit.
#:
#: The collective noun has to be last, which is what keeps "Parts Kit" itself
#: out of here -- that is a kit and _is_a_parts_kit has already said so.
_PART_ASSORTMENT = re.compile(
    r"\b(?:spare\s+)?(?:parts?|fire\s+control|rear\s+sight|front\s+end|trigger|"
    r"hardware|furniture|small\s+parts?)\s+"
    r"(?:package|set|selection|assortment|group|lot)\b",
    re.I,
)


def _is_a_standalone_part(title_lower: str) -> bool:
    """Bayonets, magazines and bolts, sold on their own rather than fitted.

    All three appear in a firearm's own title as often as they head a listing,
    so only the standalone case may be filtered out. A bayonet is the product
    when it is the head noun, not merely when the title avoids the word
    "rifle" — "M1 Garand Rifle Bayonet (M-1942)" says rifle and is a bayonet.
    """
    blade = _BAYONET.search(title_lower)
    if blade is not None and _is_the_head_noun(title_lower, blade):
        return True
    # A lot of parts, whatever gun the title names first -- unless the gun is
    # the product and the parts merely come with it. "Ishapore Enfield No.1
    # MK.III 410 Musket w/ Complete Trigger Group, Rear Sight, and Frontsight"
    # is a musket, and the same _COMES_WITH guard _is_a_bayonet has always used
    # is what tells it from a fire-control package.
    lot = _PART_ASSORTMENT.search(title_lower)
    if (
        lot is not None
        and _COMES_WITH.search(title_lower[: lot.start()]) is None
        and _is_the_head_noun(title_lower, lot)
    ):
        return True
    # The model vocabulary, not the FIREARM_WORDS list, which does not know
    # "CZ82 9x18 Makarov - 12RD Magazine". A magazine sold on its own is
    # still caught: "East German Luger Magazine" puts the part flush against
    # the name, which _accessory_leads reads as the part being the product.
    clip = re.search(r"\bmagazines?\b", title_lower)
    if clip is not None and not re.search(r"\bwith\s+magazine\b", title_lower):
        if not _NAMES_A_FIREARM_OR_MODEL.search(title_lower):
            return True
        # ...and when it does name one, the head noun settles it -- unless the
        # title goes on to bundle something else with it. "East German Galil /
        # Valmet Bakelite 5.56/223 30rd Magazine, Collector New, Sealed in
        # Wrapper" is a magazine and what follows is its condition; "CZ82 9x18
        # Makarov - 12RD Magazine + Free Accessories" is a pistol whose title
        # dropped the word, which the vendor's own URL slug confirms
        # (/cz82-pistol-9x18-makarov-12-round-magazine-free-accessories/).
        after = title_lower[clip.end() :]
        if _BUNDLED_WITH_MORE.search(after) is None and _is_the_head_noun(
            title_lower, clip, also=_MAGAZINE
        ):
            return True
    # _lacks rather than a bespoke "without bolt": a rifle described by what is
    # missing is still a rifle, and the dealer writes that half a dozen ways.
    # "Romanian UMC Cugir - No Bolt" was filed under accessories because this
    # knew only "without" and "w/o".
    return (
        _BOLT.search(title_lower) is not None
        and not _lacks(title_lower, _BOLT)
        and not any(word in title_lower for word in FIREARM_WORDS)
    )


#: Designations whose type cannot be read from the words themselves, each one
#: here because somebody who knows the trade said so. This is the place for
#: facts about the market rather than facts about English, and it is expected
#: to grow.
KNOWN_DESIGNATIONS: tuple[tuple[str, bool, bool], ...] = (
    # "Govt 1911" and "Government Model" are the Colt automatic. A bare "1911"
    # is not enough on its own -- the Schmidt-Rubin Model 1911 is a rifle, and
    # the armory refuses that designation for exactly this reason -- but the
    # word in front of it settles which one a dealer means.
    (r"\bgov(?:'?t|ernment)\b[\s,-]*(?:model\s*)?1911\b", False, True),
    # On a surplus flyer "Enfield No1 Mk2" is the revolver, not the SMLE rifle
    # that shares most of that designation. Reported by the site's owner.
    (r"\benfield\s*n[o0]\.?\s*1\s*mk\.?\s*2\b", False, True),
)


def _known_designation(title_lower: str) -> tuple[bool, bool] | None:
    for pattern, is_rifle, is_pistol in KNOWN_DESIGNATIONS:
        if re.search(pattern, title_lower):
            return (is_rifle, is_pistol)
    return None


def _is_a_bare_frame(title_lower: str) -> bool:
    """Whether the title offers a frame or receiver, which is the firearm itself."""
    if not _FRAME_PATTERN.search(title_lower) or _NO_FRAME_PATTERN.search(title_lower):
        return False
    return any(re.search(pattern, title_lower) for pattern in RIFLE_PATTERNS + PISTOL_PATTERNS)


#: The licenses the ATF issues, and the ways a dealer writes them: an 03 Curio
#: and Relic license, and a Federal Firearms License. Every surplus listing
#: says which one a buyer needs, so these words are on the page constantly —
#: but they name a *permission*, not a thing, and nobody sells one.
#:
#: This matters because they behave like a product name otherwise. They are set
#: in capitals like one, they sit next to a price like one ("Add frame for
#: $38.88. C&R/FFL required."), and on a flyer read by OCR that was enough to
#: produce a $38.88 listing called "C&R/FFL".
#: The grammar a dealer wraps those words in. Checked by splitting the title
#: into words rather than with one big pattern.
#:
#: The pattern this replaces was `^[punct]*(?:(?:alt|alt|…)[punct]*)+$`, which
#: CodeQL flagged as an inefficient regular expression and was right to: the
#: alternatives overlap ("req" against "required", "license" against
#: "licence"), the separator can match nothing, and the whole thing is inside a
#: `+` anchored at the end. A title that *nearly* matches makes the engine try
#: every way of splitting it before giving up.
#:
#: Splitting on words first is linear, and easier to read besides.
_LICENSE_GRAMMAR = frozenset(
    ["no", "or", "and", "not", "only", "required", "require", "req", "needed"]
)

#: The words that actually name a license. One of these has to be present:
#: "required" on its own names nothing.
_LICENSE_NAMES = frozenset(
    [
        "c&r",
        "ffl",
        "curio",
        "curios",
        "relic",
        "relics",
        "license",
        "licenses",
        "licensed",
        "licence",
        "licences",
        "licenced",
        "permit",
        "permits",
    ]
)

#: A word, keeping "&" so "C&R" survives as one. Dots are dropped afterwards,
#: which turns "F.F.L." into "ffl" and "req." into "req".
_LICENSE_TOKEN = re.compile(r"[a-z0-9&.]+")


def license_words(text: str) -> list[str]:
    """A licence line split into comparable words.

    Public because the flyer reader asks the same question of a line of OCR,
    and one definition of "what counts as a word here" is better than two.
    """
    spaced = re.sub(r"\s*&\s*", "&", text.lower())
    return [word for word in (t.replace(".", "") for t in _LICENSE_TOKEN.findall(spaced)) if word]


def names_only_a_license(title: str) -> bool:
    """Whether a title says nothing but which ATF license a buyer needs.

    A listing cannot be a C&R. It can *require* one, and almost all of them do.
    """
    words = license_words(title or "")
    if not words:
        return False
    if not all(word in _LICENSE_GRAMMAR or word in _LICENSE_NAMES for word in words):
        return False
    return any(word in _LICENSE_NAMES for word in words)


def is_ruled_out(title: str) -> bool:
    """True when the title itself says this is not a firearm.

    The difference between "we decided this is a scabbard" and "we could not
    tell what this is" matters to anything that wants to fill the gap from
    elsewhere: the first is an answer, and borrowing over it would turn a
    sling into the rifle it is a sling for.
    """
    title_lower = (title or "").lower()
    return (
        names_only_a_license(title)
        or _is_not_a_firearm(title_lower)
        or _accessory_leads(title_lower)
    )


def _break_the_tie(title_lower: str) -> tuple[bool, bool]:
    """Decide between rifle and handgun when the text names both.

    The title is the claim; the description is context. When only one of the
    two is named in the title, that is the answer — a listing headed "COLT PP
    .38 FRAMES" is a handgun even if the paragraph beneath it wanders onto
    rifles, which on a flyer read by OCR it routinely does, because the
    neighboring panel's prose bleeds into it.
    """
    rifle_hits = [pattern for pattern in RIFLE_PATTERNS if re.search(pattern, title_lower)]
    rifle_in_title = bool(rifle_hits)
    pistol_in_title = any(re.search(pattern, title_lower) for pattern in PISTOL_PATTERNS)

    if rifle_in_title != pistol_in_title:
        return (rifle_in_title, pistol_in_title)

    # The rifle signal is only a maker's name and the pistol signal is a model.
    # "Mauser C96 Broomhandle" is a Mauser and a C96, and the C96 is the more
    # specific of the two — without this the maker outvoted the model and the
    # broomhandle came back a rifle.
    if pistol_in_title and rifle_hits and all(hit in _AMBIGUOUS_MAKERS for hit in rifle_hits):
        return (False, True)

    # Named in both, or in neither: go with whichever the title leads with, and
    # with rifle when the title settles nothing.
    rifle_at = min(
        (title_lower.find(word) for word in ("rifle", "carbine") if title_lower.find(word) >= 0),
        default=10_000,
    )
    pistol_at = min(
        (title_lower.find(word) for word in ("pistol", "revolver") if title_lower.find(word) >= 0),
        default=10_000,
    )
    return (True, False) if rifle_at <= pistol_at else (False, True)


def classify_firearm(  # noqa: PLR0911 - one return per rule class; a single
    #                        exit would mean a mutable answer threaded through
    #                        every veto, which is harder to read, not easier
    title: str,
    description: str | None = None,
    caliber: str | None = None,
    price: float | None = None,
    category: str | None = None,
    stated_kind: str | None = None,
) -> tuple[bool, bool]:
    """Return ``(is_rifle, is_pistol)``. Both false means "not a firearm"."""
    # Trademark marks out first: "M&P®15X" is an M&P15, and the ® sat between
    # the two halves of the model name so that nothing could read it.
    title = _TRADEMARKS.sub("", title or "")
    title_lower = title.lower()

    # A designation somebody has told us about outranks everything, including
    # the vendor's own category: it is the most specific knowledge available.
    known = _known_designation(title_lower)
    if known is not None:
        return known

    # Before anything else, including the vendor's category: a listing whose
    # name is only a license is not a listing at all, and a category cannot
    # make it one.
    if names_only_a_license(title):
        return (False, False)

    # A category names the *section*, not the item: IMA-USA file their slings,
    # bayonets and dummy cartridges under "M1 Garand & U.S. Rifles", because
    # that is what those things are for. So the confident half of the accessory
    # test goes first — a title that says outright it is a part, or that ends
    # in the part it is selling.
    #
    # Only the confident half. The rest of that test fires on "Winchester Model
    # 1873 - Octagonal Barrel" and "Swiss K31 Carbine Rifle w/ Matching
    # Bayonet", and the category is what has been quietly rescuing those.
    # What the vendor said about *this listing*, which beats what their section
    # says about hundreds and beats anything a pattern reads off a title.
    # Simpson Ltd. state it per listing and leave it blank on accessories, so
    # a value here is a positive claim rather than a default -- see
    # Item.stated_kind. Placed above the accessory test for the same reason a
    # type-only category is: "LUGER P.08 1941 RIG" is a pistol, and "rig" is
    # in the accessory vocabulary.
    said = kind_from_category(stated_kind)
    if said is not None:
        return said

    stated = kind_from_category(category)
    if stated is not None and _CATEGORY_IS_ONLY_A_TYPE.match(category or ""):
        # A section named for nothing but a type outranks even the confident
        # accessory test. Two listings in SARCO's "Pistols" were being read as
        # parts because of a word inside them: "Hungarian FEG Hi Power -
        # Plastic Grips" describes its grips, and "FRANZ STOCK TYPE 1" is a
        # maker whose surname is a gun part.
        return stated

    if _definitely_not_a_firearm(title_lower):
        return (False, False)

    if stated is not None:
        return stated

    haystack = f"{title or ''} {description or ''}".lower()

    if _is_not_a_firearm(title_lower) or _too_cheap_to_be_one(title_lower, price):
        return (False, False)

    is_rifle = any(re.search(p, haystack) for p in RIFLE_PATTERNS)
    is_pistol = any(re.search(p, haystack) for p in PISTOL_PATTERNS)

    if is_rifle and is_pistol:
        is_rifle, is_pistol = _break_the_tie(title_lower)

    # A rifle caliber overrules a pistol *keyword*: "holster, Mauser pistol
    # cartridge" style prose otherwise mislabels rifles.
    #
    # Only a keyword, though — never a title that names a pistol and nothing
    # else. The caliber is often extracted from the description, and on an
    # OCR'd flyer the description carries whatever the neighboring panel said:
    # "MAUSER C96 PISTOL KITS" picked up "8mm Mauser" from the column beside it
    # and stopped being a handgun on the strength of it. A title naming *both*
    # ("Mauser pistol carbine") is genuinely ambiguous, and there the caliber
    # is still the best evidence available.
    pistol_alone_in_title = any(
        re.search(p, title_lower) for p in PISTOL_PATTERNS
    ) and not _RIFLE_NOUN.search(title_lower)
    if is_pistol and caliber and not pistol_alone_in_title:
        caliber_lower = caliber.lower()
        if not any(re.search(p, caliber_lower) for p in PISTOL_CALIBERS):
            is_pistol = False
            # Still a firearm. Reaching here means the title named a rifle as
            # well, and the caliber has just said which of the two it is:
            # "Springfield Model 1855 Percussion Pistol Carbine" in .58 is a
            # carbine. Leaving it at neither filed two of them under parts.
            is_rifle = True

    if not (is_rifle or is_pistol) and _CATEGORY_FIREARM.search(category or ""):
        # Last resort, and only ever from neither-of-the-two.
        #
        # A dealer's generic firearms section -- "Shop All Firearms", "Firearms
        # & Ammunition" -- says the thing IS a gun without saying which kind.
        # Nothing else here reads that, so a title naming a maker, a
        # designation and a caliber and no gun noun at all fell through to
        # accessories: "SAVAGE 4C .22LR", "JARMANN 1883 10.15 x 61R",
        # "ANSCHUTZ MODEL 525 .22 LR". Eighteen of them in one SARCO scan.
        #
        # Placed *after* the accessory vetoes and the price floor rather than
        # beside kind_from_category, which is deliberate and is the whole of
        # its safety: it can only rescue a listing that every other rule has
        # already declined to call anything, so it cannot promote a sling out
        # of a shop's "Guns" section.
        #
        # The caliber splits it, because the category will not. A cartridge
        # only ever chambered in handguns says handgun; anything else is the
        # long gun that a surplus dealer's general section is mostly made of.
        return _kind_from_caliber(caliber)

    return (is_rifle, is_pistol)


#: Where a title stops naming the gun and starts listing what comes with it,
#: for :func:`kind_before_extras`: the accessory vocabulary, plus the three
#: words a gun's own furniture is listed under ("Sadlak Airborne Mount",
#: "Matching Bolt", "30 Round Mag").
_EXTRAS_START = re.compile(_ACCESSORY_NOUN.pattern + r"|\b(?:mounts?|bolts?|mags?)\b", re.I)


#: A title selling the action alone, which no cut makes a gun: "WWII Japanese
#: Type 99 Arisaka Receiver & Bolt 7.7 Jap Stripped Action", $74.99.
_STRIPPED_ACTION = re.compile(
    r"\bstripped\s+(?:actions?|receivers?)\b|\breceivers?\s*(?:&|and|\+)\s*bolts?\b", re.I
)


def kind_before_extras(
    title: str, description: str | None = None, price: float | None = None
) -> str | None:
    """The firearm a title names before it lists what comes with it.

    **Only for a section the vendor keeps for firearms alone.** National Armory
    file accessories in a sibling section, and name a gun and then everything
    in the box: "1950 Beretta .32 ACP Postwar Italian Police Pistol Leather
    Holster M1935", "1943 Long Branch No. 4 Mk I* Lee-Enfield .303 British 25"
    Spike Bayonet". The head-noun rule reads those as a holster and a bayonet,
    and in general it is right to: "M1 Garand Rifle Leather Sling" is a sling,
    and price does not tell them apart either -- production has Luger holsters
    at $995 and bayonets at $575 (measured 2026-12-03). The section is the
    evidence, so the caller is the scraper that knows it.

    The title is cut at the first accessory word that follows a firearm or a
    model, and what is left is classified as usual. Returns "Rifle" or
    "Pistol" for the scraper to state, or None. A part stays a part: "Type 99
    Arisaka Receiver & Bolt" is a receiver once the bolt is cut away.
    """
    title_lower = _TRADEMARKS.sub("", title or "").lower()
    if _STRIPPED_ACTION.search(title_lower):
        return None
    for extra in _EXTRAS_START.finditer(title_lower):
        before = title_lower[: extra.start()]
        if not _NAMES_A_FIREARM_OR_MODEL.search(before):
            continue
        # The description as well, as enrich() reads it: a title cut short
        # may name no type that its prose does. The trailing junk includes an
        # en dash, written as an escape so it cannot pass for a hyphen.
        cut = before.rstrip(" -\u2013,/&+(")
        is_rifle, is_pistol = classify_firearm(
            cut, description, extract_caliber(cut, description), price
        )
        if is_rifle != is_pistol:
            return "Rifle" if is_rifle else "Pistol"
        return None
    return None


def finer_kind(
    model_kind: object | None,
    stated_kind: str | None,
    title_form: str | None = None,
    section_form: str | None = None,
) -> str | None:
    """The finer kind of a firearm, from the four sources that can say.

    The armory model first: it is curated, and it is the finest of the three --
    it knows ``percussion_revolver`` where a vendor writing per listing says
    only "Revolver". The vendor's own category second, because it reaches
    thousands of listings no model does. The title's own words last, from
    :func:`form_in_title`.

    The title is last on purpose, and it earns its place by being consulted at
    all: for a long time it was not, and 1,548 firearms sat with no kind while
    835 of them said "Revolver", "Carbine" or "Rifle" in plain text. It ranks
    below the other two because where they disagree with it the title is
    usually the loose one -- "German K98 8mm Rifle" is a Karabiner, and the
    model row knows that -- so this fills blanks and never overrules.

    The shop's section name comes after all three, from :func:`form_in_section`.
    The wholesale-feed dealers file every handgun under "Pistols" or
    "Revolvers" with titles that say neither ("CHIAPPA RHINO 60SAR 9MM 6\" 6RD
    BLK"), and 5,500 of their handguns had no kind (2026-11-03). It ranks last
    because a section is about the shelf rather than the listing: a revolver
    whose title says so is a revolver whatever shelf it sits on.

    Returns one of :class:`FirearmKind`'s values, or None when no source had an
    answer. See Item.kind.
    """
    if model_kind is not None:
        return getattr(model_kind, "value", str(model_kind))
    word = (stated_kind or "").strip().lower().replace("-", " ")
    return _STATED_TO_KIND.get(word) or title_form or section_form


#: What a vendor's own word maps to. Deliberately small: a word that names no
#: form -- Simpson's "Combination", "Gun Deal" -- is left unanswered rather
#: than forced into the nearest bucket.
_STATED_TO_KIND = {
    "rifle": "rifle",
    "carbine": "carbine",
    "shotgun": "shotgun",
    "pistol": "pistol",
    "revolver": "revolver",
    "musket": "rifle",
}


# ---------------------------------------------------------------------------
# The form a title names
# ---------------------------------------------------------------------------
#: ".30 Carbine" is a cartridge. Stripped before the form words are looked for,
#: and stripped *only where a number introduces it*, which is the whole trick:
#: an M1 Carbine chambered in .30 Carbine is still a carbine, and a rule that
#: discounted the word everywhere would lose it. A Ruger Blackhawk in the same
#: cartridge is a revolver, and that is the case this rescues.
_CARTRIDGE_FORM = re.compile(r"\b[\d.]+\s*carbines?\b", re.I)

#: Long guns and handguns. A title naming one of each is not an answer unless
#: the coarse flags settle it -- see form_in_title.
_LONG = "long"
_HAND = "hand"

#: Form words as a vendor writes them in a title, most specific first *within*
#: a family. "M4 Carbine ... Rifle" is a carbine; "Model 10 Revolver" listed
#: under pistols is a revolver.
#:
#: Musket sits with rifle rather than having a slot of its own, matching
#: _STATED_TO_KIND. A fowling piece is a smoothbore long gun and reads as one.
_TITLE_FORMS: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"\bcarbines?\b", re.I), "carbine", _LONG),
    (re.compile(r"\bshot\s?guns?\b", re.I), "shotgun", _LONG),
    (re.compile(r"\brifles?\b|\bmuskets?\b|\bfowling\s+pieces?\b", re.I), "rifle", _LONG),
    (re.compile(r"\brevolvers?\b", re.I), "revolver", _HAND),
    (re.compile(r"\bpistols?\b", re.I), "pistol", _HAND),
)

#: The ignition systems that have a slot in FirearmKind. Matchlock and
#: wheellock are deliberately absent: seven listings name one and the enum has
#: nowhere to put them, so they keep the plain form rather than being invented
#: a bucket.
_TITLE_IGNITION: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bflint\s?locks?\b", re.I), "flintlock"),
    (re.compile(r"\bpercussion\b|\bcap\s?locks?\b", re.I), "percussion"),
)

#: Which ignition-and-form pairs FirearmKind actually has. Spelled out rather
#: than imported, because this module deliberately depends on nothing but the
#: standard library -- see finer_kind's signature. test_title_form.py asserts
#: the two agree, so adding a member to the enum cannot leave this behind.
#:
#: Note the gaps: there is no flintlock_revolver and no percussion_shotgun, so
#: those fall back to the plain form rather than being spelled into existence.
_COMBINED_KINDS = frozenset(
    {
        "flintlock_rifle",
        "flintlock_carbine",
        "flintlock_pistol",
        "percussion_rifle",
        "percussion_carbine",
        "percussion_pistol",
        "percussion_revolver",
    }
)


#: Section names that say the form, as the shops write them: DeLeon's
#: "Pistols" and "Revolvers", Frisco's "Semi-Auto Handguns" and "Derringers".
#: "Handguns" says neither and is not here; nor is "Rifles", which the coarse
#: flags already cover and which shops use for carbines as well.
_SECTION_FORMS: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"\brevolvers?\b", re.I), "revolver", _HAND),
    (
        re.compile(r"\bpistols?\b|\bderringers?\b|\bsemi[\s-]?auto(?:matic)?\s+handguns?\b", re.I),
        "pistol",
        _HAND,
    ),
    (re.compile(r"\bshot\s?guns?\b", re.I), "shotgun", _LONG),
)


def form_in_section(
    category: str | None,
    title: str | None = None,
    *,
    is_rifle: bool = False,
    is_pistol: bool = False,
) -> str | None:
    """What the shop's section says this firearm is, or None.

    The fourth source :func:`finer_kind` consults. Answers only when the
    section names exactly one form, "Pistols & Revolvers" naming two, and only
    when the coarse flags agree with its family: a rifle filed under
    "Pistols" is a mistake on the shelf, not a pistol. The title's ignition
    words still apply, so a "Black Powder Pistols" flintlock reads as a
    flintlock pistol.
    """
    found = [
        (kind, family) for pattern, kind, family in _SECTION_FORMS if pattern.search(category or "")
    ]
    if len(found) != 1:
        return None
    form, family = found[0]
    agrees = (is_pistol and not is_rifle) if family == _HAND else (is_rifle and not is_pistol)
    if not agrees:
        return None
    for pattern, ignition in _TITLE_IGNITION:
        if pattern.search(title or ""):
            combined = f"{ignition}_{form}"
            return combined if combined in _COMBINED_KINDS else form
    return form


def form_in_title(
    title: str | None,
    *,
    is_rifle: bool = False,
    is_pistol: bool = False,
) -> str | None:
    """What the listing's own title says this firearm *is*, or None.

    The third and last source :func:`finer_kind` consults. Distinct from
    :func:`stated_kind`, which answers the coarse rifle/handgun question for
    the browse buckets; this answers the finer one, and it answers it from the
    same sentence.

    ``is_rifle`` and ``is_pistol`` are the coarse flags, used only to break a
    tie. A title naming one form from each family -- "Volcanic No. 1 Pistol"
    beside a "rifle" -- is not an answer on its own, but the flags were derived
    by a much larger rule set and can settle it. With neither or both set, the
    title is left unanswered rather than guessed.
    """
    text = _CARTRIDGE_FORM.sub(" ", title or "")
    found = [(kind, family) for pattern, kind, family in _TITLE_FORMS if pattern.search(text)]
    if not found:
        return None

    families = {family for _kind, family in found}
    if len(families) == 1:
        # Most specific first in _TITLE_FORMS, so the first match is the answer.
        form = found[0][0]
    elif is_pistol and not is_rifle:
        form = next(kind for kind, family in found if family == _HAND)
    elif is_rifle and not is_pistol:
        form = next(kind for kind, family in found if family == _LONG)
    else:
        return None

    for pattern, ignition in _TITLE_IGNITION:
        if pattern.search(text):
            combined = f"{ignition}_{form}"
            return combined if combined in _COMBINED_KINDS else form
    return form


def _kind_from_caliber(caliber: str | None) -> tuple[bool, bool]:
    """Long gun or handgun, on the cartridge alone. Used only as a last resort."""
    if caliber and any(re.search(p, caliber.lower()) for p in PISTOL_CALIBERS):
        return (False, True)
    return (True, False)


# ---------------------------------------------------------------------------
# Country of origin and manufacturer
# ---------------------------------------------------------------------------
# Nationality words, checked against the start of the title first: these
# vendors reliably lead with it ("ITALIAN Model 1935 ..."). Brand names are
# deliberately excluded -- a Browning may be Belgian or American.
COUNTRY_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bFinn(?:ish)?\b", "Finland"),
    (r"\bGerman(?:y|ic)?\b|\bNazi\b|\bPrussian\b", "Germany"),
    (r"\bRussian?\b|\bSoviet\b|\bUSSR\b|\bTula\b|\bIzhevsk\b", "Russia"),
    (r"\bSwedish\b|\bSweden\b", "Sweden"),
    (r"\bSwiss\b|\bSwitzerland\b", "Switzerland"),
    (r"\bBritish\b|\bEnglish\b|\bBritain\b|(?-i:\bU\.?K\.?\b)", "United Kingdom"),
    # The abbreviations in capitals only: "us" is a pronoun (2026-10-12).
    (r"\bAmerican\b|(?-i:\bU\.?\s?S\.?\s?A?\.?\b)|\bUnited States\b", "United States"),
    (r"\bJapanese\b|\bJapan\b", "Japan"),
    (r"\bItalian\b|\bItaly\b", "Italy"),
    (r"\bFrench\b|\bFrance\b", "France"),
    (r"\bCzech\b|\bCzechoslovak(?:ian)?\b", "Czech Republic"),
    (r"\bAustrian?\b|\bAustro-Hungarian\b", "Austria"),
    (r"\bBelgian?\b|\bBelgium\b", "Belgium"),
    (r"\bSpanish\b|\bSpain\b", "Spain"),
    (r"\bYugoslav(?:ian)?\b|\bSerbian?\b", "Yugoslavia"),
    (r"\bPolish\b|\bPoland\b", "Poland"),
    (r"\bRomanian?\b", "Romania"),
    (r"\bHungarian?\b", "Hungary"),
    (r"\bChinese\b|\bChina\b", "China"),
    (r"\bTurkish\b|\bTurkey\b|\bOttoman\b", "Turkey"),
    (r"\bGreek\b|\bGreece\b", "Greece"),
    (r"\bArgentin(?:e|ian)\b", "Argentina"),
    (r"\bBrazil(?:ian)?\b", "Brazil"),
    (r"\bPeruvian?\b", "Peru"),
    (r"\bChilean?\b", "Chile"),
    (r"\bPersian?\b|\bIranian?\b|\bIran\b", "Persia"),
    (r"\bNorwegian?\b|\bNorway\b", "Norway"),
    (r"\bDanish\b|\bDenmark\b", "Denmark"),
    (r"\bDutch\b|\bNetherlands\b|\bHolland\b", "Netherlands"),
    (r"\bPortuguese\b|\bPortugal\b", "Portugal"),
    (r"\bMexican?\b|\bMexico\b", "Mexico"),
    (r"\bSouth African\b", "South Africa"),
    (r"\bCanadian?\b|\bCanada\b", "Canada"),
    (r"\bIndian?\b|\bIshapore\b", "India"),
    (r"\bEgyptian?\b", "Egypt"),
    # Armscor's Rock Island Armory guns are made in Marikina (2026-10-15).
    (r"\bPhilippines?\b|\bPhilippine\b|\bFilipino\b", "Philippines"),
    # Grand Power builds the Stribog in Slovakia (2026-10-21).
    (r"\bSlovakia\b|\bSlovak(?:ian)?\b", "Slovakia"),
    # Arex builds the Delta in Slovenia (2026-11-03).
    (r"\bSlovenia\b|\bSlovenian\b", "Slovenia"),
    # IM Metal built the PHP MV-9 in Croatia, and Daewoo the DP51 in South
    # Korea (2026-12-03). "South" is required: "Korean War" dates a Garand.
    (r"\bCroatian?\b", "Croatia"),
    (r"\bSouth Korean?\b", "South Korea"),
    (r"\bEthiopian?\b", "Ethiopia"),
    (r"\bBulgarian?\b", "Bulgaria"),
    # Added with the modern shelf: 27 active listings say Israel or Israeli
    # and the armory could not spell the country at all, so an IWI or IMI row
    # had nowhere to put it. IMI and IWI are the firm's two names either side
    # of its 2005 split and are distinctive enough to read as the country, the
    # same way Tula and Izhevsk do for Russia.
    (r"\bIsraeli?\b|\bIMI\b|\bIWI\b", "Israel"),
)

MANUFACTURER_PATTERNS: tuple[tuple[str, str], ...] = (
    # The model designations too, because a dealer often gives only those:
    # "RUSSIAN M44 CARBINES" and "WW2 RUSSIAN 91/30 RIFLES" name no maker at
    # all. Deliberately not M38, which is a Carcano as often as it is a Mosin.
    (r"\bMosin[- ]?Nagant\b|\bM?91/30\b|\bM44\b", "Mosin-Nagant"),
    (r"\bTikka\b", "Tikka"),
    (r"\bVKT\b", "VKT"),
    (r"\bSAKO\b", "SAKO"),
    (r"\bMauser\b", "Mauser"),
    (r"\bEnfield\b", "Enfield"),
    (r"\bSpringfield\b", "Springfield"),
    (r"\bWinchester\b", "Winchester"),
    (r"\bRemington\b", "Remington"),
    (r"\bMarlin\b", "Marlin"),
    (r"\bSavage\b", "Savage"),
    (r"\bColt\b", "Colt"),
    (r"\bSmith\s*&?\s*Wesson\b|\bS&W\b", "Smith & Wesson"),
    (r"\bRuger\b", "Ruger"),
    (r"\bBeretta\b", "Beretta"),
    (r"\bBrowning\b", "Browning"),
    (r"\bGlock\b", "Glock"),
    (r"\bWalther\b", "Walther"),
    (r"\bLuger\b|\bP-?08\b", "Luger"),
    # "Arisika" is not a spelling anyone uses; it is what OCR makes of a
    # flyer's "ARISAKA", and a scanned page is a source like any other.
    (r"\bArisaka\b|\bArisika\b", "Arisaka"),
    (r"\bCarcano\b", "Carcano"),
    (r"\bSchmidt-?Rubin\b", "Schmidt-Rubin"),
    (r"\bHusqvarna\b", "Husqvarna"),
    (r"\bCarl Gustaf\b", "Carl Gustaf"),
    (r"\bSteyr\b", "Steyr"),
    (r"\bZastava\b", "Zastava"),
    (r"\bRadom\b", "Radom"),
    (r"\bTokarev\b|\bTT-?33\b", "Tokarev"),
    (r"\bNagant\b", "Nagant"),
    (r"\bIzhevsk\b", "Izhevsk"),
    (r"\bTula\b", "Tula"),
    (r"\bFN\b", "FN"),
    # ZB is Zbrojovka Brno, the same firm. Named by model because a bare "ZB"
    # is two letters that turn up inside other things; ZB26 and ZB37 are what
    # a dealer actually writes. Without this a ZB37 machine gun took its maker
    # from its cartridge and came back a Mauser.
    (r"\bCZ\b|\bBrno\b|\bZB\s?(?:26|37|30)\b", "CZ"),
    (r"\bVetterli\b", "Vetterli"),
    (r"\bBerthier\b", "Berthier"),
    (r"\bMannlicher\b", "Mannlicher"),
)


def _match_first(patterns: tuple[tuple[str, str], ...], text: str) -> str | None:
    for pattern, label in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return label
    return None


#: "Polish" the finish, which is not the nationality.
#:
#: A gun described as "High Polish blued" or whose bluing is "even though
#: showing wear" is not from Warsaw. 116 of the 247 listings filed under Poland
#: were German Lugers and Walthers in high polish, an Austrian Steyr whose
#: description reads "THE HIGH POLISH BLUING IS EVEN", and their like -- nearly
#: half the country's listings, and the single largest wrong answer the country
#: rules were giving.
#:
#: Capitalization cannot settle it: half these vendors type in capitals, so
#: "POLISH" is both. The words on either side can, and they are consistent --
#: the finish is always graded or always applied to something.
_POLISH_THE_FINISH = re.compile(
    r"\b(?:high|mirror|bright|deep|gloss|glossy|even|full|factory|original|beautiful"
    r"|nice|fine|excellent|good|superb|rust)\s+polish(?:ed|ing)?\b"
    r"|\bpolish(?:ed|ing)?\s+(?:blu\w+|finish\w*|surface\w*|steel|metal|job|work)\b",
    re.I,
)


def extract_country(title: str, description: str | None = None) -> str | None:
    """Country of origin, preferring the nationality that leads the title.

    **The rules come from the countries table when there is one**, so an
    operator can teach it that "Ishapore" means India without a deploy. See
    :mod:`app.services.countries` for why that is a process-wide registry
    rather than a session the way the maker list is.

    :data:`COUNTRY_PATTERNS` stays as the fallback and as the seed the table
    was built from. It answers for the test suite, which builds a classifier
    with no database, and for the minutes during an upgrade before the
    migration has run -- identically, because the table was seeded from it.
    """
    # Imported here rather than at the top of the file. This module has no
    # other dependency on the application -- it is regular expressions and
    # measurements, importable and testable on its own -- and a module-level
    # import of something that reaches the database would end that. The cost
    # is one dictionary lookup per call; the registry behind it is built once.
    from . import countries

    lead = _POLISH_THE_FINISH.sub(" ", (title or "")[:48])
    haystack = _POLISH_THE_FINISH.sub(" ", f"{title or ''} {description or ''}")

    if countries.available():
        # The lead of the title first, then the whole of it: a listing that
        # opens "Swedish" is Swedish however many other nationalities it goes
        # on to mention.
        return countries.match(lead) or countries.match(haystack)

    country = _match_first(COUNTRY_PATTERNS, lead)
    if country:
        return country
    return _match_first(COUNTRY_PATTERNS, haystack)


def extract_manufacturer(title: str, description: str | None = None) -> str | None:
    return _match_first(MANUFACTURER_PATTERNS, f"{title or ''} {description or ''}")


#: Any maker in the table above, as one alternation.
#:
#: Built from the table rather than beside it, so a maker added there is a
#: maker everywhere. Used by _without_attached_parts(), which runs long before
#: this point in the file but only ever at call time.
_NAMES_A_MAKER = re.compile(
    "|".join(f"(?:{pattern})" for pattern, _ in MANUFACTURER_PATTERNS), re.I
)


# ---------------------------------------------------------------------------
# Bore condition
# ---------------------------------------------------------------------------
#: Ordered most-specific-first; the first match wins.
BORE_GRADES: tuple[tuple[str, str], ...] = (
    (r"\bpoor\s+to\s+fair\b|\bfair\s+to\s+poor\b", "Poor to Fair"),
    (r"\bpoor\s+to\s+good\b", "Poor to Good"),
    (r"\bfair\s+to\s+good\b|\bgood\s+to\s+fair\b", "Fair to Good"),
    (r"\bpoor\b", "Poor"),
    (r"\bfair\b", "Fair"),
    (r"\bexcellent\b|\bvery\s+good\b|\bmint\b", "Excellent"),
    (r"\bgood\b", "Good"),
)


def extract_bore_condition(description: str | None) -> str | None:
    """Grade the bore from the description, or ``None`` if it isn't mentioned.

    Only sentences that actually contain the word "bore" are graded. Judging the
    whole description instead would pick up "overall condition is excellent" and
    report it as an excellent bore.
    """
    if not description:
        return None
    text = description.lower()
    if "bore" not in text:
        return None
    bore_sentences = " ".join(s for s in re.split(r"[.!?]+", text) if "bore" in s)
    if not bore_sentences:
        return None
    for pattern, grade in BORE_GRADES:
        if re.search(pattern, bore_sentences):
            return grade
    return None


class EnrichedFields(TypedDict):
    """The structured fields derived from a listing's free text."""

    caliber: str | None
    country: str | None
    manufacturer: str | None
    condition: str | None
    is_rifle: bool
    is_pistol: bool
    is_bayonet: bool
    is_parts_kit: bool
    #: A department trade-in. Not one of the mutually exclusive kinds above:
    #: a police trade-in Glock is still a handgun and is_pistol still says so.
    is_police_surplus: bool


def enrich(
    title: str,
    description: str | None = None,
    price: float | None = None,
    caliber: str | None = None,
    country: str | None = None,
    manufacturer: str | None = None,
    category: str | None = None,
    stated_kind: str | None = None,
    trust_description: bool = True,
) -> EnrichedFields:
    """Derive every structured field at once.

    Values a scraper already parsed off the page are trusted and passed through;
    only the gaps are filled by the heuristics. ``category`` is the vendor's own
    section name, which outranks the heuristics when it names a firearm type,
    and ``stated_kind`` is what they said about *this* listing, which outranks
    both.

    ``trust_description`` is false for a source whose prose is not about the
    listing it is attached to — a flyer read by OCR, where the text beside a
    product bleeds in from the panel next to it. The description is still used
    to tell a rifle from a handgun, which is a judgment about the whole block
    of text and survives some contamination; it is barred from supplying a
    caliber, a country, a maker or a condition, which are specific claims and
    do not.
    """
    evidence = description if trust_description else None
    stated_caliber = caliber
    caliber = caliber or extract_caliber(title, evidence)
    is_rifle, is_pistol = classify_firearm(
        title, description, caliber, price, category, stated_kind=stated_kind
    )

    # A parts kit is not a complete firearm, so it does not also count as one.
    # The same deference is_bayonet has always shown, and for the same reason:
    # the browse filter's five buckets are meant to partition the catalog, and
    # a listing in two of them is counted twice and read as whichever the
    # filter happens to ask about first. A Czech ZB37 heavy machine gun sold as
    # a kit was showing under Rifles.
    is_kit = _is_a_parts_kit(title, category, evidence)
    # A section that says bayonets outranks whatever the title's prose suggested
    # -- but not a kit, which outranks both. Arms of America sell a "Polish
    # Radom Military Collectors Package - Circle 11 AKM Parts Kit ... + Circle
    # 11 Bayonet", and the thing being sold is the kit.
    # A section that says bayonets means "this is not a firearm" even when it
    # does not establish *which* edged thing it is. "FRENCH M 1866 SWORD" is a
    # Chassepot sword bayonet and was read as a Chassepot **rifle**, because
    # the model matched and the word "bayonet" never appears. Suppressing the
    # firearm is safe on its own evidence; calling it a bayonet still needs
    # corroboration, because DuPage file bare scabbards and a K-BAR under
    # theirs.
    filed_as_edged = not is_kit and _BAYONET_SECTION.search(category or "") is not None
    in_bayonet_section = filed_as_edged and _is_a_bayonet(title, evidence, filed_as_edged)
    if is_kit or filed_as_edged:
        is_rifle = is_pistol = False
    # Settled here rather than in the dict below, because the caliber now
    # depends on it.
    #
    # Bayonet and kit are both kinds of "neither a rifle nor a handgun", so
    # they are only ever asked about a listing that is already neither.
    # "Springfield Trapdoor Rifle w/ Ramrod Bayonet" says bayonet and is a
    # rifle.
    #
    # And a kit outranks a bayonet for the same reason it outranks a rifle: the
    # buckets partition the catalog. Arms of America sell a "Polish Radom
    # Military Collectors Package - Circle 11 AKM Parts Kit ... + Circle 11
    # Bayonet & Circle 11 Magazine", which is a kit that happens to include a
    # bayonet, and it was filed under Bayonets -- where the word appears --
    # rather than under the thing being sold. Clearing the firearm flags above
    # is not enough on its own: it is what makes the bayonet question get asked
    # at all.
    is_bayonet = not (is_rifle or is_pistol or is_kit) and (
        in_bayonet_section or _is_a_bayonet(title, evidence)
    )
    return {
        # A bayonet is a blade. The cartridge in its title is the *rifle's* --
        # "1891 Carcano Bayonet", "NORWEGIAN M1 GARAND BAYONET", "CZECH VZ24
        # MAUSER BAYONET" -- and reading it put 89 bayonets into the browse
        # filter's caliber list, where somebody asking for .32 found blades.
        # Same rule the armory follows in fill_in: a designation on an
        # accessory names what it fits.
        #
        # A caliber the *vendor* put in a field of their own is still kept.
        # They had the thing in their hand, and this is a judgment about a
        # title rather than about them. A parts kit keeps its caliber either
        # way: a 9mm Sten kit really is 9mm.
        "caliber": stated_caliber if is_bayonet else caliber,
        "country": country or extract_country(title, evidence),
        "manufacturer": manufacturer or extract_manufacturer(title, evidence),
        "condition": extract_bore_condition(evidence),
        "is_rifle": is_rifle,
        "is_pistol": is_pistol,
        "is_bayonet": is_bayonet,
        "is_parts_kit": is_kit,
        # Not one of the mutually exclusive kinds above, on purpose. A police
        # trade-in Glock *is* a handgun, and the armory, the caliber work and
        # every "what is this" question should keep saying so; what changes is
        # only which bucket the browse filter counts it in. See KINDS in
        # services/search.py, where police surplus is taken out of Rifles and
        # Handguns so the five buckets still partition the catalog.
        "is_police_surplus": _is_police_surplus(
            category, is_firearm=is_rifle or is_pistol, title=title
        ),
    }
