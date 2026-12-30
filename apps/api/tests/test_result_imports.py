"""Files with grades from PSA. All of them are invented."""

import io
from typing import Any
from uuid import UUID

import httpx2
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.modules.graded_sales import collect
from gradeorsell.modules.graded_sales.models import SaleLink
from gradeorsell.modules.identity.service import owner_of
from gradeorsell.modules.submissions.models import SubmissionItem
from test_cards import NAMI, URL, add, make_collection
from test_sale_imports import write
from test_submissions import SUBMISSIONS, error, ok, results, start
from test_tenant_isolation import workspace_of

IMPORTS = f"{SUBMISSIONS}/imports"
ROW = {
    "Set": "Romance Dawn",
    "Number": "OP01-016",
    "Name": "Nami",
    "Cert #": "10000001",
    "Grade": "GEM MT 10",
}
SLAB: dict[str, Any] = {"grading_company": "PSA", "grade": "9", "certification_number": "10000002"}


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


@pytest.fixture
def card(ada: TestClient) -> str:
    [card_id] = add(ada, make_collection(ada)).json()
    return str(card_id)


def send(browser: TestClient, content: bytes, path: str = "", **data: Any) -> httpx2.Response:
    return browser.post(f"{IMPORTS}{path}", files={"file": ("past.csv", content)}, data=data)


def preview(browser: TestClient, *rows: dict[str, str]) -> Any:
    return ok(send(browser, write(*rows), "/preview"))


def test_record_a_file_once_and_take_it_back(ada: TestClient, card: str) -> None:
    before = ada.get(f"{URL}/{card}").json()
    second = ROW | {"Cert #": "10000003", "Grade": "8"}
    # The same certificate twice is one result.
    content = write(ROW, second, second)
    seen = ok(send(ada, content, "/preview"))
    assert (seen["added"], seen["tens"], seen["present"], seen["problems"]) == (2, 1, 1, 0)
    assert ada.get(SUBMISSIONS).json() == []
    assert error(send(ada, content, expected=3)) == (409, "import_changed")

    done = ok(send(ada, content, expected=2))
    url = f"{SUBMISSIONS}/{done['submission_id']}"
    page = ada.get(url).json()
    submission = page["submission"]
    assert (submission["name"], submission["status"], submission["is_imported"]) == (
        "past",
        "returned",
        True,
    )
    assert (submission["totals"]["graded"], submission["totals"]["tens"]) == (2, 1)
    assert submission["totals"]["expected_gain"] is None
    assert {(item["name"], item["grade"], item["card"]) for item in page["items"]} == {
        ("Nami", "10", None),
        ("Nami", "8", None),
    }
    # The raw card at home is another copy.
    assert ada.get(f"{URL}/{card}").json() == before
    [game] = [item for item in ada.get(f"{SUBMISSIONS}/own-results").json() if item["by"] == "game"]
    assert (game["graded"], game["tens"]) == (2, 1)
    again = ok(send(ada, content, "/preview"))
    assert (again["added"], again["present"]) == (0, 3)

    assert ada.delete(url).status_code == 204
    assert ada.get(f"{SUBMISSIONS}/own-results").json() == []
    assert preview(ada, ROW)["added"] == 1


def test_a_graded_copy_is_found_by_its_certificate(ada: TestClient, card: str) -> None:
    home = ada.get(f"{URL}/{card}").json()["copy_info"]["collection_id"]
    [slab] = ok(add(ada, home, NAMI | {"number": "OP01-017"}, condition=None, **SLAB))
    only = {"Cert": "10000002", "Grade": "9"}
    done = ok(send(ada, write(only), expected=1))
    [item] = ada.get(f"{SUBMISSIONS}/{done['submission_id']}").json()["items"]
    assert (item["card"]["id"], item["number"]) == (slab, "OP01-017")
    # Its label says 9, so one of the two is wrong.
    assert ada.delete(f"{SUBMISSIONS}/{done['submission_id']}").status_code == 204
    [problem] = preview(ada, only | {"Grade": "10"})["problem_rows"]
    assert problem["issues"] == ["other_grade"]


def test_a_result_that_was_recorded_by_hand_is_not_counted_twice(
    ada: TestClient, card: str
) -> None:
    ok(results(ada, start(ada, [card]), "10", certification_number="10000001"))
    seen = preview(ada, ROW)
    assert (seen["added"], seen["present"]) == (0, 1)


