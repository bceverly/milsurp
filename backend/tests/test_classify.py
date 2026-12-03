"""The heuristics that turn listing prose into structured fields."""

from __future__ import annotations

import pytest

from app.services import classify
from app.services.classify import (
    classify_firearm,
    enrich,
    extract_bore_condition,
    extract_caliber,
    extract_country,
    extract_manufacturer,
)


class TestCaliber:
    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("Mosin Nagant M91/30 7.62x54R", "7.62x54R"),
            ("German K98 Mauser rifle", "8mm Mauser"),
            ("Lee-Enfield No. 4 Mk I", ".303 British"),
            ("M1 Garand Springfield", ".30-06"),
            ("M1 Carbine, US", ".30 Carbine"),
            ("Russian SKS carbine", "7.62x39mm"),
            ("Walther PP pistol", ".32 ACP"),
            ("Makarov PM", "9x18 Makarov"),
            ("Swiss Schmidt-Rubin K31", "7.5x55 Swiss"),
            ("Japanese Arisaka Type 99", "7.7x58mm Arisaka"),
        ],
    )
    def test_model_implies_caliber(self, title, expected):
        assert extract_caliber(title) == expected

    def test_carcano_never_becomes_30_06(self):
        """Carcano descriptions routinely mention other calibers in passing."""
        description = "Italian rifle. Comparable in power to the .30-06 Springfield."
        assert extract_caliber("Carcano M91 rifle", description) == "6.5x52mm Carcano"

    def test_carcano_7_35_variant(self):
        assert extract_caliber("Carcano M38 7.35x51 short rifle") == "7.35x51mm Carcano"

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("Shotgun, 12 gauge", "12-gauge"),
            ("Shotgun, 20 guage", "20-gauge"),  # vendor misspelling
            ("Pistol in 9x19", "9mm"),
            ("Colt 1911 .45 ACP", ".45 ACP"),
        ],
    )
    def test_explicit_calibers_normalized(self, title, expected):
        assert extract_caliber(title) == expected

    @pytest.mark.parametrize(
        "title",
        ["Leather ammo pouch", "Cleaning kit", "Stripper clip, 5 round", "Steel helmet"],
    )
    def test_accessories_get_no_caliber(self, title):
        assert extract_caliber(title) is None

    def test_firearm_bundled_with_accessory_keeps_caliber(self):
        """'with holster' marks a bundle, not an accessory listing."""
        assert extract_caliber("Makarov pistol with original holster") == "9x18 Makarov"

    def test_empty_input(self):
        assert extract_caliber("") is None


class TestABoreWrittenOnItsOwn:
    """The number without the cartridge, which is how half the catalog reads.

    Legacy Collectibles describe a percussion revolver as "- .31" and a Yugoslav
    Mauser as "8mm", and neither used to produce a caliber at all: 78 of their
    listings had an empty caliber column while the number sat in the title.
    """

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            # 8mm on a Mauser-pattern rifle, which is what a bare 8mm means
            # once Lebel and Nambu have had their turn.
            ("Yugoslavian M48 Bolt Action Rifle 8mm (L2026-02099)", "8mm Mauser"),
            ("Late War Walther K43 Semi-Auto Rifle 8mm", "8mm Mauser"),
            ("WWII German SS Issued converted Gew 98 8mm (R42670)", "8mm Mauser"),
            # Inches, the percussion end of the catalog.
            ("First Model Remington Beals M1857 Revolver - .31 Cal", ".31"),
            ("Factory-Nickel Colt M1877 Thunderer Revolver - .41", ".41"),
            ("US Civil War Burnside Saddle Ring Carbine - .54 Burnside", ".54"),
            ("Antique Webley W.G. Target Model 1892 Revolver - .450 Mark I", ".450"),
            # Millimeters with no case length.
            ("AUGUST MENZ LILIPUT MODEL 1925, 4.25MM SEMI AUTO PISTOL", "4.25mm"),
        ],
    )
    def test_the_number_is_read(self, title, expected):
        assert extract_caliber(title) == expected

    def test_a_named_cartridge_still_wins(self):
        """The bare number is the weaker statement, so it is tried last."""
        assert extract_caliber("German K98 Mauser 7.92x57") == "8mm Mauser"
        assert extract_caliber("Colt 1911 .45 ACP") == ".45 ACP"

    def test_bare_8mm_never_takes_a_lebel_or_a_nambu(self):
        assert extract_caliber("Berthier Carbine 8mm Lebel") == "8mm Lebel"
        assert extract_caliber("Japanese Type 14 Nambu Pistol 8mm") == "8mm Nambu"

    def test_the_cents_of_a_price_are_not_a_caliber(self):
        """Which is why the list of bores is closed rather than any two digits:
        a description carrying "$1,250.50" would otherwise read as a .50."""
        assert extract_caliber("Antique Revolver, reduced from $1,250.50") is None

    def test_nor_is_a_number_too_big_to_be_a_small_arm(self):
        assert extract_caliber("Photographed with a 35mm lens") is None
        assert extract_caliber("Bofors 40mm anti-aircraft gun") is None

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("Winchester Model 1873 .44-40 - 1882 mfg", ".44-40 Winchester"),
            ("Springfield Trapdoor Rifle .45-70", ".45-70 Government"),
            ("Colt Single Action Army .32-20", ".32-20 Winchester"),
            ("Winchester Model 1892 .38-40", ".38-40 Winchester"),
            ("Krag-Jorgensen Rifle .30-40 Krag", ".30-40 Krag"),
        ],
    )
    def test_a_hyphenated_name_keeps_both_halves(self, title, expected):
        """Bore and powder charge, and the second number is what says which
        cartridge it is. ".44-40" read as a bare .44, or ".32-20" read by the
        ".32" rule as a .32 ACP, throws that away."""
        assert extract_caliber(title) == expected


class TestAnAccessoryWordInsideAnotherWord:
    """ "spring" is inside "Springfield", and that was not a hypothetical.

    The accessory list was matched as substrings, so every Springfield in the
    catalog was an accessory and never got a caliber — 23 of the 28 there.
    """

    def test_springfield_is_not_a_spring(self):
        assert extract_caliber("Springfield Model 1903 .30-06") == ".30-06"
        assert extract_caliber("Springfield Trapdoor .45-70") == ".45-70 Government"

    def test_nor_is_recovered_a_cover(self):
        assert extract_caliber("M1 Garand recovered from a barn, .30-06") == ".30-06"

    def test_but_a_spring_is_still_a_spring(self):
        assert extract_caliber("Recoil spring assembly, .45 ACP") is None
        assert extract_caliber("Canvas ammo pouch, 8mm") is None

    def test_an_optic_is_named_by_what_it_ends_in(self):
        """Which is why "scope" is the one keyword still allowed a prefix: a
        telescope and a periscope are the same kind of thing as a scope and
        neither of them is spelled like one."""
        assert extract_caliber("Carl Zeiss Jena 10x60 Marina Romana Periscope") is None
        assert extract_caliber("ZF41 telescope, 8mm") is None


class TestClassification:
    @pytest.mark.parametrize(
        "title",
        ["Mosin Nagant M91/30 rifle", "M1 Garand", "SKS carbine", "Lee-Enfield No.4"],
    )
    def test_rifles(self, title):
        is_rifle, is_pistol = classify_firearm(title, price=500.0)
        assert is_rifle and not is_pistol

    @pytest.mark.parametrize(
        "title",
        ["Luger P08 pistol", "Makarov PM", "Tokarev TT-33", "Webley revolver"],
    )
    def test_pistols(self, title):
        is_rifle, is_pistol = classify_firearm(title, price=500.0)
        assert is_pistol and not is_rifle

    @pytest.mark.parametrize(
        "title",
        [
            "Rifle cleaning kit",
            "Scope mount for Mauser",
            "Pistol grip, polymer",
            "Bayonet, German",
            "Tripod for MG34",
        ],
    )
    def test_accessories_are_neither(self, title):
        assert classify_firearm(title, price=200.0) == (False, False)

    def test_a_cheap_thing_that_does_not_say_what_it_is_is_not_a_firearm(self):
        """The price floor keeps accessories out of the firearm filters.

        It used to be absolute — "nothing under $70 is a firearm, whatever the
        title claims" — and that was wrong in the one direction that matters.
        On a flyer read by OCR the price is the *least* reliable field on the
        page, and using it to overrule a listing headed "WW2 RUSSIAN 91/30
        RIFLES" excluded five genuine firearms from a single page. The floor
        still decides when the title does not say.
        """
        assert classify_firearm("Mosin Nagant, as is", price=25.0) == (False, False)
        assert classify_firearm("Assorted small parts lot", price=25.0) == (False, False)

    def test_a_title_that_says_rifle_outranks_the_price(self):
        assert classify_firearm("WW2 RUSSIAN 91/30 RIFLES", price=20.0) == (True, False)

    def test_title_wins_when_both_match(self):
        """A rifle description mentioning a pistol must stay a rifle."""
        is_rifle, is_pistol = classify_firearm(
            "Mauser rifle", "Sold alongside a Luger pistol.", price=900.0
        )
        assert is_rifle and not is_pistol

    def test_rifle_caliber_overrules_a_pistol_keyword(self):
        _is_rifle, is_pistol = classify_firearm(
            "Mauser pistol carbine", caliber="8mm Mauser", price=900.0
        )
        assert not is_pistol

    def test_firearm_with_magazine_is_still_a_firearm(self):
        is_rifle, _ = classify_firearm("Vz.58 rifle with magazine", price=800.0)
        assert is_rifle

    def test_bare_magazine_is_not(self):
        assert classify_firearm("Magazine, 10 round steel", price=90.0) == (False, False)


class TestCountryAndManufacturer:
    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("GERMAN K98 Mauser", "Germany"),
            ("RUSSIAN Mosin Nagant", "Russia"),
            ("ITALIAN Carcano M91", "Italy"),
            ("BRITISH Lee-Enfield", "United Kingdom"),
            ("FINNISH M39", "Finland"),
            ("SWISS K31", "Switzerland"),
        ],
    )
    def test_leading_nationality_wins(self, title, expected):
        assert extract_country(title) == expected

    @pytest.mark.parametrize(
        ("title", "description"),
        [
            ("Beautiful, High Polish Police Eagle/C Walther", None),
            ("Excellent, High Polish, Police Eagle/L Mauser Luger Rig", None),
            ("SIG P210 BASEL POLICE", "Original high polish blued finish and walnut grips."),
            ("STEYR DAIMLER MANNLICHER MOD L", "THE HIGH POLISH BLUING IS EVEN."),
        ],
    )
    def test_polish_the_finish_is_not_the_nationality(self, title, description):
        """A gun in "High Polish blued" is not from Warsaw.

        116 of the 247 listings filed under Poland were German Lugers and
        Walthers in high polish, and an Austrian Steyr whose description reads
        "THE HIGH POLISH BLUING IS EVEN" -- nearly half the country, and the
        largest single wrong answer the country rules were giving. 28 of them
        were SIG P210s, which is how it was found: the model row could not take
        a country from its own listings because they voted Poland 28,
        Switzerland 27.
        """
        assert extract_country(title, description) != "Poland"

    @pytest.mark.parametrize(
        ("title", "description"),
        [
            ("Polish P-64 9X18 Model M Makarov", None),
            ("POLISH Model P-64", None),
            ("Polish Tokarev Stripped Frame", None),
            ("Radom VIS wz.35", "Polish army contract, Eagle over 11."),
            ("Cutaway WZ-88 Tantal AK-74 Parts Kit", "a fine addition to any Polish collection."),
        ],
    )
    def test_but_the_nationality_still_reads(self, title, description):
        """Capitalization cannot settle it -- half these vendors type in
        capitals, so "POLISH" is both words. The neighbours settle it."""
        assert extract_country(title, description) == "Poland"

    def test_title_beats_description(self):
        """The vendors lead with the country; the body mentions others."""
        assert extract_country("FINNISH M39 rifle", "Built on a Russian receiver.") == "Finland"

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("Mosin-Nagant M91/30", "Mosin-Nagant"),
            ("Mauser K98k", "Mauser"),
            ("Springfield 1903", "Springfield"),
            ("Smith & Wesson revolver", "Smith & Wesson"),
        ],
    )
    def test_manufacturer(self, title, expected):
        assert extract_manufacturer(title) == expected

    def test_unknown_returns_none(self):
        assert extract_manufacturer("Unmarked trench club") is None


class TestBoreCondition:
    def test_grades_only_bore_sentences(self):
        """'overall excellent' must not become an excellent bore."""
        text = "Overall condition is excellent. The bore is dark and pitted, poor."
        assert extract_bore_condition(text) == "Poor"

    def test_ranges(self):
        assert extract_bore_condition("Bore is fair to good.") == "Fair to Good"

    def test_no_mention(self):
        assert extract_bore_condition("A nice rifle in great shape.") is None

    def test_none_input(self):
        assert extract_bore_condition(None) is None


class TestEnrich:
    def test_fills_every_field(self):
        result = enrich("GERMAN K98 Mauser rifle", "Bore is excellent.", 900.0)
        assert result["caliber"] == "8mm Mauser"
        assert result["country"] == "Germany"
        assert result["manufacturer"] == "Mauser"
        assert result["condition"] == "Excellent"
        assert result["is_rifle"] is True
        assert result["is_pistol"] is False

    def test_scraper_supplied_values_are_trusted(self):
        """A caliber parsed off the page beats anything guessed from prose."""
        result = enrich("Some rifle", None, 500.0, caliber="6.5x55 Swedish")
        assert result["caliber"] == "6.5x55 Swedish"


class TestVetoesReadTheTitleOnly:
    """A firearm's own description mentions its parts. That is not a veto.

    Measured against the live catalogs before this was fixed: reading the
    description here wrongly rejected 17 of 58 Empire Arms listings and 61 of
    210 Royal Tiger listings, every one of them a real firearm.
    """

    def test_a_rifle_whose_description_mentions_its_bolt_is_still_a_rifle(self):
        is_rifle, is_pistol = classify.classify_firearm(
            "C Grade Vetterli Model 1870/87 Rifle Caliber 10.4x47mmR",
            "Serial numbers match. The rifle bolt is in good order and the bore is bright.",
            caliber="10.4x47mmR",
            price=149.99,
        )
        assert is_rifle is True
        assert is_pistol is False

    def test_an_accessory_named_in_the_title_is_still_vetoed(self):
        is_rifle, is_pistol = classify.classify_firearm(
            "Mosin Nagant rifle bolt, matching",
            "A spare bolt for the 91/30.",
            price=95.0,
        )
        assert (is_rifle, is_pistol) == (False, False)


