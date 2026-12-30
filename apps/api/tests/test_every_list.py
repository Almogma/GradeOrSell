"""Every list, with every filter and order it offers, on a collection that is not tidy.

The other tests look at one feature with tidy numbers. A real collection has prices with many
decimals, several currencies, and cards of which almost nothing is known, and one such row can
stop a whole page. The lists and their choices come from the API's own description, so a new
one is tried here without a change. All prices are invented.
"""

import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from itertools import product
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.queue import get_queue
from gradeorsell.core.redis import get_redis
from gradeorsell.main import create_app
from gradeorsell.modules.buying import collect
from gradeorsell.modules.daily_summary import service as daily_summary
from gradeorsell.modules.graded_sales import collect_medians, oneprice
from gradeorsell.modules.marketplaces.client import PoliteClient
from test_currencies import forget_rates, set_rates  # noqa: F401
from test_daily_summary import choose_hour
from test_graded_prices import Medians
from test_graded_sales import Source, source  # noqa: F401
from test_messaging import workspace
from test_notifications import Later, check, later  # noqa: F401
from test_other_peoples_ids import OF_A_GAME, fill, ok, routes
from test_pricing import BOX, PARALLEL, PLAIN, Sync, publish, usd  # noqa: F401
from test_recommendations import USUAL
from test_sales import raw, sale
from test_worth_buying import market  # noqa: F401

V1 = "/api/v1"
Query = dict[str, str]

# Medians and conversions of these have more decimals than an amount may have.
UNEVEN = ("33.3333", "66.6666", "0.0001", "99.9999")
AWKWARD_CARDS: list[dict[str, Any]] = [
    {"name": 'Monkey "Straw Hat" D. Luffy\'s 100% _best_', "number": "OP01-090", "rarity": "SEC"},
    {"name": "\u05dc\u05d5\u05e4\u05d9 \U0001f3f4", "number": "P-001", "artwork": "Manga"},
    {"name": "Unknown", "number": "", "rarity": "", "set_code": ""},
    {"name": "Zoro", "number": "OP01-091", "language": "ja"},
    {"name": "X" * 160, "number": "1", "game": "pokemon", "set_code": "SV1", "set_name": "S"},
    {"name": "Naruto", "number": "NR-1", "game": "naruto-kayou", "language": "zh-Hans"},
]
HARD_TEXTS = ("%", "_", "'", '"', "\\", "\u05dc\u05d5\u05e4\u05d9", "op01-016", "  ", "<b>", "(")


@pytest.fixture
def untidy(
    register: Register,
    market: Source,  # noqa: F811
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    owner_engine: Engine,
) -> Iterator[TestClient]:
    settings.assistant_api_key = SecretStr("key")
    ada = register("ada@example.com")
    app: Any = ada.app
    app.dependency_overrides[get_queue] = lambda: lambda *_: None
    medians = Medians()
    medians.prices["PSA 10"]["price"] = 299.98999999999998
    monkeypatch.setattr(
        oneprice,
        "PoliteClient",
        lambda url, *, pause, attempts: PoliteClient(
            url, pause=0, attempts=1, transport=httpx2.MockTransport(medians)
        ),
    )
    settings.graded_sales = "assetra, oneprice"
    set_rates(utcnow().date() - timedelta(days=3), USD="1.1234567", ILS="4.0123457", JPY="163.07")
    ok(ada.patch(f"{V1}/me/preferences", json={"currency": "ILS"}))
    fill(ada, of_market="nami")
    ok(ada.put(f"{V1}/grading-costs", json=USUAL))
    binder = ok(ada.post(f"{V1}/collections", json={"name": "It's 100% _mine_"}))["id"]

    def own(card: dict[str, Any], quantity: int = 1, **copy: Any) -> str:
        body = {
            "card": {"game": "one-piece", "set_code": "OP01", "set_name": "Romance Dawn"}
            | {"number": "OP01-016", "name": "Nami", "language": "en", "rarity": "R"}
            | card,
            "copy_info": {"collection_id": binder} | copy,
            "quantity": quantity,
        }
        return str(ok(ada.post(f"{V1}/cards", json=body))[0])

    for number, card in enumerate(AWKWARD_CARDS):
        owned = own(card, quantity=1 + number % 2)
        sales = [raw(amount, days=day + 1) for day, amount in enumerate(UNEVEN)] if number else []
        for grade in ("10", "9"):
            sales += [
                sale(amount, day + 1, grade=grade, currency=("USD", "JPY", "EUR")[number % 3])
                for day, amount in enumerate(UNEVEN)
            ]
        ok(ada.post(f"{V1}/cards/{owned}/sales/several", json={"sales": sales}))
    own({}, price="0.0001", currency="JPY", acquired_on="2001-01-01")
    own({}, grading_company="PSA", grade="10", price="33.3333", currency="USD")
    own({}, grading_company="BGS", grade="9.5")
    own({"artwork": "Parallel"})
    own({"kind": "sealed", "number": "", "name": "Booster Box", "rarity": ""}, quantity=3)

    # Two days of prices, with a large move and everything that follows from it.
    check()
    later(100)
    released = utcnow().date() - timedelta(days=500)
    publish(
        replace(PLAIN, quote=usd("0.3333"), released_on=released),
        replace(PARALLEL, quote=usd("123.4567"), released_on=released),
        replace(BOX, quote=usd("1234.5678")),
    )
    collect.collect(get_redis())
    collect_medians.collect(get_redis())
    check()
    choose_hour(ada, utcnow().hour)
    daily_summary.prepare(workspace(), settings)
    yield ada
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE graded_medians"))


