"""Uploading, previewing, saving and undoing. All rows here are invented."""

import io
import re
import zipfile
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from conftest import Register
from gradeorsell.core.rate_limit import Limit
from gradeorsell.modules.catalog.identity import normalize
from gradeorsell.modules.importing import api, reading, sales_api
from gradeorsell.modules.importing.interpreting import GAMES

URL = "/api/v1/imports"
HEADER = "Portfolio Name,Category,Set,Product Name,Card Number,Rarity,Grade,Quantity,Cost"
ROWS = [
    "Main,One Piece,Romance Dawn,Nami (016),OP01-016,R,Ungraded,3,0",
    "Main,One Piece,Romance Dawn,Nami (016) (Alternate Art),OP01-016,R,Ungraded,1,40",
    "Main,Pokemon,Base Set,Pikachu,58/102,Common,PSA 9.0 MINT,1,0",
    "Main,Pokemon,Base Set,Booster Box,,,Ungraded,2,0",
    "Sell,One Piece,Romance Dawn,Nami (016),OP01-016,R,Ungraded,2,0",
]


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def upload(browser: TestClient, *rows: str, name: str = "cards.csv") -> Any:
    content = "\n".join([HEADER, *rows]).encode()
    response = browser.post(URL, files={"file": (name, content)})
    assert response.status_code == 201, response.text
    return response.json()


def commit(browser: TestClient, review: Any) -> Any:
    return browser.post(
        f"{URL}/{review['job']['id']}/commit",
        json={"expected_copies": review["report"]["added"]},
    )


def total(browser: TestClient, **query: str) -> int:
    return int(browser.get("/api/v1/cards", params=query).json()["total"])


def test_preview_saves_nothing_and_commit_saves_what_was_shown(ada: TestClient) -> None:
    review = upload(ada, *ROWS)
    assert review["plan"]["overview"] == "Main"
    assert (review["report"]["added"], review["report"]["in_other_list"]) == (7, 2)
    assert total(ada) == 0

    report = commit(ada, review).json()["report"]
    assert report["added"] == total(ada) == 7
    assert (total(ada, state="sealed"), total(ada, state="graded")) == (2, 1)
    collections = {item["name"]: item["id"] for item in ada.get("/api/v1/collections").json()}
    assert set(collections) == {"Main", "Sell"}
    assert total(ada, collection=collections["Sell"]) == 2
    assert commit(ada, review).json()["error"]["code"] == "import_finished"


def test_importing_again_adds_only_what_is_new(ada: TestClient) -> None:
    commit(ada, upload(ada, *ROWS))
    again = upload(ada, *ROWS)
    assert again["report"]["added"] == 0
    assert again["imported_before_at"]

    longer = upload(ada, *ROWS[:3], ROWS[3].replace("Ungraded,2", "Ungraded,5"), ROWS[4])
    assert (longer["report"]["added"], longer["imported_before_at"]) == (3, None)


def test_cards_changed_here_are_still_recognized(ada: TestClient) -> None:
    commit(ada, upload(ada, ROWS[2].replace("PSA 9.0 MINT", "Ungraded")))
    [card] = ada.get("/api/v1/cards").json()["items"]
    copy = card["copy_info"] | {"grading_company": "PSA", "grade": "9"}
    url = f"/api/v1/cards/{card['id']}"
    assert ada.put(url, json={"card": card["card"], "copy_info": copy}).status_code == 200

    # The old file still says raw. A newer file may say PSA 9. It is one card in both.
    assert upload(ada, ROWS[2].replace("PSA 9.0 MINT", "Ungraded"))["report"]["added"] == 0
    assert upload(ada, ROWS[2])["report"]["added"] == 0
    both = upload(ada, ROWS[2], ROWS[2].replace("PSA 9.0 MINT", "Ungraded"))
    assert both["report"]["added"] == 1


def test_conflicting_names_wait_for_a_correction(ada: TestClient) -> None:
    review = upload(ada, ROWS[0], ROWS[1].replace("Nami", "Nani"))
    [problem] = review["problems"]
    assert (problem["line"], problem["issues"]) == (3, ["name_conflict"])
    assert problem["conflicting_name"] == "Nami"

    plan = review["plan"] | {"corrections": {"3": {"name": "Nami (Alternate Art)"}}}
    fixed = ada.put(f"{URL}/{review['job']['id']}/plan", json=plan).json()
    assert (fixed["problems"], fixed["report"]["added"]) == ([], 4)