class TestVendorCategoryOutranksHeuristics:
    """A dealer who files a listing under "Handguns" has settled the question."""

    def test_category_names_the_type(self):
        assert classify.kind_from_category("Rifle") == (True, False)
        assert classify.kind_from_category("Handguns") == (False, True)
        assert classify.kind_from_category("Revolvers") == (False, True)

    def test_a_category_that_says_nothing_defers_to_the_heuristics(self):
        for category in (None, "", "Antique", "Deal of the Day", "Shop All", "Parts Kit"):
            assert classify.kind_from_category(category) is None

    def test_a_contradictory_category_defers_too(self):
        assert classify.kind_from_category("Rifles & Handguns") is None

    def test_it_rescues_a_pistol_no_pattern_would_catch(self):
        # "BELGIAN Model 1910/22 Browning" names neither a pistol nor a rifle,
        # and it is a pistol. Only the vendor's section knows.
        title = "BELGIAN Model 1910/22 Browning"
        assert classify.classify_firearm(title, price=400.0) == (False, False)
        assert classify.classify_firearm(title, price=400.0, category="Handgun") == (False, True)

    def test_enrich_passes_the_category_through(self):
        derived = classify.enrich("Some Old Thing", price=400.0, category="Handgun")
        assert derived["is_pistol"] is True
        assert derived["is_rifle"] is False


class TestPluralsAreRecognized:
    """ "RIFLES" is not "rifle", and a dealer's catalog is written in plurals.

    A word boundary after "rifle" does not match "rifles", so the
    singular-only patterns silently skipped most of a listing page: measured
    against the stored catalog, six of the eight titles naming more than one
    firearm were classified as neither rifle nor pistol.
    """

    @pytest.mark.parametrize(
        "title",
        [
            "1893 SPANISH MAUSER LONG RIFLES",
            "RUSSIAN M44 CARBINES",
            "SPANISH 1916 SHORT RIFLES 7x57 as is",
            "1910 MEXICAN MAUSER RIFLES",
        ],
    )
    def test_plural_rifles(self, title):
        assert classify.classify_firearm(title, price=300.0) == (True, False)

    @pytest.mark.parametrize(
        "title",
        ["S&W MODEL 10 PISTOLS", "BRITISH Webley Mk VI revolvers", "Assorted HANDGUNS"],
    )
    def test_plural_handguns(self, title):
        assert classify.classify_firearm(title, price=300.0) == (False, True)

    def test_the_singular_still_works(self):
        assert classify.classify_firearm("Mosin Nagant M38 carbine", price=300.0) == (True, False)
        assert classify.classify_firearm("Luger P08 pistol", price=900.0) == (False, True)


class TestThingsSoldBesideFirearms:
    """A dealer's catalog is not only firearms, and prose bleeds between them."""

    def test_a_blanket_is_not_a_rifle(self):
        # Reported from a real scan: the neighboring panel's text bled into
        # this listing's description and it was filed as a rifle.
        assert classify.classify_firearm(
            "HAND WOVEN EXTRA LARGE VAQUERO BLANKETS",
            "Native hand spun and woven. Ships with the rifle order.",
            price=99.0,
        ) == (False, False)

    @pytest.mark.parametrize(
        "title",
        ["WW2 US GI HELMETS, no liner", "Original unit patches", "Reference book, Mauser rifles"],
    )
    def test_other_goods_are_not_firearms(self, title):
        assert classify.classify_firearm(title, price=99.0) == (False, False)


class TestColtPolicePositive:
    """ "Colt PP" on a dealer's flyer is a revolver, not an unknown."""

    @pytest.mark.parametrize(
        "title",
        ["COLT PP .38 FRAMES. Most have bbl& maybe few parts", "Colt Police Positive .38"],
    )
    def test_it_is_a_handgun(self, title):
        assert classify.classify_firearm(title, price=99.0) == (False, True)


class TestACheapFrameIsStillAFirearm:
    """The one exception to the price floor, and why it is drawn there.

    Below $70 a listing is a part or an accessory, whatever it is called — a
    $25 "Mosin Nagant rifle" is a book or a toy. A frame or a receiver is
    different in kind: it is the serialized part, it is what the law regulates,
    and it is the firearm. A dealer's "COLT PP .38 FRAMES" at $29 came back as
    neither rifle nor pistol before this.
    """

    def test_a_cheap_handgun_frame_is_a_handgun(self):
        assert classify.classify_firearm("COLT PP .38 FRAMES", price=29.0) == (False, True)

    def test_a_cheap_rifle_receiver_is_a_rifle(self):
        assert classify.classify_firearm("Stripped AR-15 lower receiver", price=45.0) == (
            True,
            False,
        )

    def test_a_parts_kit_with_no_frame_is_not_a_firearm(self):
        # Which is the whole point of a dealer saying so.
        for title in (
            "Enfield parts kits, no frame",
            "K98 parts kit without receiver",
            "Mauser parts set, less frame",
        ):
            assert classify.classify_firearm(title, price=48.88) == (False, False)

    def test_the_floor_still_applies_to_everything_else(self):
        assert classify.classify_firearm("Mosin Nagant, as is", price=25.0) == (False, False)
        # An accessory named ahead of the firearm is an accessory, and the
        # floor is not what decides it.
        assert classify.classify_firearm("Leather sling for a Mauser rifle", price=20.0) == (
            False,
            False,
        )

    def test_a_frame_with_no_firearm_named_is_still_nothing(self):
        # "Picture frames" should not become handguns.
        assert classify.classify_firearm("Wooden picture frames, lot of 3", price=30.0) == (
            False,
            False,
        )


class TestTheTitleOutranksTheDescription:
    """When the two disagree, the heading is the claim.

    This matters most for OCR'd flyers, where a neighboring panel's prose
    bleeds into a listing's description: "COLT PP .38 FRAMES" arrived carrying
    a paragraph about Russian carbines and was filed as a rifle.
    """

    def test_a_handgun_title_beats_rifle_prose(self):
        assert classify.classify_firearm(
            "COLT PP .38 FRAMES",
            "RUSSIAN M44 CARBINES good condition. WW2 ENFIELD rifles as is.",
            price=29.0,
        ) == (False, True)

    def test_a_rifle_title_beats_handgun_prose(self):
        assert classify.classify_firearm(
            "1893 SPANISH MAUSER LONG RIFLES",
            "Found a small lot. Pistol grip stocks available too.",
            price=110.88,
        ) == (True, False)

    def test_when_the_title_names_both_the_leading_word_still_decides(self):
        is_rifle, is_pistol = classify.classify_firearm(
            "Mauser rifle sold with a Luger pistol", price=900.0
        )
        assert is_rifle and not is_pistol


class TestACaliberDoesNotOverrideANamedPistol:
    """The caliber rule is for prose, not for a title that says "pistol".

    A caliber is often extracted from the description, and on an OCR'd flyer
    the description carries whatever the neighboring panel said: "MAUSER C96
    PISTOL KITS" picked up "8mm Mauser" from the column beside it and stopped
    being a handgun on the strength of it.
    """

    def test_a_rifle_caliber_does_not_unmake_a_named_pistol(self):
        assert classify.classify_firearm(
            "MAUSER C96 PISTOL KITS",
            "with frames, used, good condition. 8mm Mauser rifles also available.",
            caliber="8mm Mauser",
            price=278.88,
        ) == (False, True)

    def test_it_still_rescues_a_rifle_described_with_a_pistol_word(self):
        _is_rifle, is_pistol = classify.classify_firearm(
            "GERMAN K98 Mauser",
            "Comes with a holster for the pistol cartridge conversion.",
            caliber="8x57",
            price=900.0,
        )
        assert not is_pistol

    def test_a_title_naming_both_still_defers_to_the_caliber(self):
        """ "Mauser pistol carbine" is genuinely ambiguous; the caliber decides."""
        _is_rifle, is_pistol = classify.classify_firearm(
            "Mauser pistol carbine", caliber="8mm Mauser", price=900.0
        )
        assert not is_pistol

    def test_enrich_extracts_a_caliber_without_losing_the_handgun(self):
        derived = classify.enrich(
            "MAUSER C96 PISTOL KITS",
            "with frames, used. 8mm Mauser mentioned nearby.",
            278.88,
            category="Flyer",
        )
        assert derived["is_pistol"] is True
        assert derived["is_rifle"] is False


class TestAccessoryOrBundle:
    """A listing is titled for the thing being sold, so order decides.

    "Leather sling for a Mauser rifle" and "Mosin Nagant rifle with sling" both
    name an accessory and a firearm. Whichever is named first is the thing.
    """

    @pytest.mark.parametrize(
        "title",
        [
            "Leather sling for a Mauser rifle",
            "Leather ammo pouch, Wehrmacht",
            "Holster for a Luger pistol",
            "Bayonet scabbard, K98",
        ],
    )
    def test_the_accessory_comes_first(self, title):
        assert classify.classify_firearm(title, price=400.0) == (False, False)

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("Mosin Nagant rifle with sling and cleaning rod", (True, False)),
            ("Makarov pistol with original holster", (False, True)),
            ("K98 Mauser rifle, bayonet and scabbard included", (True, False)),
        ],
    )
    def test_the_firearm_comes_first(self, title, expected):
        assert classify.classify_firearm(title, price=400.0) == expected


class TestBarrelledReceivers:
    """ "BBL REC" is a barreled receiver: the serialized part with a barrel."""

    @pytest.mark.parametrize(
        "title",
        [
            "JAP ARISIKA BBL REC .T-99, T-38, CARBINE AND RIFLE",
            "GAHENDRA MARTINI RIFLE BBL Action/Rec",
            "Mauser barreled receiver, matching",
        ],
    )
    def test_it_is_the_firearm_even_below_the_price_floor(self, title):
        assert classify.classify_firearm(title, price=45.0) == (True, False)


class TestModelsTheHeuristicsDidNotKnow:
    @pytest.mark.parametrize(
        "title",
        [
            "JAP ARISAKA Type 99, matching",
            "Italian Vetterli 1870/87, as is",
            "Swiss Schmidt-Rubin K31",
            "GAHENDRA MARTINI, Nepalese",
        ],
    )
    def test_they_are_rifles(self, title):
        is_rifle, _is_pistol = classify.classify_firearm(title, price=400.0)
        assert is_rifle


class TestDesignationsSomebodyHadToTellUs:
    """Names whose type cannot be read out of the words.

    Everything else here is a rule about English or about the trade in
    general. This table is the opposite: single designations, each one
    present because somebody who knows the market said what it is. The
    rules cannot derive these, so they are asserted, and the table is
    consulted first.
    """

    def test_the_enfield_no1_mk2_is_the_revolver(self):
        # Reported by the site's owner. Note it is *not* the No.1 Mk III,
        # which is the SMLE rifle -- hence a deliberately narrow pattern.
        for title in (
            "WW2 ENFIELD NO1 MK2 PARTS KITS",
            "Enfield No.1 Mk.2 revolver, .38",
            "ww2 enfield no 1 mk 2 parts kits",
        ):
            assert classify.classify_firearm(title, price=48.88) == (False, True)

    def test_it_outranks_the_no_frame_veto(self):
        """A named handgun kit is still a handgun.

        The dealer sells "revolver kits" and "pistol kits" as handguns, and
        counts them that way. A general "no frame" is what stops an unnamed
        parts pile; it does not unname something we were told the type of.
        """
        assert classify.classify_firearm(
            "WW2 ENFIELD NO1 MK2 PARTS KITS. No frame", price=48.88
        ) == (False, True)

    def test_the_smle_is_untouched(self):
        for title in (
            "BRITISH Lee-Enfield No.4 Mk I rifles",
            "Enfield No1 Mk3 SMLE, .303",
        ):
            is_rifle, is_pistol = classify.classify_firearm(title, price=400.0)
            assert (is_rifle, is_pistol) == (True, False), title


class TestPartsAndAccessories:
    """Things a dealer sells beside firearms, at firearm prices.

    Royal Tiger lists $449 AK parts kits and $149 barrels among the rifles;
    neither is a firearm. Reported from the live catalog by the site's owner:
    "any 'parts kit' is in that category".
    """

    @pytest.mark.parametrize(
        "title",
        [
            "Polish AK Underfolder Parts Kits with Rear Sight & Live Barrel, 7.62x39",
            "Ethiopian Gafat ET-97 AK Parts Kit with Live Barrel, 7.62x39",
            "East German KM 72 AK Parts Kits with Live Barrel, POOR BORE",
            "K98 Mauser parts kit",
        ],
    )
    def test_a_parts_kit_is_parts(self, title):
        assert classify.classify_firearm(title, price=449.99) == (False, False)

    def test_a_kit_named_for_a_handgun_is_still_a_handgun(self):
        """The dealer's own way of selling one, and not the phrase "parts kit"."""
        for title in ("S&W K-Frame Snub Nose Revolver Kits", "CZ 50/70 Pistol Kits"):
            assert classify.classify_firearm(title, price=88.0) == (False, True)

    def test_a_buttstock_is_not_a_rifle(self):
        assert classify.classify_firearm(
            "AK-47 Black Polymer Buttstock with hardware", price=129.99
        ) == (False, False)

    @pytest.mark.parametrize(
        "title",
        [
            'AK47 / AKM 16" Chrome Lined Barrels, New Production Parkerized, 7.62x39',
            'AK47 / AKM 16" BARRELS, NEW PRODUCTION, CHROME LINED BARREL, IN THE WHITE',
        ],
    )
    def test_a_loose_barrel_is_not_a_rifle(self, title):
        assert classify.classify_firearm(title, price=149.99) == (False, False)

    def test_but_a_barreled_action_still_is(self):
        """The distinction the owner drew: barrels, "not barreled action"."""
        assert classify.classify_firearm(
            "Berthier 1907/15 barreled action, shortened barrel, Serial number 19668",
            price=149.99,
        ) == (True, False)

    def test_a_rifle_sold_with_a_new_stock_is_a_rifle(self):
        # The accessory is named after the firearm, so the firearm is the thing.
        assert classify.classify_firearm(
            "Gunsmith Special Yugo SKS MODEL 59/66 CAL. 7.62x39 with New Production Stock",
            price=349.99,
        ) == (True, False)


class TestLicensesAreNotProducts:
    """C&R and FFL are licenses the ATF issues, not things anybody sells.

    They are on every surplus listing, because every listing has to say which
    one a buyer needs. That makes them behave like a product name: set in
    capitals like one, sitting next to a price like one — "Add frame for
    $38.88. C&R/FFL required." — and on a flyer read by OCR that was enough to
    produce a $38.88 listing called "C&R/FFL".
    """

    @pytest.mark.parametrize(
        "title",
        [
            "C&R/FFL",
            "FFL",
            "C&R required",
            "No FFL required",
            "FFL or C&R req.",
            "Curio and Relic",
            "C & R only",
        ],
    )
    def test_a_title_that_is_only_a_license_names_nothing(self, title):
        assert classify.names_only_a_license(title)
        assert classify.classify_firearm(title, price=38.88) == (False, False)

    @pytest.mark.parametrize(
        "title",
        [
            "1888 GERMAN COMMISSION RIFLE",
            "ENFIELD NO1 MK2 PARTS KITS",
            "WW2 RUSSIAN 91/30 RIFLES C&R/FFL required",
            "COLT PP .38 FRAMES, FFL required",
        ],
    )
    def test_a_listing_that_merely_requires_one_is_untouched(self, title):
        assert not classify.names_only_a_license(title)

    def test_it_outranks_the_vendor_category(self):
        """No category can make a license into a rifle."""
        assert classify.classify_firearm("C&R/FFL", category="Rifles", price=300.0) == (
            False,
            False,
        )

    def test_a_license_is_ruled_out_rather_than_merely_unknown(self):
        """The difference matters to anything that fills gaps from elsewhere."""
        assert classify.is_ruled_out("C&R/FFL required")


