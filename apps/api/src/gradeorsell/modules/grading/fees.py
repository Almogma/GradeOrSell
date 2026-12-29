"""What a grading company charges, and which of its levels a card needs.

The list is code, not data of a user: it changes with a new date and a review. Every level has a
highest value. When a card turns out to be worth more, the company moves it to the level that
fits and charges the difference, so the fee depends on the grade.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, Decimal

from gradeorsell.core.money import Currency
from gradeorsell.modules.inventory.values import GradingCompany

ONE = Decimal(1)


@dataclass(frozen=True)
class Level:
    name: str
    fee: Decimal
    limit: Decimal | None
    """The highest value of a card. None: any value."""
    days: tuple[int, int]
    """Business days as the company estimates them."""
    is_for_members: bool = False
    min_cards: int | None = None
    """In one submission."""
    most_per_month: int | None = None


@dataclass(frozen=True)
class Growth:
    """How the fee of the last level goes on."""

    above: Decimal
    step: Decimal
    fee: Decimal


@dataclass(frozen=True)
class PriceList:
    company: GradingCompany
    currency: Currency
    url: str
    read_on: date
    levels: tuple[Level, ...]
    """From the cheapest to the dearest, and so from the lowest limit to the highest."""
    growth: Growth


@dataclass(frozen=True)
class Charge:
    level: str
    amount: Decimal


def _level(name: str, fee: str, limit: int | None, days: tuple[int, int]) -> Level:
    return Level(name, Decimal(fee), None if limit is None else Decimal(limit), days)


PSA = PriceList(
    company="PSA",
    currency="USD",
    url="https://www.psacard.com/services/tradingcardgrading",
    read_on=date(2026, 12, 29),
    levels=(
        Level(
            "Bulk",
            Decimal("31.99"),
            Decimal(500),
            (90, 110),
            is_for_members=True,
            min_cards=15,
            most_per_month=50,
        ),
        _level("Value", "39.99", 500, (75, 85)),
        _level("Standard", "59.99", 1_000, (60, 70)),
        _level("Priority", "79.99", 1_500, (40, 50)),
        _level("Express", "199", 2_500, (20, 30)),
        _level("Super Express", "349", 5_000, (10, 15)),
        _level("Premier", "599", 10_000, (7, 10)),
        _level("Premium 1", "999", 25_000, (7, 10)),
        _level("Premium 2", "1999", 50_000, (7, 10)),
        _level("Premium 3", "2999", 100_000, (7, 10)),
        _level("Premium 5", "4999", 250_000, (7, 10)),
        _level("Premium 10", "9999", None, (7, 10)),
    ),
    growth=Growth(above=Decimal(350_000), step=Decimal(10_000), fee=Decimal(399)),
)


def charge_for(value: Decimal | None, *, has_bulk: bool, prices: PriceList = PSA) -> Charge:
    """The cheapest level that takes a card of this value. An unknown value counts as low."""
    level = next(
        item
        for item in prices.levels
        if (has_bulk or not item.is_for_members)
        and (item.limit is None or value is None or value <= item.limit)
    )
    fee, growth = level.fee, prices.growth
    if level.limit is None and value is not None and value > growth.above:
        steps = ((value - growth.above) / growth.step).to_integral_value(ROUND_CEILING)
        fee += steps * growth.fee
    return Charge(level.name, fee)


def charge_that_pays(
    needed: Callable[[Decimal], Decimal], *, has_bulk: bool, prices: PriceList = PSA
) -> Charge:
    """The charge at the lowest value for which grading pays.

    `needed` says what a card has to sell for with a fee. A higher value can need a dearer level,
    which raises what is needed again, so the levels are tried from below.
    """
    charge = charge_for(None, has_bulk=has_bulk, prices=prices)
    while True:
        following = charge_for(needed(charge.amount), has_bulk=has_bulk, prices=prices)
        if following.amount <= charge.amount or following.level == prices.levels[-1].name:
            return following
        charge = following