def lists(browser: TestClient) -> dict[str, list[dict[str, Any]]]:
    """The addresses that need no id, and what each can be asked."""
    app: Any = browser.app
    paths = app.openapi()["paths"]
    return {
        path: [item for item in paths[path]["get"].get("parameters", []) if item["in"] == "query"]
        for method, path, takes_id in routes(browser)
        if method == "GET" and not takes_id
    }


def choices(parameter: dict[str, Any], schemas: dict[str, Any]) -> list[str]:
    """Every value that can be chosen. None for a field that takes any text or number."""

    def of(schema: dict[str, Any]) -> list[str]:
        if "$ref" in schema:
            return of(schemas[schema["$ref"].rsplit("/", 1)[-1]])
        if schema.get("type") == "boolean":
            return ["true", "false"]
        if "const" in schema:
            return [str(schema["const"])]
        nested = [value for part in schema.get("anyOf", []) for value in of(part)]
        return [str(value) for value in schema.get("enum", [])] + nested

    return of(parameter["schema"])


def needed(path: str, parameters: list[dict[str, Any]], browser: TestClient) -> Query:
    """What the address cannot do without."""
    if path.endswith("/graded-prices/cards"):
        ungraded = ok(browser.get(f"{V1}/cards", params={"state": "raw"}))
        return {"ids": ungraded["items"][0]["id"]}
    names = {item["name"] for item in parameters if item.get("required")}
    assert names <= OF_A_GAME.keys(), f"say in OF_A_GAME what {path} needs"
    return {name: OF_A_GAME[name] for name in names}


def questions(parameters: list[dict[str, Any]], schemas: dict[str, Any]) -> Iterator[Query]:
    yield {}
    known = {item["name"]: choices(item, schemas) for item in parameters}
    for name, values in known.items():
        yield from ({name: value} for value in values)
    # A row can break one order in one filter only.
    if "sort" in known:
        for name in known.keys() & {"state", "category", "with_unsure", "descending"}:
            for order, value in product(known["sort"], known[name]):
                yield {"sort": order, name: value}
    if "q" in known:
        yield from ({"q": text} for text in HARD_TEXTS)
    if "offset" in known:
        yield {"offset": "100000"}
    for name in known.keys() & {"min_return_9", "min_return_10", "least_gain"}:
        yield {name: "0.3333333"}
    for name in known:
        if name in {"min_gain", "max_loss", "min_return", "max_cost", "min_value", "max_value"}:
            yield {name: "0.3333"}
        if name in {"min_net", "max_price", "shipping", "tax_from"}:
            yield {name: "0.3333"}