class TestAMakersNameIsTheLastResortForACaliber:
    """Mauser and Enfield each made a famous rifle and a famous revolver.

    The name alone points at the rifle, which is right for a listing that says
    nothing more and wrong the moment it does. "MAUSER C96 PISTOL KITS" came
    back in 8mm Mauser — the 98's cartridge, not the C96's — and "ENFIELD NO1
    MK2 PARTS KITS", a .38 revolver, came back in .303 British.
    """

    def test_a_maker_alone_still_answers_for_a_rifle(self):
        assert classify.extract_caliber("1903 TURKISH CONTRACT MAUSERS") == "8mm Mauser"
        assert classify.extract_caliber("ENFIELD NO4 MK1 RIFLES") == ".303 British"

    def test_but_never_for_a_handgun(self):
        assert classify.extract_caliber("MAUSER C96 PISTOL KITS") is None
        assert classify.extract_caliber("Mauser C96 Broomhandle") is None

    def test_including_one_only_a_designation_identifies(self):
        """The Enfield No.1 Mk.2 does not say "revolver" anywhere in its name."""
        assert classify.extract_caliber("ENFIELD NO1 MK2 PARTS KITS") is None

    def test_an_explicit_caliber_beats_the_maker(self):
        """The maker rule used to be reached first and overrule the page."""
        assert classify.extract_caliber("Spanish Mauser 7x57 short rifle") == "7x57mm Mauser"

    def test_a_model_rule_still_beats_both(self):
        assert classify.extract_caliber("GERMAN K98 Mauser rifle") == "8mm Mauser"
        assert classify.extract_caliber("BRITISH Lee-Enfield No4 Mk1") == ".303 British"

    def test_a_dealer_sells_them_in_lots(self):
        """ "MAUSERS" is not "MAUSER" to a word boundary."""
        assert classify.extract_caliber("Lot of Mausers, as is") == "8mm Mauser"


class TestDescriptionsThatAreNotAboutTheirListing:
    """A flyer read by OCR carries the panel next door into every description.

    Reading it is useful. Deriving facts from it is not: it filed hand-woven
    blankets under 8mm Mauser and put a Japanese Arisaka in Sweden.
    """

    BLED = "8mm Mauser, Swedish steel, excellent bore. $47.88 C&R"

    def test_by_default_a_description_is_evidence(self):
        found = classify.enrich("HAND WOVEN BLANKETS", self.BLED)
        assert found["caliber"] == "8mm Mauser"
        assert found["country"] == "Sweden"

    def test_and_for_a_bleeding_source_it_is_not(self):
        found = classify.enrich("HAND WOVEN BLANKETS", self.BLED, trust_description=False)
        assert found["caliber"] is None
        assert found["country"] is None
        assert found["condition"] is None

    def test_the_title_still_answers(self):
        found = classify.enrich(
            "6.5MM ITALIAN CARCANO CARBINES", self.BLED, trust_description=False
        )
        assert found["caliber"] == "6.5x52mm Carcano"
        assert found["country"] == "Italy"

    def test_the_rifle_handgun_split_still_reads_the_description(self):
        """A judgment about a whole block of text survives some contamination;
        a specific claim like a caliber does not."""
        found = classify.enrich("GAHENDRA MARTINI", "a fine old rifle", trust_description=False)
        assert found["is_rifle"] is True

    def test_what_a_vendor_states_is_still_taken(self):
        found = classify.enrich("Blankets", self.BLED, caliber="8mm", trust_description=False)
        assert found["caliber"] == "8mm"


class TestACartridgeNamedAfterItsDesigner:
    """This table names the maker wherever the cartridge does, and that is
    where a listing gets a maker it never mentions.

    "SPANISH 1916 SHORT RIFLES 7x57" is a Mauser and says so nowhere. Left as
    a bare "7x57" by the generic metric fallback, it named nobody.
    """

    def test_7x57_is_a_mauser_cartridge(self):
        assert classify.extract_caliber("SPANISH 1916 SHORT RIFLES 7x57 as is") == "7x57mm Mauser"

    def test_and_is_not_confused_with_8x57(self):
        assert classify.extract_caliber("SPANISH M43 RIFLES 8x57 as is") == "8mm Mauser"

    @pytest.mark.parametrize(
        ("caliber", "expected"),
        [
            ("8mm Mauser", "Mauser"),
            ("7x57mm Mauser", "Mauser"),
            ("6.5x52mm Carcano", "Carcano"),
            ("7.7x58mm Arisaka", "Arisaka"),
            (".45 ACP", None),
            ("7.62x54R", None),
        ],
    )
    def test_the_label_is_read_for_a_maker(self, caliber, expected):
        """Only what the name actually says. 7.62x54R is a Mosin cartridge and
        does not say so, which is what the catalog scan is for."""
        assert classify.extract_manufacturer(caliber) == expected


class TestCalibersFoundByAuditingTheCatalog:
    """Found by asking the catalog which listings have caliber-shaped text in
    the title and no caliber recorded — which is what the "Unknown" bucket in
    the filters is for.
    """

    def test_a_trailing_mm_no_longer_hides_a_caliber(self):
        """The class bug behind three of these.

        The generic metric rule ended in a word boundary, and "10.35x22mm" has
        none between the 22 and the mm — so it matched nothing at all.
        """
        assert classify.extract_caliber("Bodeo M1889 Revolver, 10.35x22mm") == "10.35x22mm"
        assert classify.extract_caliber("Beaumont Rifle Cal. 11x52mm") == "11x52mm"

    def test_and_the_label_is_not_shouted(self):
        """Upper-cased for the R of a rimmed cartridge, then mm put back."""
        assert classify.extract_caliber("Rifle 7.62x54R") == "7.62x54R"
        assert "MM" not in (classify.extract_caliber("Revolver 10.35x22mm") or "")

    @pytest.mark.parametrize(
        "title",
        [
            "BAYARD MODEL 1908 .25ACP/6.35 SEMI-AUTO PISTOL",
            "Colt Vest Pocket .25 ACP",
            "Browning 6.35mm pocket pistol",
        ],
    )
    def test_25_acp_however_it_is_written(self, title):
        """A dealer writes it with no space, or under its metric name, or both
        at once."""
        assert classify.extract_caliber(title) == ".25 ACP"

    @pytest.mark.parametrize(
        ("title", "caliber"),
        [
            ("33004- RUGER NO. 1 SINGLE SHOT .25-06 CAL. RIFLE", "25-06 Remington"),
            ("Remington 700 25-06 Rem", "25-06 Remington"),
            ("WINCHESTER MODEL 1892 .25-20 WCF LEVER ACTION RIFLE", ".25-20 Winchester"),
            ("Winchester Model 1894 .25-35 WCF", ".25-35 Winchester"),
        ],
    )
    def test_a_hyphenated_25_is_a_rifle_cartridge(self, title, caliber):
        """Each was stored as .25 ACP until 2026-10-15: the bare ".25" took the
        start of the name."""
        assert classify.extract_caliber(title) == caliber

    def test_the_metric_name_for_8mm_mauser(self):
        assert classify.extract_caliber("Yugoslavian 24/47 rifle 7.92x57mm") == "8mm Mauser"

    def test_8mm_lebel_spelled_out(self):
        assert classify.extract_caliber("M16 Carbine 8mm Lebel") == "8mm Lebel"

    def test_the_japanese_6_5(self):
        assert classify.extract_caliber("Japanese Training Rifle 6.5x50mm") == "6.5x50mm Arisaka"

    def test_38_after_380_so_the_longer_number_wins(self):
        assert classify.extract_caliber("Beretta 1934 .380 ACP") == ".380 ACP"
        assert classify.extract_caliber("COLT PP .38 FRAMES") == ".38 Special"

    def test_a_periscope_is_not_a_caliber(self):
        """ "10×60" on an optic looks exactly like a metric cartridge."""
        assert classify.extract_caliber("Carl Zeiss Jena 10×60 Marina Romana Periscope") is None


class TestAStandalonePistolMagazine:
    """A magazine on its own is a part; a firearm sold with one is a firearm.

    Both are written the same way — a model name, then the word "magazine" —
    and eight Luger magazines at $130 to $200 were filed as handguns because
    of it.
    """

    def kind(self, title, price=150.0, category=None):
        d = classify.enrich(title, None, price, category=category)
        return "pistol" if d["is_pistol"] else "rifle" if d["is_rifle"] else "accessory"

    @pytest.mark.parametrize(
        "title",
        [
            "East German Luger Magazine, Serial Number 137",
            "Erma Luger Magazine",
            "FXO WWII GERMAN LUGER MAGAZINE",
            "GERMAN LUGER MAGAZINE, SERIAL NUMBER 0388",
        ],
    )
    def test_the_magazine_is_the_product(self, title):
        assert self.kind(title) == "accessory"

    @pytest.mark.parametrize(
        "title",
        [
            "CZ75D Pistol 9mm Luger with Factory Box and 2 Magazines",
            "AR-15 9MM Rifle / Carbine with Glock Magazine",
            "CZ BRNO Model 2 Trainer Rifle, .22 Long Rifle, 5 round magazine included",
            "Czech VZ 82 / CZ82 - 9x18mm Makarov Pistol with Holster & 2 Magazines",
            # This one was listed here as a magazine until the site's owner
            # said otherwise, and the vendor's own pages agree: the sibling
            # listing is "CZ82 *Pistol* 9x18 Makarov - 10 Round Magazine +
            # FREE Accessories" at $209.99, and this one's URL slug is
            # /shop/cz82-pistol-9x18-makarov-12-round-magazine-free-accessories/.
            # It is a pistol whose title dropped the word.
            "CZ82 9x18 Makarov - 12RD Magazine + Free Accessories",
        ],
    )
    def test_a_firearm_sold_with_one_is_still_a_firearm(self, title):
        assert self.kind(title, price=900.0) != "accessory"

    def test_an_unknown_model_falls_back_to_the_vendor_category(self):
        """ "Pre-Ban Interdynamic KG-99 w/ Extra Magazines" names no word this
        code knows to be a firearm, so the title alone genuinely does not say —
        and the section the dealer filed it under does."""
        title = "Pre-Ban Interdynamic KG-99 w/ Extra Magazines"
        assert self.kind(title, 900.0) == "accessory"
        assert self.kind(title, 900.0, category="Modern Handguns") == "pistol"

    def test_a_matching_magazine_is_a_fact_about_the_pistol(self):
        """The hard pair. Same shape, same words, opposite meanings — and only
        "matching" tells them apart, because a collector writes it to mean the
        serial numbers agree, which presupposes the gun."""
        assert self.kind("Rare 1925-Dated Simson Luger - Matching Magazine", 3250.0) == "pistol"
        assert self.kind('1934 "K Date" Mauser Luger - Matching Magazine', 3995.0) == "pistol"
        assert self.kind("Erma Luger Magazine", 199.99) == "accessory"

    def test_mag_is_not_accepted_as_an_abbreviation(self):
        """ ".44 Mag" is a cartridge and "Mag Fed Shotgun" is a shotgun. Either
        would lead the rule straight past the firearm it is describing."""
        assert self.kind("Toros Arms Coppola TR-12 Semi Auto Mag Fed Shotgun, 12 Gauge", 400.0) == (
            "rifle"
        )
        assert self.kind("Smith & Wesson Model 29 .44 Mag Revolver", 1200.0) == "pistol"

    def test_the_barrels_you_were_told_about_are_still_parts(self):
        """Teaching the *order* rule about model names undid this: the AK47 is
        named before the barrels, so the listing read as a rifle. It is a box
        of barrels, and the AK47 only says what they fit."""
        title = "AK47 / AKM 16in Chrome Lined Barrels, New Production Parkerized, 7.62x39"
        assert self.kind(title, 89.99) == "accessory"


