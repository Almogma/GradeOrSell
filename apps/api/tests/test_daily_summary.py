"""The daily summary: when it is due, what it says, and that it goes out once.

All prices are invented.
"""

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.modules.daily_summary import service
from gradeorsell.modules.daily_summary.rules import Seen, choose_moves, choose_picks, is_due
from gradeorsell.modules.daily_summary.values import (
    Contents,
    Moves,
    Pick,
    Picks,
    PriceMove,
    Updates,
)
from gradeorsell.modules.messaging import service as messaging
from gradeorsell.modules.messaging import texts
from gradeorsell.modules.notifications.models import Alert
from test_cards import NAMI, URL, add, make_collection
from test_messaging import MESSAGES, Browser, Web, destinations, web, workspace  # noqa: F401
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_sales import sale

SUMMARY = "/api/v1/daily-summary"
SETTINGS = "/api/v1/alerts/settings"
DAY = timedelta(days=1)


@pytest.fixture
def ada(register: Register) -> TestClient:
    """With the summary due at this very hour."""
    browser = register("ada@example.com")
    choose_hour(browser, utcnow().hour)
    return browser


def choose_hour(browser: TestClient, hour: int, **changes: Any) -> None:
    current = browser.get(SETTINGS).json()
    saved = browser.put(SETTINGS, json=current | {"summary_hour": hour} | changes)
    assert saved.status_code == 200, saved.text


def let_days_pass(engine: Engine, days: int) -> None:
    moved = {
        "price_snapshots": "observed_at",
        "price_products": "seen_at",
        "daily_summaries": "created_at",
    }
    with engine.begin() as connection:
        for table, column in moved.items():
            connection.execute(
                text(f"UPDATE {table} SET {column} = {column} - make_interval(days => :days)"),  # noqa: S608
                {"days": days},
            )
        connection.execute(text("UPDATE daily_summaries SET day = day - :days"), {"days": days})
        connection.execute(
            text("UPDATE message_destinations SET summary_day = summary_day - :days"),
            {"days": days},
        )


# --- Rules


@pytest.mark.parametrize(
    ("hour", "wanted", "due"),
    [(7, 8, False), (8, 8, True), (11, 8, True), (12, 8, False), (23, 22, True), (0, 22, False)],
)
def test_it_is_due_in_the_morning_only(hour: int, wanted: int, due: bool) -> None:
    assert is_due(datetime(2026, 1, 5, hour, 7, tzinfo=UTC), wanted) is due


def seen(
    number: int,
    before: str,
    now: str,
    *,
    copies: int = 1,
    age: int = 0,
    changes: dict[int, Decimal] | None = None,
) -> Seen:
    was, amount = Decimal(before), Decimal(now)
    move = PriceMove(
        card_id=UUID(int=number),
        copies=copies,
        before=was,
        amount=amount,
        fraction=amount / was - 1,
    )
    return Seen(move, amount, age, changes or {})


def numbers(moves: Sequence[PriceMove]) -> list[int]:
    return [move.card_id.int for move in moves]


def test_doubtful_prices_never_lead() -> None:
    found = choose_moves(
        [
            seen(1, "100", "110", copies=2),
            seen(2, "50", "45"),
            seen(3, "200", "230"),
            # Too small to tell, and still part of the total.
            seen(4, "100", "101"),
            seen(5, "1", "1.10"),
            # Doubled in a day, jumps within the month, fell by half in a quarter, not seen lately.
            seen(6, "100", "200"),
            seen(7, "100", "120", changes={30: Decimal("0.4")}),
            seen(8, "100", "90", changes={90: Decimal("-0.6")}),
            seen(9, "100", "95", age=20),
        ],
        Decimal(5),
        "USD",
    )
    assert numbers(found.up) == [3, 1]
    assert numbers(found.down) == [2]
    assert numbers(found.doubtful) == [6, 7, 8, 9]
    assert found.doubtful_count == 4
    assert found.change == Decimal("46.10")


def test_only_what_is_new_is_named() -> None:
    def picks(told: set[int] | None) -> Picks:
        return choose_picks(
            [3, 1, 3, 2],
            lambda number: UUID(int=number),
            None if told is None else {UUID(int=number) for number in told},
            lambda number: Pick(card_id=UUID(int=number), amount=Decimal(number)),
            "USD",
        )

    def named(told: set[int] | None) -> tuple[int, int | None, list[int]]:
        found = picks(told)
        return found.count, found.new, [item.card_id.int for item in found.items]

    assert named(None) == (3, None, [3, 1, 2])
    assert named({3, 7}) == (3, 2, [1, 2])
    assert named({1, 2, 3}) == (3, 0, [3, 1, 2])


