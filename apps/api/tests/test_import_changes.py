"""An export that was filled in with a spreadsheet program and comes back."""

import io
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from conftest import Register
from gradeorsell.modules.importing.interpreting import Item, Updates
from gradeorsell.modules.importing.updating import (
    CopyValues,
    MixedCurrencyError,
    compare,
    give_back,
)
from test_catalog_identity import LUFFY
from test_imports import URL, total, upload
from test_selling import ok, sell

Row = dict[str, Any]
Edit = Callable[[list[Row]], object]

ROWS = [
    "Main,One Piece,Romance Dawn,Nami,OP01-016,R,Ungraded,2,0",
    "Main,One Piece,Romance Dawn,Zoro,OP01-001,L,Ungraded,1,40",
    "Main,Pokemon,Base Set,Pikachu,58/102,Common,PSA 9,1,0",
]


@pytest.fixture
def ada(register: Register) -> TestClient:
    browser = register("ada@example.com")
    save(browser, upload(browser, *ROWS))
    return browser


def save(browser: TestClient, review: Any) -> Any:
    response = browser.post(
        f"{URL}/{review['job']['id']}/commit",
        json={
            "expected_copies": review["report"]["added"],
            "expected_changes": review["changes_fingerprint"],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["report"]


def edited(browser: TestClient, edit: Edit) -> bytes:
    sheet = load_workbook(io.BytesIO(browser.get("/api/v1/cards/export").content)).active
    assert sheet is not None
    header, *lines = sheet.iter_rows(values_only=True)
    rows: list[Row] = [
        {str(name): value for name, value in zip(header, line, strict=True)} for line in lines
    ]
    edit(rows)
    book = Workbook()
    assert book.active is not None
    for line in (list(header), *([row.get(str(name)) for name in header] for row in rows)):
        book.active.append(line)
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


def send(browser: TestClient, content: bytes, updates: Updates = "fill") -> Any:
    review = browser.post(URL, files={"file": ("mine.xlsx", content)}).json()
    if updates == "fill":
        return review
    plan = review["plan"] | {"updates": updates}
    return browser.put(f"{URL}/{review['job']['id']}/plan", json=plan).json()


def of(rows: list[Row], name: str) -> list[Row]:
    return [row for row in rows if row["Name"] == name]


def copies(browser: TestClient, name: str) -> list[Any]:
    items = browser.get("/api/v1/cards", params={"q": name}).json()["items"]
    return [item["copy_info"] for item in items]


def prices(browser: TestClient, name: str) -> set[str | None]:
    return {copy["price"] for copy in copies(browser, name)}


def test_filled_in_prices_go_to_their_own_copies(ada: TestClient) -> None:
    def edit(rows: list[Row]) -> None:
        first, second = of(rows, "Nami")
        first |= {"Purchase price": 12.5, "Currency": "EUR", "Purchase date": "2026-03-31"}
        second |= {"Purchase price": 20, "Source": "Card fair", "Notes": "Swapped"}
        rows.reverse()

    content = edited(ada, edit)
    review = send(ada, content)
    assert (review["report"]["added"], review["report"]["changed"]) == (0, 2)
    assert prices(ada, "Nami") == {None}

    assert save(ada, review)["changed"] == 2
    found = {copy["price"]: copy for copy in copies(ada, "Nami")}
    assert (found["12.5"]["currency"], found["12.5"]["acquired_on"]) == ("EUR", "2026-03-31")
    # Without a currency in the row, it is the one the review shows.
    assert (found["20"]["currency"], found["20"]["source"]) == ("USD", "Card fair")
    assert total(ada) == 4

    again = send(ada, content)["report"]
    assert (again["added"], again["changed"], again["present"]) == (0, 0, 4)


def test_known_values_are_replaced_only_on_request(ada: TestClient) -> None:
    content = edited(ada, lambda rows: of(rows, "Zoro")[0].update({"Purchase price": 35}))
    review = send(ada, content)
    assert (review["report"]["changed"], review["report"]["differ"]) == (0, 1)

    review = send(ada, content, "replace")
    assert (review["report"]["changed"], review["report"]["differ"]) == (1, 0)
    (change,) = review["changes"]
    assert (change["before"]["price"], change["after"]["price"]) == ("40", "35")
    save(ada, review)
    assert prices(ada, "Zoro") == {"35"}

    ignored = send(ada, edited(ada, lambda rows: rows[0].update({"Notes": "x"})), "none")
    assert ignored["report"]["changed"] == 0


def test_empty_cells_never_clear_anything(ada: TestClient) -> None:
    def edit(rows: list[Row]) -> None:
        for row in rows:
            row |= {"Purchase price": None, "Currency": None, "Condition": None, "Notes": None}

    assert send(ada, edited(ada, edit), "replace")["report"]["changed"] == 0


def test_undo_takes_back_only_what_nobody_changed_since(ada: TestClient) -> None:
    def edit(rows: list[Row]) -> None:
        for row in rows:
            row |= {"Purchase price": 7, "Currency": "USD", "Notes": "From the file"}

    review = send(ada, edited(ada, edit), "replace")
    save(ada, review)
    item = ada.get("/api/v1/cards", params={"q": "Zoro"}).json()["items"][0]
    copy = item["copy_info"] | {"price": "8"}
    ada.put(f"/api/v1/cards/{item['id']}", json={"card": item["card"], "copy_info": copy})

    report = ada.post(f"{URL}/{review['job']['id']}/undo").json()["report"]
    assert (report["restored"], report["kept"], report["removed"]) == (3, 1, 0)
    assert prices(ada, "Nami") == {None}
    (zoro,) = copies(ada, "Zoro")
    assert (zoro["price"], zoro["notes"]) == ("8", "")


def test_a_repeated_line_is_a_new_copy(ada: TestClient) -> None:
    def edit(rows: list[Row]) -> None:
        zoro = of(rows, "Zoro")[0]
        # Before the original, and one that was turned into another card.
        rows.insert(0, zoro | {"Name": "Luffy", "Number": "OP01-003"})
        rows.append(zoro | {"Purchase price": 50})

    review = send(ada, edited(ada, edit))
    assert (review["report"]["added"], review["report"]["other_card"]) == (2, 0)
    save(ada, review)
    assert prices(ada, "Zoro") == {"40", "50"}


def test_a_row_that_names_another_card_changes_nothing(ada: TestClient) -> None:
    def edit(rows: list[Row]) -> None:
        # Someone sorted all columns but the last.
        rows.sort(key=lambda row: str(row["Name"]))
        ids = [row["Copy id"] for row in rows]
        for row, copy_id in zip(rows, ids[1:] + ids[:1], strict=True):
            row |= {"Copy id": copy_id, "Notes": "Mixed up"}

    report = send(ada, edited(ada, edit))["report"]
    # One of the two equal cards took the other's place, which changes nothing about it.
    assert (report["added"], report["other_card"], report["changed"]) == (0, 3, 1)


def test_ids_of_other_people_mean_nothing(ada: TestClient, register: Register) -> None:
    content = edited(ada, lambda rows: of(rows, "Zoro")[0].update({"Notes": "Mine"}))
    bob = register("bob@example.com")
    report = save(bob, send(bob, content, "replace"))
    assert (report["added"], report["changed"]) == (4, 0)
    assert copies(ada, "Zoro")[0]["notes"] == ""


def test_a_card_that_changed_meanwhile_stops_the_import(ada: TestClient) -> None:
    review = send(ada, edited(ada, lambda rows: rows[0].update({"Notes": "x"})))
    refused = ada.post(f"{URL}/{review['job']['id']}/commit", json={"expected_copies": 0})
    assert refused.json()["error"]["code"] == "import_changed"


def test_sold_copies_stay_as_they_were(ada: TestClient) -> None:
    content = edited(ada, lambda rows: of(rows, "Zoro")[0].update({"Notes": "x"}))
    zoro = ada.get("/api/v1/cards", params={"q": "Zoro"}).json()["items"][0]
    ok(sell(ada, zoro["id"]))
    report = send(ada, content, "replace")["report"]
    assert (report["added"], report["changed"], report["present"]) == (0, 0, 4)


def item(**values: Any) -> Item:
    return Item(collection="Main", card=LUFFY, quantity=1, **values)


def test_a_cost_keeps_its_currency() -> None:
    paid = CopyValues(price=Decimal(10), expenses=Decimal(2), currency="EUR")
    more = item(price=Decimal(10), expenses=Decimal(3), currency="USD")
    assert compare(paid, more, "fill").after == paid
    changed = compare(paid, more, "replace").after
    assert (changed.expenses, changed.currency) == (Decimal(3), "USD")
    # 10 euros must not become 10 dollars because its cell is empty.
    with pytest.raises(MixedCurrencyError):
        compare(paid, item(expenses=Decimal(3), currency="USD"), "replace")
    # Nothing in the row says dollars, so it stays euros.
    assumed = item(price=Decimal(11), currency="USD", currency_is_assumed=True)
    assert compare(paid, assumed, "replace").after.currency == "EUR"


def test_rewritten_spaces_are_not_a_change() -> None:
    now = CopyValues(notes="one\r\ntwo ", acquired_on=date(2026, 1, 2))
    result = compare(now, item(notes="one\ntwo", acquired_on=date(2026, 1, 2)), "replace")
    assert (result.after, result.differs) == (now, False)


def test_a_cost_is_given_back_as_one() -> None:
    before = CopyValues(notes="old")
    after = CopyValues(notes="new", price=Decimal(5), currency="USD")
    now = after.model_copy(update={"expenses": Decimal(1)})
    assert give_back(now, before, after) == now.model_copy(update={"notes": "old"})
