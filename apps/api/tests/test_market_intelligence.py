"""The daily ranking and what a budget can buy, with an invented market."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select, text, update

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying.collect import collect
from gradeorsell.modules.buying.models import MarketCard
from gradeorsell.modules.intelligence import ranking, service
from gradeorsell.modules.intelligence.models import MarketRecord, MarketSignal
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot
from gradeorsell.worker.app import rank_the_market
from test_graded_sales import Source, source  # noqa: F401
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_worth_buying import market as to_grade  # noqa: F401

NAMES = ("Nami", "Zoro", "Luffy", "Robin", "Sanji", "Law", "Ace", "Shanks", "Yamato", "Kid")
SETS = 6


@pytest.fixture
def market(
    publish: Sync,  # noqa: F811
    owner_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """Sixty old cards. Those of the first characters rose, and cost less than cards like them."""
    monkeypatch.setattr(service, "IS_PAUSED", False)
    released = utcnow().date() - timedelta(days=700)
    publish(
        *(
            replace(
                PLAIN,
                external_id=f"{row}{column}:Foil",
                name=f"{name} ({row}{column:02})",
                number=f"OP0{column + 1}-0{row}0",
                set_name=f"Set {column}",
                set_code=f"OP0{column + 1}",
                rarity="Super Rare",
                finish="Foil",
                quote=replace(usd(str(30 + row + column)), low=Decimal(29 + row + column)),
                released_on=released,
            )
            for row, name in enumerate(NAMES)
            for column in range(SETS)
        )
    )
    now = utcnow()
    with session_scope() as session:
        for product in session.scalars(select(PriceProduct)):
            assert product.amount is not None
            before = product.amount / (Decimal("1.18") - Decimal(product.amount % 10) / 50)
            session.add_all(
                PriceSnapshot(
                    product_id=product.id,
                    observed_at=now - timedelta(days=days),
                    amount=before,
                    currency="USD",
                )
                for days in (400, 100, 31, 8)
            )
    yield
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE market_signals, market_records"))


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def ranked(now: datetime | None = None) -> str:
    with session_scope() as session:
        return ranking.refresh(session, get_settings(), now or utcnow())


def seen(browser: TestClient, **query: str) -> Any:
    response = browser.get("/api/v1/market-intelligence", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_before_the_first_ranking_nothing_is_recommended(market: None, ada: TestClient) -> None:
    found = seen(ada)
    assert (found["is_on"], found["ranked_on"]) == (True, None)
    assert found["chosen"] == found["opportunities"] == found["markets"] == []
    assert found["basket"]["left"] == found["budget"] == "500"


def test_a_budget_buys_whole_cards_with_all_costs(market: None, ada: TestClient) -> None:
    assert ranked() == "60 cards ranked"
    found = seen(ada, budget="200", risk="aggressive")
    [state] = found["markets"]
    assert (state["game"], state["language"], state["ranked"]) == ("one-piece", "en", 60)
    basket = found["basket"]
    assert found["chosen"]
    assert Decimal(basket["cost"]) + Decimal(basket["left"]) == 200
    assert sum(Decimal(card["cost"]) for card in found["chosen"]) == Decimal(basket["cost"])
    characters = [card["character"] for card in found["chosen"]]
    assert max(characters.count(name) for name in characters) <= 2
    best = found["opportunities"][0]
    # Shipping of a single card is part of what it costs.
    assert Decimal(best["cost"]) == Decimal(best["pay"]) + 5
    assert float(best["score"]) >= 80
    assert set(best["parts"]) == {"offers", "breadth", "character", "comparables"}
    assert Decimal(best["net"]["low"]) < 0 < Decimal(best["net"]["middle"])
    assert best["graded"] is None
    assert len(best["history"]) >= 2


def test_a_pause_withdraws_the_advice_and_nothing_else(
    market: None, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ranked()
    before = seen(ada, budget="5000")
    monkeypatch.setattr(service, "IS_PAUSED", True)
    found = seen(ada, budget="5000")
    assert before["chosen"]
    assert before["opportunities"]
    assert (before["is_paused"], found["is_paused"]) == (False, True)
    assert (found["chosen"], found["opportunities"], found["fitting"]) == ([], [], 0)
    assert found["basket"]["left"] == "5000"
    assert found["markets"][0]["worth"] == 0
    for same in ("ranked_on", "week", "month", "fallen", "grading", "ready", "records"):
        assert found[same] == before[same]


def test_money_is_kept_when_nothing_fits(market: None, ada: TestClient) -> None:
    ranked()
    small = seen(ada, budget="20")
    assert (small["chosen"], small["opportunities"], small["fitting"]) == ([], [], 0)
    assert small["basket"]["left"] == "20"
    # Over a quarter, costs were more than such cards brought.
    assert seen(ada, weeks="13", budget="5000")["chosen"] == []


def test_cards_that_mislead_are_ranked_and_never_chosen(market: None, ada: TestClient) -> None:
    ranked()
    before = {card["printing"]["id"] for card in seen(ada, budget="5000")["opportunities"]}
    assert before
    with session_scope() as session:
        first, second, third, *others = before
        for product, times in ((second, 2), (third, None)):
            session.execute(
                update(PriceProduct)
                .where(PriceProduct.id == product)
                .values(low=PriceProduct.amount * times if times else None)
            )
        session.execute(
            update(MarketSignal).where(MarketSignal.product_id == first).values(jumped=True)
        )
        session.execute(
            update(PriceProduct)
            .where(PriceProduct.id.in_(others))
            .values(sold=PriceProduct.amount / 3)
        )
    found = seen(ada, budget="5000")
    assert before.isdisjoint(card["printing"]["id"] for card in found["opportunities"])
    assert found["markets"][0]["ranked"] == 60


def test_the_amounts_are_in_the_currency_of_the_user(
    market: None, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ranked()
    dollars = seen(ada, budget="200")
    monkeypatch.setattr("gradeorsell.modules.buying.service.dollar_rate", lambda *_: Decimal(2))
    doubled = seen(ada, budget="400")
    assert [card["printing"] for card in doubled["chosen"]] == [
        card["printing"] for card in dollars["chosen"]
    ]
    assert Decimal(doubled["basket"]["cost"]) == 2 * Decimal(dollars["basket"]["cost"])


def test_the_first_ranking_of_a_month_is_kept_and_judged_later(
    market: None, ada: TestClient
) -> None:
    now = utcnow()
    ranked(now)
    ranked(now)
    with session_scope() as session:
        assert session.scalar(select(func.count()).select_from(MarketRecord)) == 60
        # As if it was made two months ago, and all prices doubled since.
        session.execute(
            update(MarketRecord).values(
                ranked_on=now.date() - timedelta(days=60), price=MarketRecord.price / 2
            )
        )
    [record] = seen(ada)["records"]
    assert (record["cards"], record["high"], record["all"]) == (60, "1", "1")
    with session_scope() as session:
        session.execute(delete(MarketRecord))
    ranked(now)
    assert seen(ada)["records"] == []


def test_new_cards_and_cards_without_a_price_are_left_out(market: None) -> None:
    with session_scope() as session:
        one, two = session.scalars(select(PriceProduct).limit(2))
        one.released_on = utcnow().date() - timedelta(days=90)
        two.amount = None
    assert ranked() == "58 cards ranked"


def test_the_worker_ranks_once_for_each_part_of_a_day(market: None, ada: TestClient) -> None:
    rank_the_market()
    assert seen(ada)["ranked_on"] == date.isoformat(utcnow().date())
    with session_scope() as session:
        session.execute(delete(MarketSignal))
    rank_the_market()
    assert seen(ada)["ranked_on"] is None


@pytest.mark.parametrize("query", ["budget=0", "budget=-5", "risk=wild", "weeks=4", "budget=x"])
def test_unusual_questions_are_refused(ada: TestClient, query: str) -> None:
    assert ada.get(f"/api/v1/market-intelligence?{query}").status_code == 422


def test_it_needs_a_sign_in(client: TestClient) -> None:
    assert client.get("/api/v1/market-intelligence").status_code == 401


def test_cards_to_grade_need_a_sure_price_and_an_average_that_pays(
    to_grade: Source,  # noqa: F811
    ada: TestClient,
) -> None:
    collect(get_redis())
    [row] = seen(ada)["grading"]
    assert row["graded"]["caution"] is None
    assert Decimal(row["graded"]["average"]) > 0
    assert Decimal(row["graded"]["if_lower"]) < 0
    # The copy costs less than that, and its grading does not.
    assert seen(ada, budget="30")["grading"] == []
    to_grade.sales["10"] = to_grade.sales["10"][:3]
    with session_scope() as session:
        session.execute(update(MarketCard).values(checked_at=None))
    collect(get_redis())
    assert seen(ada)["grading"] == []