class TestBayonetsAndPartsKits:
    """Their own flags, so they stop hiding in the accessories pile.

    Both used to be "neither a rifle nor a handgun", which is also what a
    sling, a helmet and a cleaning kit are — so somebody watching for a Carcano
    bayonet had to read the lot.
    """

    def flags(self, title, category=None, price=200.0):
        d = classify.enrich(title, None, price, category=category)
        return (d["is_rifle"], d["is_pistol"], d["is_bayonet"], d["is_parts_kit"])

    @pytest.mark.parametrize("title", ["1891 Carcano Bayonet", "VZ24 BAYONET", "BAYONET GRAB BAG"])
    def test_a_bayonet_is_a_bayonet(self, title):
        assert self.flags(title) == (False, False, True, False)

    @pytest.mark.parametrize(
        "title",
        [
            'Excellent Remington Model 1863 "Zouave" Rifle w/ bayonet',
            "Springfield Model 1884 Trapdoor w/ Ramrod Bayonet - 1891 mfg",
            "WWII Italian Carcano M91 Cavalry Carbine 6.5x52mm with bayonet",
        ],
    )
    def test_but_a_firearm_that_comes_with_one_is_not_a_bayonet(self, title):
        """A third of the listings that say "bayonet" are these, and what marks
        them is "with" or "w/" before the word. A bayonet named without one is
        what is for sale; "Bayonet w/ Scabbard" is still a bayonet, so only a
        "with" that comes *before* the word counts."""
        _rifle, _pistol, bayonet, _kit = self.flags(title, price=900.0)
        assert bayonet is False

    def test_a_bayonet_keeps_its_own_scabbard(self):
        assert self.flags("German S84/98 Bayonet w/ Scabbard")[2] is True

    @pytest.mark.parametrize(
        "title",
        [
            "1891 Carcano Bayonet",
            "NORWEGIAN M1 GARAND BAYONET & SCABBARD",
            "CZECH VZ24 MAUSER BAYONET",
            "ENFIELD P1907 SMLE BAYONET",
        ],
    )
    def test_a_bayonet_has_no_caliber_of_its_own(self, title):
        """The cartridge in a bayonet's title is the rifle's. Reading it put 89
        blades into the browse filter's caliber list."""
        found = classify.enrich(title)
        assert found["is_bayonet"] is True
        assert found["caliber"] is None

    def test_but_a_caliber_the_vendor_stated_is_still_theirs(self):
        found = classify.enrich("1891 Carcano Bayonet", caliber="6.5x52mm Carcano")
        assert found["caliber"] == "6.5x52mm Carcano"

    def test_and_a_parts_kit_keeps_the_one_it_is_chambered_for(self):
        found = classify.enrich("British STEN Mk 3 SMG Parts Kit, 9mm Luger")
        assert found["is_parts_kit"] is True
        assert found["caliber"] == "9mm Luger"

    def test_a_rifle_sold_without_one_is_not_a_bayonet(self):
        """The listing that prompted all of this. Every rule involved saw the
        word "Bayonet" and none of them saw the "No" in front of it, so a
        799-dollar SKS was filed as a blade."""
        # En dashes, because that is what the vendor actually types. Rewriting
        # them as hyphens would test a title that does not exist.
        title = (
            "Russian Tula SKS – Letter Series 1958 – No Import Marks – "  # noqa: RUF001
            "Numbers Matching – No Bayonet – C&R"  # noqa: RUF001
        )
        rifle, _pistol, bayonet, _kit = self.flags(title, price=799.99)
        assert bayonet is False
        assert rifle is True

    def test_the_negation_has_to_be_next_to_the_word(self):
        """That title also says "No Import Marks" forty characters earlier. An
        unanchored search found that one and concluded nothing."""
        assert self.flags("K98 Bayonet, no import marks")[2] is True

    def test_and_it_is_not_a_negation_inside_another_word(self):
        """ "Carca-no Bayonet". A missing word boundary here turns every Carcano
        bayonet in the catalog into a rifle that has none."""
        assert self.flags("1891 Carcano Bayonet")[2] is True

    @pytest.mark.parametrize(
        "title",
        [
            "Enfield No4 Mk1 .303 British w Bayonet",
            "Mauser 1900 Danzig Gewehr 98 7.92x57 Mauser w Bayonet",
        ],
    )
    def test_a_bare_w_also_means_with(self, title):
        """Which is how one vendor writes it, and neither of these rifles names
        the word "rifle" anywhere."""
        rifle, _pistol, bayonet, _kit = self.flags(title, price=900.0)
        assert bayonet is False
        assert rifle is True

    def test_a_matching_bayonet_belongs_to_the_rifle(self):
        """Nine identical Portuguese-contract Kar98ks came back as blades. A
        collector writes "matching" to mean the serials agree, which is a claim
        about a rifle that has the bayonet — the same word that already had to
        be taught about magazines."""
        title = (
            "German Kar98k M937B 8mm WWII (Portuguese Contract) Mauser - "
            "Matching Bayonet and Scabbard"
        )
        assert self.flags(title, price=1200.0)[2] is False

    def test_the_adjective_between_with_and_bayonet_can_be_anything(self):
        """Enumerating them missed "with Spike Bayonet" on the first real
        catalog this ran against."""
        for title in (
            "Chinese SKS Type 56 7.62x39mm Semi-Auto Rifle with Spike Bayonet",
            "Century Arms Portuguese Mauser M937A -K98 Rifle with Bayonet",
            "Springfield Model 1884 Trapdoor w/ Ramrod Bayonet - 1891 mfg",
        ):
            assert self.flags(title, price=900.0)[2] is False, title

    def test_but_a_bare_w_is_not_the_start_of_a_makers_name(self):
        """W+F Bern is Waffenfabrik Bern. Reading that W as "with" cost them
        their K31 Pioneer Sawback Bayonet."""
        assert self.flags("W+F Bern K31 Pioneer Sawback Bayonet 7.5x55 Swiss")[2] is True

    def test_a_parts_kit_from_the_title(self):
        assert self.flags("ENFIELD NO1 MK2 PARTS KITS")[3] is True

    def test_and_from_the_vendors_own_section(self):
        """Royal Tiger files them under a category and does not always say so
        in the title."""
        assert self.flags("Mauser K98 kit, no receiver", category="Parts Kit")[3] is True

    def test_a_parts_kit_is_not_also_a_firearm(self):
        """It used to be both, on the reasoning that a kit is a firearm minus
        its serialized part and a filter for either should find it.

        The site's owner asked for the opposite, and the browse page agrees
        with them: its five types are meant to partition the catalog -- "other"
        is defined as the absence of the other four so that the counts add up
        -- and a listing in two buckets is counted twice and shown under
        whichever is asked for first. A Czechoslovakian ZB37 heavy machine gun
        sold as a kit was appearing under Rifles.

        The same deference is_bayonet has always shown, for the same reason.
        """
        rifle, pistol, _bayonet, kit = self.flags("ENFIELD NO1 MK2 PARTS KITS")
        assert kit is True
        assert not (rifle or pistol)

    def test_a_kit_that_includes_a_bayonet_is_still_a_kit(self):
        """Arms of America's "Polish Radom Military Collectors Package" is an
        AKM parts kit sold with a bayonet and a magazine in the box, and it was
        filed under Bayonets -- where the word appears -- rather than under the
        thing being sold.

        This is the one case clearing the firearm flags made *worse*: the
        bayonet question is only asked of a listing that is neither a rifle nor
        a handgun, so calling the kit neither is what let the bayonet through.
        """
        flags = classify.enrich(
            "Polish Radom Military Collectors Package - Circle 11 AKM Parts Kit "
            "headspaced to an original Polish barrel + Circle 11 Bayonet & "
            "Circle 11 Magazine & More",
            None,
            category="Parts Kits",
        )
        assert flags["is_parts_kit"] is True
        assert flags["is_bayonet"] is False
        assert not (flags["is_rifle"] or flags["is_pistol"])

    def test_and_a_bayonet_that_is_not_a_kit_still_reads_as_one(self):
        """The guard is narrow: it only fires where a kit was already found."""
        assert self.flags("Circle 11 Polish AKM Bayonet & Scabbard") == (
            False,
            False,
            True,
            False,
        )

    def test_including_one_the_vendor_filed_rather_than_titled(self):
        """The section proposes and the listing corroborates: this one never
        says "kit" in its title and its description says "parts kits"."""
        flags = classify.enrich(
            "Czechoslovakian ZB37, Heavy machine gun with FREE AMMUNITION BOX",
            "Czechoslovakian ZB37 Heavy machine gun parts kits, good condition.",
            900.0,
            category="Parts Kit",
        )
        assert flags["is_parts_kit"] is True
        assert not (flags["is_rifle"] or flags["is_pistol"])

    @pytest.mark.parametrize(
        ("title", "description"),
        [
            # Royal Tiger file both of these under "Parts Kit", and both were
            # parts kits until the listing had to say so itself.
            ("M3 Tripod Mount", "A complete weapons mounting platform for the M2HB."),
            ("WWII German Carl Zeiss Jena Periscope", "These sights are incomplete."),
        ],
    )
    def test_but_the_section_alone_is_not_enough(self, title, description):
        assert (
            classify.enrich(title, description, 500.0, category="Parts Kit")["is_parts_kit"]
            is False
        )

    @pytest.mark.parametrize(
        "title",
        [
            # All of these are filed under a shop's parts-kits section.
            "Original Romanian AKM PM-MD63 Cleaning Kit NEW",
            "K31 Swiss Military Issue Service Kit",
            "Romanian AK Gas Block/Combo Sight (Wieger Style)",
            "Romanian made AK Side Rail for Optics Mounting with Rivets",
            "1911 .45 Cal Auto Repair Parts Kit",
            "CZ-52 Armorer's Repair Kit 7.62x25",
            "Mauser 45 ACP Large Ring Military Profile Conversion Kit",
        ],
    )
    def test_nor_is_every_kit_in_a_parts_kit_section_one(self, title):
        """A $9.99 cleaning kit and a $24.95 service kit sit beside the FALs."""
        assert self.flags(title, category="Parts Kits")[3] is False

    def test_and_the_title_settles_it_however_often_the_prose_says_kit(self):
        """A service kit's description says "kit" five more times, and every
        one of them corroborated the section heading."""
        flags = classify.enrich(
            "K31 Swiss Military Issue Service Kit",
            "An original 1960s K31 Swiss military cleaning kit. The kit comes with "
            "its original cloth wrap and the kit includes a chamber cleaner.",
            24.95,
            category="Parts Kits",
        )
        assert flags["is_parts_kit"] is False

    def test_a_conversion_kit_is_not_a_rifle_either(self):
        """Disqualifying it from parts kits left it to the ordinary rules,
        which read the word "Mauser" and called it a rifle."""
        flags = classify.enrich(
            "Rhineland Arms .45 ACP Mauser Small Ring Conversion Kit",
            None,
            229.99,
            category="Parts Kits",
        )
        assert (flags["is_parts_kit"], flags["is_rifle"], flags["is_pistol"]) == (
            False,
            False,
            False,
        )

    def test_a_demilled_part_is_a_kit_even_when_only_the_prose_says_so(self):
        """CO Gun Sales title two FAL front ends "Front Stub w Barrel" and call
        them de-milled only in the description. Read there because the section
        heading is what makes it safe to."""
        flags = classify.enrich(
            "Imbel Chilean Contract FN FAL 7.62x51 NATO Front Stub w Barrel & Wood",
            "Chilean Contract FAL - Demilled Front Stub w Wood Handguard.",
            899.99,
            category="Parts Kits",
        )
        assert flags["is_parts_kit"] is True

    def test_an_ordinary_accessory_is_neither(self):
        assert self.flags("Canvas ammo pouch") == (False, False, False, False)


class TestWhatTheListingIsActuallySelling:
    """A dealer names the firearm an accessory fits, first and prominently.

    IMA-USA's slings, bayonets, scabbards and dummy cartridges all arrived as
    rifles, because the rule read whichever was mentioned *first* and they file
    them under "M1 Garand & U.S. Rifles" besides. English puts the head noun
    last: "M1 Garand Rifle 1907 Pattern Leather Sling" is a sling.
    """

    def kind(self, title, price=90.0, category=None):
        d = classify.enrich(title, None, price, category=category)
        return (
            "bayonet"
            if d["is_bayonet"]
            else "rifle" if d["is_rifle"] else "pistol" if d["is_pistol"] else "other"
        )

    @pytest.mark.parametrize(
        "title",
        [
            "U.S. M1 Garand Rifle WWII 1907 Pattern Leather Sling with Steel Fittings",
            "U.S. WWII M1 Carbine Web Sling - Marked U.S.",
            "U.S. M1887 Springfield Trapdoor and Krag Rifle Leather Sling",
            "Original U.S. WWI Era Unissued M1903 Springfield Rifle Handguard",
            "U.S. WWII M1 Carbine Leather Scabbard Holster",
        ],
    )
    def test_the_accessory_at_the_end_is_the_product(self, title):
        assert self.kind(title) == "other"

    @pytest.mark.parametrize(
        "title",
        [
            "U.S. WWI M1917 Enfield Bayonet with Scabbard",
            "U.S. WWII M1 Garand Rifle Bayonet & M3 Scabbard",
            "U.S. M-1905 Springfield Bayonet Scabbard Number 2",
            "U.S. WWII M3 Scabbard for Long M1 Garand Bayonet",
        ],
    )
    def test_a_bayonet_is_a_bayonet_even_when_the_title_says_rifle(self, title):
        assert self.kind(title) == "bayonet"

    def test_dummy_cartridges_are_not_a_rifle(self):
        title = (
            "Original U.S. WWII-Style Set of 8 Dummy .30-06 Cartridges in M1 Garand En-Bloc Clip"
        )
        assert self.kind(title) == "other"

    def test_the_vendors_category_does_not_make_a_sling_a_rifle(self):
        """A category names the *section*, not the item, and a section called
        "M1 Garand & U.S. Rifles" is full of things for M1 Garands."""
        title = "U.S. M1 Garand Rifle WWII 1907 Pattern Leather Sling with Steel Fittings"
        assert self.kind(title, category="M1 Garand & U.S. Rifles") == "other"

    # -- and the things that must not move ---------------------------------
    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            # A trailing specification, not a product.
            ("Swiss K1911 Carbine Straight Pull Rifle 7.5x55 23.3in Barrel", "rifle"),
            ("CZ82 Pistol 9x18 Makarov - 10 Round Magazine + FREE Accessories", "pistol"),
            ("Colt Single Action Army .41 Colt Revolver with 4 3/4 barrel", "pistol"),
            # A lug is a fitting on the barrel.
            (
                "JRA Gallant Rifle, 5.56 NATO, 18in Bbl W/ Comp & Bayonet Lug, Side Fold Stock",
                "rifle",
            ),
            # One entry in a list of the rifle's features.
            (
                "Russian M44 Mosin Nagant Rifle, 7.62x54r, Bolt Action, Bayonet, Exc Cond, Ser # M4",
                "rifle",
            ),
            (
                "Chinese Norinco SKS Rifle, 7.62x39, All Matching, Rare Handguard, As New, Ser # 23",
                "rifle",
            ),
            # A chain of things it comes with.
            ("Schmidt Rubin K31 with Matching Bayonet, Scabbard & Frog - 7.5 Swiss", "rifle"),
            (
                "Bulgarian Makarov PM Pistol, 9x18mm - Unissued with Two Magazines, Holster & Box",
                "pistol",
            ),
            ("Southern Tactical VZ61 32 ACP Skorpion Pistol w/3 Mags & Leather Pouch", "pistol"),
            # Joined by a slash, and furniture among them: the orange marks a
            # less-lethal police 870, which is still a shotgun.
            (
                (
                    "Remington 870 Express Magnum 12GA Police Trade-In Shotgun with "
                    "Synthetic Orange Furniture/Pistol Grip"
                ),
                "rifle",
            ),
            # The serialized part is the firearm however the title ends.
            ("Berthier barreled action, shortened barrel", "rifle"),
        ],
    )
    def test_a_firearm_that_merely_mentions_a_part_is_still_a_firearm(self, title, expected):
        assert self.kind(title, price=700.0) == expected

    @pytest.mark.parametrize(
        "title",
        [
            # Either half of a designation is not a count. Read as "24 Luger
            # Magazine" or "56 furniture", the part being sold was stripped as
            # an attachment and what was left was filed as a gun.
            "LUGER 06/34 MAGAZINE",
            "SWISS 1906/24 LUGER MAGAZINE",
            "MAUSER P.08 FXO E/37 MAGAZINE",
            "FINNISH M/23 LUGER HOLSTER",
            "Yugo M24/47 Blem Stock C&R",
            "Mas 49/56 Furniture Set, new production",
            # And a bare space does not continue a list nothing has started:
            # "Type 1 Prairie Cartridge" is not a list the "Belt" belongs to.
            (
                "Original U.S. Indian Wars M1876 Type 1 \u201cPrairie\u201d Cartridge Belt by "
                "Watervliet Arsenal with Extremely Rare 1879 Trials Brass Adapter Rings"
            ),
        ],
    )
    def test_a_part_named_with_a_designation_is_still_the_part(self, title):
        assert self.kind(title, price=90.0) == "other"

    @pytest.mark.parametrize(
        ("title", "category", "expected"),
        [
            (
                "Colt Model 1849 Pocket Revolver - Inscribed & Real Ivory Grips",
                "Antique Handguns",
                "pistol",
            ),
            ("ANIB Kimber Micro 9 - Laser Grips", "Modern Handguns", "pistol"),
            ("Excellent, 1971 Marlin 444S w/ Ammo - JM Marked", "Modern Long Guns", "rifle"),
        ],
    )
    def test_the_category_still_rescues_the_weak_signals(self, title, category, expected):
        """And this is why only the confident half of the accessory test is
        allowed to outrank it.

        `grips` is in the accessory vocabulary, and "Real Ivory Grips" is a
        description of a revolver. "Marlin 444S" names no word this code knows
        to be a firearm at all. Both are decided by the section the dealer put
        them in, which is the right answer and the reason promoting the whole
        veto above the category turned forty firearms into accessories.
        """
        assert self.kind(title, price=700.0, category=category) == expected

    def test_a_holster_pistol_is_a_pistol(self):
        """The name of a type, not a holster."""
        title = "Original U.S. Volcanic Repeating Arms Co. No. 2 Navy Holster Pistol in .41 Caliber"
        assert self.kind(title, price=4000.0) == "pistol"


