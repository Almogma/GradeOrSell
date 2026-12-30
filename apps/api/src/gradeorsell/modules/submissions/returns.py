"""What was expected from grading a card, and what it brought. Pure functions."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from gradeorsell.modules.grading.economics import evaluate
from gradeorsell.modules.grading.scenario import Scenario

ONE = Decimal(1)


@dataclass(frozen=True)
class Return:
    """Amounts are in the currency of the submission. None: not known."""

    cost: Decimal | None
    """The share of the actual cost, else what the assumptions say."""
    expected_gain: Decimal | None
    """Against selling raw, on average, with the user's own odds."""
    actual_gain: Decimal | None
    """The same for the grade that came back, at its value and not at a sale."""


@dataclass(frozen=True)
class Returned:
    """A grade that came back, beside how often the company gives a 10 to this printing."""

    is_ten: bool
    rate: Decimal | None
    """None: not known, or of too few copies to say anything."""


def usable(scenario: Scenario | None, company: str, currency: str) -> Scenario | None:
    """Values for another company or currency say nothing about this submission."""
    if scenario is None or (scenario.company, scenario.currency) != (company, currency):
        return None
    return scenario


def return_of(
    scenario: Scenario | None,
    outcome: str,
    grade: Decimal | None,
    *,
    cost_share: Decimal | None,
    value_now: Decimal | None,
) -> Return:
    """`value_now` is from recorded sales at the grade, and goes before the assumed value."""
    costs = scenario.costs() if scenario else None
    if scenario is None or costs is None:
        return Return(cost_share, None, None)
    outcomes = scenario.possible()
    expected = evaluate(scenario.raw_value, outcomes, costs).expectation
    actual = None
    if scenario.raw_value is not None and outcome != "pending":
        assumed = next((item for item in outcomes if item.grade == grade), None)
        value, upcharge = (assumed.value, assumed.upcharge) if assumed else (None, Decimal(0))
        if outcome == "not_graded":
            value = value if value is not None else scenario.raw_value
        elif grade is None:
            # A label without a number, such as "Authentic", has no value here.
            value, upcharge = None, Decimal(0)
        elif value_now is not None:
            value = value_now
        if value is not None:
            spent = costs.grading + upcharge if cost_share is None else cost_share
            # Both ways pay the fixed part of one sale, so only the rate matters.
            actual = (value - scenario.raw_value) * (ONE - costs.selling_rate) - spent
    return Return(
        cost=costs.grading if cost_share is None else cost_share,
        expected_gain=expected.versus_raw if expected else None,
        actual_gain=actual,
    )


def gain_if(
    scenario: Scenario | None, shares: Mapping[Decimal, Decimal], *, cost_share: Decimal | None
) -> Decimal | None:
    """The average gain against selling raw, if these shares of such cards got these grades.

    None when a grade that is asked about has no value in the assumptions.
    """
    total = Decimal(0)
    for grade, share in shares.items():
        found = return_of(scenario, "graded", grade, cost_share=cost_share, value_now=None)
        if found.actual_gain is None:
            return None
        total += found.actual_gain * share
    return total


@dataclass(frozen=True)
class Candidate:
    card_id: UUID
    cost: Decimal
    gain_after_risk: Decimal


def plan(candidates: Iterable[Candidate], budget: Decimal) -> list[Candidate]:
    """Take the best gain for each unit of cost first, as long as it fits.

    Simple to explain, and close to the best total when costs are alike.
    """
    left = budget
    chosen = []
    for item in sorted(
        (item for item in candidates if item.gain_after_risk > 0),
        key=lambda item: (
            -(item.gain_after_risk / item.cost if item.cost else Decimal("Infinity")),
            -item.gain_after_risk,
        ),
    ):
        if item.cost <= left:
            chosen.append(item)
            left -= item.cost
    return chosen


def total(amounts: Sequence[Decimal | None]) -> tuple[Decimal | None, int]:
    """The sum of what is known, and how many that is."""
    known = [amount for amount in amounts if amount is not None]
    return (sum(known, Decimal(0)) if known else None), len(known)
