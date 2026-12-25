from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import Register
from gradeorsell.modules.saved_filters import service

FILTERS = "/api/v1/saved-filters"


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def saved(**change: Any) -> dict[str, Any]:
    return {"list": "cards", "name": "Raw", "query": "state=raw&sort=value"} | change


def test_save_and_delete(ada: TestClient, register: Register) -> None:
    first = ada.post(FILTERS, json=saved(name=" Raw "))
    assert first.status_code == 201
    assert first.json()["name"] == "Raw"
    # The same name in another list is something else.
    assert ada.post(FILTERS, json=saved(list="opportunities")).status_code == 201
    again = ada.post(FILTERS, json=saved(name="raw"))
    assert again.json()["error"]["code"] == "filter_name_taken"
    assert [item["list"] for item in ada.get(FILTERS).json()] == ["cards", "opportunities"]

    bob = register("bob@example.com")
    url = f"{FILTERS}/{first.json()['id']}"
    assert bob.get(FILTERS).json() == []
    assert bob.delete(url).status_code == 404
    assert ada.delete(url).status_code == 204
    assert len(ada.get(FILTERS).json()) == 1


def test_limits(ada: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    for wrong in ({"query": ""}, {"query": "a b"}, {"name": " "}, {"list": "sales"}):
        assert ada.post(FILTERS, json=saved(**wrong)).status_code == 422
    monkeypatch.setattr(service, "MOST", 1)
    ada.post(FILTERS, json=saved())
    second = ada.post(FILTERS, json=saved(name="Other"))
    assert second.json()["error"]["code"] == "too_many_filters"
