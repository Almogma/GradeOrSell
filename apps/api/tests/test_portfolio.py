"""The dashboard. All prices and rates are invented."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from conftest import Register
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.modules.identity.service import owner_of, workspace_ids
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.marketplaces.provider import Quote
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot
from gradeorsell.modules.pricing.trends import value_over_time
from test_cards import URL, add, make_collection
from test_currencies import forget_rates, set_rates  # noqa: F401
from test_notifications import Later, later  # noqa: F401
from test_pricing import PARALLEL, PLAIN, Sync, publish, usd  # noqa: F401
from test_sales import sale

PORTFOLIO = "/api/v1/portfolio"
ZORO = replace(PLAIN, external_id="9:Normal", name="Zoro", number="OP01-001")


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def get(browser: TestClient, path: str = "", **query: Any) -> Any:
    response = browser.get(f"{PORTFOLIO}{path}", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_value_over_time_follows_the_same_cards(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("10")))
    binder = make_collection(ada)
    add(ada, binder, quantity=2)
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"})
    later(10)
    # Zoro gets a first price now. That is not a gain.
    publish(replace(PLAIN, quote=usd("15")), replace(ZORO, quote=usd("100")))

    found = get(ada, "/history", days=7)
    assert (found["copies"], found["priced"], found["currency"]) == (2, 3, "USD")
    assert (found["points"][0]["amount"], found["points"][-1]["amount"]) == ("20", "30")
    assert len(found["points"]) == 31
    # A year ago nothing had a price, so there is nothing to compare.
    assert get(ada, "/history", days=365)["points"] == []
    assert ada.get(f"{PORTFOLIO}/history", params={"days": 8}).status_code == 422


def test_a_day_without_a_price_is_not_a_loss(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("10")))
    add(ada, make_collection(ada))
    later(5)
    publish(replace(PLAIN, quote=None))
    later(5)
    publish(replace(PLAIN, quote=usd("10")))
    assert {point["amount"] for point in get(ada, "/history", days=7)["points"]} == {"10"}


def test_each_new_price_counts_from_its_moment_on(ada: TestClient, publish: Sync) -> None:  # noqa: F811
    publish(replace(PLAIN, quote=usd("10")), replace(ZORO, quote=usd("1")))
    binder = make_collection(ada)
    add(ada, binder, quantity=2)
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"})
    now = datetime(2026, 3, 31, tzinfo=UTC)
    # A point is one day in thirty days, so the first change is exactly at the sixth point.
    prices: dict[str, dict[float, str | None]] = {
        PLAIN.external_id: {-40: "10", -25: "12", -24.5: "11", -10: None, -9: "20", 0: "21"},
        ZORO.external_id: {-30: "1", -20.5: "5", -20.4: "4"},
    }
    with session_scope() as session:
        products = {item.external_id: item for item in session.scalars(select(PriceProduct))}
        session.execute(delete(PriceSnapshot))
        for external_id, found in prices.items():
            for day, amount in found.items():
                session.add(
                    PriceSnapshot(
                        product_id=products[external_id].id,
                        observed_at=now + timedelta(days=day),
                        amount=amount and Decimal(amount),
                        currency="USD",
                    )
                )
    with session_scope() as session:
        [workspace_id] = workspace_ids(session)
        bind_workspace(session, workspace_id)
        actor = owner_of(session, workspace_id)
        trend = value_over_time(session, actor, CardFilter(), 30, "USD", now)

    def expected(day: int) -> Decimal:
        last = [
            next(
                Decimal(amount)
                for at, amount in reversed(found.items())
                if at <= day and amount is not None
            )
            for found in prices.values()
        ]
        return 2 * last[0] + last[1]

    assert [point.amount for point in trend.points] == [expected(day) for day in range(-30, 1)]
    assert trend.copies == 3


def test_movers_are_ranked_by_money(
    ada: TestClient,
    register: Register,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    def prices(nami: str, parallel: str, zoro: str) -> None:
        publish(
            replace(PLAIN, quote=usd(nami)),
            replace(PARALLEL, quote=usd(parallel)),
            replace(ZORO, quote=usd(zoro)),
        )

    prices("1", "100", "50")
    binder = make_collection(ada)
    add(ada, binder, quantity=2)
    [parallel] = add(ada, binder, {"artwork": "Parallel"}).json()
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"})
    later(8)
    prices("3", "110", "40")

    found = get(ada, "/movers", days=7)
    assert [(item["name"], item["copies"], item["fraction"]) for item in found["up"]] == [
        ("Nami", 1, "0.1"),
        ("Nami", 2, "2"),
    ]
    assert found["up"][0]["card_id"] == parallel
    [down] = found["down"]
    assert (down["name"], down["before"], down["amount"]) == ("Zoro", "50", "40")
    assert get(ada, "/movers", days=30) == {"currency": "USD", "up": [], "down": []}
    assert get(register("bob@example.com"), "/movers", days=7)["up"] == []


def test_the_past_is_shown_at_one_exchange_rate(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    ada.patch("/api/v1/me/preferences", json={"currency": "ILS"})
    set_rates(date(2026, 1, 5), USD="1", ILS="2")
    set_rates(date(2026, 3, 6), USD="1", ILS="4")
    publish(replace(PLAIN, quote=usd("10")))
    add(ada, make_collection(ada))
    later(10)
    publish(replace(PLAIN, quote=usd("15")))
    found = get(ada, "/history", days=7)
    assert (found["currency"], found["rate_day"]) == ("ILS", "2026-03-06")
    assert (found["points"][0]["amount"], found["points"][-1]["amount"]) == ("40", "60")
    [up] = get(ada, "/movers", days=7)["up"]
    assert (up["before"], up["amount"], up["fraction"]) == ("40", "60", "0.5")


def test_gain_counts_only_what_can_be_compared(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    binder = make_collection(ada)
    assert get(ada)["gain"] is None
    add(ada, binder, quantity=2, price="55", expenses="5", currency="USD")
    add(ada, binder)
    add(ada, binder, price="10", currency="ILS")
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"}, price="10", currency="USD")
    assert get(ada)["gain"] == {"amount": "80", "cost": "120", "copies": 2}


def test_small_sets_are_counted_together(ada: TestClient) -> None:
    binder = make_collection(ada)
    for number in range(10):
        add(ada, binder, {"set_code": f"T{number}", "set_name": f"Test {number}"})
    by_set = get(ada)["by_set"]
    assert (len(by_set), by_set[-1]["key"], by_set[-1]["copies"]) == (9, None, 2)
    assert [item["name"] for item in get(ada)["by_rarity"]] == ["R"]
    assert ada.get(URL).json()["total"] == 10


def test_a_part_of_the_collection(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("10")), replace(ZORO, quote=usd("50")))
    binder, box = make_collection(ada), make_collection(ada, "Box")
    add(ada, binder, quantity=2)
    add(ada, box, {"number": "OP01-001", "name": "Zoro"})
    add(ada, box, {"kind": "sealed", "number": "", "name": "Booster Box", "rarity": ""})
    later(10)
    publish(replace(PLAIN, quote=usd("15")), replace(ZORO, quote=usd("40")))

    assert get(ada, collection=box)["estimate_total"] == "40"
    assert get(ada, collection=box, state="sealed")["copies"] == 1
    assert get(ada, game="pokemon")["copies"] == 0
    assert get(ada, "/history", days=7, collection=binder)["points"][-1]["amount"] == "30"
    found = get(ada, "/movers", days=7, collection=box)
    assert (found["up"], [item["name"] for item in found["down"]]) == ([], ["Zoro"])
    assert ada.get(PORTFOLIO, params={"state": "lost"}).status_code == 422


EUROS = replace(ZORO, quote=Quote(Decimal(100), "EUR", None))


def test_prices_in_two_currencies_add_up(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    set_rates(date(2026, 3, 6), USD="1.25")
    publish(replace(PLAIN, quote=usd("10")), EUROS)
    binder = make_collection(ada)
    add(ada, binder, quantity=2)
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"})
    later(10)
    publish(replace(PLAIN, quote=usd("20")), replace(ZORO, quote=Quote(Decimal(200), "EUR", None)))

    found = get(ada)
    assert found["estimate_total"] == "290"
    for part in ("by_game", "by_collection", "by_set", "by_kind"):
        [only] = found[part]
        assert (only["copies"], only["priced"], only["amount"]) == (3, 3, "290")

    history = get(ada, "/history", days=7)
    assert (history["copies"], history["rate_day"]) == (3, "2026-03-06")
    assert (history["points"][0]["amount"], history["points"][-1]["amount"]) == ("145", "290")
    assert [
        (item["name"], item["before"], item["amount"]) for item in get(ada, "/movers", days=7)["up"]
    ] == [("Zoro", "125", "250"), ("Nami", "10", "20")]


def test_without_rates_only_one_currency_is_counted(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("10")), EUROS)
    ada.patch("/api/v1/me/preferences", json={"currency": "ILS"})
    binder = make_collection(ada)
    add(ada, binder)
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"}, quantity=2)
    later(10)

    assert get(ada)["estimate_total"] is None
    assert get(ada)["by_kind"][0]["amount"] is None
    history = get(ada, "/history", days=7)
    assert (history["currency"], history["copies"], history["priced"]) == ("EUR", 2, 3)


def test_values_in_two_currencies_are_sorted_together(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("110")), EUROS)
    binder = make_collection(ada)
    add(ada, binder, price="5", currency="USD")
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"})

    def names(**query: Any) -> list[str]:
        items = ada.get(URL, params=query).json()["items"]
        return [item["card"]["name"] for item in items]

    assert sorted(names(sort="value")) == ["Nami", "Zoro"]
    # 100 euros are 125 dollars.
    set_rates(date(2026, 3, 6), USD="1.25")
    assert names(sort="value", descending=True) == ["Zoro", "Nami"]
    assert names(sort="value", descending=False) == ["Nami", "Zoro"]
    assert (names(cost="known"), names(cost="missing")) == (["Nami"], ["Zoro"])


def test_the_list_says_how_prices_moved(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    def listed(**query: Any) -> list[Any]:
        response = ada.get(URL, params=query)
        assert response.status_code == 200, response.text
        return list(response.json()["items"])

    publish(replace(PLAIN, quote=usd("10")), replace(ZORO, quote=usd("50")))
    binder = make_collection(ada)
    add(ada, binder)
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"})
    add(ada, binder, {"artwork": "Parallel"})
    add(ada, binder, grading_company="PSA", grade="10")
    assert {item["movement"] for item in listed()} == {None}

    later(31)
    # The parallel gets its first price now, so there is nothing to compare it with.
    publish(
        replace(PLAIN, quote=usd("15")),
        replace(ZORO, quote=usd("40")),
        replace(PARALLEL, quote=usd("100")),
    )
    items = listed(sort="movement")
    assert [(item["movement"] or {}).get("fraction") for item in items] == [
        "0.5",
        "-0.2",
        None,
        None,
    ]
    assert items[0]["movement"] == {"days": 30, "before": "10", "fraction": "0.5"}
    order = [item["card"]["name"] for item in listed(sort="movement", descending=False)]
    assert order[:2] == ["Zoro", "Nami"]

    # In the currency of the estimate beside it.
    set_rates(date(2026, 3, 6), USD="1.25", ILS="5")
    assert ada.patch("/api/v1/me/preferences", json={"currency": "ILS"}).status_code == 200
    [first, *_] = listed(sort="movement")
    assert (first["estimate"]["amount"], first["estimate"]["currency"]) == ("60", "ILS")
    assert first["movement"] == {"days": 30, "before": "40", "fraction": "0.5"}


def test_old_prices_are_counted_and_found(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    def stale() -> tuple[int, int]:
        found = ada.get(URL, params={"price": "stale"}).json()["total"]
        return get(ada)["stale"], found

    publish(replace(PLAIN, quote=usd("10")), replace(ZORO, quote=usd("50")))
    binder = make_collection(ada)
    add(ada, binder, quantity=2)
    add(ada, binder, grading_company="PSA", grade="10")
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"})
    assert stale() == (0, 0)
    later(13)
    assert stale() == (0, 0)
    later(2)
    # Two raw copies. A graded one has no estimate that could be old.
    publish(replace(ZORO, quote=usd("50")))
    assert stale() == (2, 2)


def test_graded_cards_have_a_value_of_their_own(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("10")))
    binder = make_collection(ada)
    add(ada, binder)
    slab: dict[str, Any] = {"grading_company": "PSA", "grade": "10"}
    [card_id, _] = add(ada, binder, quantity=2, **slab).json()
    add(ada, binder, grading_company="BGS", grade="10")
    assert get(ada)["graded_holdings"] == {"valued": 0, "amount": "0"}

    # Two sales are too few for a value, and three far apart are not sure enough.
    for days, amount in enumerate(("50", "60", "61", "62", "70"), start=1):
        ada.post(f"{URL}/{card_id}/sales", json=sale(amount, days=days))
        found = get(ada)
        if days < 5:
            assert found["graded_holdings"]["valued"] == 0
    assert found["graded_holdings"] == {"valued": 2, "amount": "122"}
    # The total stays that of ungraded items.
    assert (found["estimate_total"], found["priced"], found["graded"]) == ("10", 1, 3)
