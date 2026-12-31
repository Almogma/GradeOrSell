"""Bob knows every id of Ada's. No route may show, change or delete anything of hers with one.

The routes come from the application itself, so a new one fails here until it is covered.
"""

import json
from collections.abc import Callable
from dataclasses import replace
from io import BytesIO
from typing import Any
from uuid import UUID, uuid4
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from conftest import Register
from gradeorsell.core.config import Settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.queue import get_queue
from gradeorsell.modules.notifications.models import Alert
from test_cards import NAMI, add, make_collection
from test_grading import SCENARIO
from test_imports import upload as import_file
from test_inspection import findings
from test_inspection import upload as take_photo
from test_messaging import Browser
from test_pricing import PLAIN, Sync, publish  # noqa: F401
from test_recommendations import USUAL
from test_sale_imports import SALE, write
from test_sale_imports import send as import_sales
from test_sales import raw, sale
from test_saved_filters import saved
from test_submissions import BATCH
from test_tenant_isolation import workspace_of

V1 = "/api/v1"
Ids = dict[str, str]
FILE = "Main,Pokemon,Base Set,Pikachu,58/102,Common,Ungraded,1,0"
ADMIN = f"{V1}/admin/"


@pytest.fixture
def people(
    register: Register,
    settings: Settings,
    publish: Sync,  # noqa: F811
) -> tuple[TestClient, TestClient]:
    settings.assistant_api_key = SecretStr("key")
    # In a set that no other test here asks for.
    publish(replace(PLAIN, name="Public card", set_name="Elsewhere"))
    ada, bob = register("ada@example.com"), register("bob@example.com")
    for browser in (ada, bob):
        app: Any = browser.app
        app.dependency_overrides[get_queue] = lambda: lambda *_: None
    return ada, bob


def ok(response: Any) -> Any:
    assert response.is_success, response.text
    return response.json() if response.content else None


def watch(browser: TestClient, words: str) -> str:
    """A card of the market. Two people can watch the same one, each with their own price."""
    found = ok(browser.get(f"{V1}/watchlist/cards", params={"q": words}))[0]
    wanted = {"grade": "raw", "direction": "below", "amount": "1"}
    ok(browser.post(f"{V1}/watchlist", json=wanted | {"product_id": found["printing"]["id"]}))
    return str(ok(browser.get(f"{V1}/watchlist"))["items"][0]["id"])


def fill(browser: TestClient, *, of_market: str = "public") -> Ids:
    """One of everything. The names are those of the parameters in the routes.

    `of_market` finds a card that the price source has.
    """
    collection = make_collection(browser)
    [card] = ok(
        browser.post(
            f"{V1}/cards",
            json={"card": NAMI, "copy_info": {"collection_id": collection, "notes": "secret"}},
        )
    )
    image = ok(take_photo(browser, card))["id"]
    assessment = ok(browser.post(f"{V1}/cards/{card}/assessments", json=findings(image)))
    recorded = ok(browser.post(f"{V1}/cards/{card}/sales", json=sale("100")))
    ok(browser.put(f"{V1}/cards/{card}/grading", json=SCENARIO))
    submission = ok(browser.post(f"{V1}/submissions", json=BATCH))["submission"]["id"]
    page = ok(browser.post(f"{V1}/submissions/{submission}/cards", json={"ids": [card]}))
    ok(browser.post(f"{V1}/messages/browsers", json=Browser().subscription()))
    ok(browser.put(f"{V1}/grading-costs", json=USUAL))
    [sold] = ok(add(browser, collection, NAMI | {"number": "OP01-002"}))
    terms = {"ids": [sold], "sold_on": "2026-12-01", "price": "5", "currency": "USD"}
    ok(browser.post(f"{V1}/sold", json=terms))
    [bought] = ok(add(browser, collection, NAMI | {"number": "OP01-003"}))
    together = {"ids": [bought], "total": "5", "currency": "USD", "method": "equal"}
    asked = ok(browser.post(f"{V1}/assistant/questions", json={"question": "How many?"}))
    return {
        "collection_id": collection,
        "card_id": card,
        "image_id": image,
        "assessment_id": assessment,
        "sale_id": recorded["items"][0]["id"],
        "submission_id": submission,
        "item_id": page["items"][0]["id"],
        "filter_id": ok(browser.post(f"{V1}/saved-filters", json=saved()))["id"],
        "job_id": import_file(browser, FILE)["job"]["id"],
        "import_id": ok(import_sales(browser, write(SALE), expected=1))["id"],
        "destination_id": ok(browser.get(f"{V1}/messages"))["destinations"][0]["id"],
        "sold_id": sold,
        "purchase_id": ok(browser.post(f"{V1}/purchases", json=together)),
        "conversation_id": asked["conversation_id"],
        "watch_id": watch(browser, of_market),
        "session_id": ok(browser.get(f"{V1}/me/sessions"))[0]["id"],
    }


def everything(browser: TestClient) -> dict[str, Any]:
    """What the account's own download holds, apart from the note that it was downloaded."""
    archive = ZipFile(BytesIO(browser.get(f"{V1}/me/data").content))
    return {
        name: json.loads(archive.read(name))
        for name in archive.namelist()
        if name.startswith("records/") and "audit" not in name
    }


