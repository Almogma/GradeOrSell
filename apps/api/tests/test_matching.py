"""Which product of a price source is this card? A wrong answer is a wrong value."""

from dataclasses import replace

import pytest

from gradeorsell.modules.pricing.matching import (
    Match,
    Printing,
    details_of,
    find_match,
    number_key,
    product_printing,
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
) -> Printing:
    return product_printing(
        kind="card",
        language=language,
        set_code=set_code,
        set_name=set_name,
        number="OP01-016",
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
