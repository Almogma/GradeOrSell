"""The price list and the choice of a level, without a database."""

from decimal import Decimal

import pytest

from gradeorsell.modules.grading.fees import PSA, charge_for, charge_that_pays


@pytest.mark.parametrize(
    ("value", "level", "fee"),
    [
        (None, "Value", "39.99"),
        ("0", "Value", "39.99"),
        ("500", "Value", "39.99"),
        ("500.01", "Standard", "59.99"),
        ("1500", "Priority", "79.99"),
        ("2500", "Express", "199"),
        ("5000", "Super Express", "349"),
        ("10000", "Premier", "599"),
        ("250000", "Premium 5", "4999"),
        ("350000", "Premium 10", "9999"),
        ("350001", "Premium 10", "10398"),
        ("370000", "Premium 10", "10797"),
    ],
)
def test_the_cheapest_level_that_takes_the_card(value: str | None, level: str, fee: str) -> None:
    charge = charge_for(None if value is None else Decimal(value), has_bulk=False)
    assert (charge.level, charge.amount) == (level, Decimal(fee))


def test_bulk_is_for_members_and_up_to_its_limit() -> None:
    assert charge_for(Decimal(500), has_bulk=True).level == "Bulk"
    assert charge_for(Decimal(501), has_bulk=True).level == "Standard"


def test_the_list_goes_up() -> None:
    fees = [level.fee for level in PSA.levels]
    limits = [level.limit or Decimal("Infinity") for level in PSA.levels]
    assert (fees, limits) == (sorted(fees), sorted(limits))
    assert [level.name for level in PSA.levels if level.limit is None] == ["Premium 10"]


@pytest.mark.parametrize(
    ("raw", "level"),
    [
        ("100", "Bulk"),
        ("450", "Bulk"),
        ("470", "Standard"),
        ("950", "Priority"),
        ("9e6", "Premium 10"),
    ],
)
def test_the_level_that_the_needed_value_leads_to(raw: str, level: str) -> None:
    charge = charge_that_pays(lambda fee: Decimal(raw) + fee, has_bulk=True)
    assert charge.level == level