class TestWhatTheSiteOwnerReported:
    """The two lists of misclassifications reported against the live catalog.

    Kept as one class because they were one piece of work and they pull
    against each other: the accessories below are titled with the firearm they
    fit, and the firearms are titled with the parts they are made of. Every
    rule that fixes one half is a chance to break the other, which is what
    happened repeatedly while these were being written.
    """

    def kind(self, title, price=None, category=None):
        d = classify.enrich(title, None, price, category=category)
        if d["is_bayonet"]:
            return "bayonet"
        return "rifle" if d["is_rifle"] else "pistol" if d["is_pistol"] else "accessory"

    @pytest.mark.parametrize(
        "title",
        [
            # Reported as showing up under rifles. IMA-USA file all of these
            # under "M1 Garand & U.S. Rifles", because that is what they fit.
            "Original U.S. Military Vietnam War PSYOP Chieu Hoi Magazine Bag - Set of Five Bags",
            "U.S. WWII Rifle Muzzle Cover- SOCOM",
            "Handbook: U.S. .30 M1 Garand",
            "Original U.S. WWII NOS M1910 Wire Hanger - Parkerized",
            "U.S. WWII M1 Carbine Butt Magazine Pouch",
            "U.S. M1 Carbine Carry Case Bag - Marked U.S.",
            "U.S. Garand Leather Sniper Rifle Cheek Pad- Medium Brown",
            "U.S. M1 Garand Rifle Carry Case Bag - Marked U.S.M.C.",
            "U.S. WWI BAR Magazine Bandoleer",
            "Original U.S. WWII Cal .30 M1 Carbine Oiler - Unissued",
            "Original U.S. Vietnam Era M1956 Ammunition Case",
            "U.S. WWII Garand and Springfield Scabbard Replacement Body",
            "U.S. WWII Fleece Lined M1 Carbine Rifle Case - Marked U.S.",
            "U.S. WWII Fleece Lined M1 Garand Rifle Case - Marked U.S.",
            "U.S. WWII BAR Magazine Belt - Browning Automatic Rifle",
            "Original Rubber Film Prop M1 Garand En Bloc Clip As Used in Saving Private Ryan",
            "U.S. WWII M1 Garand Rifle Ammunition Cartridge Belt",
            "Original U.S. WWII Rear Sight for the M1903A1 Springfield Rifle - Unissued",
            "Original U.S. Indian War Era Springfield M1870 Rifle & Carbine Combination Tool",
        ],
    )
    def test_an_accessory_named_for_its_rifle_is_still_an_accessory(self, title):
        assert self.kind(title, category="M1 Garand & U.S. Rifles") == "accessory"

    @pytest.mark.parametrize(
        "title",
        [
            # And the other list: firearms showing up under parts and
            # accessories. A collector's dealer names the model and stops, or
            # names the gun and then everything it is made of.
            "ANIB FN SCAR 16S - Desert Camo",
            "Like-New Marcolmar CETME-LV",
            "ANIB Galil Ace Gen 1 - 7.62x39",
            "ANIB Springfield Armory M1A Super Match - Pre-1994 Ban",
            "Early Colt SP1 w/ Colt Letter - 1964 mfg",
            "Excellent Boxed Colt Sporter Competition HBAR",
            "Romangian Cugir SAR-1 AKM - 7.62x39",
            "Like-New DSA SA 58 FALO",
            "Springfield Model 1903 - 1918 mfg",
            "Winchester Model 1873, .44-40 - 1882 mfg",
            "Winchester Model 94 .30-30 Win 1971 Production",
            "Nice Remington Model 7400 - .30-06",
            "Excellent Remington Model 1903A3, Faux Sniper - Rock Ridge Conversion",
            "GMG / Inglis Bren MKI Semi Automatic .303 British",
            "Rare, Gorgeous Sauer M30 Luftwaffe Drilling w/ Case",
            "Gorgeous Gebruder Merkel 96K Drilling Combination Gun - 20 Gauge / 7x57R",
            "Harrington & Richardson M48 H&R Topper 16 Gauge",
            "Manufacture D'armes De Saint-etienne Lebel 1886 MLE M93 8x50R",
            "W+F Bern K31 Barreled Action Kar31 Receiver 7.5x55 Swiss",
            "Excellent French MAS Mle 1949-56 w/ APX Scope",
            "Original 18th Century Spanish Snaphaunce Lock 20 Bore Fowling Piece by Diego Esquivel",
            (
                "Original U.S. Springfield Trapdoor Model 1873 Converted to Blunderbuss "
                'Blank Fire Prop Gun for 1960 "Swiss Family Robinson" Movie'
            ),
            "Original U.S. Rare Remington-Keene Bolt-Action Magazine Sporting Rifle in .45/70",
            (
                "Original U.S. Pennsylvania Over & Under Double Barrel .44 Caliber Swivel "
                "Breech Percussion Rifle by W. Filman"
            ),
            "Swiss Martini Stutzer - 7.5x55 Swiss - GP11 - Target Rifle - Hammerli Barrel",
            "Awesome Japanese Type 99 Arisaka Rare Toyo Juki Kogyo 27th Series Rejected Stock",
            "Southern Tactical VZ58 Rifle Fixed Stock",
            (
                "Gunsmith Special Yugo SKS MODEL 59/66 CAL. 7.62x39 with New Production "
                "Stock and New Old Stock Barrel"
            ),
        ],
    )
    def test_a_firearm_named_for_its_parts_is_still_a_firearm(self, title):
        assert self.kind(title, price=1200.0) == "rifle"

    @pytest.mark.parametrize(
        "title",
        [
            "Excellent Glock 19 Gen 2",
            "ANIB Kimber Micro 9 - Laser Grips",
            "Excellent HK 45 w/ Jarvis Ported Match Barrel & Extended Magazines",
            "ANIB Springfield Armory XDM Elite - Threaded Barrel & Optics Ready",
            "Scarce Walther Model 1 - 2nd Variation",
            "Walther Model 8 - .25 ACP (6.35 Browning) - First Variant 1920s - C&R - Germany",
            "French Manurhin PP Sport",
            "ANIB Intratec AB-10 - 9mm",
            "EIG Titan .25 ACP - 1964 Pre Ban - FIE Tanfoglio GT27 TA27 GT Targa Italy - C&R",
            "SIG Switzerland P210-1 9x19mm",
            "Nazi CZ Model 27 Rig",
            "Rare CZ 46, Czech P.38 Rig - FNH Barrel",
            "Scarce Nazi FN Browning M1922 Rig - Waffen 103",
            "Excellent Atlas Gunworks Apollo",
            "Hammerli of Switzerland Model 208 .22lr Jubilee 125 Year Anniversary Commemorative",
            "Zastava M83 .357 Magnum Revolver 4 Inch Blued - Fair Condition - Factory Wood Grips",
            'Glock G23 Gen 4 .40cal Semi-Auto 4" Barrel Fixed Sights Factory Handgun',
            'CZ vz.50 .32 ACP 3.8" Barrel Czech Police Surplus Blued Pistol , C&R Eligible',
            'COLT-C&R-POLICE POSITIVE SPECIAL 3RD ISSUE .38SPL 4" BARREL ROUND BUTT BLUED',
            "Original Imperial German M1883 Regimentally Marked Reichsrevolver by Erfurt Arsenal",
            (
                "Original 19th Century U.S. Blunt & Syms Medium Frame Underhammer "
                "Percussion Pepperbox Revolver with Ivory Grips"
            ),
            (
                "Original Early 18th Century Matched Pair of Franco-Flemish Flintlock "
                "Holster Pistols by Gilles Massin of Liege"
            ),
            "Southern Tactical VZ61 32 ACP Skorpion Pistol w/3 Mags & Leather Pouch Black Grip",
            "1900 DWM American Eagle Luger - Rare Ideal Stock & Grips",
            "Rare 1902 American Eagle Fat Barrel Luger",
        ],
    )
    def test_a_handgun_named_for_its_parts_is_still_a_handgun(self, title):
        assert self.kind(title, price=1200.0) == "pistol"

    @pytest.mark.parametrize(
        "title",
        [
            # The parts these sit next to, which must not follow them across.
            'AK47 / AKM 16" Chrome Lined Barrels, New Production Parkerized, 7.62x39',
            '1928A1 Thompson .45 ACP 10.5" Finned SMG Barrel in the White',
            "1919A6 barrel shroud with muzzle bearing",
            "East German Luger Magazine, Serial Number 137",
            "Erma Luger Magazine",
        ],
    )
    def test_and_the_parts_beside_them_are_still_parts(self, title):
        assert self.kind(title, price=200.0) == "accessory"


class TestDeactivatedAndDisplayPieces:
    """A gun that has been made safe is still filed as that gun.

    Reported against the live catalog: a $9,995 inert M2HB, a non-firing 1903
    training rifle and a scale replica revolver were all in "parts &
    accessories", where a collector watching for one would never look. The
    words that put them there -- inert, dummy, non-firing, prop -- also cover
    boxes of dummy cartridges and a bare movie prop, so they veto only when
    the title does not *name* the thing as a gun.
    """

    def kind(self, title, price=1000.0, category=None):
        d = classify.enrich(title, None, price, category=category)
        if d["is_bayonet"]:
            return "bayonet"
        return "rifle" if d["is_rifle"] else "pistol" if d["is_pistol"] else "accessory"

    def test_an_inert_display_gun_is_a_gun(self):
        title = (
            "Original U.S. Browning M2HB .50-Caliber Ma Deuce Inert Display Machine Gun "
            "Built with Original USGI Parts, Pintle and M3 Tripod"
        )
        assert self.kind(title, price=9995.0) == "rifle"

    def test_a_non_firing_training_rifle_is_a_rifle(self):
        title = (
            "Original U.S. WWI Model 1903 Springfield Pattern Non-Firing Training Rifle "
            "by U.S. Training Rifle Co. with Web Sling"
        )
        assert self.kind(title, price=995.0) == "rifle"

    def test_a_scale_replica_revolver_is_a_handgun(self):
        title = (
            "Colt Single Action Army 47% Scale Non-Firing Miniature Replica Revolver by "
            'Uberti with 4 3/4" Barrel, Serial No. 1895, Plugged Barrel'
        )
        assert self.kind(title, price=695.0) == "pistol"

    @pytest.mark.parametrize(
        "title",
        [
            # Named as something else entirely, so the veto still holds.
            "Original U.S. WWII-Style Set of 8 Dummy .30-06 Cartridges in M1 Garand En-Bloc Clip",
            "Original U.S. WWII-Style .30 Carbine 7.62x33mm Dummy Cartridge for the M1 Carbine",
            "U.S. Ruger Mini-14 Muzzelite MZ14 Bullpup Non-Firing Prop Gun - From Ellis Props",
            "Original Rubber Film Prop M1 Garand En Bloc Clip As Used in Saving Private Ryan",
        ],
    )
    def test_but_a_thing_that_is_not_named_as_a_gun_is_not_one(self, title):
        assert self.kind(title, price=200.0) == "accessory"


class TestGoodsMentionedBesideTheGun:
    """A book, a cap or a medal named *after* the gun is describing it.

    "Single Action Revolver Grouping - As Featured In The Story of Merwin,
    Hulbert & Co. Firearms Book" is a $8,295 revolver grouping. The gun has to
    be named first, which is the whole difference from "Reference book, Mauser
    rifles" -- both name a book and a gun, and only one is selling the gun.
    """

    def kind(self, title, price=1000.0):
        d = classify.enrich(title, None, price)
        return "rifle" if d["is_rifle"] else "pistol" if d["is_pistol"] else "accessory"

    def test_a_revolver_featured_in_a_book(self):
        title = (
            "Original Union Pacific Railroad Merwin, Hulbert & Co. First Model Frontier "
            "Army Single Action Revolver Grouping - As Featured In The Story of Merwin, "
            "Hulbert & Co. Firearms Book"
        )
        assert self.kind(title, price=8295.0) == "pistol"

    def test_a_pistol_with_a_butt_cap(self):
        title = (
            "Original 18th Century Italian-Made Ottoman Silver-Mounted Flintlock Pistol "
            "with Carved Flamed Stock, Grotesque Mask Butt Cap, and Perforated Side Plate"
        )
        assert self.kind(title, price=4995.0) == "pistol"

    def test_but_a_book_about_rifles_is_a_book(self):
        assert self.kind("Reference book, Mauser rifles", price=99.0) == "accessory"

    def test_and_a_blanket_is_a_blanket(self):
        assert self.kind("HAND WOVEN EXTRA LARGE VAQUERO BLANKETS", price=99.0) == "accessory"


class TestMoreThanOneKindOfGunInTheTitle:
    def test_a_pistol_carbine_in_a_rifle_caliber_is_a_carbine(self):
        """The caliber decides which of the two, and used to decide neither.

        "Percussion Pistol Carbine" reads as both; the tie went to pistol, the
        .58 then said that is no handgun round, and two $3,000 carbines came
        out as parts.
        """
        title = (
            "Original U.S. Civil War Springfield Model 1855 Percussion Pistol Carbine "
            "with Functional Tape Primer System and Original Cap Roll - Dated 1855"
        )
        assert classify.classify_firearm(title, caliber=".58", price=3195.0) == (True, False)

    def test_a_combination_gun_keeps_both_its_barrels(self):
        title = (
            "Original U.S. Circa 1850 Engraved Double Barrel Percussion Cape Combination "
            "Gun with Rifle & Shotgun Barrels - Lansingburgh, New York"
        )
        assert classify.classify_firearm(title, price=1595.0) == (True, False)

    @pytest.mark.parametrize(
        "title",
        [
            "WW2 Italian Beretta Model 1934 Rig - Blank Slide Variation",
            "Beretta M1934 .380 ACP - New Barrel + Free Holster & Threaded Barrel",
        ],
    )
    def test_a_beretta_names_its_model_either_way(self, title):
        """With "Model" in the middle or without, and a "+" bundles the extras
        exactly as "with" does."""
        assert classify.classify_firearm(title, price=750.0) == (False, True)


