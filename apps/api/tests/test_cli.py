import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gradeorsell import cli


def run(monkeypatch: pytest.MonkeyPatch, *arguments: str, password: str = "") -> None:
    monkeypatch.setattr("sys.argv", ["gradeorsell", *arguments])
    monkeypatch.setattr("sys.stdin", io.StringIO(password + "\n"))
    cli.main()


def test_create_an_administrator_and_reset_the_password(
    monkeypatch: pytest.MonkeyPatch, client: TestClient
) -> None:
    create = ("create-user", "ada@example.com", "--name", "Ada", "--admin")
    run(monkeypatch, *create, password="first long password")
    with pytest.raises(SystemExit, match="already exists"):
        run(monkeypatch, *create, password="first long password")
    with pytest.raises(SystemExit, match="12 to 128"):
        run(monkeypatch, "reset-password", "ada@example.com", password="short")

    login = {"email": "ada@example.com", "password": "first long password"}
    assert client.post("/api/v1/auth/login", json=login).json()["role"] == "admin"

    run(monkeypatch, "reset-password", "ada@example.com", password="second long password")
    assert client.get("/api/v1/me").status_code == 401
    assert client.post("/api/v1/auth/login", json=login).status_code == 401


def test_committed_api_description_is_current(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run(monkeypatch, "export-openapi")
    committed = Path(__file__).parents[1] / "openapi.json"
    assert json.loads(capsys.readouterr().out) == json.loads(committed.read_text())
