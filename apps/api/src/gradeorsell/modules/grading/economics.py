"""Is grading worth it? The formulas of docs/GRADING_ECONOMICS.md, as pure functions.

Everything is in one currency. The function names use the words of that document.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Literal

ZERO, ONE = Decimal(0), Decimal(1)
SENSITIVITY_STEP = Decimal("0.2")

Status = Literal["ready", "odds_incomplete", "missing_value"]
BreakEven = Literal["probability", "never", "without_top_grade", "unknown"]
Factor = Literal["raw_value", "top_value", "grading_cost"]


@dataclass(frozen=True)
class Costs:
    grading: Decimal
    """Paid whatever the grade: the fee, both shipments, insurance, import."""
    selling_rate: Decimal
    selling_fixed: Decimal
    """For each sale, with shipping to the buyer."""


@dataclass(frozen=True)
class Sold:
    """What ungraded copies sold for lately, where the market price is far above it."""

    amount: Decimal
    over: Decimal
    """How far above it the price is. 0.2 is 20%."""
    counts: bool
    """The raw value is this amount. False: it may be of another print, so the price stays."""


@dataclass(frozen=True)
class Outcome:
    grade: Decimal | None
    """None: returned without a grade."""
    value: Decimal | None
    probability: Decimal
    upcharge: Decimal = ZERO


@dataclass(frozen=True)
class Net:
    """What one outcome leaves. None where its value is not known."""

    proceeds: Decimal | None
    versus_raw: Decimal | None
    total_profit: Decimal | None
    """Against what the card cost, so also None when that is not known."""


@dataclass(frozen=True)
class Expectation:
    """Only exists when every possible outcome has a value and the odds add up."""

    proceeds: Decimal
    versus_raw: Decimal
    return_on_grading: Decimal | None
    chance_of_loss: Decimal
    """The chance of ending with less than selling raw now."""
    expected_shortfall: Decimal
    risk_adjusted: Decimal
    worst: Decimal
    best: Decimal
    break_even_grading_cost: Decimal
    break_even: BreakEven
    break_even_probability: Decimal | None
    """The chance of the top grade at which both choices are equal."""
    versus_raw_without_top_grade: Decimal | None
    versus_raw_with_top_grade: Decimal


@dataclass(frozen=True)
class Evaluation:
    status: Status
    missing: tuple[Decimal | None, ...]
    """Grades that are possible but have no value."""
    is_raw_value_missing: bool
    odds_total: Decimal
    raw: Net
    outcomes: tuple[Net, ...]
    expectation: Expectation | None


@dataclass(frozen=True)
class Sensitivity:
    """How the expected gain over selling raw changes when one input is off by 20%."""

    factor: Factor
    lower: Decimal
    higher: Decimal


def evaluate(
    raw_value: Decimal | None,
    outcomes: Sequence[Outcome],
    costs: Costs,
    *,
    acquisition_cost: Decimal | None = None,
    risk_aversion: Decimal = ONE,
) -> Evaluation:
    # A card that comes back without a grade is still the raw card, unless told otherwise.
    outcomes = [
        replace(item, value=raw_value) if item.grade is None and item.value is None else item
        for item in outcomes
    ]

    def after_sale(value: Decimal) -> Decimal:
        return value * (ONE - costs.selling_rate) - costs.selling_fixed

    def net(proceeds: Decimal | None) -> Net:
        return Net(
            proceeds=proceeds,
            versus_raw=None if proceeds is None or raw is None else proceeds - raw,
            total_profit=(
                None
                if proceeds is None or acquisition_cost is None
                else proceeds - acquisition_cost
            ),
        )

    raw = None if raw_value is None else after_sale(raw_value)
    proceeds = [
        None if item.value is None else after_sale(item.value) - costs.grading - item.upcharge
        for item in outcomes
    ]
    odds_total = sum((item.probability for item in outcomes), ZERO)
    missing = tuple(item.grade for item in outcomes if item.probability > 0 and item.value is None)
    status: Status = "ready"
    if raw is None or missing:
        status = "missing_value"
    elif odds_total != ONE:
        status = "odds_incomplete"
    known = [
        (item, amount)
        for item, amount in zip(outcomes, proceeds, strict=True)
        if amount is not None
    ]
    return Evaluation(
        status=status,
        missing=missing,
        is_raw_value_missing=raw is None,
        odds_total=odds_total,
        raw=net(raw),
        outcomes=tuple(net(amount) for amount in proceeds),
        expectation=(
            _expect(raw, known, costs, risk_aversion)
            if status == "ready" and raw is not None
            else None
        ),
    )


def _expect(
    raw: Decimal,
    known: Sequence[tuple[Outcome, Decimal]],
    costs: Costs,
    risk_aversion: Decimal,
) -> Expectation:
    possible = [(item, amount) for item, amount in known if item.probability > 0]
    expected = sum((item.probability * amount for item, amount in possible), ZERO)
    shortfall = sum((item.probability * max(ZERO, raw - amount) for item, amount in possible), ZERO)
    spent = costs.grading + sum((item.probability * item.upcharge for item, _ in possible), ZERO)
    gain = expected - raw

    # A grade that got no chance is still the one to break even with.
    top, top_amount = max(known, key=lambda pair: pair[0].grade or ZERO)
    rest = ONE - top.probability
    # What the card brings when it misses the top grade, at the same odds of the others.
    without_top = (expected - top.probability * top_amount) / rest if rest else None
    break_even, probability = _break_even(raw, top_amount, without_top)
    return Expectation(
        proceeds=expected,
        versus_raw=gain,
        return_on_grading=gain / spent if spent else None,
        chance_of_loss=sum((item.probability for item, amount in possible if amount < raw), ZERO),
        expected_shortfall=shortfall,
        risk_adjusted=expected - risk_aversion * shortfall,
        worst=min(amount for _, amount in possible),
        best=max(amount for _, amount in possible),
        break_even_grading_cost=costs.grading + gain,
        break_even=break_even,
        break_even_probability=probability,
        versus_raw_without_top_grade=None if without_top is None else without_top - raw,
        versus_raw_with_top_grade=top_amount - raw,
    )


def _break_even(
    raw: Decimal, top: Decimal, without_top: Decimal | None
) -> tuple[BreakEven, Decimal | None]:
    if without_top is None:
        return "unknown", None
    if without_top >= raw:
        return "without_top_grade", None
    if top <= raw:
        return "never", None
    return "probability", (raw - without_top) / (top - without_top)


def sensitivity(raw_value: Decimal, outcomes: Sequence[Outcome], costs: Costs) -> list[Sensitivity]:
    """Move one input at a time. Empty when there is nothing to expect."""

    def top_times(rate: Decimal) -> list[Outcome]:
        best = max(item.grade or ZERO for item in outcomes)
        return [
            replace(item, value=item.value * rate)
            if item.grade is not None and item.grade == best and item.value is not None
            else item
            for item in outcomes
        ]

    def gains(factor: Factor) -> list[Decimal]:
        found = []
        for rate in (ONE - SENSITIVITY_STEP, ONE + SENSITIVITY_STEP):
            match factor:
                case "raw_value":
                    result = evaluate(raw_value * rate, outcomes, costs)
                case "top_value":
                    result = evaluate(raw_value, top_times(rate), costs)
                case "grading_cost":
                    changed = replace(costs, grading=costs.grading * rate)
                    result = evaluate(raw_value, outcomes, changed)
            if result.expectation:
                found.append(result.expectation.versus_raw)
        return found

    factors: tuple[Factor, ...] = ("top_value", "raw_value", "grading_cost")
    return [Sensitivity(factor, *values) for factor in factors if len(values := gains(factor)) == 2]
