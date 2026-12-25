"""How a file's rows are understood. All rows here are invented."""

from datetime import date
from decimal import Decimal

import pytest

from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.importing.interpreting import (
    FieldName,
    ImportPlan,
    Reading,
    find_header,
    guess_mapping,
    guess_plan,
    read_row,
)

NAMES: tuple[FieldName, ...] = (
    "collection", "game", "set_name", "name", "number", "rarity", "finish", "grade",
    "condition", "price", "quantity", "acquired_on", "currency",
)  # fmt: skip


def read(plan: dict[str, object] | None = None, **cells: str) -> Reading:
    values = {
        "collection": "Main",
        "game": "One Piece",
        "set_name": "Romance Dawn",
        "name": "Nami",
        "number": "OP01-016",
        "rarity": "R",
    } | cells
    mapping: dict[FieldName, int] = {name: index for index, name in enumerate(NAMES)}
    settings = {"mapping": mapping, "default_collection": "Main"} | (plan or {})
    return read_row([values.get(name, "") for name in NAMES], ImportPlan.model_validate(settings))


def test_headers_are_recognized_in_both_languages() -> None:
    assert guess_mapping(["Product Name", "Card Number", "Average Cost Paid", "Junk"]) == {
        "name": 0,
        "number": 1,
        "price": 2,
    }
    assert guess_mapping(["שם הקלף", "סט", "כמות"]) == {"name": 0, "set_name": 1, "quantity": 2}


def test_header_can_stand_below_a_title() -> None:
    assert find_header({1: ["My cards"], 3: ["Name", "Set", "Qty"], 4: ["Nami", "OP01", "1"]}) == 3


@pytest.mark.parametrize(
    ("text", "number", "name", "is_japanese", "artwork", "detail"),
    [
        ("Nami (016) (Alternate Art) (JP)", "OP01-016", "Nami", True, "Alternate Art", ""),
        ("Nami - OP01-016 (Parallel)", "OP01-016", "Nami", False, "Parallel", ""),
        ("Pikachu (Poke Ball Pattern)", "025/165", "Pikachu", False, "", "Poke Ball Pattern"),
        ("Mr.2 (Bentham) (Manga)", "OP01-016", "Mr.2", False, "Manga", "Bentham"),
        ("Ho-Oh - Lugia", "001", "Ho-Oh - Lugia", False, "", ""),
    ],
)
def test_names_are_taken_apart(
    text: str, number: str, name: str, is_japanese: bool, artwork: str, detail: str
) -> None:
    result = split_name(text, number)
    assert (result.name, result.is_japanese, result.artwork, result.detail) == (
        name,
        is_japanese,
        artwork,
        detail,
    )


@pytest.mark.parametrize(
    ("text", "company", "grade", "label"),
    [
        ("PSA 10.0 GEM - MT", "PSA", Decimal(10), ""),
        ("PSA 8 OC", "PSA", Decimal(8), "OC"),
        ("BGS 9.5 Gem Mint", "BGS", Decimal("9.5"), "Gem Mint"),
        ("CGC 10.0 Pristine", "CGC", Decimal(10), "Pristine"),
        ("Ungraded", None, None, ""),
    ],
)
def test_grades(text: str, company: str | None, grade: Decimal | None, label: str) -> None:
    item = read(grade=text).item
    assert item
    assert (item.grading_company, item.grade, item.grade_label) == (company, grade, label)


def test_a_row_without_number_and_rarity_is_sealed() -> None:
    result = read(name="Booster Box [Set of 2] (JP)", number="", rarity="", condition="Near Mint")
    assert result.item
    assert result.item.card.kind == "sealed"
    assert result.item.card.name == "Booster Box [Set of 2]"
    assert result.item.card.language == "ja"
    assert result.item.condition is None
    # A DON!! card has no number, but it is a card.
    don = read(name="DON!! Card", number="", rarity="DON!!").item
    assert don
    assert don.card.kind == "card"


@pytest.mark.parametrize(
    ("text", "amount"),
    [("1,002.06", "1002.06"), ("$12", "12"), ("16.6667", "16.6667"), ("12,50", "12.50")],
)
def test_amounts(text: str, amount: str) -> None:
    item = read(price=text).item
    assert item
    assert (item.price, item.currency) == (Decimal(amount), "USD")


def test_zero_cost_means_unknown_unless_told_otherwise() -> None:
    unknown, free = read(price="0").item, read({"zero_cost_is_unknown": False}, price="0").item
    assert unknown
    assert free
    assert (unknown.price, unknown.currency) == (None, None)
    assert (free.price, free.currency) == (Decimal(0), "USD")


def test_only_unambiguous_dates_are_accepted() -> None:
    known = read(acquired_on="25/12/2025").item
    assert known
    assert known.acquired_on == date(2025, 12, 25)
    assert read(acquired_on="03/04/2025").issues == ["bad_date"]


@pytest.mark.parametrize(
    ("cells", "issue"),
    [
        ({"name": ""}, "no_name"),
        ({"set_name": ""}, "no_set"),
        ({"game": "Chess"}, "unknown_game"),
        ({"grade": "PSA 11"}, "unknown_grade"),
        ({"grade": "Nice"}, "unknown_grade"),
        ({"condition": "So-so"}, "unknown_condition"),
        ({"quantity": "-1"}, "bad_quantity"),
        ({"quantity": "many"}, "bad_quantity"),
        ({"price": "cheap"}, "bad_amount"),
        ({"price": "5", "currency": "XXX"}, "unknown_currency"),
        ({"name": "x" * 201}, "too_long"),
    ],
)
def test_unclear_rows_are_reported_and_not_guessed(cells: dict[str, str], issue: str) -> None:
    result = read(None, **cells)
    assert result.issues == [issue]
    assert result.item is None


def test_a_correction_replaces_what_the_file_says() -> None:
    mapping = {name: index for index, name in enumerate(NAMES)}
    plan = ImportPlan.model_validate(
        {"mapping": mapping, "default_collection": "Main", "corrections": {7: {"name": "Nami"}}}
    )
    row = ["Main", "One Piece", "Romance Dawn", "", "OP01-016", "R"]
    assert read_row(row, plan, 6).issues == ["no_name"]
    corrected = read_row(row, plan, 7).item
    assert corrected
    assert corrected.card.name == "Nami"


def test_a_condition_that_every_row_repeats_is_not_an_assessment() -> None:
    columns = ["Name", "Set", "Game", "Condition"]
    rows = [[f"Card {number}", "A", "Pokemon", "Near Mint"] for number in range(20)]
    assert guess_plan(columns, rows, "USD", "x").ignore_condition
    rows[3][3] = "Damaged"
    assert not guess_plan(columns, rows, "USD", "x").ignore_condition


def test_a_list_that_repeats_all_others_is_the_overview() -> None:
    columns = ["Portfolio Name", "Name", "Set", "Game", "Quantity"]
    rows = [
        ["Main", "Nami", "A", "One Piece", "3"],
        ["Main", "Zoro", "A", "One Piece", "1"],
        ["Sell", "Nami", "A", "One Piece", "2"],
    ]
    assert guess_plan(columns, rows, "USD", "x").overview == "Main"
    rows[2][4] = "4"
    assert guess_plan(columns, rows, "USD", "x").overview is None
