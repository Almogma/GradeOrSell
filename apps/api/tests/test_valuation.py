"""What a raw card is worth, or why nobody can say. All sales are invented."""

import random
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from statistics import median
from typing import Any

import pytest

from gradeorsell.modules.intelligence.valuation import (
    Evidence,
    Middle,
    Paid,
    Refusal,
    Valuation,
    Value,
    denied_by,
    range_of,
    valuation,
)

TODAY = date(2026, 12, 31)


def paid(
    *amounts: int, near_mint: bool = True, first: int = 1, place: str = "TCGplayer"
) -> list[Paid]:
    """One a day, going back from `first` days ago."""
    return [
        Paid(TODAY - timedelta(days=first + n), Decimal(amount), place, near_mint)
        for n, amount in enumerate(amounts)
    ]


def known(*sales: Paid, price: str = "100", **changes: object) -> Evidence:
    evidence = Evidence(Decimal(price), TODAY, TODAY, sales=sales)
    return replace(evidence, **changes)  # type: ignore[arg-type]


def value_of(evidence: Evidence) -> Value:
    found = valuation(evidence, TODAY)
    assert found.refusal is None
    assert found.value
    return found.value


def test_a_value_says_what_it_rests_on() -> None:
    found = value_of(known(*paid(90, 100, 95, 110, 105), asked=Decimal(80)))
    assert found == Value(
        amount=Decimal(100),
        low=Decimal(90),
        high=Decimal(110),
        basis="near_mint",
        sales=5,
        since=TODAY - timedelta(days=5),
        last_sold_on=TODAY - timedelta(days=1),
        until=TODAY - timedelta(days=1),
        confidence="medium",
    )


OLD = Middle(Decimal(100), 9, 91, TODAY)


@pytest.mark.parametrize(
    ("evidence", "refusal"),
    [
        (known(), "no_sales"),
        # Neither the market price nor what is asked is a sale.
        (known(asked=Decimal(100)), "no_sales"),
        (known(*paid(100, 100, 100, 100)), "too_few"),
        # Four of each kind are not eight of one.
        (known(*paid(100, 100, 100, 100), *paid(90, 90, 90, 90, near_mint=False)), "too_few"),
        (known(*paid(100, 100, 100, 100, 100, first=46)), "too_old"),
        (known(*paid(100, 100, 100, 100, 100, first=91)), "too_old"),
        # Three of late and three that are too old to count.
        (known(*paid(100, 100, 100), *paid(100, 100, 100, first=91)), "too_few"),
        # Somebody sells to themselves on one day.
        (known(*[*paid(100, 100), *3 * paid(100, first=9)]), "one_day"),
        # Lugia of the test in document 03: the price is of copies that hardly anybody sells.
        (known(*paid(12, 30, 32, 35, 50, near_mint=False)), "contradicted"),
        (known(*paid(74, 74, 74, 74, 74), price="100"), "contradicted"),
        (known(middle=Middle(Decimal(100), 4, 30, TODAY)), "too_few"),
        (known(middle=OLD), "too_old"),
        (known(middle=Middle(Decimal(100), 9, 90, TODAY - timedelta(days=46))), "too_old"),
        (known(middle=Middle(Decimal(50), 90, 30, TODAY)), "contradicted"),
        (known(*paid(100, 100, 100, 100, 100), fault="stale"), "price_fault"),
        # A sale of tomorrow is a mistake, and four are too few.
        (known(*paid(100, 100, 100, 100, 100, first=0 - 1)), "too_few"),
        (known(*paid(100, 100, 100, 100, 100), fault="currency"), "price_fault"),
    ],
)
def test_it_abstains_and_says_why(evidence: Evidence, refusal: Refusal) -> None:
    assert valuation(evidence, TODAY) == Valuation(None, refusal)


def test_sales_answer_the_doubt_about_an_old_card() -> None:
    assert value_of(known(*paid(100, 100, 100, 100, 100), fault="unconfirmed")).amount == 100


def test_a_price_that_stood_still_is_confirmed_by_sales() -> None:
    assert value_of(known(*paid(100, 100, 100, 100, 100), fault="standing")).amount == 100


