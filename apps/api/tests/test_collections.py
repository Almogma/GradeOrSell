from sqlalchemy import Engine, text

from conftest import Register

URL = "/api/v1/collections"


def test_create_rename_and_delete(register: Register) -> None:
    browser = register("ada@example.com")
    created = browser.post(URL, json={"name": "  Grails ", "description": "The best"}).json()
    assert created["name"] == "Grails"

    renamed = browser.put(f"{URL}/{created['id']}", json={"name": "אוסף ראשי"}).json()
    assert (renamed["name"], renamed["description"]) == ("אוסף ראשי", "")

    assert browser.delete(f"{URL}/{created['id']}").status_code == 204
    assert browser.get(URL).json() == []


def test_names_are_unique_within_a_workspace_only(register: Register) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    assert ada.post(URL, json={"name": "Grails"}).status_code == 201
    duplicate = ada.post(URL, json={"name": "GRAILS"})
    assert duplicate.json()["error"]["code"] == "collection_name_taken"
    assert bob.post(URL, json={"name": "Grails"}).status_code == 201


def test_blank_names_are_rejected(register: Register) -> None:
    assert register("ada@example.com").post(URL, json={"name": "   "}).status_code == 422


def test_viewers_can_read_but_not_change(register: Register, owner_engine: Engine) -> None:
    browser = register("ada@example.com")
    created = browser.post(URL, json={"name": "Grails"}).json()
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE workspace_members SET role = 'viewer'"))
    assert browser.get(f"{URL}/{created['id']}").status_code == 200
    assert browser.post(URL, json={"name": "More"}).status_code == 403
    assert browser.delete(f"{URL}/{created['id']}").status_code == 403


def test_deleting_leaves_an_audit_entry(register: Register, owner_engine: Engine) -> None:
    browser = register("ada@example.com")
    created = browser.post(URL, json={"name": "Grails"}).json()
    browser.delete(f"{URL}/{created['id']}")
    with owner_engine.connect() as connection:
        name = connection.execute(
            text("SELECT details->>'name' FROM audit_logs WHERE action = 'collection.deleted'")
        ).scalar_one()
    assert name == "Grails"
