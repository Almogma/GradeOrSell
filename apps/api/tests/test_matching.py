"""Which product of a price source is this card? A wrong answer is a wrong value."""

from dataclasses import replace

import pytest

from gradeorsell.modules.pricing.matching import (
    Match,
    Printing,
    details_of,
    find_match,
    find_picture,
    most_alike,
    number_key,
    product_printing,
    says_the_same,
)

NAMI = Printing(
    kind="card",
    language="en",
    set_code="OP01",
    set_name="Romance Dawn",
    number="OP01-016",
    name="Nami",
    details=frozenset(),
    finish="Normal",
)


def product(
    name: str = "Nami",
    *,
    set_name: str = "Romance Dawn",
    set_code: str = "OP01",
    language: str = "en",
    finish: str = "Normal",
    number: str = "OP01-016",
) -> Printing:
    return product_printing(
        kind="card",
        language=language,
        set_code=set_code,
        set_name=set_name,
        number=number,
        name=name,
        finish=finish,
    )


def test_the_only_equal_product_is_accepted() -> None:
    products = [product("Nami (Parallel)"), product("Nami (016)"), product(finish="Foil")]
    assert find_match(NAMI, products).product == 1


@pytest.mark.parametrize(
    "other",
    [
        product("Nami (Parallel)"),
        product("Nami (Alternate Art)"),
        product("Nami (Reprint)"),
        product(set_name="Premium Booster", set_code="PRB-01"),
        product(finish="Foil"),
    ],
)
def test_another_printing_is_only_offered(other: Printing) -> None:
    assert find_match(NAMI, [other]) == Match(None, (0,))


def test_another_language_or_card_is_never_offered() -> None:
    products = [product(language="ja"), product("Nico Robin")]
    assert find_match(NAMI, products) == Match(None)


def test_an_unknown_finish_needs_a_person_when_prices_differ_by_finish() -> None:
    unknown = replace(NAMI, finish="")
    assert find_match(unknown, [product(), product(finish="Foil")]) == Match(None, (0, 1))
    assert find_match(unknown, [product(finish="Foil")]) == Match(0)


def test_two_equal_products_need_a_person() -> None:
    assert find_match(NAMI, [product(), product()]).product is None


def test_the_most_similar_product_is_offered_first() -> None:
    parallel = replace(NAMI, details=details_of("Parallel", "Winner"))
    products = [product(), product("Nami (Parallel)", finish="Foil"), product("Nami (Parallel)")]
    assert find_match(parallel, products).candidates == (2, 1, 0)


@pytest.mark.parametrize(
    ("ours", "theirs", "is_same"),
    [
        ("Evolving Skies", "SWSH07: Evolving Skies", True),
        ("Ultra Prism", "SM - Ultra Prism", True),
        ("Pokemon 151", "SV2a: Pokemon Card 151", True),
        ("Galarian Gallery", "Crown Zenith - Galarian Gallery", False),
    ],
)
def test_a_set_name_may_carry_its_code(ours: str, theirs: str, is_same: bool) -> None:
    card = replace(NAMI, set_code="", set_name=ours)
    listed = product(set_name=theirs, set_code="X")
    assert (find_match(card, [listed]).product == 0) is is_same


def test_a_foil_pattern_is_the_same_as_a_finish_or_in_the_name() -> None:
    card = replace(NAMI, finish="Master Ball Reverse Holo")
    patterned = [
        product(f"Nami ({ball} Ball Pattern)", finish="Holofoil") for ball in ("Poke", "Master")
    ]
    assert find_match(card, [product(finish="Holofoil"), *patterned]).product == 2


def test_a_sealed_product_is_known_by_its_name() -> None:
    box = replace(NAMI, kind="sealed", number="", name="Romance Dawn Booster Box", finish="")
    listed = replace(box, set_name="Elsewhere", name="Romance Dawn - Booster Box")
    case = replace(box, name="Romance Dawn - Booster Box Case")
    assert find_match(box, [case, listed]) == Match(1)


@pytest.mark.parametrize(
    ("ours", "theirs", "is_same"),
    [
        ("Cup Charizard Ultra Premium Collection", "Cup Ultra-Premium Collection: Charizard", True),
        (
            "Game: 1st Anniversary Set",
            "Game: 1st Anniversary Set (Sealed Promotional Bundle)",
            True,
        ),
        ("Dawn Booster Box (Wave 1 - Blue Bottom)", "Dawn - Booster Box (Wave 1 - Blue)", True),
        ("Dawn Booster Box (Wave 1 - Blue Bottom)", "Dawn - Booster Box (Wave 2 - White)", False),
        ("Dawn Booster Box", "Dawn Booster Box Case", False),
    ],
)
def test_a_sealed_product_can_have_its_words_in_another_order(
    ours: str, theirs: str, is_same: bool
) -> None:
    box = replace(NAMI, kind="sealed", number="", name=ours, finish="")
    assert (find_match(box, [replace(box, name=theirs)]).product == 0) is is_same


