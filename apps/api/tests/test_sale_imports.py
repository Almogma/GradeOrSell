"""Files with completed sales. All of them are invented."""

import csv
import io
from datetime import timedelta
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from conftest import Register
from gradeorsell.core.clock import utcnow
from test_cards import URL, add, make_collection

IMPORTS = "/api/v1/sales/imports"
WHEN = str(utcnow().date() - timedelta(days=10))
SALE = {
    "Set": "Romance Dawn",
    "Number": "OP01-016",
    "Name": "Nami",
    "Date sold": WHEN,
    "Sold price": "$120",
    "Currency": "USD",
    "Sale type": "Sold",
    "Grading company": "PSA",
    "Grade": "10",
}


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


@pytest.fixture
def card(ada: TestClient) -> str:
    [card_id] = add(ada, make_collection(ada)).json()
    return str(card_id)


def write(*rows: dict[str, str]) -> bytes:
    output = io.StringIO()
    writer = csv.DictWriter(output, list(dict.fromkeys(name for row in rows for name in row)))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def send(browser: TestClient, content: bytes, path: str = "", **data: Any) -> httpx2.Response:
    return browser.post(f"{IMPORTS}{path}", files={"file": ("sales.csv", content)}, data=data)


def preview(browser: TestClient, *rows: dict[str, str], **data: Any) -> Any:
    response = send(browser, write(*rows), "/preview", **data)
    assert response.status_code == 200, response.text
    return response.json()


def issues(browser: TestClient, **change: str) -> list[str]:
    body = preview(browser, SALE | change)
    return [issue for row in body["problem_rows"] for issue in row["issues"]]


def sales_of(browser: TestClient, card_id: str) -> Any:
    return browser.get(f"{URL}/{card_id}/sales").json()


def test_record_a_file_once_and_take_it_back(ada: TestClient, card: str) -> None:
    by_hand = {
        "sold_on": WHEN,
        "amount": "120",
        "currency": "USD",
        "grading_company": "PSA",
        "grade": "10",
    }
    ada.post(f"{URL}/{card}/sales", json=by_hand)
    # Two equal rows are two sales, and one of them is recorded already.
    content = write(SALE, SALE, SALE | {"Sold price": "130", "Link": "https://example.com/1"})
    body = send(ada, content, "/preview").json()
    assert (body["added"], body["present"], body["problems"]) == (2, 1, 0)
    assert len(sales_of(ada, card)["items"]) == 1

    assert send(ada, content, expected=3).json()["error"]["code"] == "import_changed"
    job = send(ada, content, expected=2)
    assert job.status_code == 201, job.text
    found = sales_of(ada, card)
    assert len(found["items"]) == 3
    assert found["summaries"][0]["value"] == "120"
    again = send(ada, content, "/preview").json()
    assert (again["added"], again["present"]) == (0, 3)

    [past] = ada.get(IMPORTS).json()
    assert (past["filename"], past["added"], past["remaining"]) == ("sales.csv", 2, 2)
    assert ada.delete(f"{IMPORTS}/{past['id']}").status_code == 204
    assert len(sales_of(ada, card)["items"]) == 1
    assert ada.get(IMPORTS).json() == []


def test_the_template_can_be_filled_in(ada: TestClient, card: str) -> None:
    sheet = load_workbook(io.BytesIO(ada.get(f"{IMPORTS}/template").content)).worksheets[0]
    columns = [str(cell.value) for cell in sheet[1]]
    [line] = [
        {name: str(cell.value or "") for name, cell in zip(columns, row, strict=True)}
        for row in sheet.iter_rows(min_row=2)
    ]
    assert line["Name"] == "Nami"
    assert preview(ada, line)["empty"] == 1
    filled = line | {
        "Date sold": WHEN,
        "Sold price": "9.5",
        "Currency": "EUR",
        "Condition": "NM",
        "Sale type": "auction",
    }
    [sample] = preview(ada, filled)["samples"]
    assert (sample["amount"], sample["currency"], sample["grade"]) == ("9.5", "EUR", None)
    # The ids stayed behind when the other columns were sorted.
    [problem] = preview(ada, filled | {"Name": "Zoro"})["problem_rows"]
    assert problem["issues"] == ["unknown_card"]


