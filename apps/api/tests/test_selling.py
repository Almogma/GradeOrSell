from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import Register
from gradeorsell.modules.selling.results import Money, Result, Totals, result_of, total
from test_cards import NAMI, URL, add, make_collection
from test_imports import upload
from test_submissions import BATCH

SOLD = "/api/v1/sold"
TERMS = {"sold_on": "2026-12-01", "price": "100", "fees": "13", "currency": "USD"}


def usd(amount: str) -> Money:
    return Money(Decimal(amount), "USD", None)


def only_usd(money: Money) -> Decimal | None:
    return money.amount if money.currency == "USD" else None


def test_the_profit_is_what_is_left_after_everything_that_was_paid() -> None:
    assert result_of(usd("100"), usd("13"), usd("20"), [usd("34")], only_usd) == Result(
        Decimal(87), Decimal(54), Decimal(33), ()
    )


def test_an_unknown_cost_is_named_and_not_taken_as_zero() -> None:
    unknown = result_of(usd("100"), usd("0"), None, [None], only_usd)
    assert (unknown.proceeds, unknown.cost, unknown.profit) == (Decimal(100), None, None)
    assert unknown.missing == ("cost", "grading_cost")
    foreign = Money(Decimal(5), "JPY", None)
    assert result_of(usd("100"), usd("0"), foreign, [], only_usd).missing == ("rate",)
    assert result_of(foreign, foreign, usd("1"), [], only_usd).proceeds is None

    known = result_of(usd("10"), usd("0"), usd("15"), [], only_usd)
    totals = total([unknown, known])
    assert totals == Totals(2, Decimal(110), Decimal(-5), 1)
    assert total([]).profit is None


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def ok(response: Any) -> Any:
    assert response.is_success, response.text
    return response.json() if response.content else None


def sell(browser: TestClient, *ids: str, **terms: str) -> Any:
    return browser.post(SOLD, json=TERMS | {"ids": ids} | terms)


def test_a_sold_copy_leaves_the_collection_and_stays_in_the_history(ada: TestClient) -> None:
    binder = make_collection(ada)
    kept, sold = ok(add(ada, binder, quantity=2, price="20", currency="USD"))
    ok(sell(ada, sold, sold_to="eBay"))

    assert [item["id"] for item in ok(ada.get(URL))["items"]] == [kept]
    assert ok(ada.get(f"{URL}/ids")) == [kept]
    assert ok(ada.get("/api/v1/portfolio"))["copies"] == 1
    page = ok(ada.get(SOLD))
    assert (page["copies"], page["proceeds"], page["profit"], page["counted"]) == (1, "87", "67", 1)
    [item] = page["items"]
    assert (item["card"]["id"], item["sold_to"], item["result"]["cost"]) == (sold, "eBay", "20")
    assert ok(ada.get(f"{URL}/{sold}"))["sold_on"] == "2026-12-01"

    # A cost that is entered later counts.
    copy = ok(ada.get(f"{URL}/{sold}"))
    change = {"card": NAMI, "copy_info": copy["copy_info"] | {"price": "90"}}
    ok(ada.put(f"{URL}/{sold}", json=change))
    assert ok(ada.get(f"{SOLD}/{sold}"))["result"]["profit"] == "-3"

    ok(ada.delete(f"{SOLD}/{sold}"))
    assert ok(ada.get(URL))["total"] == 2
    assert ok(ada.get(SOLD))["items"] == []
    assert ada.delete(f"{SOLD}/{sold}").status_code == 404


def test_copies_are_sold_together_or_not_at_all(ada: TestClient, register: Register) -> None:
    binder = make_collection(ada)
    first, second = ok(add(ada, binder, quantity=2))
    ok(sell(ada, first))
    again = sell(ada, first, second)
    assert (again.status_code, again.json()["error"]["code"]) == (409, "already_sold")
    assert ok(ada.get(URL))["total"] == 1

    bob = register("bob@example.com")
    [his] = ok(add(bob, make_collection(bob)))
    assert sell(ada, his).status_code == 404
    assert sell(ada, second, sold_on="2199-01-01").status_code == 422


def test_an_old_file_does_not_bring_a_sold_copy_back(ada: TestClient) -> None:
    file = "Main,Pokemon,Base Set,Pikachu,58/102,Common,Ungraded,1,0"
    job = upload(ada, file)["job"]["id"]
    ok(ada.post(f"/api/v1/imports/{job}/commit", json={"expected_copies": 1}))
    [card] = ok(ada.get(URL))["items"]
    ok(sell(ada, card["id"]))
    assert upload(ada, file)["report"]["added"] == 0
    # Undoing the first import does not touch what happened since.
    assert ok(ada.post(f"/api/v1/imports/{job}/undo"))["report"]["kept"] == 1
    assert ok(ada.get(SOLD))["copies"] == 1


def test_the_cost_of_grading_counts(ada: TestClient) -> None:
    binder = make_collection(ada)
    [card] = ok(add(ada, binder, price="20", currency="USD"))
    submissions = "/api/v1/submissions"
    batch = ok(ada.post(submissions, json=BATCH))["submission"]["id"]
    page = ok(ada.post(f"{submissions}/{batch}/cards", json={"ids": [card]}))
    waiting = sell(ada, card)
    assert (waiting.status_code, waiting.json()["error"]["code"]) == (409, "in_submission")

    result = {"item_id": page["items"][0]["id"], "outcome": "graded", "grade": "10"}
    ok(
        ada.put(
            f"{submissions}/{batch}/results",
            json={"results": [result | {"certification_number": "123"}]},
        )
    )
    ok(sell(ada, card))
    assert ok(ada.get(f"{SOLD}/{card}"))["result"]["missing"] == ["grading_cost"]
    paid = BATCH | {"status": "completed", "actual_cost": "34"}
    ok(ada.put(f"{submissions}/{batch}", json=paid))
    assert ok(ada.get(f"{SOLD}/{card}"))["result"]["profit"] == "33"

    # The same card can be bought back. Then the old sale cannot be undone.
    ok(add(ada, binder, grading_company="PSA", grade="10", certification_number="123"))
    undone = ada.delete(f"{SOLD}/{card}")
    assert (undone.status_code, undone.json()["error"]["code"]) == (409, "certification_taken")
    # A submission still shows it, but it cannot be sent again.
    other = ok(ada.post(submissions, json=BATCH))["submission"]["id"]
    assert ada.post(f"{submissions}/{other}/cards", json={"ids": [card]}).status_code == 404