def test_similar_sealed_products_are_put_in_order() -> None:
    names = ["Dawn Booster Box Case", "Something Else", "Dawn - Booster Box"]
    assert most_alike("Dawn Booster Box", names, 5) == [2, 0]
    assert most_alike("Dawn Booster Box", names, 1) == [2]


@pytest.mark.parametrize(
    ("ours", "theirs"),
    [
        ("Mega Evolution Promos", "ME: Mega Evolution Promo"),
        ("Sword & Shield Promo", "SWSH: Sword & Shield Promo Cards"),
        ("Premium Booster", "PRB01: Premium Booster -The Best-"),
        ("Starter Deck EX: Gear 5", "ST-21: Starter Deck 21 EX Gear 5"),
        (
            "Super Pre-Release Starter Deck 1: Straw Hat Crew",
            "ST-01: Starter Deck 1 Straw Hat Crew (Super Pre-Release Edition)",
        ),
        ("Terastal Festival ex", "SV8a: Terastal Fest ex"),
    ],
)
def test_another_spelling_of_a_set_is_the_same_set(ours: str, theirs: str) -> None:
    card = replace(NAMI, set_code="", set_name=ours)
    assert find_match(card, [product(set_name=theirs, set_code="X")]).product == 0


@pytest.mark.parametrize(
    "ours", ["Starter Deck 1: Straw Hat Crew", "Starter Deck 01: RED Straw Hat Crew"]
)
def test_the_number_of_a_deck_is_its_code(ours: str) -> None:
    card = replace(NAMI, set_code="", set_name=ours)
    deck = product(set_name="Starter Deck: Crew", set_code="ST01")
    assert find_match(card, [deck]).product == 0
    assert find_match(card, [replace(deck, set_code="ST11")]).product is None
    first = replace(card, set_name=f"Super Pre-Release {ours}")
    assert find_match(first, [deck]).product is None


def test_a_card_of_another_set_in_a_deck_is_a_reprint_said_or_not() -> None:
    card = replace(NAMI, set_code="", set_name="Starter Deck 23: Crew", is_reprint=True)
    deck = product(set_name="Starter Deck: Crew", set_code="ST23", finish="")
    assert find_match(card, [deck]).product == 0
    assert find_match(card, [replace(deck, set_name="Crew")]).product is None
    own = replace(deck, number="ST23-001")
    assert find_match(replace(card, number="ST23-001"), [own]).product is None


def test_another_volume_or_kind_of_promo_is_another_set() -> None:
    card = replace(NAMI, set_code="", set_name="Premium Booster")
    second = product(set_name="PRB02: Premium Booster -The Best- Vol. 2", set_code="X")
    assert find_match(card, [second]).product is None


def test_a_remark_that_says_nothing_does_not_hide_a_price() -> None:
    horsea = replace(NAMI, name="Horsea", number="31/101", finish="Reverse Holofoil")
    listed = product("Horsea - 031/101 (Delta Species)", number="31/101", finish="Reverse Holofoil")
    assert find_match(horsea, [listed]).product == 0
    assert find_match(replace(horsea, details=details_of("31, Delta Species")), [listed]) == Match(
        0
    )
    stamped = replace(horsea, details=details_of("Stamped"))
    assert find_match(stamped, [listed]) == Match(None, (0,))


def test_a_manga_card_and_a_treasure_rare_are_written_in_several_ways() -> None:
    manga = replace(NAMI, details=details_of("Manga Alternate Art"))
    products = [product("Nami (Parallel)"), product("Nami (Parallel) (Manga) (Alternate Art)")]
    assert find_match(manga, products).product == 1
    treasure = replace(NAMI, details=details_of("Alternate Art"), is_treasure=True)
    assert find_match(treasure, [product(), product("Nami (TR)")]).product == 1
    assert find_match(replace(treasure, is_treasure=False), [product("Nami (TR)")]).product is None


POKEMON = replace(NAMI, name="Old Amber", number="154/165", shares_number=False)


@pytest.mark.parametrize(
    ("ours", "theirs", "is_same"),
    [
        ("Old Amber", "Antique Old Amber", True),
        ("BuddyPoffin", "Buddy-Buddy Poffin", True),
        ("Professor's Research", "Professor's Research [Professor Oak]", True),
        ("Flabebe", "Flab\u00e9b\u00e9", True),
        ("Old Amber", "Moo-Moo Milk", False),
        ("Old Amber", "Antique Old Amber (Master Ball Pattern)", False),
    ],
)
def test_a_number_of_its_own_forgives_another_name(ours: str, theirs: str, is_same: bool) -> None:
    listed = product(theirs, number="154/165")
    match = find_match(replace(POKEMON, name=ours), [listed])
    assert (match.product == 0) is is_same
    elsewhere = replace(listed, set_name="Expedition", set_code="EX")
    assert find_match(replace(POKEMON, name=ours), [elsewhere]).product is None