def test_the_name_that_most_rows_give_is_kept(ada: TestClient) -> None:
    wrong = ROWS[1].replace("Nami", "Nani")
    [problem] = upload(ada, wrong, ROWS[0], ROWS[4])["problems"]
    assert (problem["line"], problem["conflicting_name"]) == (2, "Nami")


def test_problem_rows_stay_visible_after_saving(ada: TestClient) -> None:
    review = upload(ada, ROWS[0], "Main,Chess,Set,Queen,1,R,Ungraded,1,0")
    commit(ada, review)
    url = f"{URL}/{review['job']['id']}/rows"
    [row] = ada.get(url, params={"status": "problem"}).json()
    assert (row["line"], row["issues"], row["cells"][3]) == (3, ["unknown_game"], "Queen")


def test_a_changed_collection_stops_the_commit(ada: TestClient) -> None:
    first = upload(ada, *ROWS)
    stale = {"job": first["job"], "report": {"added": 6}}
    assert commit(ada, stale).json()["error"]["code"] == "import_changed"
    assert total(ada) == 0


def test_undo_keeps_cards_that_were_edited(ada: TestClient) -> None:
    review = upload(ada, *ROWS)
    commit(ada, review)
    card = ada.get("/api/v1/cards", params={"state": "graded"}).json()["items"][0]
    copy = card["copy_info"] | {"notes": "From my brother"}
    ada.put(f"/api/v1/cards/{card['id']}", json={"card": card["card"], "copy_info": copy})

    undone = ada.post(f"{URL}/{review['job']['id']}/undo").json()
    assert (undone["report"]["removed"], undone["report"]["kept"]) == (6, 1)
    assert total(ada) == 1
    # "Sell" was created by the import and is empty again. "Main" still holds a card.
    assert [item["name"] for item in ada.get("/api/v1/collections").json()] == ["Main"]
    assert ada.post(f"{URL}/{review['job']['id']}/undo").status_code == 409


def test_undo_never_removes_a_collection_that_was_there_before(ada: TestClient) -> None:
    ada.post("/api/v1/collections", json={"name": "main"})
    review = upload(ada, ROWS[0])
    commit(ada, review)
    ada.post(f"{URL}/{review['job']['id']}/undo")
    assert [item["name"] for item in ada.get("/api/v1/collections").json()] == ["main"]


def test_export_can_be_imported_without_loss(ada: TestClient, register: Register) -> None:
    commit(ada, upload(ada, *ROWS, 'Main,Pokemon,Base Set,"=1+1 (JP)",9/102,Rare,,1,16.6667'))
    exported = ada.get("/api/v1/cards/export").content
    same = ada.post(URL, files={"file": ("mine.xlsx", exported)}).json()
    assert (same["report"]["added"], same["problems"]) == (0, [])

    bob = register("bob@example.com")
    review = bob.post(URL, files={"file": ("mine.xlsx", exported)}).json()
    assert commit(bob, review).status_code == 200

    def content(browser: TestClient) -> list[Any]:
        items = browser.get("/api/v1/cards", params={"sort": "name", "limit": 100}).json()["items"]
        return sorted(
            str((item["card"], item["collection_name"], item["copy_info"] | {"collection_id": ""}))
            for item in items
        )

    assert content(ada) == content(bob)
    assert any("=1+1" in text and "16.6667" in text for text in content(bob))


def test_every_game_is_recognized_by_its_own_name(ada: TestClient) -> None:
    games = ada.get("/api/v1/catalog/games").json()
    assert {game["slug"] for game in games} == set(GAMES.values())
    assert all(GAMES.get(normalize(game["name"])) == game["slug"] for game in games)


def test_imports_are_private(ada: TestClient, register: Register) -> None:
    review = upload(ada, *ROWS)
    url = f"{URL}/{review['job']['id']}"
    bob = register("bob@example.com")
    assert bob.get(URL).json() == []
    assert bob.get(url).status_code == 404
    assert bob.get(f"{url}/review").status_code == 404
    assert bob.put(f"{url}/plan", json=review["plan"]).status_code == 404
    assert commit(bob, review).status_code == 404
    assert bob.delete(url).status_code == 404
    assert upload(bob, *ROWS)["report"]["added"] == 7
    assert ada.delete(url).status_code == 204