class TestADashSeparatedSpecList:
    """Some vendors write a gun's specifications with dashes, not commas.

    "Smith & Wesson Model 30-1 - .32 Long - Pachmayr Grips - 4 Inch Barrel -
    1969 C&R" is an $850 revolver whose third entry happens to be its grips.
    The list rule only understood commas, so the grips read as the product.
    """

    def kind(self, title, price=850.0):
        d = classify.enrich(title, None, price)
        return "rifle" if d["is_rifle"] else "pistol" if d["is_pistol"] else "accessory"

    def test_a_part_inside_one_is_an_entry_not_the_head(self):
        title = "Smith & Wesson Model 30-1 - .32 Long - Pachmayr Grips - 4 Inch Barrel - 1969 C&R"
        assert self.kind(title) == "pistol"

    def test_the_hyphen_inside_a_model_number_is_not_a_separator(self):
        """ "30-1" and "M1903A3" must not count toward the three."""
        assert self.kind("Colt SAA Revolver Grips", price=120.0) == "accessory"

    def test_two_dashes_are_not_a_list(self):
        """A dash sets off a description all the time -- "Kimber Micro 9 -
        Laser Grips" -- so the threshold has to be high enough that ordinary
        punctuation does not trip it."""
        assert self.kind("Original U.S. M1907 Leather Sling - Boyt - 1943") == "accessory"


class TestCalibersThatShareABore:
    """A bare ".38" used to answer ".38 Special" for every one of them.

    That filed a Colt 1911 in .38 Super as a revolver cartridge, and it looked
    entirely reasonable on the page. The named cartridges are tried before the
    bare-bore fallback, and the fallback now refuses the ones it cannot tell
    apart rather than guessing.
    """

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ('Colt "Inti The Sun God" Govt 1911, 38 Super, 5in Barrel', ".38 Super"),
            ("Colt 1911, .38 Super, Stainless", ".38 Super"),
            ("Enfield No2 Mk1 Revolver .38 S&W", ".38 S&W"),
            ("Smith & Wesson Model 10 .38 Special 4in", ".38 Special"),
            ("Colt Lightning .38-40 Winchester", ".38-40 Winchester"),
            # The fallback still answers where nothing contradicts it.
            ("A .38 revolver, blued", ".38 Special"),
        ],
    )
    def test_the_thirty_eights(self, text, expected):
        assert classify.extract_caliber(text) == expected

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ('Colt "Nimschke Edition" SAA Revolver, 45LC, Polished Nickel', ".45 Colt"),
            ("Colt SAA .45 Long Colt, 5.5in", ".45 Colt"),
            ("Colt SAA, .45 LC", ".45 Colt"),
            ("Government Model 1911A1 .45 ACP", ".45 ACP"),
            ("Springfield Trapdoor .45-70 Government", ".45-70 Government"),
        ],
    )
    def test_the_forty_fives(self, text, expected):
        assert classify.extract_caliber(text) == expected


class TestTheFourthPassOfReports:
    """Twenty-eight listings the site's owner sent back, and two causes.

    Most of them had *no rule fire at all*. A surplus dealer's title is often a
    maker, a designation and a caliber and nothing else -- "SAVAGE 4C .22LR",
    "JARMANN 1883 10.15 x 61R", "ANSCHUTZ MODEL 525 .22 LR" -- and with no gun
    noun to read, the classifier said nothing and the listing fell to "other
    parts & accessories". The rest were complete firearms carrying an accessory
    word: a barrel count, a missing bolt, an engraved slide, or a maker whose
    surname is a gun part.
    """

    def kind(self, title, category=None, price=500.0, description=None):
        f = classify.enrich(title, description, price, category=category)
        if f["is_parts_kit"]:
            return "parts kit"
        if f["is_rifle"]:
            return "rifle"
        if f["is_pistol"]:
            return "handgun"
        if f["is_bayonet"]:
            return "bayonet"
        return "other"

    @pytest.mark.parametrize(
        "title",
        [
            "JARMANN 1883 10.15 x 61R",
            "SAVAGE 4C .22LR",
            "ANSCHUTZ MODEL 525 .22 LR",
            "HUSQVARNA MODEL 16 .22 LR",
            "MOSSBERG 640 KD .22 MAGNUM",
            "CANADIAN INDUSTRIES LIMITED MODEL 171 .22LR",
            "CHINESE JW-8 .22 LR",
            "VOERE LAUFSTAHL 1 .22 LR",
            "Deutch Werke Model 1 (FG413)",
            "GECO ALPHA 6MM GLATT (FG366)",
            "MARLIN MODEL 88 .22LR *GUNSMITH SPECIAL*",
            "Smith & Wesson M&P 15 SPORT II with MAGPUL® MOE® M-LOK®",
        ],
    )
    def test_a_generic_firearms_section_says_it_is_a_gun(self, title):
        """No gun noun, no designation the heuristics know, and a section that
        says only "firearms". That is still more than nothing, and it is the
        last thing consulted rather than the first -- so it can only rescue a
        listing every other rule has already declined to call anything."""
        assert self.kind(title, category="Shop All Firearms") == "rifle"

    def test_and_the_caliber_says_which_kind(self):
        assert self.kind("Some Unknown 9mm", category="Shop All Firearms") == "handgun"

    def test_but_it_cannot_rescue_an_accessory(self):
        """The whole of its safety: it sits after the vetoes, not beside the
        category. A shop's "Guns" section is full of things that are not."""
        assert self.kind("Leather sling for a Mauser rifle", category="Firearms") == "other"
        assert self.kind("Canvas ammo pouch", category="Shop All Firearms") == "other"

    def test_a_shotgun_section_is_a_long_gun(self):
        """The browse split is long gun against handgun, and this was the one
        type heading the classifier could read and did nothing with."""
        assert self.kind("GEBR MERKEL SUHL 9.3 X 74R", category="Shotguns") == "rifle"

    @pytest.mark.parametrize(
        "title",
        ["KRICO SINGLE BARREL .22LR", "HUSQVARNA SINGLE BARREL .22LR", "KRICO .22LR SINGLE BARREL"],
    )
    def test_a_barrel_count_describes_the_gun(self, title):
        """ "Single barrel" is how many barrels it has, not an offer of one."""
        assert self.kind(title, category="Shop All Firearms") == "rifle"

    def test_a_part_the_listing_says_is_missing(self):
        """A rifle described by what it lacks is still a rifle. The bolt rule
        knew "without bolt" and "w/o bolt" and not the plain "No Bolt"."""
        assert self.kind("Romanian UMC Cugir - No Bolt", category="Shop All Firearms") == "rifle"

    @pytest.mark.parametrize(
        "title",
        [
            "Hungarian FEG Hi Power - Plastic Grips",
            "FRANZ STOCK TYPE 1 7.65 MM (FG128)",
        ],
    )
    def test_a_section_named_only_for_a_type_outranks_a_part_word(self, title):
        """One describes its grips; the other is a maker whose surname is a gun
        part. A section called nothing but "Pistols" settles both -- unlike
        IMA-USA's "M1 Garand & U.S. Rifles", which is a collection of
        everything to do with an M1 Garand and must not."""
        assert self.kind(title, category="Pistols") == "handgun"

    @pytest.mark.parametrize(
        "title",
        [
            "German Military Radom VIS 35 - Red Grips",
            "Rare, Factory Engraved Colt Army Special - Steer Head Grips",
            "Excellent, Possible SS Contract Walther PPK Rig - W/ SS Mags & Leather Holster",
            "Very Rare, Dual-Marked Ithaca M1911A1 - Documented In Clawson Book",
        ],
    )
    def test_the_shop_that_writes_it_as_two_words(self, title):
        """ "long guns" was already spelled with its space and "hand guns" was
        not, so Legacy Collectibles' section -- 696 of their 1,001 listings --
        did not count as a bare type at all, and six of their guns read as
        accessories on the strength of a word in the title."""
        assert self.kind(title, category="Hand Guns") == "handgun"

    @pytest.mark.parametrize(
        "title",
        [
            "Boxed 1921 Colt Model 1903 Pocket Hammerless - .32 ACP",
            "Colt Model 1903 Pocket Hammerless",
            "Model 1903 Pocket Hammer",
        ],
    )
    def test_a_designation_shared_with_a_rifle_is_not_settled_by_the_rifle(self, title):
        """ "Model 1903" is on the rifle list because the Springfield is, and
        Colt's pocket automatic wears the same number. With no handgun word in
        the title the vote used to be one-nil for rifle, `stated_kind` said so,
        and the armory then **discarded its own correct Colt match** as
        contradicted — filing a .32 ACP pocket pistol under Rifles.

        "Pocket Hammerless" is Colt's own name for these and is now on the
        handgun list, so the vote ties and `stated_kind` returns None. An
        undecided title is the honest answer and it no longer overrules the
        armory, which knows which 1903 this is.
        """
        assert classify.stated_kind(title) is None

    def test_and_the_springfield_still_reads_as_a_rifle(self):
        assert classify.stated_kind("U.S.A. Model 1903 Springfield") == "rifle"

    @pytest.mark.parametrize(
        "title",
        [
            "Beautiful, Boxed, Transitional Mauser Model 1914/34",
            "Scarce Army Mauser Model 1934",
            "Excellent Mauser Bolo Model 1921 Rig - Matching Stock",
            "MAUSER P.08 BYF 41 BLACK WIDOW",
            "1942 Commercial Mauser HSC Rig",
        ],
    )
    def test_a_maker_who_built_both_settles_nothing_either(self, title):
        """The same bug wearing a maker's name instead of a model's.

        RIFLE_PATTERNS carries a bare "mauser" because on a surplus catalog the
        name usually *is* a rifle -- a fair bias when the question is what to
        call something, and the wrong one when the question is whether the
        seller contradicted the armory. 787 titles were decided by that word
        alone with no type noun in them, and 230 of those are handguns.

        Each one made `_contradicted` throw away a correct model match, so
        Mauser pocket pistols came back carrying no model at all.
        """
        assert classify.stated_kind(title) is None

    def test_but_the_word_beside_a_noun_still_decides(self):
        """Only the *bare* maker is toothless. Nothing here weakens a title
        that says outright what it is."""
        assert classify.stated_kind("German K98 Mauser Rifle 8mm") == "rifle"
        assert classify.stated_kind("Mauser C96 Broomhandle Pistol") == "handgun"

    def test_nor_does_it_weaken_a_maker_that_only_made_long_guns(self):
        assert classify.stated_kind("Swiss Schmidt-Rubin 1911") == "rifle"
        assert classify.stated_kind("Finnish Mosin 91/30") == "rifle"

    def test_enfield_is_deliberately_not_on_that_list(self):
        """Tried and backed out -- see _AMBIGUOUS_MAKERS.

        Enfield built the No.2 Mk I revolver, so the word really is ambiguous;
        adding it changed not one model match, because the unmatched Enfield
        revolvers have no armory row to match at all. And it cost something:
        "enfield" is the only rifle signal in this title.
        """
        assert classify.stated_kind("British Enfield No.4 Mk.I .303") == "rifle"

    def test_but_a_collection_named_after_a_model_still_does_not(self):
        assert (
            self.kind(
                "M1 Garand Rifle 1907 Pattern Leather Sling", category="M1 Garand & U.S. Rifles"
            )
            == "other"
        )

    def test_the_colt_government_model(self):
        """A bare "1911" is a Schmidt-Rubin rifle as often as a Colt; the word
        in front of it says which a dealer means."""
        assert (
            self.kind(
                "Colt “Oscuro Y Plata” Govt 1911, 5″ Barrel, Polished Blue, "
                "Silver Inlay Scroll Engraved Slide, 38 Super, New.",
                category="Collector's Corner",
            )
            == "handgun"
        )

    def test_a_bayonet_scabbard_is_a_bayonet(self):
        """The title says scabbard and never says bayonet; the description
        does. Safe to read here because enrich() only asks about a listing
        already neither a rifle nor a handgun."""
        assert (
            self.kind(
                "U.S. WWII Garand and Springfield Scabbard Replacement Body",
                category="M1 Garand & U.S. Rifles",
                description="Replacement scabbard body for the WW2 Long Garand and "
                "Springfield Bayonet scabbards that are often split or broken.",
            )
            == "bayonet"
        )

    def test_but_a_scabbard_a_rifle_rides_in_is_not(self):
        assert (
            self.kind(
                "U.S. WWII M1 Carbine Leather Scabbard Holster",
                description="A leather scabbard for carrying the carbine.",
            )
            == "other"
        )


class TestACutUpReceiverIsAPartsKit:
    """Asked for directly by the site's owner: "a cut up receiver ... should be
    a parts kit regardless of how the ATF categorizes it".

    That overrides a rule this module has held from the beginning -- that a
    receiver *is* the firearm, being the serialized part the law regulates.
    True of an intact one, and beside the point for the remains of a machine
    gun that has been torched in half.
    """

    def kind(self, title, category=None, price=500.0):
        f = classify.enrich(title, None, price, category=category)
        if f["is_parts_kit"]:
            return "parts kit"
        if f["is_rifle"]:
            return "rifle"
        if f["is_pistol"]:
            return "handgun"
        return "other"

    @pytest.mark.parametrize(
        "title",
        [
            "Czechoslovakian ZB37 Receiver, Torch Cut",
            "MG42 receiver, saw cut",
            "Demilled Bren gun receiver",
            "German MG34 demilitarized receiver",
            "Vickers receiver, cut apart",
        ],
    )
    def test_a_destroyed_receiver_is_a_kit(self, title):
        assert self.kind(title) == "parts kit"

    def test_but_an_intact_one_is_still_the_firearm(self):
        """The rule it overrides is still right about everything else."""
        assert self.kind("Rock Island Armory 1911-A1 Frame, Parkerized") != "parts kit"

    @pytest.mark.parametrize(
        "title",
        [
            # "Billet cut" is how a receiver was machined, not how it was
            # destroyed. A bare "cut receiver" pattern took both of these and
            # was removed for it.
            "BM-59 7.62 NATO, Semi-Auto Rifle, W/ New Steel Billet Cut Receiver, by JRA",
            "BM-62 7.62 NATO Semi-Automatic W/ New Barrel & New Steel Billet Cut Receiver",
            # A factory cutaway is a teaching aid; a cutdown is simply short.
            "Enfield No.1 MKI Cutaway .303 British (R20113)",
            "Ethiopian Cutdown B GRADE M95 STEYR MANNLICHER RIFLE 8X50",
        ],
    )
    def test_and_the_word_cut_is_a_minefield(self, title):
        assert self.kind(title, category="Military Surplus Rifles") == "rifle"

    def test_including_inside_another_word_entirely(self):
        """ "Consecutive" contains "cut"."""
        assert (
            self.kind(
                "Pair of Consecutive Serial Number WaffenFabrik Bern 1929 Lugers",
                category="Pistols",
            )
            == "handgun"
        )


