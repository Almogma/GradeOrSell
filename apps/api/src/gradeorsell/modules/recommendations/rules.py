"""Grade, hold or sell: fixed rules, as pure functions.

The rules, the limits and the scores are explained in docs/RECOMMENDATIONS.md. Change
METHOD together with any of them.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from gradeorsell.modules.grading.economics import Costs, Evaluation, Expectation, Sold
from gradeorsell.modules.pricing.analysis import is_frozen
from gradeorsell.modules.pricing.graded_values import SOURCES_DIFFER

METHOD = "8"

ZERO, ONE = Decimal(0), Decimal(1)
STRONG_RETURN = Decimal("0.5")
STRONG_CHANCE_OF_LOSS = Decimal("0.25")
STRONG_QUALITY = 70
RISING = Decimal("0.10")
UNSTABLE = Decimal("0.25")
STALE_DAYS = 14
# Shares of the opportunity score. The quality of the data caps it.
PROFIT_WEIGHT, MARKET_WEIGHT = Decimal("0.7"), Decimal("0.3")
# Shares of the data quality score.
RAW_POINTS, GRADED_POINTS, HISTORY_POINTS = 30, 50, 20

Category = Literal[
    "strong_grade",
    "grade",
    "conditional_grade",
    "inspect",
    "monitor",
    "hold",
    "sell_raw",
    "insufficient_data",
]
ReasonCode = Literal[
    "raw_value_missing",
    "costs_missing",
    "top_value_missing",
    "top_value_unsure",
    "graded_values_missing",
    "odds_missing",
    "major_defect",
    "top_grade_does_not_pay",
    "grading_gains",
    "grading_loses",
    "risk_outweighs_gain",
    "chance_of_loss",
    "selling_costs_more",
    "price_rising",
    "price_falling",
    "price_unstable",
    "price_stale",
    "price_frozen",
    "price_above_sales",
    "counted_by_sales",
]


@dataclass(frozen=True)
class Reason:
    code: ReasonCode
    amount: Decimal | None = None
    fraction: Decimal | None = None
    days: int | None = None


@dataclass(frozen=True)
class Facts:
    """Everything that an advice depends on."""

    raw_value: Decimal | None
    is_raw_value_checked: bool
    """From the market. False for a value that the user typed in."""
    price_age_days: int | None
    """Since the source last confirmed the estimate. None when no estimate is used."""
    changes: dict[int, Decimal]
    """How the estimate changed, by days. 0.1 is 10% more."""
    costs: Costs | None
    top_value: Decimal | None
    top_upcharge: Decimal
    graded_support: Decimal
    """How well the values of the possible grades are known, from 0 to 1."""
    evaluation: Evaluation | None
    condition_checked: Decimal | None = None
    """How much of the card its owner has examined, from 0 to 1. None: nothing."""
    sold: Sold | None = None
    """What ungraded copies sold for lately, when the price is clearly above it."""
    is_top_value_sure: bool = True
    """False when the sales of the top grade are few, old or far apart."""
    has_major_defect: bool = False
    """The owner saw one. What it does to the grade is for the owner to judge."""


@dataclass(frozen=True)
class Scores:
    """Each from 0 to 100, or None when nothing is known about it."""

    profitability: int | None
    market: int | None
    condition: int | None
    data_quality: int


@dataclass(frozen=True)
class Advice:
    category: Category
    reasons: tuple[Reason, ...]
    score: int | None
    """The opportunity score. None as long as there is no expected result."""
    scores: Scores
    raw_net: Decimal | None
    """What selling raw leaves after the costs of the sale."""
    grading_cost: Decimal | None
    needed_top_value: Decimal | None
    """What the top grade must sell for to bring as much as selling raw."""
    top_value: Decimal | None
    upside: Decimal | None
    """The top grade against selling raw."""
    downside: Decimal | None
    """The worst outcome against selling raw. None until all of them have a value."""
    expectation: Expectation | None


def advise(facts: Facts) -> Advice:
    category, reasons = _decide(facts)
    scores = Scores(
        profitability=_profitability(facts),
        market=_market(facts),
        condition=(
            None if facts.condition_checked is None else _points(100 * facts.condition_checked)
        ),
        data_quality=_data_quality(facts),
    )
    evaluation = facts.evaluation
    outcomes = [item.versus_raw for item in evaluation.outcomes] if evaluation else []
    known = [amount for amount in outcomes if amount is not None]
    needed = needed_top_value(facts)
    return Advice(
        category=category,
        reasons=tuple(reasons),
        score=_opportunity(scores),
        scores=scores,
        raw_net=evaluation.raw.proceeds if evaluation else None,
        grading_cost=facts.costs.grading if facts.costs else None,
        needed_top_value=needed,
        top_value=facts.top_value,
        upside=(
            (facts.top_value - needed) * (ONE - facts.costs.selling_rate)
            if facts.costs and facts.top_value is not None and needed is not None
            else None
        ),
        downside=min(known) if known and len(known) == len(outcomes) else None,
        expectation=evaluation.expectation if evaluation else None,
    )


def needed_top_value(facts: Facts) -> Decimal | None:
    """Both choices pay the same fees for one sale, so only grading has to be earned back."""
    if facts.raw_value is None or facts.costs is None or facts.costs.selling_rate >= ONE:
        return None
    spent = facts.costs.grading + facts.top_upcharge
    return facts.raw_value + spent / (ONE - facts.costs.selling_rate)


def _decide(facts: Facts) -> tuple[Category, list[Reason]]:
    if facts.raw_value is None:
        return "insufficient_data", [Reason("raw_value_missing")]
    needed = needed_top_value(facts)
    if facts.costs is None or facts.evaluation is None or needed is None:
        return "insufficient_data", [Reason("costs_missing")]
    if facts.top_value is None:
        return "insufficient_data", [Reason("top_value_missing", amount=needed)]

    if facts.top_value <= needed:
        category, reasons = _without_grading(
            facts, facts.evaluation, Reason("top_grade_does_not_pay", amount=needed)
        )
    elif facts.evaluation.missing:
        return "insufficient_data", [Reason("graded_values_missing")]
    elif facts.evaluation.expectation is None:
        defect = [Reason("major_defect")] if facts.has_major_defect else []
        return "inspect", [Reason("odds_missing"), *defect, *market_reasons(facts)]
    else:
        category, reasons = _with_expectation(facts, facts.evaluation, facts.evaluation.expectation)

    # Odds that make grading pay need a second look when the card has a major defect.
    if facts.has_major_defect and category in ("strong_grade", "grade", "conditional_grade"):
        category, reasons = "inspect", [Reason("major_defect"), *reasons]
    # What grading earns is as uncertain as the price of the top grade.
    if category in ("strong_grade", "grade"):
        category = category if facts.is_top_value_sure else "conditional_grade"
    market = market_reasons(facts)
    # An advice to act needs a price that holds still.
    if category != "hold" and any(
        item.code in ("price_unstable", "price_stale") for item in market
    ):
        category = "monitor"
    # Too high a raw value speaks against grading. An advice to grade stands in spite of it.
    if category == "sell_raw" and facts.sold and not facts.sold.counts:
        category = "monitor"
    # Nobody can take back a sale, so it does not rest on a price that may be too low.
    if category == "sell_raw" and _may_still_pay(facts, needed):
        category = "monitor"
    seen = {item.code for item in reasons}
    return category, reasons + [item for item in market if item.code not in seen]


def _may_still_pay(facts: Facts, needed: Decimal) -> bool:
    """The top grade is not sure, and close to what it must sell for."""
    return (
        facts.top_value is not None
        and not facts.is_top_value_sure
        and facts.top_value * SOURCES_DIFFER > needed
    )


def _with_expectation(
    facts: Facts, evaluation: Evaluation, expected: Expectation
) -> tuple[Category, list[Reason]]:
    gain = expected.versus_raw
    if gain <= 0:
        return _without_grading(facts, evaluation, Reason("grading_loses", amount=gain))
    reasons = [Reason("grading_gains", amount=gain)]
    if expected.chance_of_loss > 0:
        reasons.append(Reason("chance_of_loss", fraction=expected.chance_of_loss))
    # After the risk is taken off, grading is no better than selling raw.
    if expected.expected_shortfall >= gain:
        reasons.append(Reason("risk_outweighs_gain", amount=expected.expected_shortfall))
        return "conditional_grade", reasons
    is_strong = (
        (expected.return_on_grading is None or expected.return_on_grading >= STRONG_RETURN)
        and expected.chance_of_loss <= STRONG_CHANCE_OF_LOSS
        and _data_quality(facts) >= STRONG_QUALITY
    )
    return "strong_grade" if is_strong else "grade", reasons


def _without_grading(
    facts: Facts, evaluation: Evaluation, why: Reason
) -> tuple[Category, list[Reason]]:
    raw = evaluation.raw.proceeds
    if raw is not None and raw <= 0:
        return "hold", [why, Reason("selling_costs_more", amount=raw)]
    change = facts.changes.get(90)
    if change is not None and change >= RISING:
        return "hold", [why, Reason("price_rising", fraction=change, days=90)]
    return "sell_raw", [why]


def market_reasons(facts: Facts) -> list[Reason]:
    """What the price did, and how far it can be believed."""
    reasons = []
    if facts.top_value is not None and not facts.is_top_value_sure:
        reasons.append(Reason("top_value_unsure"))
    if sold := facts.sold:
        code: ReasonCode = "counted_by_sales" if sold.counts else "price_above_sales"
        reasons.append(Reason(code, amount=sold.amount, fraction=sold.over))
    return reasons + price_reasons(facts.raw_value, facts.price_age_days, facts.changes)


def price_reasons(
    price: Decimal | None, age_days: int | None, changes: Mapping[int, Decimal]
) -> list[Reason]:
    """The same for a price alone, also that of a sealed product. Changes over 30 and 90 days."""
    reasons = []
    if age_days is not None and age_days > STALE_DAYS:
        reasons.append(Reason("price_stale", days=age_days))
    month, quarter = changes.get(30), changes.get(90)
    if _stands_still(price, changes):
        reasons.append(Reason("price_frozen", days=90))
    if month is not None and abs(month) >= UNSTABLE:
        reasons.append(Reason("price_unstable", fraction=month, days=30))
    if quarter is not None and abs(quarter) >= RISING:
        code: ReasonCode = "price_rising" if quarter > 0 else "price_falling"
        reasons.append(Reason(code, fraction=quarter, days=90))
    return reasons


def _is_frozen(facts: Facts) -> bool:
    return _stands_still(facts.raw_value, facts.changes)


def _stands_still(price: Decimal | None, changes: Mapping[int, Decimal]) -> bool:
    known = [changes[days] for days in (30, 90) if days in changes]
    return 90 in changes and is_frozen(price, known)


def _points(value: Decimal) -> int:
    return int(min(Decimal(100), max(ZERO, value)).to_integral_value())


def _profitability(facts: Facts) -> int | None:
    """50 is break-even after risk. 100 is earning back twice what grading costs."""
    expected = facts.evaluation.expectation if facts.evaluation else None
    if expected is None or facts.costs is None:
        return None
    after_risk = expected.versus_raw - expected.expected_shortfall
    if not facts.costs.grading:
        return 100 if after_risk > 0 else 50 if after_risk == 0 else 0
    return _points(50 + 50 * after_risk / facts.costs.grading)


def _market(facts: Facts) -> int | None:
    """50 is a steady price. A change of 50% in 90 days moves it to 0 or 100.

    Nothing is known about the market of a price that stands still.
    """
    change = None if _is_frozen(facts) else facts.changes.get(90)
    return None if change is None else _points(50 + 100 * change)


def _data_quality(facts: Facts) -> int:
    points = GRADED_POINTS * facts.graded_support
    is_stale = facts.price_age_days is not None and facts.price_age_days > STALE_DAYS
    if facts.raw_value is not None:
        is_sure = facts.is_raw_value_checked and not is_stale and not _is_frozen(facts)
        points += RAW_POINTS if is_sure else RAW_POINTS // 2
    if 90 in facts.changes:
        points += HISTORY_POINTS
    return _points(points)


def _opportunity(scores: Scores) -> int | None:
    if scores.profitability is None:
        return None
    # An unknown market counts as a steady one.
    market = 50 if scores.market is None else scores.market
    combined = PROFIT_WEIGHT * scores.profitability + MARKET_WEIGHT * market
    return min(_points(combined), scores.data_quality)
