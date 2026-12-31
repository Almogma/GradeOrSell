"""What the strategies choose and what is counted as a result. Expected numbers are done by hand."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradeorsell.modules.intelligence.laboratory import (
    Costs,
    Mark,
    Result,
    Seen,
    alike,
    benchmark,
    drawdown,
    has_result,
    order,
    performance,
    periods,
    result,
)
from gradeorsell.modules.intelligence.shadow import (
    BUDGETS,
    STRATEGIES,
    Candidate,
    Strategy,
    StrategyName,
    bought_for,
    choose,
)

# Buying adds 10 dollars, and a sale costs a tenth and 5 dollars.
COSTS = Costs(lambda price: price + 10, lambda price: price * Decimal("0.9") - 5)
RAW, GRADED = STRATEGIES["random"], STRATEGIES["grading_open"]
D = Decimal


def card(key: str, pay: int = 20, **known: Any) -> Candidate:
    facts = {"set_name": key, "characters": (key,), "market": key, **known}
    return Candidate(key, D(pay), D(pay + 10), **facts)


def chosen(name: StrategyName, *cards: Candidate, budget: int = 10000) -> list[str]:
    return [str(one.key) for one in choose(STRATEGIES[name], cards, D(budget), "week 1").cards]


def test_each_strategy_takes_its_own_cards_the_best_first() -> None:
    market = [
        card("heat", heat="emerging", place=70.0),
        card("hotter", heat="emerging", place=90.0),
        card("hype", heat="hype", place=99.0),
        card("cheap", margin=D("0.1")),
        card("cheaper", margin=D("0.2"), is_eligible=True),
        card("dear", margin=D(0), is_eligible=True),
        card("grade", grading_rate=D("0.3"), grading_cost=D(20)),
        card("graded", grading_rate=D("0.1"), grading_cost=D(20), is_gradable=True),
        card("strong", score=80.0),
        card("weak", score=79.9),
    ]
    assert chosen("heat", *market) == ["hotter", "heat"]
    assert chosen("undervalued", *market) == ["cheaper"]
    assert chosen("undervalued_open", *market) == ["cheaper", "cheap"]
    assert chosen("grading", *market) == ["graded"]
    assert chosen("grading_open", *market) == ["grade", "graded"]
    assert chosen("long_term", *market) == ["strong"]
    assert chosen("diversified", *market) == ["hotter", "cheaper", "strong", "heat", "cheap"]
    assert sorted(chosen("random", *market)) == sorted(one.key for one in market)
    assert chosen("benchmark", *market) == chosen("cash", *market) == []


def test_spread_out_means_one_card_of_a_character_and_little_in_each() -> None:
    dear = [card(str(n), 140, score=90.0 - n, characters=("one",)) for n in range(3)]
    # 150 of 1000 is the most that one card may take, and of one character there is one.
    assert chosen("diversified", *dear, budget=1000) == ["0"]
    assert chosen("diversified", *dear, budget=990) == []
    assert chosen("long_term", *dear, budget=990) == ["0"]


def test_a_gate_for_selling_does_not_open_the_one_for_grading() -> None:
    assert chosen("grading", card("a", grading_rate=D(1), is_eligible=True)) == []
    assert chosen("undervalued", card("a", margin=D(1), is_gradable=True)) == []


def test_grading_has_to_fit_the_budget_too() -> None:
    one = card("a", 20, grading_rate=D(1), grading_cost=D(25))
    assert chosen("grading_open", one, budget=50) == []
    assert chosen("grading_open", one, budget=100) == []  # More than 50 in one card.
    assert chosen("grading_open", one, budget=250) == ["a"]
    assert chosen("random", one, budget=50) == ["a"]


def test_chance_is_the_same_on_every_machine_and_in_any_order() -> None:
    cards = [card(str(number)) for number in range(30)]
    first = choose(RAW, cards, D(500), "a").cards
    assert first == choose(RAW, cards[::-1], D(500), "a").cards
    assert first != choose(RAW, cards, D(500), "b").cards


@given(
    st.sampled_from(sorted(STRATEGIES)),
    st.sampled_from(BUDGETS),
    st.lists(st.tuples(st.integers(1, 5000), st.floats(0, 100), st.booleans()), max_size=40),
)
def test_no_strategy_spends_more_than_it_has(
    name: StrategyName, budget: Decimal, market: list[tuple[int, float, bool]]
) -> None:
    cards = [
        card(
            str(number),
            pay,
            heat="emerging",
            place=place,
            score=place,
            margin=D(1),
            grading_rate=D(1),
            grading_cost=D(20),
            is_eligible=is_open,
            is_gradable=is_open,
        )
        for number, (pay, place, is_open) in enumerate(market)
    ]
    basket = choose(STRATEGIES[name], cards, budget, "week")
    assert basket.cost <= budget
    assert basket.cost + basket.left == budget
    if STRATEGIES[name].has_gates:
        assert all(cards[int(str(one.key))].is_eligible for one in basket.cards)


@pytest.mark.parametrize(
    ("then", "outcome", "paid"),
    [
        (None, "gone", None),
        ("99", "bought", "100"),
        ("105", "bought", "105"),
        ("105.01", "dearer", None),
    ],
)
def test_a_card_is_bought_a_day_later_if_it_is_still_there(
    then: str | None, outcome: str, paid: str | None
) -> None:
    found = bought_for(D(100), D(then) if then else None)
    assert found == (outcome, D(paid) if paid else None)


def after(
    marks: dict[str, Mark], *cards: Candidate, strategy: Strategy = RAW, budget: int = 100
) -> Result:
    by_key = {one.key: one for one in cards}
    first = {one.key: Mark(one.pay, one.pay) for one in cards if one.key != "gone"}
    return result(list(by_key), D(budget), strategy, by_key, first, marks, COSTS)


def test_a_result_counts_every_cost_and_the_money_that_was_kept() -> None:
    found = after({"a": Mark(D(40), D(40))}, card("a", 20))
    # Paid 30. A sale at 38 leaves 29.20. 70 dollars stayed money.
    assert found.net == D("-0.008")
    assert found.marked == D("0.1")
    assert (found.used, found.fees) == (D("0.3"), D("0.1"))
    assert (found.bought, found.missed, found.unpriced, found.lost) == (1, 0, 0, 1)


def test_a_card_that_was_gone_costs_nothing_and_earns_nothing() -> None:
    found = after({"gone": Mark(D(500), D(500))}, card("gone"))
    assert (found.net, found.used, found.bought, found.missed) == (D(0), D(0), 0, 1)


def test_a_card_without_a_price_is_a_loss_and_not_forgotten() -> None:
    found = after({"a": Mark(None)}, card("a", 20))
    assert (found.net, found.marked) == (D("-0.3"), D("-0.3"))
    assert (found.unpriced, found.lost) == (1, 1)
    assert after({}, card("a", 20)) == found


def test_a_graded_card_counts_what_all_grades_bring_together() -> None:
    one = card("a", 20, grading_cost=D(25))
    found = after({"a": Mark(D(20), D(20), graded=D(80))}, one, strategy=GRADED)
    assert (found.net, found.used, found.fees) == (D("0.25"), D("0.55"), D("0.35"))
    unknown = after({"a": Mark(D(20), D(20))}, one, strategy=GRADED)
    assert (unknown.net, unknown.unpriced) == (D("-0.55"), 1)


def test_what_became_dearer_never_takes_more_than_there_is() -> None:
    cards = {key: card(key, 40) for key in ("a", "b", "c")}
    first = {"a": Mark(None, D(42)), "b": Mark(None, D(40)), "c": Mark(None, D(20))}
    found = order(cards, D(100), RAW, cards, first, COSTS)
    # 52 of 100 are gone, and the others cost 50 each.
    assert [(one.outcome, one.paid) for one in found] == [
        ("bought", D(52)),
        ("no_money", D(0)),
        ("no_money", D(0)),
    ]
    assert result(list(cards), D(100), RAW, cards, first, {}, COSTS).missed == 2


def test_the_benchmark_puts_the_same_into_every_card_and_pays_the_same_costs() -> None:
    cards = {"a": card("a", 20), "b": card("b", 90), "gone": card("gone")}
    first = {"a": Mark(D(20), D(20)), "b": Mark(D(90), D(90)), "gone": Mark(D(20))}
    marks = {"a": Mark(D(40)), "b": Mark(D(200)), "gone": Mark(D(999))}
    found = benchmark(STRATEGIES["benchmark"], cards, first, marks, COSTS)
    # 29.2 / 30 and 166 / 100, so half of each.
    assert found is not None
    assert round(found.net, 4) == D("0.3167")
    assert round(found.marked, 4) == D("0.6667")
    assert (found.used, found.bought, found.missed, found.lost) == (D(1), 2, 1, 1)
    assert benchmark(STRATEGIES["benchmark"], cards, {}, marks, COSTS) is None


FLAT = Result(D(0), D(0), D("0.5"), D("0.1"), bought=2, missed=1, unpriced=0, lost=1)


def test_performance_over_several_rounds() -> None:
    seen = [
        Seen(date(2027, 1, 4), replace(FLAT, net=D("0.1"), marked=D("0.3")), D("0.2")),
        Seen(date(2027, 1, 11), replace(FLAT, net=D("-0.3"), lost=2), D("-0.1")),
        Seen(date(2027, 2, 8), FLAT, None),
    ]
    found = performance(seen, 30)
    assert found is not None
    assert (found.portfolios, found.periods, found.is_enough) == (3, 2, False)
    assert round(found.net, 4) == D("-0.0667")
    assert round(found.marked, 4) == D("0.1")
    # Half of the money was spent, so half of what the whole market did counts against it.
    assert found.ahead == D("-0.125")
    assert round(found.positive, 4) == D("0.3333")
    assert (found.lowest, found.highest) == (D("-0.3"), D("0.1"))
    assert (found.used, found.fees) == (D("0.5"), D("0.2"))
    assert (found.bought, found.missed) == (6, 3)
    assert found.lost is not None
    assert round(found.lost, 4) == D("0.6667")
    assert performance([], 30) is None


def test_keeping_the_money_is_not_skill() -> None:
    idle = Seen(date(2027, 1, 4), replace(FLAT, net=D(0), used=D(0)), D("-0.4"))
    found = performance([idle], 30)
    assert found is not None
    assert found.ahead == 0


def test_periods_that_overlap_count_once() -> None:
    weeks = [date(2027, 1, day) for day in (4, 11, 18, 25)]
    assert [periods(weeks, days) for days in (7, 14, 30)] == [4, 2, 1]
    assert periods([], 7) == 0


def test_the_deepest_fall_is_from_the_height_before_it() -> None:
    assert drawdown([D("0.5"), D("-0.25"), D("0.2")]) == D("0.5")
    assert drawdown([D("-0.1")]) == D("0.1")
    assert drawdown([D("0.1"), D("0.2")]) == drawdown([]) == 0


def test_how_much_of_a_portfolio_stays() -> None:
    assert alike([["a", "b"], ["b", "c"], ["b", "c"]]) == (D(1) / 3 + 1) / 2
    assert alike([["a"]]) is alike([[], []]) is None


def test_graded_cards_have_no_result_before_they_are_back() -> None:
    assert [days for days in (7, 30, 90, 180, 365) if has_result(GRADED, days)] == [180, 365]
    assert has_result(RAW, 7)