@pytest.mark.parametrize("kind", ["Asking price", "Buy It Now", "Active", "Best offer", "Estimate"])
def test_what_is_not_a_sale_is_refused(ada: TestClient, card: str, kind: str) -> None:
    assert issues(ada, **{"Sale type": kind}) == ["not_a_sale"]
    # Not even when the user says that all rows are sales.
    assert preview(ada, SALE | {"Sale type": kind}, are_all_sales=True)["added"] == 0


def test_a_file_without_a_sold_price_is_refused(ada: TestClient, card: str) -> None:
    content = write({"Name": "Nami", "Number": "OP01-016", "Price": "120", "Market price": "9"})
    response = send(ada, content, "/preview")
    assert (response.status_code, response.json()["error"]["code"]) == (422, "no_sold_price")


def test_rows_without_a_type_need_the_users_word(ada: TestClient, card: str) -> None:
    row = SALE | {"Sale type": ""}
    body = preview(ada, row)
    assert (body["added"], body["unconfirmed"]) == (0, 1)
    assert preview(ada, row, are_all_sales=True)["added"] == 1


@pytest.mark.parametrize(
    ("change", "issue"),
    [
        ({"Date sold": ""}, "no_date"),
        ({"Date sold": "03/04/2025"}, "bad_date"),
        ({"Date sold": str(utcnow().date() + timedelta(days=5))}, "future_date"),
        ({"Sold price": "", "Link": "https://example.com/1"}, "no_amount"),
        ({"Sold price": "0"}, "bad_amount"),
        ({"Currency": ""}, "unknown_currency"),
        ({"Currency": "EUR"}, "unknown_currency"),  # the price says "$"
        ({"Grade": "10 OC"}, "unknown_grade"),
        ({"Grade": "", "Grading company": ""}, "unknown_condition"),
        ({"Link": "javascript:alert(1)"}, "bad_link"),
        ({"Marketplace": "x" * 81}, "too_long"),
        ({"Sale type": "Swap"}, "unknown_kind"),
        ({"Name": "Zoro"}, "unknown_card"),
        ({"Number": "OP01-017"}, "unknown_card"),
        ({"Set": "Paramount War"}, "unknown_card"),
        ({"Set": ""}, "unclear_card"),
        ({"Name": "Nami (Alternate Art)"}, "unclear_card"),
        ({"Name": "Nami (JP)"}, "unknown_card"),
    ],
)
def test_unclear_rows_are_not_guessed(
    ada: TestClient, card: str, change: dict[str, str], issue: str
) -> None:
    assert issues(ada, **change) == [issue]


def test_a_currency_sign_can_be_enough(ada: TestClient, card: str) -> None:
    [sample] = preview(ada, SALE | {"Sold price": "₪400", "Currency": ""})["samples"]
    assert sample["currency"] == "ILS"


def test_a_link_with_another_price_is_not_overwritten(ada: TestClient, card: str) -> None:
    row = SALE | {"Link": "https://example.com/1"}
    assert send(ada, write(row), expected=1).status_code == 201
    assert issues(ada, **{"Link": row["Link"], "Sold price": "$99"}) == ["link_conflict"]
    assert preview(ada, row)["present"] == 1


def test_imports_are_private(ada: TestClient, card: str, register: Register) -> None:
    job = send(ada, write(SALE), expected=1).json()
    bob = register("bob@example.com")
    assert bob.get(IMPORTS).json() == []
    assert bob.delete(f"{IMPORTS}/{job['id']}").status_code == 404
    assert issues(bob) == ["unknown_card"]


def test_a_sealed_product_needs_no_condition(ada: TestClient) -> None:
    box = {"name": "Booster Box", "number": "", "kind": "sealed"}
    response = add(ada, make_collection(ada), box)
    assert response.status_code == 201, response.text
    row = SALE | {"Name": "Booster Box", "Number": "", "Grade": "", "Grading company": ""}
    [sample] = preview(ada, row)["samples"]
    assert (sample["is_sealed"], sample["grade"]) == (True, None)