def test_a_few_sales_can_only_speak_against_a_price() -> None:
    """R3-05: they give no value, whatever they say."""
    against, agreeing = known(*paid(50, 52, 54)), known(*paid(98, 100, 102))
    assert denied_by(against, TODAY) == 52
    assert valuation(against, TODAY).refusal == valuation(agreeing, TODAY).refusal == "too_few"
    assert denied_by(agreeing, TODAY) is None
    assert denied_by(known(*paid(50, 52)), TODAY) is None
    assert denied_by(known(*paid(50, 52, 54, first=46)), TODAY) is None
    assert denied_by(known(*paid(50, 52, 54, first=-1)), TODAY) is None
    middle = Middle(Decimal(50), 3, 90, TODAY - timedelta(days=45))
    assert denied_by(known(middle=middle), TODAY) == 50
    for changes in ({"sales": 2}, {"days": 91}, {"seen_on": TODAY - timedelta(days=46)}):
        assert denied_by(known(middle=replace(middle, **changes)), TODAY) is None


def test_the_better_kind_of_sale_counts_alone() -> None:
    near_mint, others = paid(*5 * [100]), paid(*9 * [80], near_mint=False, place="eBay")
    assert value_of(known(*near_mint, *others)).basis == "near_mint"
    assert value_of(known(*near_mint[:4], *others)).basis == "condition_not_stated"
    middle = Middle(Decimal(101), 30, 30, TODAY)
    assert value_of(known(*near_mint[:4], middle=middle)).basis == "median"


@pytest.mark.parametrize(
    ("changes", "is_same"),
    [
        ({"middle": Middle(Decimal(45), 60, 90, TODAY)}, False),
        ({"middle": Middle(Decimal(80), 60, 90, TODAY)}, True),
        # Too few, or too old, to say anything.
        ({"middle": Middle(Decimal(45), 4, 90, TODAY)}, True),
        ({"middle": Middle(Decimal(45), 60, 91, TODAY)}, True),
        ({"others": 45}, False),
        ({"others": 80}, True),
    ],
)
def test_another_kind_of_sales_can_deny_the_best_one(
    changes: dict[str, Any], is_same: bool
) -> None:
    """R4-03: five sales at $100 were a value beside sixty at $45."""
    others = paid(*30 * [changes.pop("others", 100)], near_mint=False)
    found = valuation(known(*paid(*5 * [100]), *others, **changes), TODAY)
    assert found.refusal == (None if is_same else "contradicted")
    assert (found.value is not None) is is_same


def test_how_sure_it_is() -> None:
    many = paid(*10 * [100, 101])
    assert value_of(known(*many)).confidence == "medium"
    two_places = [*many[:10], *paid(*10 * [100], first=11, place="eBay")]
    assert value_of(known(*two_places)).confidence == "high"
    unstated = [replace(sale, is_near_mint=False) for sale in two_places]
    assert value_of(known(*unstated)).confidence == "medium"
    assert value_of(known(*paid(60, 99, 100, 101, 140))).confidence == "low"
    middle = Middle(Decimal(100), 19, 30, TODAY)
    assert value_of(known(middle=middle)).confidence == "low"
    assert value_of(known(middle=replace(middle, sales=20))).confidence == "medium"


def test_the_range_holds_the_middle_nine_times_in_ten() -> None:
    """Counted on markets whose middle is known, for few sales and for many."""
    chance = random.Random(7)  # noqa: S311
    for count in (5, 8, 20, 60):
        held = 0
        for _ in range(2000):
            amounts = sorted(
                Decimal(str(round(chance.lognormvariate(3, 0.5), 4))) for _ in range(count)
            )
            low, high = range_of(amounts)
            held += low <= Decimal("20.0855") <= high
        assert held / 2000 >= 0.89, count


def test_a_third_of_wild_prices_does_not_leave_the_honest_range() -> None:
    chance = random.Random(3)  # noqa: S311
    for _ in range(300):
        honest = [chance.randint(90, 110) for _ in range(14)]
        wild = [chance.choice([1, 100_000]) for _ in range(6)]
        found = median([*honest, *wild])
        assert 90 <= found <= 110
        amounts = sorted(map(Decimal, [*honest, *wild]))
        low, high = range_of(amounts)
        assert low <= found <= high
