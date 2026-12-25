"""Taking all own data out, and deleting an account."""

import json
from io import BytesIO
from typing import Any
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import Engine, text

from conftest import PASSWORD, Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.storage import get_storage
from gradeorsell.modules.inspection import service as inspection
from gradeorsell.modules.own_data.service import private_tables
from test_inspection import add_card, upload

DATA = "/api/v1/me/data"
DELETE = "/api/v1/me/delete"


def _download(browser: TestClient) -> ZipFile:
    response = browser.get(DATA)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    archive = ZipFile(BytesIO(response.content))
    assert archive.testzip() is None
    return archive


def _records(archive: ZipFile, table: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = json.loads(archive.read(f"records/{table}.json"))
    return found


def test_the_file_holds_every_record_and_photo(register: Register) -> None:
    browser = register("ada@example.com")
    card = add_card(browser, notes="from Dana")
    assert upload(browser, card).status_code == 201
    archive = _download(browser)

    names = set(archive.namelist())
    assert {f"records/{table.name}.json" for table in private_tables()} <= names
    assert json.loads(archive.read("account.json"))["email"] == "ada@example.com"
    assert [row["id"] for row in _records(archive, "owned_cards")] == [card]
    assert _records(archive, "sales") == []
    (photo,) = (name for name in names if name.startswith("photos/"))
    assert photo.startswith(f"photos/{card}-front-")
    assert archive.read(photo).startswith(b"\xff\xd8")
    sheet = load_workbook(BytesIO(archive.read("cards.xlsx"))).active
    assert sheet is not None
    assert sheet.max_row == 2


def test_the_file_has_nothing_secret_and_nothing_of_others(register: Register) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    add_card(ada, notes="of Ada")
    add_card(bob, notes="of Bob")
    everything = b"".join(map(_download(ada).read, _download(ada).namelist()))
    assert b"of Ada" in everything
    assert b"of Bob" not in everything
    assert b"bob@example.com" not in everything
    assert b"argon2" not in everything
    assert _download(ada) is not None


def test_downloads_are_limited(register: Register) -> None:
    browser = register("ada@example.com")
    assert [browser.get(DATA).status_code for _ in range(6)] == [200] * 5 + [429]


def test_deleting_an_account_leaves_nothing_of_it(register: Register, owner_engine: Engine) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    assert upload(ada, add_card(ada)).status_code == 201
    add_card(bob)

    wrong = ada.post(DELETE, json={"password": "not the password"})
    assert wrong.json()["error"]["code"] == "wrong_password"
    assert ada.post(DELETE, json={"password": PASSWORD}).status_code == 204
    assert ada.get("/api/v1/me").status_code == 401
    login = {"email": "ada@example.com", "password": PASSWORD}
    assert ada.post("/api/v1/auth/login", json=login).status_code == 401

    with owner_engine.connect() as connection:
        for table in private_tables():
            owners = connection.execute(
                text(f"SELECT DISTINCT workspace_id FROM {table.name}")  # noqa: S608
            ).scalars()
            left = {owner for owner in owners if owner is not None}
            assert len(left) <= 1, table.name
        assert connection.execute(text("SELECT count(*) FROM users")).scalar_one() == 1
        last = connection.execute(
            text("SELECT action, actor_user_id FROM audit_logs ORDER BY occurred_at DESC LIMIT 1")
        ).one()
    assert tuple(last) == ("user.deleted", None)
    assert bob.get("/api/v1/cards").json()["total"] == 1

    storage = get_storage()
    inspection.remove_unclaimed_files(storage, utcnow() + inspection.UNCLAIMED_AFTER * 2)
    assert list(storage.list()) == []


@pytest.mark.parametrize(
    ("others", "status"), [([], 204), (["user"], 409), (["admin", "user"], 204)]
)
def test_the_last_administrator_of_others_stays(
    register: Register, owner_engine: Engine, others: list[str], status: int
) -> None:
    ada = register("ada@example.com")
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))
    for index, role in enumerate(others):
        register(f"other{index}@example.com")
        with owner_engine.begin() as connection:
            connection.execute(
                text("UPDATE users SET role = :role WHERE email = :email"),
                {"role": role, "email": f"other{index}@example.com"},
            )
    assert ada.post(DELETE, json={"password": PASSWORD}).status_code == status