@pytest.mark.parametrize(
    ("grade", "expected"),
    [
        ("10", ("10", "")),
        ("PSA 10", ("10", "")),
        ("NM-MT 8", ("8", "")),
        ("NM-MT+ 8.5", ("8.5", "")),
        ("MINT 9", ("9", "")),
        ("8 OC", ("8", "OC")),
        ("Authentic", (None, "Authentic")),
    ],
)
def test_how_grades_are_written(
    ada: TestClient, card: str, grade: str, expected: tuple[str | None, str]
) -> None:
    [sample] = preview(ada, ROW | {"Grade": grade})["samples"]
    assert (sample["grade"], sample["grade_label"]) == expected


@pytest.mark.parametrize(
    ("change", "issue"),
    [
        ({"Grade": ""}, "no_grade"),
        ({"Grade": "Pending"}, "unknown_grade"),
        ({"Grade": "11"}, "unknown_grade"),
        ({"Grade": "PERFECT 10"}, "unknown_grade"),
        ({"Grader": "BGS", "Grade": "10"}, "other_company"),
        ({"Cert #": ""}, "no_certification"),
        ({"Cert #": "A-1"}, "bad_certification"),
        ({"Name": "Zoro"}, "unknown_card"),
        ({"Set": ""}, "unclear_card"),
    ],
)
def test_what_is_not_sure_is_left_out(
    ada: TestClient, card: str, change: dict[str, str], issue: str
) -> None:
    seen = preview(ada, ROW | change)
    assert seen["added"] == 0
    assert [row["issues"] for row in seen["problem_rows"]] == [[issue]]


def test_the_template_can_be_filled_in(ada: TestClient, card: str) -> None:
    file = ada.get(f"{IMPORTS}/template").content
    sheet = load_workbook(io.BytesIO(file)).worksheets[0]
    columns = [str(cell.value) for cell in sheet[1]]
    [line] = [
        {name: str(cell.value or "") for name, cell in zip(columns, row, strict=True)}
        for row in sheet.iter_rows(min_row=2)
    ]
    assert preview(ada, line)["empty"] == 1
    assert preview(ada, line | {"Certification number": "5", "Grade": "10"})["added"] == 1


def test_a_file_without_grades_is_refused(ada: TestClient, card: str) -> None:
    response = send(ada, write({"Name": "Nami", "Number": "OP01-016"}), "/preview")
    assert error(response) == (422, "no_grade_column")


def test_imported_results_are_changed_only_as_a_whole(ada: TestClient, card: str) -> None:
    url = f"{SUBMISSIONS}/{ok(send(ada, write(ROW), expected=1))['submission_id']}"
    assert error(results(ada, url, "9")) == (409, "submission_imported")
    assert error(ada.post(f"{url}/cards", json={"ids": [card]})) == (409, "submission_imported")
    body = {"name": "Old", "company": "PSA", "currency": "USD"}
    assert error(ada.put(url, json=body)) == (409, "submission_imported")
    assert error(ada.put(url, json=body | {"company": "BGS", "status": "returned"})) == (
        409,
        "submission_has_results",
    )
    renamed = ok(ada.put(url, json=body | {"status": "returned"}))
    assert (renamed["submission"]["name"], renamed["items"][0]["expected_gain"]) == ("Old", None)


def test_the_rate_of_a_card_that_is_gone_is_asked_for(ada: TestClient, card: str) -> None:
    ok(send(ada, write(ROW), expected=1))
    workspace = workspace_of(UUID(card))

    def due() -> int:
        with session_scope() as session:
            bind_workspace(session, workspace)
            return len(collect.due(session, owner_of(session, workspace), utcnow()))

    ada.post(f"{URL}/remove", json={"ids": [card]})
    assert ada.get(f"{URL}/{card}").status_code == 404
    assert due() == 1
    with session_scope() as session:
        bind_workspace(session, workspace)
        [variant] = session.scalars(select(SubmissionItem.variant_id))
        session.add(
            SaleLink(
                workspace_id=workspace,
                variant_id=variant,
                provider="assetra",
                status="none",
                checked_at=utcnow(),
            )
        )
    # The answer was that nothing is known. Asking every week would not change that.
    assert due() == 0