def test_a_promo_number_names_its_set() -> None:
    promo = replace(NAMI, name="Pikachu", number="SM167", set_code="", shares_number=False)
    promo = replace(promo, set_name="Sun & Moon Promo")
    listed = product("Pikachu - SM167", number="SM167", set_name="SM Promos", set_code="SMP")
    assert find_match(promo, [listed]).product == 0
    assert find_match(replace(promo, set_name="Sun & Moon"), [listed]).product is None


def test_a_stamped_card_is_among_the_miscellaneous_ones() -> None:
    card = replace(NAMI, details=details_of("Launch Stamped"))
    mixed = "Miscellaneous Cards & Products"
    stamped = product("Nami (Launch Stamped)", set_name=mixed, set_code="M")
    assert find_match(card, [stamped, product()]).product == 0
    assert find_match(NAMI, [product(set_name=mixed, set_code="M")]).product is None


def test_a_foil_that_only_exists_as_a_box_topper() -> None:
    foil = replace(NAMI, finish="Foil")
    topper = product("Nami (Box Topper)", finish="Foil")
    assert find_match(foil, [product(), topper]).product == 1
    assert find_match(foil, [topper, product("Nami (Parallel)", finish="Foil")]).product is None
    # It is easy to forget to say that a card is a parallel, and a dear mistake.
    assert find_match(foil, [product("Nami (Parallel)", finish="Foil")]).product is None


@pytest.mark.parametrize(
    ("ours", "theirs", "of_set", "is_same"),
    [
        ("XY Dawn Booster Pack", "Dawn Booster Pack", "XY - Dawn", True),
        ("Starter Deck 10: Ultimate Deck: Crew", "Ultra Deck: Crew", "ST-10: Crew", True),
        ("Dawn Booster Pack Case", "Dawn Booster Pack", "XY - Dawn", False),
        ("Dawn Booster Pack", "Dawn Booster Pack Case", "XY - Dawn", False),
    ],
)
def test_a_sealed_product_can_repeat_its_set(
    ours: str, theirs: str, of_set: str, is_same: bool
) -> None:
    assert says_the_same(ours, theirs, of_set) is is_same


def test_what_is_spelled_the_same_comes_before_what_is_not() -> None:
    products = [product("Nami (SEC)"), product()]
    assert find_match(NAMI, products).product == 1


def test_an_artwork_is_told_by_the_number_only_where_numbers_are_not_shared() -> None:
    full = replace(NAMI, details=details_of("Alternate Art"))
    listed = [product("Nami (Alternate Full Art)")]
    assert find_match(full, listed).product is None
    assert find_match(replace(full, shares_number=False), listed).product == 0


def test_what_has_no_number_is_found_by_name() -> None:
    assert number_key("sealed", "", "Romance Dawn - Booster Box") == "romancedawnboosterbox"
    assert number_key("card", "OP01 - 016", "Nami") == "op01-016"


def test_a_special_version_is_the_one_artwork_that_is_not_plain() -> None:
    products = [product("Nami", finish=""), product("Nami (Special Version)", finish="")]
    parallel = replace(NAMI, details=details_of("Parallel"), finish="Foil")
    assert find_match(NAMI, products).product == 0
    assert find_match(parallel, products).product == 1
    # A stamp or a box topper is not an artwork, so a person decides.
    assert find_match(replace(NAMI, details=details_of("Box Topper")), products).product is None
    assert find_match(parallel, [product("Nami (Version 2)", finish="")]).product is None


def test_a_picture_is_the_same_for_every_finish() -> None:
    unknown = replace(NAMI, finish="")
    assert find_picture(unknown, [product(finish="Foil"), product()]) == (0, "same")


def test_the_same_card_in_another_language_gives_a_picture() -> None:
    japanese = replace(NAMI, language="ja")
    parallel = product("Nami (Parallel)")
    assert find_picture(japanese, [parallel, product()]) == (1, "translation")
    own = replace(product("Nami (Parallel)"), language="ja")
    # The right version in another language shows more of it than another version in its own.
    assert find_picture(japanese, [own, product()]) == (1, "translation")
    assert find_picture(japanese, [product(), replace(product(), language="ja")]) == (1, "same")


def test_another_version_gives_a_picture_that_is_only_similar() -> None:
    manga = replace(NAMI, details=details_of("Manga"))
    elsewhere = replace(product("Nami (Parallel)"), set_name="Another Set", set_code="XX")
    assert find_picture(manga, [elsewhere, product("Nami (Parallel)")]) == (1, "similar")
    assert find_picture(manga, [product("Zoro")]) is None


def test_a_name_alone_gives_no_similar_picture() -> None:
    don = replace(NAMI, number="", name="DON!! Card", details=details_of("Koby"))
    assert find_picture(don, [product("DON!! Card (Buggy)", number="")]) is None