@pytest.mark.parametrize(
    "content",
    [b"", b"only a header", b"\x89PNG\0\0\0\0\n1\n2", b"PK\x03\x04 not a zip", b"\xff\xfea"],
)
def test_other_files_are_refused(ada: TestClient, content: bytes) -> None:
    response = ada.post(URL, files={"file": ("cards.xlsx", content)})
    assert (response.status_code, response.json()["error"]["code"]) in {
        (422, "unreadable_file"),
        (422, "invalid_input"),
    }


def test_oversized_files_are_refused(ada: TestClient) -> None:
    def code(content: bytes) -> str:
        response = ada.post(URL, files={"file": ("cards.csv", content)})
        return str(response.json()["error"]["code"])

    assert code(b"a," * 200 + b"a\n" + b"b," * 200 + b"b") == "file_too_large"
    assert code(b"name\n" + b"x\n" * 10_001) == "file_too_large"
    assert code(b"x," * 5_000_001) == "file_too_large"

    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/workbook.xml", b"0" * 200_000_001)
    assert code(packed.getvalue()) == "file_too_large"


def _excel(change: Callable[[bytes], bytes]) -> bytes:
    """A small workbook whose sheet was edited by hand."""
    made, edited = io.BytesIO(), io.BytesIO()
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.append(["Name"])
    sheet.append(["Pikachu"])
    workbook.save(made)
    with (
        zipfile.ZipFile(made) as source,
        zipfile.ZipFile(edited, "w", zipfile.ZIP_DEFLATED) as target,
    ):
        for name in source.namelist():
            content = source.read(name)
            target.writestr(name, change(content) if name.endswith("sheet1.xml") else content)
    return edited.getvalue()


def test_a_small_file_cannot_ask_for_endless_work() -> None:
    def far_away(sheet: bytes) -> bytes:
        sheet = re.sub(rb"<dimension[^>]*>", b"", sheet)
        return sheet.replace(b'r="2"', b'r="900000000"').replace(b'"A2"', b'"A900000000"')

    def crowded(sheet: bytes) -> bytes:
        return sheet.replace(b"</sheetData>", b"<c/>" * reading.MAX_ELEMENTS + b"</sheetData>")

    assert len(reading.read_lines(_excel(lambda sheet: sheet))) == 2
    for change in (far_away, crowded):
        with pytest.raises(reading.FileTooLargeError):
            reading.read_lines(_excel(change))


def test_files_per_hour_are_limited(ada: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Of both kinds together."""
    once = Limit("files-user", 1, 3600)
    for module in (api, sales_api):
        monkeypatch.setattr(module, "FILES_PER_USER", once)
    upload(ada, ROWS[0])
    file = {"file": ("cards.csv", b"a\nb")}
    assert ada.post(URL, files=file).status_code == 429
    assert ada.post("/api/v1/sales/imports/preview", files=file).status_code == 429


def test_excel_cells_are_read_as_text(ada: TestClient) -> None:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.append(["My cards"])
    sheet.append([])
    sheet.append(["שם", "סט", "משחק", "מספר", "כמות"])
    sheet.append(["Pikachu", "Base Set", "Pokemon", 58, 2.0])
    output = io.BytesIO()
    workbook.save(output)
    review = ada.post(URL, files={"file": ("קלפים.xlsx", output.getvalue())}).json()
    assert review["report"]["added"] == 2
    assert review["samples"][0]["number"] == "58"
    assert (review["samples"][0]["line"], review["collections"]) == (4, ["קלפים"])


def test_ten_thousand_cards_stay_fast(ada: TestClient) -> None:
    rows = [
        f"Main,Pokemon,Set {number % 80},Card {number},{number},Common,Ungraded,1,0"
        for number in range(10_000)
    ]
    assert commit(ada, upload(ada, *rows)).json()["report"]["added"] == 10_000
    page = ada.get("/api/v1/cards", params={"q": "card 99", "sort": "name", "game": "pokemon"})
    assert page.json()["total"] == 280
    assert page.elapsed.total_seconds() < 0.3