class TestTheTitleOutranksTheDescriptionOnCaliber:
    """Both used to be pooled into one string, which let the *order of the
    table* decide instead of what the vendor called the thing.

    Found while curating the armory: six Zastava M83s, every one titled ".357
    Magnum Revolver", were all stored as .38 Special -- because their
    descriptions mention that a .357 also chambers .38 Special, and ".38
    Special" sits at index 20 of CALIBER_NORMALIZATIONS against ".357 Magnum"
    at 44. Measured over the catalog, 68 listings were reading a caliber out of
    their prose that their own title contradicted.
    """

    def test_a_magnum_is_not_its_shorter_cartridge(self):
        assert (
            classify.extract_caliber(
                "Zastava M83 .357 Magnum Revolver 4 Inch Blued",
                "The Zastava M83 is a .357 Magnum revolver. It will also chamber .38 Special.",
            )
            == ".357 Magnum"
        )

    @pytest.mark.parametrize(
        ("title", "description", "wanted"),
        [
            (
                "Original U.S. Winchester Model 1873 .44-40 Lever Action Rifle",
                "Sold alongside our Colt Single Action Army revolvers in .45 Colt.",
                ".44-40 Winchester",
            ),
            (
                "Browning Hi Power 9mm Pistol Serial E02172",
                "The Hi Power was later offered in .40 S&W as well.",
                "9mm",
            ),
            (
                "Egyptian Hakim Rifle - 8mm Mauser - 1967 C&R",
                "Based on the Swedish Ljungman, which was made in 6.5x55 and 7x57mm Mauser.",
                "8mm Mauser",
            ),
            (
                "Beretta M1935 Pistol, .32 ACP / 7.65mm - New Barrel",
                "The Beretta 1934 was the .380 ACP version of the same design.",
                ".32 ACP",
            ),
        ],
    )
    def test_the_title_wins_wherever_the_table_puts_them(self, title, description, wanted):
        assert classify.extract_caliber(title, description) == wanted

    def test_a_stated_cartridge_now_outranks_a_designation(self):
        """The precedence this class deferred, taken once its conditions were met.

        The old rule was that MODEL_CALIBERS ran first, and the note here said
        reversing it was a wash: it fixed the 9mm AR-15s and the Ishapore 2As
        in .308, and broke the Berthiers -- "8mm Lebel" misread as 8mm Mauser
        by a bare 8mm pattern -- and the Lugers, where 7.65mm means 7.65
        Parabellum and not the .32 ACP that shares the number. It said those
        two pattern bugs were the real fault and worth fixing first.

        Both are fixed. A bare metric bore is no longer treated as a cartridge
        (see `_AMBIGUOUS_BORES`), matching is by how much *literal* text a rule
        matched rather than by table order (`_longest_match`), and the table
        itself is split into cartridges a listing spells and cartridges a
        designation implies. So a Lee-Enfield sold as a .22 trainer conversion
        is a .22, which is what it is: the conversion is the whole point of the
        listing, and .303 British was the armory answering a question the
        seller had already answered.
        """
        assert (
            classify.extract_caliber("Lee-Enfield No 1 Mark III .22lr Trainer - Conversion")
            == ".22 LR"
        )
        # ...and with nothing stated, the designation still answers.
        assert classify.extract_caliber("Lee-Enfield No 1 Mark III Rifle") == ".303 British"

    def test_the_two_pattern_bugs_that_gated_it(self):
        """Kept together, because they are the reason the precedence could not
        be changed before and the reason it can be now."""
        assert (
            classify.extract_caliber("French Berthier M 1907/15 - 8mm Lebel - St Etienne")
            == "8mm Lebel"
        )
        assert classify.extract_caliber("DWM 1906 Luger 7.65mm Pistol") == "7.65 Luger"

    def test_and_the_cases_the_change_was_for(self):
        assert classify.extract_caliber("Scarce, Minty Colt AR-15 - 9mm Carbine") == "9mm"
        assert classify.extract_caliber("Ishapore 2A1 .308 Win Rifle") == ".308 Winchester"

    def test_a_designation_may_refine_a_bare_bore_but_not_contradict_it(self):
        """A bare "8mm" is a diameter naming four cartridges, so a Nambu in the
        same title settles which. A "9mm" beside an AR-15 is not something the
        AR-15 gets to overrule."""
        assert classify.extract_caliber("Japanese Type 14 Nambu Pistol 8mm") == "8mm Nambu"
        assert classify.extract_caliber("Colt AR-15 9mm Carbine") == "9mm"


class TestAPercentageIsNotACaliber:
    """Reported from the running site: a Luger stored as .30-40 Krag.

    Its description read "Type: Luger. Caliber: 9mm. Condition: ~30-40%." and
    the pattern for .30-40 accepts the bare form, with `\\b` satisfied by the
    "%" that follows. The trade writes these constantly -- "90% blue", "30-40%
    original finish", "98%+" -- so they come out of the text before any
    cartridge rule sees it.
    """

    def test_a_condition_range_is_not_a_cartridge(self):
        assert (
            classify.extract_caliber(
                "Rare Weimar-Era Simson Luger",
                "Type: Luger. Caliber: 9mm. Condition: ~30-40%.",
            )
            == "9mm"
        )

    def test_a_plain_percentage_is_not_either(self):
        assert classify.extract_caliber("A Luger", "Caliber: 9mm. 30% finish.") == "9mm"

    def test_but_a_real_cartridge_reads_through_one(self):
        assert (
            classify.extract_caliber("US Krag Model 1898", "Original .30-40 Krag, 90% blue")
            == ".30-40 Krag"
        )
        assert classify.extract_caliber("M1 Garand", "98%+ finish. Caliber: .30-06") == ".30-06"


class TestTheTwoCarcanoCartridges:
    """The Mod. 38 left the factory in 7.35x51mm; the M91/38 is a shortened 91
    in the older 6.5x52mm. Reading a bare "38" as 6.5 because that is the
    commoner Carcano round is a default that is wrong quietly."""

    def test_a_model_38_is_the_7_35(self):
        assert classify.extract_caliber("Italian Carcano M38 Short Rifle") == ("7.35x51mm Carcano")
        assert classify.extract_caliber("Carcano Model 38 carbine") == "7.35x51mm Carcano"

    def test_a_91_38_is_the_6_5(self):
        assert classify.extract_caliber("Italian Carcano M91/38 Short Rifle") == (
            "6.5x52mm Carcano"
        )

    def test_a_stated_cartridge_wins_either_way(self):
        """Many 7.35 rifles were put back to 6.5 during the war, so what the
        listing says outranks what the designation implies."""
        assert classify.extract_caliber("Carcano M38 rifle, 6.5 Carcano") == ("6.5x52mm Carcano")

    def test_anything_else_carcano_stays_the_6_5(self):
        assert classify.extract_caliber("Italian Carcano M91/41 Rifle") == "6.5x52mm Carcano"


class TestAMakerIsNotAModel:
    """Twelve Italian shotguns were stored as 6.5x52mm Carcano.

    `\\bbreda\\b` sat in MODEL_CALIBERS, which is consulted before anything the
    vendor said -- so a "BREDA ASTRO 12 GA" was labeled with the cartridge of
    the rifles Breda built in the 1890s, over the gauge in its own title.
    """

    def test_a_breda_shotgun_keeps_its_gauge(self):
        assert classify.extract_caliber("BREDA ASTRO 12 GA") == "12-gauge"
        assert classify.extract_caliber("BREDA ALTAIR LUSSO 12 GA SEMI AUTO") == "12-gauge"


class TestHowTheCaliberRulesAreWeighed:
    """Three kinds of evidence, and the order they are trusted in.

    Measured over 4,566 active listings: 140 change, and the four groups this
    class pins are the four biggest.

    1. A cartridge the listing **spells**, longest literal match winning, so a
       bare "8mm" cannot beat "8mm Lebel" by sitting earlier in a table.
    2. A bare metric bore, which is a *diameter* and not a cartridge -- a
       designation may refine it but never contradict it.
    3. What a **designation** implies, in the author's hand-written order,
       because many of those rules are "these two words co-occur" and would win
       a length contest by reaching across half a description.

    The title is exhausted before the description at every step, which is the
    rule this file's other caliber classes already establish.
    """

    def test_length_decides_among_spellings_not_table_order(self):
        assert classify.extract_caliber("Berthier Carbine 8mm Lebel") == "8mm Lebel"
        assert classify.extract_caliber("PM63 PARTS KIT + 9MM MAK BARREL") == "9x18 Makarov"

    def test_order_decides_among_designations(self):
        """`swiss.*rifle` scored on what it matched beat `\\bvetterli\\b` and
        relabeled five Vetterli and Peabody rifles -- which state .41 Swiss and
        10.4mm in their own titles -- as 7.5x55 Swiss."""
        assert (
            classify.extract_caliber("W+F Bern Vetterli Model 1878/81 Rifle M.78 .41 Swiss")
            == "10.4x47mmR"
        )

    def test_a_designation_refines_a_bare_bore(self):
        assert classify.extract_caliber("Japanese Type 14 Nambu Pistol 8mm") == "8mm Nambu"

    def test_but_never_contradicts_one(self):
        assert classify.extract_caliber("Scarce, Minty Colt AR-15 - 9mm Carbine") == "9mm"

    def test_a_gap_costs_nothing_so_two_words_can_be_apart(self):
        """ "Swiss Luger Model 1906/1924 Waffenfabrik Bern, 7.65mm" puts four
        words between the two that matter. Scoring letters and digits rather
        than characters is what makes a wide gap safe to allow."""
        assert (
            classify.extract_caliber("Swiss Luger Model 1906/1924 Waffenfabrik Bern, 7.65mm")
            == "7.65 Luger"
        )
        # ...and 7.65 without a Luger beside it is still the Browning round.
        assert classify.extract_caliber("Mauser HSc 7.65mm") == ".32 ACP"

    def test_the_p38_that_started_it(self):
        """A P.38 is 9mm. Twelve of them were stored as .38 Special, because
        ".38" matched inside the designation."""
        assert classify.extract_caliber("Rare Walther P.38 - 480 Code") == "9mm Luger"


class TestTheOtherTwentyTwos:
    """Not every .22 is a Long Rifle, and the bare rule used to say otherwise.

    ``\\.22(?!\\s*\\d)`` mapped anything starting ".22" to .22 LR, so five .22
    WMRs, a .22 WRF and six .22 Shorts were stored as Long Rifle. The armory
    made the same mistake from the other side: ".22 LR" carried ".22", "22 CAL"
    and "22 Long" as aliases, and the caliber registry tries whole rows in
    order of their longest spelling -- so the Long Rifle row was reached first
    and its ".22" matched everything.

    ``.22 WRF`` is worth stating outright because it looks like a typo and is
    not: the .22 Winchester Rimfire of 1890 chambers in a .22 WMR rifle, but
    not the other way round.
    """

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("Excellent Marlin Model 25MN - .22 WMR", ".22 WMR"),
            ("MOSSBERG 640 KD .22 MAGNUM", ".22 WMR"),
            ("Minty, Boxed Grendel P.30 - .22 WMR", ".22 WMR"),
            ("Colt Police Positive Target Revolver - .22 WRF", ".22 WRF"),
            ("Minty, Boxed Beretta 950B - .22 Short", ".22 Short"),
            ("Colt Open Top Pocket Model .22 Short Revolver", ".22 Short"),
            ("Winchester Model 1890 in .22 Long", ".22 Long"),
            ("Winchester 1885 Low Wall .22 Hornet", ".22 Hornet"),
        ],
    )
    def test_each_is_read_as_itself(self, title, expected):
        assert classify.extract_caliber(title) == expected

    @pytest.mark.parametrize(
        "title",
        [
            "Anschutz Model 525 .22 LR",
            "Savage 4C .22LR",
            "Ruger 10/22 .22 Long Rifle",
            # A chamber marked S/L/LR takes all three, and the rifle is sold as
            # a Long Rifle.
            "Remington Model 512 .22 S/L/LR",
        ],
    )
    def test_and_a_long_rifle_still_is_one(self, title):
        assert classify.extract_caliber(title) == ".22 LR"

    def test_the_bare_twenty_two_still_defaults_to_long_rifle(self):
        """Most of them are, and the rule is kept broad on purpose -- it is
        just no longer the *first* thing tried."""
        assert classify.extract_caliber("Winchester Model 69 .22 bolt action") == ".22 LR"


class TestLebelIsADesignationToo:
    """The rifle the cartridge is named after, which was the French
    designation missing.

    The roadmap listed two caliber patterns as wrong in the same way. Measuring
    them found both already right: 7.65 beside "Luger" reads as 7.65 Parabellum
    (five live listings, all correct), and a bare 8mm is held back and weighed
    against the designation (244 of 249 correctly Mauser, the rest Lebel).

    What the measurement found instead was the gap underneath them. Nothing
    claimed a bare 8mm *for Lebel*, so the Mauser fallback took it with the
    word "Lebel" sitting in the title -- the one French designation the table
    did not have, beside Berthier and St Etienne which it did.
    """

    def test_a_lebel_rifle_with_a_bare_8mm_is_not_a_mauser(self):
        assert classify.extract_caliber("French Lebel Model 1886 Rifle 8mm") == "8mm Lebel"

    def test_a_spelled_cartridge_still_outranks_the_designation(self):
        """A Lebel rebarrelled to 8x57 is whatever the seller says it is:
        designations are weighed only after a cartridge the listing states."""
        assert (
            classify.extract_caliber("Lebel Model 1886 rifle 8mm Mauser conversion") == "8mm Mauser"
        )

    def test_a_lebel_bayonet_gains_no_caliber(self):
        """The accessory rules already keep a designation from reaching a part,
        which is what makes adding this one safe -- three of the nine Lebel
        listings in the catalog are bayonets."""
        assert (
            classify.extract_caliber("Mle. 1886/16 Lebel cruciform bayonet with scabbard") is None
        )

    def test_the_mauser_fallback_is_untouched(self):
        assert classify.extract_caliber("Yugoslavian M48 Bolt Action Rifle 8mm") == "8mm Mauser"
        assert classify.extract_caliber("German Kar98k 8mm Mauser") == "8mm Mauser"

    def test_the_other_french_designations_still_answer(self):
        assert classify.extract_caliber("Berthier Mle 1907/15 Carbine 8mm") == "8mm Lebel"


