"""Rules and the opportunities list. All prices are invented."""

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.modules.grading.economics import Costs, Outcome, Sold, evaluate
from gradeorsell.modules.recommendations.rules import Advice, Facts, advise
from test_cards import URL, add, make_collection
from test_grading import SCENARIO
from test_inspection import findings, upload
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_sales import sale

COSTS = Costs(grading=Decimal(40), selling_rate=Decimal("0.13"), selling_fixed=Decimal(5))
USUAL = {key: value for key, value in SCENARIO.items() if key not in ("raw_value", "outcomes")}


def facts(
    raw: str | None = "100",
    values: tuple[str | None, ...] = ("300", "110", "80"),
    odds: tuple[str, ...] = ("0.4", "0.45", "0.15"),
    **change: Any,
) -> Facts:
    outcomes = [
        Outcome(Decimal(10 - n), None if value is None else Decimal(value), Decimal(chance))
        for n, (value, chance) in enumerate(zip(values, odds, strict=True))
    ]
    raw_value = None if raw is None else Decimal(raw)
    known = Facts(
        raw_value=raw_value,
        is_raw_value_checked=True,
        price_age_days=1,
        changes={30: Decimal("0.02"), 90: Decimal(0)},
        costs=COSTS,
        top_value=outcomes[0].value,
        top_upcharge=Decimal(0),
        graded_support=Decimal(1),
        evaluation=evaluate(raw_value, outcomes, COSTS),
    )
    return replace(known, **change)


def codes(advice: Advice) -> list[str]:
    return [reason.code for reason in advice.reasons]


def test_the_worked_example_is_worth_grading() -> None:
    advice = advise(facts())
    assert advice.category == "grade"
    assert codes(advice) == ["grading_gains", "chance_of_loss"]
    assert advice.needed_top_value is not None
    assert round(advice.needed_top_value, 2) == Decimal("145.98")
    assert (advice.upside, advice.downside) == (Decimal("134.00"), Decimal("-57.40"))
    # After risk 30.905 - 22.695 is earned on 40, and the market is steady.
    assert advice.scores.profitability == 60
    assert (advice.scores.market, advice.scores.condition) == (50, None)
    assert advice.score == 57


def test_a_raw_value_above_the_sales_stops_only_the_advice_to_sell() -> None:
    unknown_print = Sold(Decimal(80), Decimal("0.25"), counts=False)
    sell = advise(facts(values=("110", "90", "80"), sold=unknown_print))
    assert (sell.category, codes(sell)[-1]) == ("monitor", "price_above_sales")
    assert sell.reasons[-1].fraction == Decimal("0.25")
    # At a lower raw value grading would pay even more.
    assert advise(facts(sold=unknown_print)).category == "grade"

    # When the value is already of the sales, it only says so.
    counted = replace(unknown_print, counts=True)
    sell = advise(facts(values=("110", "90", "80"), sold=counted))
    assert (sell.category, codes(sell)[-1]) == ("sell_raw", "counted_by_sales")


def test_needed_top_value_is_where_both_choices_are_equal() -> None:
    needed = advise(facts()).needed_top_value
    result = evaluate(Decimal(100), [Outcome(Decimal(10), needed, Decimal(1))], COSTS)
    assert result.expectation is not None
    assert abs(result.expectation.versus_raw) < Decimal("1e-20")


@pytest.mark.parametrize(
    ("given", "category", "code"),
    [
        (facts(raw=None), "insufficient_data", "raw_value_missing"),
        (facts(costs=None, evaluation=None), "insufficient_data", "costs_missing"),
        (facts(values=(None, "110", "80")), "insufficient_data", "top_value_missing"),
        (facts(values=("300", None, "80")), "insufficient_data", "graded_values_missing"),
        (facts(odds=("0", "0", "0")), "inspect", "odds_missing"),
        (facts(odds=("0.9", "0.1", "0")), "strong_grade", "grading_gains"),
        (facts(odds=("0.9", "0.1", "0"), graded_support=Decimal("0.3")), "grade", "grading_gains"),
        (facts(odds=("0.3", "0.6", "0.1")), "conditional_grade", "risk_outweighs_gain"),
        (facts(odds=("0.1", "0.8", "0.1")), "sell_raw", "grading_loses"),
        (facts(values=("140", None, None)), "sell_raw", "top_grade_does_not_pay"),
        (facts(values=("140", None, None), changes={90: Decimal("0.2")}), "hold", "price_rising"),
        (facts(raw="4", values=("9", None, None)), "hold", "selling_costs_more"),
        (facts(changes={30: Decimal("-0.3")}), "monitor", "price_unstable"),
        (facts(price_age_days=40), "monitor", "price_stale"),
        (facts(has_major_defect=True), "inspect", "major_defect"),
        (facts(odds=("0", "0", "0"), has_major_defect=True), "inspect", "major_defect"),
        (facts(raw="150", has_major_defect=True), "sell_raw", "grading_loses"),
    ],
)
def test_rules(given: Facts, category: str, code: str) -> None:
    advice = advise(given)
    assert advice.category == category
    assert code in codes(advice)
    assert len(set(codes(advice))) == len(codes(advice))


