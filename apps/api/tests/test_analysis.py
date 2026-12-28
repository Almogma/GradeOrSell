"""What past prices and recorded sales say. All numbers are invented."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from gradeorsell.modules.pricing.analysis import (
    Confidence,
    Observed,
    Volatility,
    estimate_confidence,
    price_at,
    ranges,
    sales_confidence,
    unusual,
    volatility,
)

NOW = datetime(2026, 6, 1, tzinfo=UTC)
TODAY = date(2026, 6, 1)


def past(*prices: tuple[int, str | None]) -> list[Observed]:
    return [
        (NOW - timedelta(days=days), None if amount is None else Decimal(amount))
        for days, amount in prices
    ]


def weekly(*amounts: str) -> list[Observed]:
    return past(*((7 * weeks, amount) for weeks, amount in enumerate(reversed(amounts))))[::-1]


def test_a_range_starts_with_the_price_that_was_valid_then() -> None:
    [quarter] = ranges(past((200, "50"), (100, "10"), (40, None), (20, "12")), NOW)
    assert (quarter.days, quarter.low, quarter.high) == (90, Decimal(10), Decimal(12))
    assert quarter.low_at == NOW - timedelta(days=90)
    assert quarter.high_at == NOW - timedelta(days=20)


def test_a_period_that_is_not_known_from_its_start_has_no_range() -> None:
    assert ranges(past((30, "10")), NOW) == []
    assert ranges(past((400, None)), NOW) == []


def test_the_price_of_a_moment() -> None:
    history = past((10, "1"), (5, None))
    assert price_at(history, NOW - timedelta(days=7)) == 1
    assert price_at(history, NOW) is None
    assert price_at(history, NOW - timedelta(days=11)) is None


def test_volatility_needs_eight_weeks() -> None:
    assert volatility(weekly(*["10"] * 8), NOW) is None
    flat = volatility(weekly(*["10"] * 9), NOW)
    assert flat is not None
    assert flat == Volatility(Decimal(0), "steady")


def test_volatility_measures_the_weekly_changes() -> None:
    # Up a quarter and back down a fifth, every other week.
    found = volatility(weekly(*["8", "10"] * 7), NOW)
    assert found is not None
    assert round(found.weekly, 3) == Decimal("0.224")
    assert found.stability == "unstable"


def test_a_steady_rise_is_not_volatile() -> None:
    found = volatility(weekly(*(str(Decimal("1.05") ** week) for week in range(14))), NOW)
    assert found is not None
    assert found.stability == "steady"


def test_confidence_in_an_estimate() -> None:
    known = past((100, "10"), (50, "10.5"))

    def judge(history: list[Observed], age: int = 0, near_mint: bool = True) -> Confidence:
        seen = NOW - timedelta(days=age)
        return estimate_confidence(history, seen_at=seen, is_near_mint=near_mint, now=NOW)

    assert judge(known) == Confidence("high", ())
    assert judge(known, near_mint=False) == Confidence("medium", ("any_condition",))
    assert judge([], near_mint=False) == Confidence("low", ("any_condition", "short_history"))
    # One doubt is enough here.
    assert judge(known, age=15) == Confidence("low", ("stale",))
    assert judge(weekly(*["8", "10"] * 7)).doubts == ("unstable",)


def test_a_price_that_stands_still_is_doubted() -> None:
    def doubts(*changes: tuple[int, str | None]) -> tuple[str, ...]:
        found = estimate_confidence(past(*changes), seen_at=NOW, is_near_mint=True, now=NOW)
        return found.doubts

    assert doubts((100, "4000")) == ("frozen",)
    assert doubts((100, "4000"), (30, "4001"), (5, "4000")) == ("frozen",)
    assert doubts((100, "4000"), (30, "4100"), (5, "4000")) == ()
    # Cheap cards stand still because of rounding. An unknown past says nothing either.
    assert doubts((100, "4.99")) == ()
    assert doubts((50, "4000")) == ("short_history",)
    assert doubts((100, "4000"), (5, None)) == ()


def test_confidence_in_the_median_of_sales() -> None:
    same = [Decimal(100)] * 5
    assert sales_confidence(same, TODAY, TODAY) == Confidence("high", ())
    old = TODAY - timedelta(days=91)
    assert sales_confidence(same[:3], old, TODAY) == Confidence("low", ("few_sales", "old_sales"))
    wide = [Decimal(amount) for amount in (10, 50, 100, 150, 200)]
    assert sales_confidence(wide, TODAY, TODAY) == Confidence("medium", ("wide_range",))


def test_unusual_sales() -> None:
    def found(*amounts: int) -> set[int]:
        return unusual(enumerate(map(Decimal, amounts)))

    assert found(100, 100, 100, 100, 300) == {4}
    # Equal prices do not make a small difference unusual.
    assert found(100, 100, 100, 100, 119) == set()
    assert found(60, 80, 100, 120, 140) == set()
    # Too few to tell which one is odd.
    assert found(100, 100, 100, 900) == set()