def routes(browser: TestClient) -> list[tuple[str, str, bool]]:
    """Method, path, and whether it takes an id."""
    app: Any = browser.app
    return [
        (method.upper(), path, "{" in path)
        for path, methods in app.openapi()["paths"].items()
        for method in methods
        if path.startswith(V1) and not path.startswith(ADMIN)
    ]


def body_of(method: str, path: str, ids: Ids) -> Any:
    """Valid input, so that only the ownership can be the reason to refuse."""
    card = {"card": NAMI, "copy_info": {"collection_id": ids["collection_id"]}}
    bodies: dict[tuple[str, str], Any] = {
        ("PUT", "/collections/{collection_id}"): {"name": "Bob's now"},
        ("PUT", "/cards/{card_id}"): card,
        ("PUT", "/cards/{card_id}/price"): {"product_id": None},
        ("PUT", "/cards/{card_id}/graded-sales"): {"external_id": None},
        ("POST", "/cards/{card_id}/sales"): raw("5"),
        ("POST", "/cards/{card_id}/sales/several"): {"sales": [raw("5")]},
        ("PUT", "/cards/{card_id}/grading"): SCENARIO,
        ("PUT", "/cards/{card_id}/target"): {"direction": "above", "amount": "12"},
        ("POST", "/cards/{card_id}/grading/preview"): SCENARIO,
        ("POST", "/cards/{card_id}/assessments"): findings(ids["image_id"]),
        ("PUT", "/submissions/{submission_id}"): BATCH | {"name": "Bob's now"},
        ("POST", "/submissions/{submission_id}/cards"): {"ids": [ids["card_id"]]},
        ("PUT", "/submissions/{submission_id}/results"): {
            "results": [{"item_id": ids["item_id"], "outcome": "graded", "grade": "10"}]
        },
        ("POST", "/imports/{job_id}/commit"): {"expected_copies": 1},
        ("PUT", "/imports/{job_id}/plan"): None,
    }
    return bodies.get((method, path.removeprefix(V1)))


def call(browser: TestClient, method: str, path: str, ids: Ids, plan: Any) -> Any:
    if path.startswith(f"{V1}/sold/"):
        ids = ids | {"card_id": ids["sold_id"]}
    # A product of a price source belongs to nobody. This one does not exist.
    url = path.format(**ids, product_id=uuid4(), side="front", source="ebay")
    if path.endswith("/images/{side}") and method == "POST":
        return take_photo(browser, ids["card_id"])
    body = plan if path.endswith("/plan") else body_of(method, path, ids)
    query = {"status": "new"} if path.endswith("/rows") else None
    return browser.request(method, url, json=body, params=query)


def test_no_route_accepts_the_id_of_someone_else(people: tuple[TestClient, TestClient]) -> None:
    ada, bob = people
    ids = fill(ada)
    plan = ok(ada.get(f"{V1}/imports/{ids['job_id']}/review"))["plan"]
    before = everything(ada)

    with_id = [(method, path) for method, path, takes_id in routes(ada) if takes_id]
    assert len(with_id) > 40
    answers = {
        f"{method} {path}": call(bob, method, path, ids, plan).status_code
        for method, path in with_id
    }
    assert {route: code for route, code in answers.items() if code != 404} == {}
    assert everything(ada) == before

    # The same requests work for Ada, so it was not something else that was not found.
    reads = {
        path: call(ada, method, path, ids, plan).status_code
        for method, path in with_id
        # These need an outside service, or a product of a price source.
        if method == "GET"
        and not path.endswith(
            ("/certificate", "/{source}", "/offers", "/market-intelligence/cards/{product_id}")
        )
    }
    assert set(reads.values()) == {200}, reads


NEED_A_GAME = ("/sets", "/set", "/cards/values")
OF_A_GAME = {"game": "one-piece", "language": "en", "name": "Romance Dawn"}


def test_no_list_shows_anything_of_someone_else(people: tuple[TestClient, TestClient]) -> None:
    ada, bob = people
    ids = fill(ada)
    seen = 0
    for method, path, takes_id in routes(bob):
        if method != "GET" or takes_id:
            continue
        params = OF_A_GAME if path.endswith(NEED_A_GAME) else None
        if path.endswith("/graded-prices/cards"):
            assert ok(ada.get(path, params={"ids": ids["card_id"]})) != []
            params = {"ids": ids["card_id"]}
        if path.endswith("/watchlist/cards"):
            params = {"q": "public"}
        answer = bob.get(path, params=params)
        # No price source is on, so no set is known.
        expected = 404 if path.endswith("/checklists/set") else 200
        assert answer.status_code == expected, (path, answer.text)
        content = answer.content
        if path.endswith("/me/data"):
            archive = ZipFile(BytesIO(content))
            content = b"".join(archive.read(name) for name in archive.namelist())
        for private in (*ids.values(), "Nami", "ada@example.com", "secret"):
            assert private.encode() not in content, (path, private)
        seen += 1
    assert seen > 20