def test_a_price_that_stands_still_is_not_a_steady_market() -> None:
    still = {30: Decimal(0), 90: Decimal("0.004")}
    advice = advise(facts(changes=still))
    assert (advice.category, codes(advice)[-1]) == ("grade", "price_frozen")
    assert advice.scores.market is None
    assert advice.scores.data_quality == advise(facts()).scores.data_quality - 15
    assert "price_frozen" not in codes(advise(facts(raw="4", changes=still)))
    assert "price_frozen" not in codes(advise(facts(changes={30: Decimal(0)})))


def test_weak_data_caps_the_score() -> None:
    great = facts(values=("5000", "2000", "1000"))
    assert advise(great).score == 85
    weak = advise(replace(great, graded_support=Decimal("0.5"), changes={}))
    assert (weak.scores.profitability, weak.score) == (100, 55)
    assert weak.scores.market is None


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def listing(browser: TestClient, **query: str) -> Any:
    response = browser.get("/api/v1/opportunities", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_the_list_ranks_and_filters(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    owner_engine: Engine,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    binder = make_collection(ada)
    [first, second] = add(ada, binder, quantity=2).json()
    add(ada, binder, {"name": "Unknown", "number": "OP99-001"})
    add(ada, binder, {"number": "OP01-099"}, grading_company="PSA", grade="10")

    body = listing(ada)
    assert (body["total"], body["counts"]) == (2, {"insufficient_data": 2})
    assert "costs_missing" not in {
        reason["code"] for item in body["items"] for reason in item["result"]["advice"]["reasons"]
    }

    assert ada.put("/api/v1/grading-costs", json=USUAL).json()["grading_fee"] == "25"
    [top, _] = listing(ada)["items"]
    assert (top["copies"], top["result"]["raw_value"]) == (2, "100")
    assert top["result"]["advice"]["needed_top_value"] == "145.98"
    # A new scenario starts with the same costs.
    fresh = ada.get(f"{URL}/{first}/grading").json()["scenario"]
    assert (fresh["grading_fee"], fresh["selling_rate"]) == ("25", "0.13")

    for amount in ("290", "300", "310"):
        ada.post(f"{URL}/{first}/sales", json=sale(amount))
    assert listing(ada)["items"][0]["result"]["advice"]["category"] == "inspect"

    ada.put(f"{URL}/{first}/grading", json=SCENARIO)
    body = listing(ada)
    assert [item["copies"] for item in body["items"]] == [1, 1, 1]
    best = body["items"][0]
    assert (best["card"]["id"], best["result"]["is_own_scenario"]) == (first, True)
    assert best["result"]["advice"]["category"] == "grade"
    assert best["result"]["advice"]["expectation"]["versus_raw"] == "30.9"
    assert ada.get(f"{URL}/{first}/advice").json() == best["result"]
    assert ada.get(f"{URL}/{second}/advice").json()["advice"]["category"] == "inspect"

    assert listing(ada, category="grade")["total"] == 1
    assert listing(ada, category="grade")["counts"]["inspect"] == 1
    assert (listing(ada, min_gain="30")["total"], listing(ada, min_gain="31")["total"]) == (1, 0)
    assert (listing(ada, max_loss="50")["total"], listing(ada, max_loss="60")["total"]) == (0, 1)
    # Grading costs 40 and brings 30.9 more, so 77% of it. The worst outcome is 52.4 less.
    for limits, expected in (
        ({"min_return": "0.7"}, 1),
        ({"min_return": "0.8"}, 0),
        ({"max_cost": "40"}, 3),
        ({"max_cost": "39"}, 0),
        ({"min_value": "100", "max_value": "100"}, 2),
        ({"max_value": "99"}, 0),
    ):
        assert listing(ada, **limits)["total"] == expected, limits
    assert listing(ada, sort="safest")["items"][0]["card"]["id"] == first
    assert listing(ada, limit="1", offset="1")["items"][0]["result"] == body["items"][1]["result"]
    assert listing(ada, sort="needed", q="unknown")["total"] == 1


def test_a_scan_counts_for_its_own_copy_only(ada: TestClient) -> None:
    ada.put("/api/v1/grading-costs", json=USUAL)
    cards = add(ada, make_collection(ada), quantity=3).json()
    ada.put(f"{URL}/{cards[0]}/grading", json=SCENARIO)
    image = upload(ada, cards[0]).json()["id"]
    seen = findings(image, corners="major", edges="clean", surface=None)
    assert ada.post(f"{URL}/{cards[0]}/assessments", json=seen).status_code == 201
    advice = ada.get(f"{URL}/{cards[0]}/advice").json()["advice"]
    assert advice["category"] == "inspect"
    assert advice["reasons"][0]["code"] == "major_defect"
    # Corners, edges and the centering of the front, out of five.
    assert advice["scores"]["condition"] == 60

    image = upload(ada, cards[1]).json()["id"]
    ada.post(f"{URL}/{cards[1]}/assessments", json=findings(image))
    assert ada.get(f"{URL}/{cards[2]}/advice").json()["advice"]["scores"]["condition"] is None
    assert [item["copies"] for item in listing(ada)["items"]] == [1, 1, 1]


def test_equal_scores_are_ordered_by_profit(ada: TestClient) -> None:
    binder = make_collection(ada)
    better = [dict(item) for item in SCENARIO["outcomes"]]
    better[0]["value"] = "900"
    for number, outcomes in (("1", SCENARIO["outcomes"]), ("2", better), ("3", None)):
        [card] = add(ada, binder, {"number": number}).json()
        if outcomes:
            ada.put(f"{URL}/{card}/grading", json=SCENARIO | {"outcomes": outcomes})
    items = listing(ada)["items"]
    assert [item["card"]["card"]["number"] for item in items] == ["2", "1", "3"]
    assert [item["result"]["advice"]["score"] for item in items] == [40, 40, None]


def test_a_jump_in_the_estimate_shows(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    owner_engine: Engine,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    [card] = add(ada, make_collection(ada)).json()
    with owner_engine.begin() as connection:
        connection.execute(
            text("UPDATE price_snapshots SET observed_at = observed_at - :past"),
            {"past": timedelta(days=100)},
        )
    publish(replace(PLAIN, quote=usd("150")))
    ada.put(f"{URL}/{card}/grading", json=SCENARIO | {"raw_value": None})
    advice = ada.get(f"{URL}/{card}/advice").json()["advice"]
    assert advice["category"] == "hold"
    assert {"code": "price_unstable", "amount": None, "fraction": "0.5", "days": 30} in advice[
        "reasons"
    ]
    assert advice["scores"]["market"] == 100


def test_advice_is_private_and_for_ungraded_cards(register: Register) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    [hers] = add(ada, make_collection(ada)).json()
    ada.put("/api/v1/grading-costs", json=USUAL)
    assert bob.get(f"{URL}/{hers}/advice").status_code == 404
    assert bob.get("/api/v1/grading-costs").json()["grading_fee"] is None
    assert listing(bob)["total"] == 0
    [slab] = add(
        ada, make_collection(ada, "Slabs"), grading_company="PSA", grade="9", condition=None
    ).json()
    assert ada.get(f"{URL}/{slab}/advice").json()["error"]["code"] == "not_gradable"


def test_an_unsure_price_of_the_top_grade_makes_the_advice_conditional() -> None:
    advice = advise(facts(is_top_value_sure=False))
    assert advice.category == "conditional_grade"
    assert "top_value_unsure" in codes(advice)


def test_nobody_is_told_to_sell_on_an_unsure_price_that_is_close() -> None:
    needed = advise(facts()).needed_top_value
    assert needed is not None

    def category(share: str, *, is_sure: bool) -> str:
        top = str(needed * Decimal(share))
        return advise(facts(values=(top, None, None), is_top_value_sure=is_sure)).category

    assert category("0.97", is_sure=False) == "monitor"
    assert category("0.97", is_sure=True) == "sell_raw"
    # Even 15% more would not pay.
    assert category("0.8", is_sure=False) == "sell_raw"