class TestFirearmsTheSeptember2026ScansMissed:
    """Three live listings that landed in the wrong bucket, from DBG Firearms
    and Botach, measured on their first runs."""

    def test_an_m_and_p15_named_with_its_handguard_is_a_rifle(self):
        """The ® sat between "M&P" and "15", and "rail" is an accessory word."""
        result = classify.enrich(
            "USED M&P®15X 5.56 NATO 16IN TROY QUAD RAIL", category="Used Firearms"
        )
        assert (result["is_rifle"], result["is_pistol"]) == (True, False)

    def test_a_colt_sporter_is_a_rifle(self):
        result = classify.enrich(
            'Colt SPORTER LIGHTWEIGHT 16" BBL .223, Police Trade', category="Police Trade-Ins"
        )
        assert (result["is_rifle"], result["is_pistol"]) == (True, False)
        assert result["is_police_surplus"] is True

    @pytest.mark.parametrize(
        "title",
        [
            "Ruger 22/45 MK III .22LR, Used",
            "Ruger MK II .22LR Pistol, Used",
            "Rugar Mark I - 22LR",
            "Ruger Mark IV Target .22 LR",
        ],
    )
    def test_a_ruger_mark_series_is_a_handgun(self, title):
        """Named without "pistol", in .22 LR -- which the last-resort caliber
        rule reads as a long gun."""
        result = classify.enrich(title, category="Used Guns")
        assert (result["is_rifle"], result["is_pistol"]) == (False, True)

    def test_but_the_m77_mark_ii_is_still_a_rifle(self):
        result = classify.enrich("Ruger M77 Mark II Rifle .30-06", category="Used Guns")
        assert (result["is_rifle"], result["is_pistol"]) == (True, False)

    def test_a_barrel_with_a_rail_is_still_a_part(self):
        result = classify.enrich("M&P15 16in Barrel w/ Quad Rail", category="Parts")
        assert result["is_rifle"] is False

    def test_an_m_and_p15_magazine_is_still_not_a_rifle(self):
        result = classify.enrich(
            "S&W M&P15 30 Round 5.56 Magazine", price=19.99, category="Magazines"
        )
        assert result["is_rifle"] is False


class TestEdgedWeaponsAreFiledWithBayonets:
    """Surplus Defense's daggers and sword were landing under "Other", with the
    slings and magazines. They are collectible blades, and the bayonet bucket
    is where a collector of those looks."""

    @pytest.mark.parametrize(
        "title",
        [
            "SS Dagger",
            "SA Dagger by J.P. Sauer und Sohn",
            "Japanese Imperial Type 98 Sword",
            "British 1796 Pattern Light Cavalry Sabre",
            "US Navy Model 1917 Cutlass",
            "Scottish Dirk",
        ],
    )
    def test_a_blade_is_a_bayonet(self, title):
        result = classify.enrich(title, price=800.0, category="Edged Weapons")
        assert result["is_bayonet"] is True
        assert (result["is_rifle"], result["is_pistol"]) == (False, False)

    @pytest.mark.parametrize(
        "title",
        [
            "Japanese Army Sword Knot, Leather",
            "German Officer's Dagger Hanger",
            "Sword Belt, Victorian",
        ],
    )
    def test_what_hangs_off_one_is_not(self, title):
        assert classify.enrich(title, price=60.0)["is_bayonet"] is False

    def test_a_rifle_mentioning_a_sword_is_still_a_rifle(self):
        result = classify.enrich("French Chassepot Rifle with Sword", price=900.0)
        assert result["is_rifle"] is True
        assert result["is_bayonet"] is False


class TestTheWOfSAndWIsWesson:
    """Read as "with", the W of "S&W" cut every S&W title off at the maker's
    name, and whatever was left decided the listing."""

    def test_it_is_not_read_as_with(self):
        assert classify._without_attached_parts("s&w m&p15 30 round magazine").startswith(
            "s&w m&p15"
        )

    def test_so_an_s_and_w_magazine_is_not_a_rifle(self):
        """No price on purpose: the price floor must not be what decides it."""
        result = classify.enrich("S&W M&P15 30 Round 5.56 Magazine", category="Magazines")
        assert result["is_rifle"] is False

    def test_and_an_s_and_w_revolver_is_still_a_handgun(self):
        assert classify.enrich("S&W Model 10 .38 Special Revolver", price=400.0)["is_pistol"]


class TestABarrelLengthInPassingDescribesTheGun:
    """ "3 ¼ inch barrel with a good bore" is a revolver being described. It
    only looked right before because of the S&W misreading above, which cut
    the title off before the word "barrel"."""

    def test_a_revolver_whose_title_describes_its_barrel(self):
        result = classify.enrich(
            "Published Smith & Wesson 1903 Hand Ejector 2nd Model 1st Change 32 Long "
            "Serial #45993, .32 S&W Long, 3 ¼ inch barrel with a good bore showing mild "
            "roughness",
            price=775.0,
            category="Curio & Relic",
        )
        assert (result["is_rifle"], result["is_pistol"]) == (False, True)

    @pytest.mark.parametrize(
        "text",
        [
            "3 ¼ inch barrel with a good bore",
            '7.5" barrel, very good bore',
            "18 inch barrel and police markings",
            "5 1/2 in. barrel; blued",
        ],
    )
    def test_the_length_is_recognized_when_more_follows(self, text):
        assert classify._BARREL_DESCRIBED.search(text)

    @pytest.mark.parametrize("text", ["mauser 98 24 inch barrel", "24 inch barrel"])
    def test_a_title_ending_on_its_barrel_is_still_selling_one(self, text):
        assert not classify._BARREL_DESCRIBED.search(text)


class TestAPoliceTradeInShelfNamesItsGunsByModel:
    """Clyde Armory's agency trade-ins: a gun is named by its model and
    nothing else, and was filed with the optics and lights beside it."""

    @pytest.mark.parametrize(
        ("title", "kind"),
        [
            ("Agency Trade-in Sig Sauer P320 Full Size", "pistol"),
            ("Agency Trade-in HK VP9 w/Night Sights", "pistol"),
            ("Agency Trade-In M&P 9 Full Size", "pistol"),
            ("Agency Trade-in G43X With Trijicon RMRcc", "pistol"),
            ("Agency Trade-In Colt AR6721", "rifle"),
            ('Agency Trade-in Sig Sauer 516 Gen 2 10.3" SBR', "rifle"),
            ("Agency Trade-In Bushmaster XM15-E2S", "rifle"),
            ("Agency Trade-in LRP-07 .308WIN", "rifle"),
            ("Agency Trade-In Benelli Supernova Tactical", "rifle"),
            ("Agency Trade-in USAS-12", "rifle"),
        ],
    )
    def test_the_gun_is_a_gun(self, title, kind):
        result = classify.enrich(title, price=500.0, category="Agency Trade-In")
        assert result[f"is_{kind}"] is True
        assert result["is_police_surplus"] is True

    @pytest.mark.parametrize(
        "title",
        [
            'Agency Trade-In Colt 11.5" 6933 Complete Upper Receiver Group',
            "Agency Trade-In Colt LE6945 Complete Upper Receiver",
            "Agency Trade-in XPS2-0 Holographic Sight",
        ],
    )
    def test_an_upper_or_an_optic_is_not(self, title):
        result = classify.enrich(title, price=500.0, category="Agency Trade-In")
        assert (result["is_rifle"], result["is_pistol"]) == (False, False)

    def test_but_a_lower_is_the_firearm(self):
        """The serialized half, and the firearm in law -- the same rule as a
        stripped lower in TestACheapFrameIsStillAFirearm."""
        result = classify.enrich(
            "Agency Trade-In Colt LE6940 Complete Lower Receiver",
            price=559.0,
            category="Agency Trade-In",
        )
        assert result["is_rifle"] is True

    def test_sabre_defence_is_a_company_not_a_sword(self):
        result = classify.enrich(
            'Agency Trade-In Sabre Defence 11.5" Complete Upper Receiver Group', price=649.0
        )
        assert result["is_bayonet"] is False

    def test_the_m_and_p15_rifle_is_not_read_as_an_m_and_p_pistol(self):
        result = classify.enrich("S&W M&P15 Sport II 5.56 Rifle", price=700.0)
        assert (result["is_rifle"], result["is_pistol"]) == (True, False)


class TestASectionOfGunsAndHowAGunIsDescribed:
    """Real firearms that were filed as accessories, measured on production
    2026-10-05: 18 of them, every one a gun."""

    @pytest.mark.parametrize(
        ("title", "category", "expected"),
        [
            # A barrel described by a word is the gun being described, once
            # the stock it comes with has been set aside.
            (
                "Rare Conehammer Broomhandle Mauser C96 Short Barrel W/ Stock (AH8758)",
                "Military Handguns",
                (False, True),
            ),
            (
                "Very Rare DWM 1902 American Eagle Fat Barrel With Ideal Shoulder Stock",
                "Military Handguns",
                (False, True),
            ),
            # How it works: "belt fed" is not a belt, "bolt action" not a bolt.
            (
                "Russian WW2 1910 MAXIM Belt Fed 7.62X54R USSR Soviet WWII Semi Auto",
                "Guns for Sale",
                (True, False),
            ),
            (
                "RARE SPRINGFIELD 1903 30-06 Bolt Action PROTOTYPE Documented WWI Match",
                "Guns for Sale",
                (True, False),
            ),
            # A curio-and-relic section is a section of guns.
            ("1971 Colt Detective Special C&R Eligible-Gunsmith Special", "C&R Eligible", None),
        ],
    )
    def test_it_is_a_gun(self, title, category, expected):
        found = classify.classify_firearm(title, None, None, 2000.0, category)
        assert found != (False, False)
        if expected is not None:
            assert found == expected

    @pytest.mark.parametrize(
        ("title", "category"),
        [
            ("Glock 17 Semi Auto Magazine", "Guns for Sale"),
            ("MG34 Belt Fed Feed Tray Cover", "Parts"),
        ],
    )
    def test_it_is_still_not_one(self, title, category):
        assert classify.classify_firearm(title, None, None, 150.0, category) == (False, False)


class TestPoliceSurplusSaidInTheTitle:
    """A vendor without a trade-in section says so in the title instead: 17
    firearms on production, 2026-10-05, none of them flagged."""

    @pytest.mark.parametrize(
        "title",
        [
            "Police Trade In Glock 22 Gen 4 40S&W W Night Sights",
            "Glock 22 Gen 3 .40 S&W LE Trade-In Semi-Auto Pistol",
            "Smith & Wesson Model 10-6 Police Turn-In Revolvers 38 Spl",
            "CZ vz.50 .32 ACP 3.8 inch Barrel Czech Police Surplus Blued Pistol",
            "Remington 870 Magnum- Police Trade-in Shotgun",
        ],
    )
    def test_a_trade_in_is_police_surplus(self, title):
        found = classify.enrich(title, price=400.0, category="Used Guns")
        assert found["is_police_surplus"] is True

    @pytest.mark.parametrize(
        "title",
        [
            # A police *marking* is not a trade-in.
            "DWM 1906 SWISS POLICE CROSS IN SHIELD Luger Pistol",
            "Colt Police Positive Special .38 Revolver",
            # And a magazine from a trade-in is an accessory.
            "Police Trade In Glock 22 Magazine",
        ],
    )
    def test_a_marking_or_an_accessory_is_not(self, title):
        price = 25.0 if "Magazine" in title else 400.0
        assert (
            classify.enrich(title, price=price, category="Used Guns")["is_police_surplus"] is False
        )


class TestZastavaSurplusShelf:
    """Two titles from Zastava Arms USA's surplus shelf, 2026-12-03."""

    def test_stock_meaning_inventory_is_not_a_rifle_stock(self):
        title = "Factory Refurbished Zastava Tokarev M57 7.62×25 (Serbian Law Enforcement stock)"
        assert classify.enrich(title, price=409.99)["is_pistol"] is True

    def test_a_stock_outside_an_aside_is_unchanged(self):
        """Only the parenthetical aside is provenance; running text may be a part."""
        assert classify._STOCK_MEANING_INVENTORY.search("mosin nagant police stock") is None

    def test_a_blank_firing_adapter_is_not_a_rifle(self):
        title = (
            "Zastava AK Blank Firing Adapter (Yugoslav Military Surplus) For 7.62×39 AK-47 Rifles"
        )
        found = classify.enrich(title, price=11.99)
        assert (found["is_rifle"], found["is_pistol"]) == (False, False)

    @pytest.mark.parametrize(
        "title",
        [
            "Yugo M70 AK Rifle with Blank Firing Adapter",
            "Yugo M70 AK Rifle w/ Blank Firing Adapter",
        ],
    )
    def test_a_rifle_that_comes_with_one_still_is_one(self, title):
        assert classify.enrich(title, price=899.0)["is_rifle"] is True


class TestKindBeforeExtras:
    """National Armory name a gun and then what comes in the box (2026-12-03).

    Only a scraper whose section holds guns alone may ask this; the head-noun
    rule is right in general, and these titles still read as accessories.
    """

    @pytest.mark.parametrize(
        ("title", "price", "kind"),
        [
            (
                "1950 Beretta .32 ACP Postwar Italian Police Pistol Leather Holster M1935",
                499.99,
                "Pistol",
            ),
            (
                "1943 Long Branch No. 4 Mk I* Lee-Enfield .303 British 25″ Spike Bayonet",
                849.99,
                "Rifle",
            ),
            (
                "1920 Arisaka Type 38 Infantry Rifle 6.5×50 Intact Dust Cover Ground Mum",
                549.99,
                "Rifle",
            ),
            (
                "1991 Norinco SKS 7.62×39 16.5″ Folding Stock 30 Round Mag Free Scope",
                799.99,
                "Rifle",
            ),
            (
                "1988 CZ M82 9×18 Makarov Fixed Barrel Blowback Pistol Two Mags & Holster",
                699.99,
                "Pistol",
            ),
            (
                "1941 FN Browning Hi-Power WWII German Occupation Pistole 640(b) 9mm Holster",
                3499.99,
                "Pistol",
            ),
            (
                "Springfield Armory M1A .308 Win Archangel Stock Sadlak Airborne Mount M14",
                1549.99,
                "Rifle",
            ),
        ],
    )
    def test_the_gun_named_first_is_the_gun(self, title, price, kind):
        assert classify.kind_before_extras(title, None, price) == kind

    @pytest.mark.parametrize(
        "title",
        [
            "WWII Japanese Type 99 Arisaka Receiver & Bolt 7.7 Jap Stripped Action C&R",
            "1978 US M72A2 LAW 66mm Anti-Tank Rocket Launcher Tube - Empty / Inert",
            "Springfield Model 1896 Action .30-40 Krag",
        ],
    )
    def test_a_part_stays_a_part(self, title):
        assert classify.kind_before_extras(title, None, 150.0) is None

    def test_the_general_rule_is_untouched(self):
        """A holster titled for the gun it fits is still a holster."""
        title = "1950 Beretta .32 ACP Postwar Italian Police Pistol Leather Holster M1935"
        assert classify.classify_firearm(title, None, None, 499.99) == (False, False)

    def test_pistole_is_a_pistol(self):
        title = "CZ Pistole vz.82"
        assert classify.classify_firearm(title, None, None, 400.0) == (False, True)


class TestNewOldStock:
    def test_new_old_stock_is_inventory(self):
        """No longer vetoed as a stock; the title names no rifle on its own,
        and its section and description settle the rest."""
        title = "ruger ar-556 5.56 nato 16.1″ magpul moe sl 08515 *2018 new old stock*"
        assert classify._definitely_not_a_firearm(title) is False
        assert classify._is_not_a_firearm(title) is False

    def test_a_part_sold_as_new_old_stock_is_still_a_part(self):
        title = "Galil ARM Barrel - CZ Factory New Old Stock"
        found = classify.enrich(title, price=150.0)
        assert (found["is_rifle"], found["is_pistol"]) == (False, False)