# --- Wording


NOW = datetime(2026, 1, 5, 6, 7, tzinfo=UTC)


def contents(**changes: Any) -> Contents:
    nothing = Picks(currency="USD", count=0, new=0, items=[])
    moves = Moves(currency="USD", change=Decimal(0), up=[], down=[], doubtful=[], doubtful_count=0)
    return Contents(
        since=NOW - DAY, prices_from=None, moves=moves, grading=nothing, selling=nothing
    ).model_copy(update=changes)


def said(locale: str, found: Contents) -> tuple[str, list[str]]:
    names = {UUID(int=number): f"Card {number}" for number in range(1, 9)}
    message = texts.summary(locale, found, names, NOW, "")
    plain = str.maketrans("", "", "\N{LEFT-TO-RIGHT ISOLATE}\N{POP DIRECTIONAL ISOLATE}")
    return message.title.translate(plain), message.body.translate(plain).splitlines()


def test_what_the_message_says() -> None:
    full = contents(
        moves=choose_moves(
            [seen(1, "100", "110"), seen(2, "50", "45"), seen(6, "100", "200")],
            Decimal(5),
            "USD",
        ),
        selling=Picks(
            currency="USD",
            count=12,
            new=1,
            items=[Pick(card_id=UUID(int=3), amount=Decimal("41.5"))],
        ),
        grading=Picks(
            currency="USD",
            count=4,
            new=None,
            items=[Pick(card_id=UUID(int=4), amount=Decimal(80), grade="PSA 10")],
        ),
        updates=[Updates(kind="price", count=12), Updates(kind="advice", count=3)],
    )
    assert said("en", full) == (
        "Your cards: +5.00 USD since yesterday",
        [
            "▲ Card 1: +10%, now 110.00 USD",
            "▼ Card 2: -10%, now 45.00 USD",
            "Worth selling RAW: 12 (1 new): Card 3 (41.50 USD)",
            "Worth grading: 4: Card 4 (80.00 USD at PSA 10)",
            "Not counted, the price is in doubt: 1",
            "More in the application: RAW prices 12, changed recommendations 3",
        ],
    )
    title, lines = said("he", full)
    assert title == "הקלפים שלך: +5.00 USD מאז אתמול"
    assert len(lines) == 6


def test_a_quiet_day_and_old_prices() -> None:
    assert said("en", contents()) == ("Your cards: no price changes since yesterday", [])
    told_before = Picks(
        currency="USD", count=2, new=0, items=[Pick(card_id=UUID(int=1), amount=Decimal(9))]
    )
    later = contents(since=NOW - 3 * DAY, selling=told_before)
    assert said("en", later) == (
        "Your cards: no price changes since 2026-01-02",
        ["Worth selling RAW: 2 (none new)"],
    )
    # Without new prices, nobody knows that nothing changed.
    old = contents(prices_from=NOW - 2 * DAY)
    assert said("en", old) == ("Your cards today", ["No new prices since 2026-01-03."])


# --- The whole way


