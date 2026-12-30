"""Recorded sales. All of them are invented."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.modules.pricing.sale_values import Bucket, summarize
from test_cards import URL, add, make_collection

TODAY = date(2026, 1, 31)
TEN = Bucket("PSA", Decimal(10), None, "USD")


def ago(days: int) -> str:
    return str(utcnow().date() - timedelta(days=days))


def sale(amount: str, days: int = 10, **change: Any) -> dict[str, Any]:
    graded = {"grading_company": "PSA", "grade": "10"}
    return graded | {"sold_on": ago(days), "amount": amount, "currency": "USD"} | change


def raw(amount: str, **change: Any) -> dict[str, Any]:
    ungraded: dict[str, Any] = {"grading_company": None, "grade": None, "condition": "near_mint"}
    return sale(amount) | ungraded | change


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def own(browser: TestClient, **copy: Any) -> str:
    [card] = add(browser, make_collection(browser), **copy).json()
    return f"{URL}/{card}"


def test_three_recent_sales_make_a_value() -> None:
    days = [(TEN, TODAY - timedelta(days=n), Decimal(price)) for n, price in enumerate([10, 90])]
    [two] = summarize(days, TODAY)
    assert (two.value, two.recent) == (None, 2)

    # The old one shows in the range but does not count towards the value.
    old = (TEN, TODAY - timedelta(days=400), Decimal(500))
    [still_two] = summarize([*days, old], TODAY)
    assert (still_two.value, still_two.high) == (None, Decimal(500))

    [three] = summarize([*days, old, (TEN, TODAY, Decimal(20))], TODAY)
    assert (three.value, three.recent, three.newest) == (Decimal(20), 3, TODAY)
    # The mean of 10, 90 and 20. The old sale does not count here either.
    assert (three.average, still_two.average) == (Decimal(40), None)


def test_a_value_between_two_sales_has_no_more_decimals_than_an_amount(ada: TestClient) -> None:
    """Sources convert prices from other currencies. One of these stopped every list."""
    card = own(ada)
    for amount in ("300", "310.0001", "320.5302", "330"):
        assert ada.post(f"{card}/sales", json=sale(amount)).status_code == 201
    [summary] = ada.get(f"{card}/sales").json()["summaries"]
    assert summary["value"] == "315.2652"
    for page in ("graded-prices", "worth-grading", "opportunities", "portfolio"):
        response = ada.get(f"/api/v1/{page}")
        assert response.status_code == 200, (page, response.text)


def test_only_equal_things_are_compared() -> None:
    others = [
        TEN,
        Bucket("BGS", Decimal(10), None, "USD"),
        Bucket("PSA", Decimal(9), None, "USD"),
        Bucket("PSA", Decimal(10), None, "EUR"),
        Bucket(None, None, "near_mint", "USD"),
        Bucket(None, None, "damaged", "USD"),
    ]
    found = summarize([(bucket, TODAY, Decimal(5)) for bucket in others], TODAY)
    assert {item.bucket for item in found} == set(others)
    assert [item.bucket.grading_company for item in found[:2]] == [None, None]


def test_record_and_remove(ada: TestClient) -> None:
    url = f"{own(ada)}/sales"
    link = "https://example.com/sold/1"
    body = ada.post(url, json=sale("300", marketplace="eBay", url=link)).json()
    assert (body["items"][0]["amount"], body["items"][0]["kind"]) == ("300", "completed_sale")
    assert body["summaries"][0]["value"] is None

    again = ada.post(url, json=sale("300", url=link))
    assert (again.status_code, again.json()["error"]["code"]) == (409, "sale_exists")
    assert len(ada.post(url, json=sale("310")).json()["items"]) == 2

    removed = ada.delete(f"{url}/{body['items'][0]['id']}").json()
    assert [item["amount"] for item in removed["items"]] == ["310"]


def test_several_sales_are_recorded_together_or_not_at_all(ada: TestClient) -> None:
    url = f"{own(ada)}/sales"
    link = "https://example.com/sold/1"
    three = [sale("290", url=link), sale("300"), sale("340")]
    [summary] = ada.post(f"{url}/several", json={"sales": three}).json()["summaries"]
    assert (summary["value"], summary["average"], summary["recent"]) == ("300", "310", 3)

    again = ada.post(f"{url}/several", json={"sales": [sale("1"), sale("290", url=link)]})
    assert again.json()["error"]["code"] == "sale_exists"
    assert len(ada.get(url).json()["items"]) == 3
    assert ada.post(f"{url}/several", json={"sales": []}).status_code == 422


@pytest.mark.parametrize(
    "wrong",
    [
        sale("0"),
        sale("5", days=-3),
        sale("5", condition="near_mint"),
        sale("5", grade=None),
        raw("5", condition=None),
        sale("5", kind="active_listing"),
        sale("5", kind="provider_estimate"),
        sale("5", url="javascript:alert(1)"),
    ],
)
def test_wrong_sales_are_refused(ada: TestClient, wrong: dict[str, Any]) -> None:
    assert ada.post(f"{own(ada)}/sales", json=wrong).status_code == 422


def test_all_copies_of_a_printing_share_its_sales(ada: TestClient) -> None:
    binder = make_collection(ada)
    first, second = add(ada, binder, quantity=2).json()
    [other] = add(ada, binder, {"language": "ja"}).json()
    ada.post(f"{URL}/{first}/sales", json=sale("300"))
    assert len(ada.get(f"{URL}/{second}/sales").json()["items"]) == 1
    assert ada.get(f"{URL}/{other}/sales").json()["items"] == []


def test_sales_are_private(register: Register) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    url = f"{own(ada)}/sales"
    [item] = ada.post(url, json=sale("300")).json()["items"]
    his = f"{own(bob)}/sales"
    assert bob.get(url).status_code == 404
    assert bob.post(url, json=sale("1")).status_code == 404
    assert bob.delete(f"{his}/{item['id']}").status_code == 404
    assert bob.get(his).json()["items"] == []


def test_sales_stay_when_the_last_copy_goes(ada: TestClient) -> None:
    card = own(ada)
    ada.post(f"{card}/sales", json=sale("300"))
    assert ada.post(f"{URL}/remove", json={"ids": [card.split("/")[-1]]}).status_code == 204
    again = add(ada, make_collection(ada, "Again")).json()[0]
    assert len(ada.get(f"{URL}/{again}/sales").json()["items"]) == 1


def test_enough_sales_fill_in_the_grading_scenario(ada: TestClient) -> None:
    card = own(ada)
    for amount in ("290", "300", "320"):
        ada.post(f"{card}/sales", json=sale(amount))
        ada.post(f"{card}/sales", json=raw(str(int(amount) // 3)))
    ada.post(f"{card}/sales", json=sale("110", grade="9"))
    scenario = {
        "currency": "USD",
        "grading_fee": "40",
        "outcomes": [{"grade": "10", "probability": "1"}, {"grade": "9"}],
    }
    body = ada.post(f"{card}/grading/preview", json=scenario).json()
    assert (body["raw_value"], body["result"]["status"]) == ("100", "ready")
    assert body["result"]["expectation"]["versus_raw"] == "160"
    # One sale of a 9 is not enough, so there is nothing to show for it.
    assert body["result"]["outcomes"][1]["proceeds"] is None
    assert {(item["grade"], item["value"]) for item in body["sales"]} == {
        ("10", "300"),
        (None, "100"),
    }

    own_value = scenario | {"outcomes": [{"grade": "10", "probability": "1", "value": "200"}]}
    body = ada.post(f"{card}/grading/preview", json=own_value).json()
    assert body["result"]["expectation"]["versus_raw"] == "60"
    other_company = ada.post(f"{card}/grading/preview", json=scenario | {"company": "BGS"}).json()
    assert other_company["result"]["missing"] == ["10"]


def test_a_sale_far_from_the_others_is_marked(ada: TestClient) -> None:
    url = f"{own(ada)}/sales"
    for days, amount in enumerate(["100", "101", "99", "100"], start=1):
        ada.post(url, json=sale(amount, days))
    # An ungraded copy is cheaper, and is not compared with graded ones.
    ada.post(url, json=raw("10"))
    ada.post(url, json=sale("900", 200))
    found = ada.get(url).json()
    assert [item["amount"] for item in found["items"] if item["is_unusual"]] == ["900"]
    [few, graded] = found["summaries"]
    assert few["confidence"] is None
    assert (graded["recent"], graded["last_quarter"], graded["days"]) == (4, 4, 90)
    assert graded["confidence"] == {"level": "medium", "doubts": ["few_sales"]}
