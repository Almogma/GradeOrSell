"""The formulas of docs/GRADING_ECONOMICS.md. All numbers are invented."""

import random
from dataclasses import replace
from decimal import Decimal

import pytest

from gradeorsell.modules.grading.economics import Costs, Outcome, evaluate, sensitivity

D = Decimal
COSTS = Costs(grading=D(40), selling_rate=D("0.13"), selling_fixed=D(5))
OUTCOMES = [
    Outcome(D(10), D(300), D("0.40")),
    Outcome(D(9), D(110), D("0.45")),
    Outcome(D(8), D(80), D("0.15")),
]


def test_the_worked_example() -> None:
    result = evaluate(D(100), OUTCOMES, COSTS, acquisition_cost=D(60))
    assert result.status == "ready"
    assert result.raw.proceeds == D("82")
    assert result.raw.total_profit == D("22")
    assert [item.proceeds for item in result.outcomes] == [D("216"), D("50.7"), D("24.6")]
    assert result.outcomes[1].versus_raw == D("-31.3")
    assert result.outcomes[1].total_profit == D("-9.3")

    expected = result.expectation
    assert expected is not None
    assert expected.proceeds == D("112.905")
    assert expected.versus_raw == D("30.905")
    assert expected.return_on_grading == D("30.905") / 40
    assert expected.chance_of_loss == D("0.60")
    assert expected.expected_shortfall == D("22.695")
    assert expected.risk_adjusted == D("90.21")
    assert (expected.worst, expected.best) == (D("24.6"), D("216"))
    assert expected.break_even_grading_cost == D("70.905")
    assert expected.break_even == "probability"
    assert expected.break_even_probability is not None
    assert round(expected.break_even_probability, 3) == D("0.220")


def test_what_was_paid_does_not_change_the_decision() -> None:
    cheap = evaluate(D(100), OUTCOMES, COSTS, acquisition_cost=D(1))
    dear = evaluate(D(100), OUTCOMES, COSTS, acquisition_cost=D(1000))
    unknown = evaluate(D(100), OUTCOMES, COSTS)
    assert cheap.expectation == dear.expectation == unknown.expectation
    assert unknown.raw.total_profit is None


def test_a_missing_value_stops_the_expectation_and_is_named() -> None:
    outcomes = [OUTCOMES[0], replace(OUTCOMES[1], value=None), OUTCOMES[2]]
    result = evaluate(D(100), outcomes, COSTS)
    assert (result.status, result.missing, result.expectation) == ("missing_value", (D(9),), None)
    assert result.outcomes[0].proceeds == D("216")

    impossible = [
        replace(OUTCOMES[0], probability=D("0.85")),
        replace(OUTCOMES[1], value=None, probability=D(0)),
        OUTCOMES[2],
    ]
    assert evaluate(D(100), impossible, COSTS).status == "ready"

    no_raw = evaluate(None, OUTCOMES, COSTS)
    assert (no_raw.status, no_raw.is_raw_value_missing) == ("missing_value", True)


@pytest.mark.parametrize("change", ["-0.01", "0.01"])
def test_odds_must_add_up_exactly(change: str) -> None:
    outcomes = [replace(OUTCOMES[0], probability=D("0.40") + D(change)), *OUTCOMES[1:]]
    result = evaluate(D(100), outcomes, COSTS)
    assert (result.status, result.expectation) == ("odds_incomplete", None)
    assert result.odds_total == 1 + D(change)


def test_a_card_without_a_grade_is_worth_what_it_was() -> None:
    outcomes = [replace(OUTCOMES[0], probability=D("0.5")), Outcome(None, None, D("0.5"))]
    result = evaluate(D(100), outcomes, COSTS)
    assert result.outcomes[1].proceeds == D("42")
    altered = [outcomes[0], Outcome(None, D(10), D("0.5"))]
    assert evaluate(D(100), altered, COSTS).outcomes[1].proceeds == D("-36.3")


def test_an_upcharge_is_paid_only_with_its_grade() -> None:
    outcomes = [replace(OUTCOMES[0], upcharge=D(50)), *OUTCOMES[1:]]
    result = evaluate(D(100), outcomes, COSTS).expectation
    assert result is not None
    assert result.versus_raw == D("10.905")
    assert result.return_on_grading == D("10.905") / 60


@pytest.mark.parametrize(
    ("top", "other", "chance", "expected"),
    [
        (120, 80, "0.4", "never"),
        (300, 200, "0.4", "without_top_grade"),
        (300, 80, "1", "unknown"),
        (300, 80, "0", "probability"),
    ],
)
def test_break_even_is_said_in_words_when_it_is_not_a_chance(
    top: int, other: int, chance: str, expected: str
) -> None:
    outcomes = [Outcome(D(10), D(top), D(chance)), Outcome(D(9), D(other), 1 - D(chance))]
    result = evaluate(D(100), outcomes, COSTS).expectation
    assert result is not None
    assert result.break_even == expected
    assert (result.break_even_probability is None) == (expected != "probability")


def test_free_grading_has_no_rate_of_return() -> None:
    result = evaluate(D(100), OUTCOMES, replace(COSTS, grading=D(0))).expectation
    assert result is not None
    assert result.return_on_grading is None


def test_properties_hold_for_any_numbers() -> None:
    chance = random.Random(7)  # noqa: S311
    for _ in range(300):
        cut = sorted(chance.randint(0, 100) for _ in range(2))
        odds = [cut[0], cut[1] - cut[0], 100 - cut[1]]
        outcomes = [
            Outcome(D(10 - index), D(chance.randint(0, 500)), D(odd) / 100)
            for index, odd in enumerate(odds)
        ]
        raw, costs = D(chance.randint(1, 300)), replace(COSTS, grading=D(chance.randint(0, 90)))
        result = evaluate(raw, outcomes, costs).expectation
        assert result is not None
        assert result.worst <= result.proceeds <= result.best
        assert result.risk_adjusted <= result.proceeds

        # Paying exactly the break-even cost makes both choices equal.
        at_cost = replace(costs, grading=result.break_even_grading_cost)
        equal = evaluate(raw, outcomes, at_cost).expectation
        assert equal is not None
        assert abs(equal.versus_raw) < D("1e-20")

        if (p := result.break_even_probability) is not None:
            assert 0 < p < 1
            rest = 1 - outcomes[0].probability
            moved = [replace(outcomes[0], probability=p)] + [
                replace(item, probability=item.probability * (1 - p) / rest)
                for item in outcomes[1:]
            ]
            total = sum(
                (item.probability * net.proceeds)
                for item, net in zip(moved, evaluate(raw, moved, costs).outcomes, strict=True)
                if net.proceeds is not None
            )
            raw_net = evaluate(raw, moved, costs).raw.proceeds
            assert raw_net is not None
            assert abs(total - raw_net) < D("1e-15")

        dearer = evaluate(raw, outcomes, replace(costs, grading=costs.grading + 1)).expectation
        assert dearer is not None
        assert dearer.versus_raw == result.versus_raw - 1


def test_sensitivity_moves_one_input_at_a_time() -> None:
    found = {item.factor: item for item in sensitivity(D(100), OUTCOMES, COSTS)}
    assert found["grading_cost"].lower == D("38.905")
    assert found["grading_cost"].higher == D("22.905")
    assert found["raw_value"].lower == D("30.905") + D("17.4")
    assert found["top_value"].higher == D("30.905") + D("0.4") * 60 * D("0.87")
    assert sensitivity(D(100), OUTCOMES[:2], COSTS) == []