def test_a_summary_goes_out_once_a_day(
    ada: TestClient,
    web: Web,  # noqa: F811
    publish: Sync,  # noqa: F811
    settings: Settings,
    owner_engine: Engine,
) -> None:
    def morning() -> int:
        service.prepare(workspace(), settings)
        return messaging.send_summary(workspace(), settings)

    browser = Browser()
    ada.post(f"{MESSAGES}/browsers", json=browser.subscription())
    assert ada.get(SUMMARY).json() is None
    # Nothing has a price, so there is nothing to tell.
    binder = make_collection(ada)
    assert morning() == 0

    products = [
        replace(PLAIN, external_id=str(n), number=f"OP01-00{n}", quote=usd("100"))
        for n in (1, 2, 3)
    ]
    rising, jumping, done = products
    publish(*products)
    cards = [add(ada, binder, NAMI | {"number": item.number}).json()[0] for item in products]
    for _ in range(5):
        found = ada.post(f"{URL}/{cards[2]}/sales", json=sale("105", 1) | {"grade": "10"})
        assert found.status_code == 201, found.text
    let_days_pass(owner_engine, 2)
    publish(replace(rising, quote=usd("110")), replace(jumping, quote=usd("300")), done)

    # A price that moved a lot is an update. It is counted here, and sends no message of its own.
    details = {"before": "100", "amount": "300", "currency": "USD", "fraction": "2"}
    workspace_id = workspace()
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        session.add(
            Alert(
                workspace_id=workspace_id,
                kind="price",
                owned_card_id=UUID(cards[1]),
                details=details,
            )
        )
    assert messaging.send_alerts(workspace(), settings) == 0
    assert web.requests == []

    # A service that is down gets it an hour later, and only once.
    web.answers = lambda _: httpx2.Response(500)
    assert morning() == 0
    web.answers = lambda _: httpx2.Response(201)
    web.requests.clear()
    assert morning() == 1
    assert morning() == 0
    [request] = web.requests
    sent = browser.read(request.content)
    assert "+10.00 USD" in sent["title"]
    assert sent["url"] == "http://testserver/daily-summary"
    assert "OP01-001" in sent["body"]
    # The ordinary printing needs no name.
    assert "Standard" not in sent["body"]
    assert "OP01-002" not in sent["body"]
    assert "RAW prices 1" in sent["body"]

    body = ada.get(SUMMARY).json()
    [up] = body["moves"]["up"]
    assert (up["card"]["id"], up["before"], up["amount"]) == (cards[0], "100", "110")
    assert up["fraction"] == "0.1"
    [doubtful] = body["moves"]["doubtful"]
    assert doubtful["card"]["id"] == cards[1]
    assert body["prices_from"] is None
    assert {"kind": "price", "count": 1} in body["updates"]
    assert (body["selling"]["count"], body["selling"]["new"]) == (1, None)
    assert body["selling"]["items"][0]["card"]["id"] == cards[2]

    # The next day compares with this one, not with the price before it.
    let_days_pass(owner_engine, 1)
    publish(replace(rising, quote=usd("121")), replace(jumping, quote=usd("300")), done)
    assert morning() == 1
    body = ada.get(SUMMARY).json()
    assert [item["before"] for item in body["moves"]["up"]] == ["110"]
    assert body["moves"]["doubtful"] == []
    assert (body["selling"]["count"], body["selling"]["new"]) == (1, 0)

    # A card that is gone is left out of what was said about it.
    assert ada.post(f"{URL}/remove", json={"ids": [cards[0]]}).is_success
    assert ada.get(SUMMARY).json()["moves"]["up"] == []

    # The sources are silent, and the message says so.
    let_days_pass(owner_engine, 2)
    web.requests.clear()
    assert morning() == 1
    assert "No new prices since" in browser.read(web.requests[0].content)["body"]
    assert ada.get(SUMMARY).json()["prices_from"] is not None


def test_a_card_worth_grading_is_told(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    settings: Settings,
) -> None:
    publish(replace(PLAIN, quote=usd("20")))
    [card] = add(ada, make_collection(ada)).json()
    for grade, price in (("10", "900"), ("9", "400")):
        for _ in range(5):
            recorded = ada.post(f"{URL}/{card}/sales", json=sale(price, 1) | {"grade": grade})
            assert recorded.status_code == 201, recorded.text
    assert service.prepare(workspace(), settings)
    body = ada.get(SUMMARY).json()
    [pick] = body["grading"]["items"]
    assert (pick["card"]["id"], pick["grade"]) == (card, "PSA 10")
    assert Decimal(pick["amount"]) > 500
    assert body["selling"]["count"] == 0


def test_it_can_be_off_or_at_another_hour(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    settings: Settings,
) -> None:
    publish(replace(PLAIN, quote=usd("20")))
    add(ada, make_collection(ada))
    at = datetime.combine(utcnow().date(), datetime.min.time(), UTC) + timedelta(hours=6, minutes=7)

    choose_hour(ada, 8)
    assert not service.prepare(workspace(), settings, now=at)
    # The same moment is after eight in Jerusalem, in winter and in summer.
    ada.patch("/api/v1/me/preferences", json={"time_zone": "Asia/Jerusalem"})
    choose_hour(ada, 8, summary=False)
    assert not service.prepare(workspace(), settings, now=at)
    choose_hour(ada, 8, summary=True)
    assert service.prepare(workspace(), settings, now=at)
    assert not service.prepare(workspace(), settings, now=at)
    invalid = ada.get(SETTINGS).json() | {"summary_hour": 24}
    assert ada.put(SETTINGS, json=invalid).status_code == 422


def test_summaries_are_private(
    register: Register,
    ada: TestClient,
    publish: Sync,  # noqa: F811
    settings: Settings,
) -> None:
    publish(replace(PLAIN, quote=usd("20")))
    add(ada, make_collection(ada))
    assert service.prepare(workspace(), settings)
    assert register("bob@example.com").get(SUMMARY).json() is None