NOT_JSON = ("/me/data", "/cards/export", "/imports/template")
MAY_BE_EMPTY = {
    # They need a key of an outside service.
    "/lookups",
    # Says how much of a plan is used, and here nothing is left out.
    "/me/usage",
    # Counts of the collecting. Here nothing waits for a choice.
    "/graded-sales",
    # Searches only for words that somebody typed.
    "/watchlist/cards",
    # Needs a whole market of cards older than a year, as test_market_intelligence.py has.
    "/market-intelligence",
    # They need a card that came back from grading.
    "/submissions/own-results",
    "/assessments/outcomes",
}


def test_the_collection_reaches_every_list(untidy: TestClient) -> None:
    """Otherwise the other tests here would only look at empty lists."""

    def has_rows(value: Any) -> bool:
        if isinstance(value, dict):
            return any(has_rows(part) for part in value.values())
        return isinstance(value, list) and bool(value)

    empty = set()
    for path, parameters in lists(untidy).items():
        if path.endswith(NOT_JSON):
            continue
        body = ok(untidy.get(path, params=needed(path, parameters, untidy)))
        # Some addresses answer with a few facts, and never with rows.
        is_list = isinstance(body, list) or "[" in json.dumps(body) or body is None
        if is_list and not has_rows(body):
            empty.add(path.removeprefix(V1))
    assert empty <= MAY_BE_EMPTY


def test_every_filter_and_order_of_every_list_answers(untidy: TestClient) -> None:
    schemas = create_app().openapi()["components"]["schemas"]
    broken: dict[str, str] = {}
    asked = 0
    for path, parameters in lists(untidy).items():
        if path.endswith("/me/data"):
            continue
        base = needed(path, parameters, untidy)
        for query in questions(parameters, schemas):
            answer = untidy.get(path, params=base | query)
            asked += 1
            # Without a price source that lists sets, a set is not known.
            if answer.status_code != 200:
                broken[f"{path} {query}"] = f"{answer.status_code} {answer.text[:200]}"
    assert broken == {}
    assert asked > 200


def test_pages_of_a_list_hold_everything_once(untidy: TestClient) -> None:
    """Equal values are common, and rows that change places between pages are lost."""
    schemas = create_app().openapi()["components"]["schemas"]
    seen = 0
    for path, parameters in lists(untidy).items():
        known = {item["name"]: choices(item, schemas) for item in parameters}
        if not {"limit", "offset"} <= known.keys():
            continue
        base = needed(path, parameters, untidy)
        for order in known.get("sort") or [""]:
            query = base | ({"sort": order} if order else {})
            whole = ok(untidy.get(path, params=query | {"limit": "50"}))
            items = whole.get("items")
            if items is None:
                continue
            paged: list[Any] = []
            for offset in range(0, len(items) + 2, 2):
                page = ok(untidy.get(path, params=query | {"limit": "2", "offset": str(offset)}))
                assert page.get("total") == whole.get("total")
                paged += page["items"]
            assert paged == items, (path, order)
            seen += bool(items)
    assert seen > 10


def test_every_list_opens_for_an_empty_account(register: Register) -> None:
    ada = register("ada@example.com")
    for path, parameters in lists(ada).items():
        if any(item.get("required") for item in parameters):
            continue
        assert ada.get(path).status_code == 200, path


def test_every_part_of_every_card_answers(untidy: TestClient) -> None:
    """The page of a card asks for all of this at once."""
    parts = [
        path.removeprefix(f"{V1}/cards/{{card_id}}")
        for method, path, _ in routes(untidy)
        if method == "GET"
        and path.startswith(f"{V1}/cards/{{card_id}}")
        # These ask an outside service.
        and not path.endswith(("/certificate", "/{source}"))
    ]
    assert len(parts) > 10
    broken = []
    for card in ok(untidy.get(f"{V1}/cards", params={"limit": "100"}))["items"]:
        for part in parts:
            answer = untidy.get(f"{V1}/cards/{card['id']}{part}")
            # A graded copy or a box cannot be graded or offered raw.
            if answer.status_code not in (200, 409):
                broken.append((card["card"]["name"][:20], part, answer.status_code, answer.text))
    assert broken == []