Attack = Callable[[Ids, Ids], tuple[str, str, Any]]
ATTACKS: dict[str, Attack] = {
    "sell her card": lambda her, _: (
        "POST",
        "/sold",
        {"ids": [her["card_id"]], "sold_on": "2026-12-01", "price": "5", "currency": "USD"},
    ),
    "say what her card cost": lambda her, his: (
        "POST",
        "/purchases",
        {
            "ids": [his["card_id"], her["card_id"]],
            "total": "5",
            "currency": "USD",
            "method": "equal",
        },
    ),
    "see the share of her card": lambda her, _: (
        "POST",
        "/purchases/preview",
        {"ids": [her["card_id"]], "total": "5", "currency": "USD", "method": "equal"},
    ),
    "move her card here": lambda her, his: (
        "POST",
        "/cards/move",
        {"ids": [her["card_id"]], "collection_id": his["collection_id"]},
    ),
    "move a card to her": lambda her, his: (
        "POST",
        "/cards/move",
        {"ids": [his["card_id"]], "collection_id": her["collection_id"]},
    ),
    "change her card": lambda her, his: (
        "POST",
        "/cards/change",
        {"ids": [his["card_id"], her["card_id"]], "change": {"source": "x"}},
    ),
    "remove her card": lambda her, his: (
        "POST",
        "/cards/remove",
        {"ids": [his["card_id"], her["card_id"]]},
    ),
    "add a card to her collection": lambda her, _: (
        "POST",
        "/cards",
        {"card": NAMI, "copy_info": {"collection_id": her["collection_id"]}},
    ),
    "submit her card": lambda her, his: (
        "POST",
        f"/submissions/{his['submission_id']}/cards",
        {"ids": [her["card_id"]]},
    ),
    "grade her item": lambda her, his: (
        "PUT",
        f"/submissions/{his['submission_id']}/results",
        {"results": [{"item_id": her["item_id"], "outcome": "not_graded"}]},
    ),
    "assess with her photo": lambda her, his: (
        "POST",
        f"/cards/{his['card_id']}/assessments",
        findings(her["image_id"]),
    ),
    "delete her sale through his card": lambda her, his: (
        "DELETE",
        f"/cards/{his['card_id']}/sales/{her['sale_id']}",
        None,
    ),
    "continue her conversation": lambda her, _: (
        "POST",
        "/assistant/questions",
        {"question": "And?", "conversation_id": her["conversation_id"]},
    ),
}


def test_no_input_accepts_the_id_of_someone_else(people: tuple[TestClient, TestClient]) -> None:
    ada, bob = people
    her, his = fill(ada), fill(bob)
    before = everything(ada), everything(bob)
    codes = {}
    for name, attack in ATTACKS.items():
        method, path, body = attack(her, his)
        codes[name] = bob.request(method, f"{V1}{path}", json=body).status_code
    assert codes == dict.fromkeys(ATTACKS, 404)
    assert (everything(ada), everything(bob)) == before


def test_marking_alerts_as_read_touches_only_own_ones(
    people: tuple[TestClient, TestClient],
) -> None:
    ada, bob = people
    ids = fill(ada)
    workspace = workspace_of(UUID(ids["card_id"]))
    with session_scope() as session:
        bind_workspace(session, workspace)
        session.add(Alert(workspace_id=workspace, kind="source", details={"provider": "x"}))
    with session_scope() as session:
        bind_workspace(session, workspace)
        [alert] = session.query(Alert).all()
    for body in ({"ids": [str(alert.id)]}, {"ids": None}):
        ok(bob.post(f"{V1}/alerts/read", json=body))
    with session_scope() as session:
        bind_workspace(session, workspace)
        assert session.get_one(Alert, alert.id).read_at is None


def test_a_stranger_gets_nothing(client: TestClient) -> None:
    """Without a session, only the way in is open."""
    public = {
        "/auth/options",
        "/auth/register",
        "/auth/login",
        "/auth/logout",
        "/auth/password/forgot",
        "/auth/password/reset",
        "/messages/email/confirm",
    }
    app: Any = client.app
    some_id = "00000000-0000-0000-0000-000000000000"
    for path, methods in app.openapi()["paths"].items():
        if not path.startswith(V1) or path.removeprefix(V1) in public:
            continue
        names = [part[1:-1] for part in path.split("/") if part.startswith("{")]
        url = path.format(**dict.fromkeys(names, some_id))
        for method in methods:
            answer = client.request(method.upper(), url)
            assert answer.status_code == 401, (method, path, answer.status_code)


def test_administration_is_closed_to_users(register: Register) -> None:
    ada = register("ada@example.com")
    app: Any = ada.app
    some_id = "00000000-0000-0000-0000-000000000000"
    found = 0
    for path, methods in app.openapi()["paths"].items():
        if path.startswith(ADMIN):
            for method in methods:
                url = path.format(plan_id=some_id, user_id=some_id)
                assert ada.request(method.upper(), url).status_code == 403, (method, path)
                found += 1
    assert found > 8
