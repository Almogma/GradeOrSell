"""Grading submissions. All prices are invented."""

from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.modules.grading.scenario import Scenario
from gradeorsell.modules.submissions.returns import Candidate, plan, return_of
from test_cards import URL, add, make_collection
from test_grading import LISTED, SCENARIO, outcomes
from test_recommendations import USUAL
from test_sales import sale

SUBMISSIONS = "/api/v1/submissions"
BATCH = {"name": "January", "company": "PSA", "currency": "USD"}


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def ok(response: Any) -> Any:
    assert response.status_code in (200, 201), response.text
    return response.json()


def error(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


def start(browser: TestClient, cards: list[str], **change: Any) -> str:
    submission = ok(browser.post(SUBMISSIONS, json=BATCH | change))["submission"]["id"]
    if cards:
        ok(browser.post(f"{SUBMISSIONS}/{submission}/cards", json={"ids": cards}))
    return f"{SUBMISSIONS}/{submission}"


def results(browser: TestClient, url: str, *grades: str | None, **extra: Any) -> Any:
    items = browser.get(url).json()["items"]
    return browser.put(
        f"{url}/results",
        json={
            "results": [
                {"item_id": item["id"], "outcome": "graded", "grade": grade} | extra
                if grade
                else {"item_id": item["id"], "outcome": "not_graded"}
                for item, grade in zip(items, grades, strict=False)
            ]
        },
    )


def test_what_a_grade_brought() -> None:
    scenario = Scenario.model_validate(SCENARIO)

    def gain(
        outcome: str, grade: int | None, value: int | None = None, share: int | None = None
    ) -> Any:
        return return_of(
            scenario,
            outcome,
            None if grade is None else Decimal(grade),
            cost_share=None if share is None else Decimal(share),
            value_now=None if value is None else Decimal(value),
        ).actual_gain

    # The same as in the worked example: 216 - 82 and 24.6 - 82.
    assert gain("graded", 10) == Decimal("134.00")
    assert gain("graded", 8) == Decimal("-57.40")
    assert gain("graded", 10, value=200) == Decimal("47.00")
    assert gain("graded", 10, share=50) == Decimal("124.00")
    assert gain("not_graded", None) == Decimal("-40")
    assert (gain("graded", 7), gain("graded", None), gain("pending", None)) == (None, None, None)


def test_a_plan_stays_within_the_budget() -> None:
    def card(cost: str, gain: str) -> Candidate:
        return Candidate(uuid4(), Decimal(cost), Decimal(gain))

    best, dear, small, bad = card("40", "80"), card("90", "100"), card("20", "10"), card("1", "0")
    assert plan([bad, small, dear, best], Decimal(100)) == [best, small]
    assert plan([bad, small, dear, best], Decimal(150)) == [best, dear, small]
    assert plan([best], Decimal(39)) == []


def test_from_planning_to_graded_cards(ada: TestClient) -> None:
    binder = make_collection(ada)
    cards = add(ada, binder, quantity=2, condition="near_mint").json()
    for card in cards:
        ada.put(f"{URL}/{card}/grading", json=SCENARIO)
    url = start(ada, cards[:1])
    ok(ada.post(f"{url}/cards", json={"ids": cards[1:]}))
    planned = ada.get(url).json()
    assert planned["submission"]["totals"]["expected_gain"] == "61.81"
    assert planned["submission"]["totals"]["cost"] == "80"

    # While planning, the expectation follows the scenario. After that it stands still.
    ada.put(f"{URL}/{cards[1]}/grading", json=SCENARIO | {"grading_fee": "35"})
    assert ada.get(url).json()["submission"]["totals"]["expected_gain"] == "51.81"
    sent = BATCH | {"status": "shipped", "tracking_out": "XX1", "submitted_on": "2026-01-05"}
    assert ok(ada.put(url, json=sent))["submission"]["tracking_out"] == "XX1"
    ada.put(f"{URL}/{cards[1]}/grading", json=SCENARIO)
    assert ada.get(url).json()["submission"]["totals"]["expected_gain"] == "51.81"

    first, second = ok(results(ada, url, "10", "8", certification_number=""))["items"]
    assert (first["grade"], first["actual_gain"], second["actual_gain"]) == ("10", "134", "-67.4")
    graded = ada.get(f"{URL}/{cards[0]}").json()["copy_info"]
    assert (graded["grading_company"], graded["grade"], graded["condition"]) == ("PSA", "10", None)

    paid = ok(ada.put(url, json=sent | {"status": "returned", "actual_cost": "120"}))
    assert paid["items"][0]["actual_gain"] == "114"
    assert paid["submission"]["totals"]["tens"] == 1
    [listed] = ada.get(SUBMISSIONS).json()
    assert listed == paid["submission"]
    own = ada.get(f"{SUBMISSIONS}/own-results").json()
    assert {(item["by"], item["graded"], item["tens"]) for item in own} == {
        ("game", 2, 1),
        ("set", 2, 1),
        ("rarity", 2, 1),
    }

    # The result still counts after the card is sold and removed.
    ada.post(f"{URL}/remove", json={"ids": [cards[0]]})
    gone = ada.get(url).json()["items"][0]
    assert (gone["card"], gone["grade"]) == (None, "10")
    assert ada.get(f"{SUBMISSIONS}/own-results").json() == own


def test_a_sent_card_keeps_the_fees_of_that_day(ada: TestClient, owner_engine: Engine) -> None:
    [card] = add(ada, make_collection(ada)).json()
    ada.put(f"{URL}/{card}/grading", json=LISTED | outcomes("1200"))
    url = start(ada, [card])
    expected = ada.get(url).json()["submission"]["totals"]["expected_gain"]
    ok(ada.put(url, json=BATCH | {"status": "shipped"}))
    assert ada.get(url).json()["submission"]["totals"]["expected_gain"] == expected
    with owner_engine.connect() as connection:
        kept = connection.scalar(text("SELECT assumptions FROM grading_submission_items"))
    assert (kept["fees"], Decimal(kept["grading_fee"])) == ("own", Decimal("31.99"))
    assert [Decimal(item["upcharge"]) for item in kept["outcomes"]] == [48, 0]


def test_recorded_sales_beat_the_assumed_value(ada: TestClient) -> None:
    [card] = add(ada, make_collection(ada)).json()
    ada.put(f"{URL}/{card}/grading", json=SCENARIO)
    url = start(ada, [card])
    results(ada, url, "10")
    for amount in ("190", "200", "210"):
        ada.post(f"{URL}/{card}/sales", json=sale(amount))
    assert ada.get(url).json()["items"][0]["actual_gain"] == "47"


def test_a_result_can_be_corrected_but_not_overwrite_an_edit(ada: TestClient) -> None:
    [card] = add(ada, make_collection(ada), condition="lightly_played").json()
    url = start(ada, [card])
    ok(results(ada, url, "9", certification_number="123"))
    ok(results(ada, url, "9.5", certification_number="124"))
    copy = ada.get(f"{URL}/{card}").json()["copy_info"]
    assert (copy["grade"], copy["certification_number"]) == ("9.5", "124")
    # The same grades again change nothing.
    assert ada.get(url).json() == ok(results(ada, url, "9.5", certification_number="124"))

    assert error(ada.delete(url)) == (409, "submission_has_results")
    assert error(ada.put(url, json=BATCH | {"company": "BGS"})) == (409, "submission_has_results")

    ok(results(ada, url, None))
    raw = ada.get(f"{URL}/{card}").json()
    assert (raw["copy_info"]["grading_company"], raw["copy_info"]["condition"]) == (
        None,
        "lightly_played",
    )

    edited = raw["copy_info"] | {"condition": None, "grading_company": "CGC", "grade": "8"}
    ok(ada.put(f"{URL}/{card}", json={"card": raw["card"], "copy_info": edited}))
    assert error(results(ada, url, "10")) == (409, "card_changed")
    assert ada.get(url).json()["items"][0]["outcome"] == "not_graded"
    assert ada.get(f"{URL}/{card}").json()["copy_info"]["grade"] == "8"


def test_a_card_waits_in_one_submission_only(ada: TestClient) -> None:
    binder = make_collection(ada)
    [card] = add(ada, binder).json()
    [slab] = add(ada, binder, {"number": "OP01-099"}, grading_company="PSA", grade="9").json()
    url, other = start(ada, [card]), start(ada, [])
    body = {"ids": [card]}
    assert error(ada.post(f"{other}/cards", json=body)) == (409, "already_submitted")
    assert error(ada.post(f"{url}/cards", json=body)) == (409, "already_submitted")
    assert error(ada.post(f"{other}/cards", json={"ids": [slab]})) == (409, "not_gradable")
    [item] = ada.get(url).json()["items"]
    assert ok(ada.delete(f"{url}/cards/{item['id']}"))["items"] == []
    ok(ada.post(f"{other}/cards", json=body))
    assert ada.delete(other).status_code == 204
    assert ada.get(f"{URL}/{card}").status_code == 200


def test_candidates_within_a_budget(ada: TestClient) -> None:
    binder = make_collection(ada)
    ada.put("/api/v1/grading-costs", json=USUAL)
    better = [dict(item) for item in SCENARIO["outcomes"]]
    better[0]["value"] = "900"
    [best] = add(ada, binder, {"number": "1"}).json()
    [good] = add(ada, binder, {"number": "2"}).json()
    [unknown] = add(ada, binder, {"number": "3"}).json()
    ada.put(f"{URL}/{best}/grading", json=SCENARIO | {"outcomes": better})
    ada.put(f"{URL}/{good}/grading", json=SCENARIO)
    url = start(ada, [])

    def found(**query: str) -> list[str]:
        body = ok(ada.get(f"{url}/candidates", params=query))
        return [item["card"]["id"] for item in body["items"]]

    assert found() == [best, good, unknown]
    assert found(q="nami") == [best, good, unknown]
    assert (found(budget="79"), found(budget="80")) == ([best], [best, good])
    # What is already in the submission uses up the budget.
    ok(ada.post(f"{url}/cards", json={"ids": [best]}))
    assert (found(budget="79"), found(budget="80")) == ([], [good])


def test_submissions_are_private(register: Register) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    [card] = add(ada, make_collection(ada)).json()
    url = start(ada, [card])
    assert bob.get(SUBMISSIONS).json() == []
    for response in (
        bob.get(url),
        bob.put(url, json=BATCH),
        bob.delete(url),
        bob.get(f"{url}/candidates"),
        bob.post(f"{start(bob, [])}/cards", json={"ids": [card]}),
    ):
        assert response.status_code == 404
