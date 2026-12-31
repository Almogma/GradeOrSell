"""Weekly shadow portfolios in the database, with the invented market of the ranking."""

from collections.abc import Iterator
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select, text, update
from sqlalchemy.exc import IntegrityError

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.modules.intelligence import laboratory, ranking, shadow_report, shadow_trading
from gradeorsell.modules.intelligence.models import (
    MarketSignal,
    ShadowCandidate,
    ShadowLook,
    ShadowMark,
    ShadowPortfolio,
    ShadowResult,
    ShadowRound,
)
from gradeorsell.modules.intelligence.registry import versions
from gradeorsell.modules.intelligence.shadow import BUDGETS, STRATEGIES, Strategy
from gradeorsell.modules.market_sales.service import keep
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.worker.app import app, rank_the_market
from test_engine_lists import VALUE, assessed
from test_market_intelligence import ada, market, ranked, sold  # noqa: F401
from test_pricing import publish  # noqa: F401

TABLES = "results", "marks", "looks", "portfolios", "candidates", "rounds"


@pytest.fixture(autouse=True)
def clean(market: None, owner_engine: Engine) -> Iterator[None]:  # noqa: F811
    yield
    with owner_engine.begin() as connection:
        names = ", ".join(f"shadow_{name}" for name in TABLES)
        connection.execute(text(f"TRUNCATE {names}"))


@pytest.fixture
def at_once() -> Iterator[None]:
    """A task that starts another one runs it here."""
    app.conf.update(task_always_eager=True, task_eager_propagates=True)
    yield
    app.conf.update(task_always_eager=False, task_eager_propagates=False)


def go(now: datetime) -> str:
    """The prices of this day come, unless a test says otherwise."""
    with session_scope() as session:
        return shadow_trading.run(session, get_settings(), now)


def prices(now: datetime, factor: str = "1") -> None:
    with session_scope() as session:
        session.execute(
            update(PriceProduct).values(
                seen_at=now,
                amount=PriceProduct.amount * Decimal(factor),
                low=PriceProduct.low * Decimal(factor),
            )
        )


def count(kind: type[Any]) -> int:
    with session_scope() as session:
        return session.scalar(select(func.count()).select_from(kind)) or 0


def shown(browser: TestClient, **query: str) -> Any:
    response = browser.get("/api/v1/market-intelligence/shadow", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def record(report: Any, strategy: str, **which: Any) -> Any:
    wanted = {"strategy": strategy, "is_replay": False, **which}
    [found] = [one for one in report["records"] if wanted.items() <= one.items()]
    return found


def test_a_round_a_week_with_every_strategy_and_budget() -> None:
    now = utcnow()
    assert go(now) == "0 looks"  # Nothing is ranked yet.
    ranked(now)
    assert go(now) == "a new round, 0 looks"
    assert (count(ShadowRound), count(ShadowCandidate)) == (1, 60)
    assert count(ShadowPortfolio) == len(STRATEGIES) * len(BUDGETS)
    assert go(now) == "0 looks"
    for days, rounds in ((6, 1), (7, 2)):
        later = now + timedelta(days=days)
        prices(later)
        ranked(later)
        go(later)
        assert count(ShadowRound) == rounds


def test_a_portfolio_keeps_what_was_known_when_it_was_made() -> None:
    now = utcnow()
    ranked(now)
    go(now)
    with session_scope() as session:
        [kept] = session.scalars(select(ShadowRound)).all()
        assert Decimal(kept.costs["shipping"]) == 5
        assert Decimal(kept.costs["selling_fixed"]) == Decimal("5.40")
        assert kept.versions == versions()
        # Without raw sales nothing passes the gates, and the strategies that need them keep money.
        assert (kept.considered, kept.closed["price"]) == (60, 60)
        portfolios = {
            one.strategy: one
            for one in session.scalars(select(ShadowPortfolio).where(ShadowPortfolio.budget == 500))
        }
        assert portfolios["undervalued"].cards == portfolios["cash"].cards == []
        assert not portfolios["long_term"].is_replay
        [first, *_] = portfolios["long_term"].cards
        facts = session.get_one(ShadowCandidate, (kept.made_on, first["id"])).facts
        product = session.get_one(PriceProduct, first["id"])
        score = session.get_one(MarketSignal, first["id"]).score
        assert facts["score"] == float(score) >= 80
        assert Decimal(facts["pay"]) == product.amount
        assert Decimal(facts["cost"]) == Decimal(first["cost"]) == (product.amount or 0) + 5
        assert facts["seen"]["low"] == str(product.low)
        assert facts["seen"]["closed"]["price"] == "no_sales"


@pytest.mark.parametrize(
    "table",
    [ShadowRound, ShadowCandidate, ShadowPortfolio, ShadowLook, ShadowMark, ShadowResult],
)
def test_nothing_of_a_shadow_portfolio_can_be_changed(table: Any) -> None:
    now = utcnow()
    ranked(now)
    go(now)
    for days in (1, 7):
        prices(now + timedelta(days=days))
        go(now + timedelta(days=days))
    assert count(table)
    column = next(iter(table.__table__.columns))
    for change in (update(table).values({column.name: column}), delete(table)):
        with pytest.raises(IntegrityError, match="never changed"), session_scope() as session:
            session.execute(change)


def test_a_result_comes_only_when_its_days_have_passed(ada: TestClient) -> None:  # noqa: F811
    now = utcnow()
    ranked(now)
    go(now)
    started = shown(ada)
    assert (started["rounds"], started["bought_on"], started["purchases"]) == (1, None, [])
    assert all(one["performances"] == [] for one in started["records"])
    assert started["horizons"][0] == {
        "days": 7,
        "rounds": 0,
        "missed": 0,
        "first_on": str(now.date() + timedelta(days=7)),
    }
    prices(now + timedelta(days=1))
    assert go(now + timedelta(days=1)) == "1 looks"
    assert count(ShadowResult) == 0
    # What it bought is known now. Until the week is over somebody could take it for advice.
    assert (shown(ada)["bought_on"], shown(ada)["purchases"]) == (None, [])
    week = now + timedelta(days=7)
    prices(week, "2")
    assert go(week) == "1 looks"
    assert go(week) == "0 looks"
    found = shown(ada, budget="500", strategy="long_term")
    [seven] = record(found, "long_term")["performances"]
    assert (seven["days"], seven["portfolios"], seven["is_enough"]) == (7, 1, False)
    # The prices doubled: the market price says more than anybody can take home.
    assert Decimal(seven["marked"]) > Decimal(seven["net"]) > 0
    [cash] = record(found, "cash")["performances"]
    assert (cash["net"], cash["used"], cash["lost"]) == ("0", "0", None)
    [average] = record(found, "benchmark")["performances"]
    assert (average["bought"], average["ahead"]) == (60, "0")
    whole = Decimal(average["net"]) * Decimal(seven["used"])
    assert Decimal(seven["ahead"]) == pytest.approx(
        Decimal(seven["net"]) - whole, abs=Decimal("0.0001")
    )
    # Cards that would still be at the grading company have no result.
    assert record(found, "grading_open")["performances"] == []


def test_the_cards_are_shown_after_a_week_with_what_became_of_the_purchase(
    ada: TestClient,  # noqa: F811
) -> None:
    then = utcnow() - timedelta(days=7)
    prices(then)
    ranked(then)
    go(then)
    with session_scope() as session:
        [cards] = session.scalars(
            select(ShadowPortfolio.cards).where(
                ShadowPortfolio.strategy == "long_term", ShadowPortfolio.budget == 500
            )
        )
        gone, dearer, *_ = [card["id"] for card in cards]
        session.execute(update(PriceProduct).where(PriceProduct.id == gone).values(low=None))
        session.execute(
            update(PriceProduct)
            .where(PriceProduct.id == dearer)
            .values(low=PriceProduct.amount * 2)
        )
    prices(then + timedelta(days=1))
    go(then + timedelta(days=1))
    found = shown(ada, strategy="long_term", budget="500")
    assert found["bought_on"] == str(then.date())
    assert [one["outcome"] for one in found["purchases"]][:3] == ["gone", "dearer", "bought"]
    assert [one["id"] for one in found["purchases"]] == [card["id"] for card in cards]
    assert found["purchases"][0]["paid"] is None
    assert Decimal(found["purchases"][2]["paid"]) > 0


def test_a_look_that_came_too_late_or_without_prices_is_not_made(
    ada: TestClient,  # noqa: F811
) -> None:
    now = utcnow() - timedelta(days=20)
    prices(now)
    ranked(now)
    go(now)
    # The source gave nothing for five days, so no card has a price of today.
    assert go(now + timedelta(days=4)) == "0 looks"
    prices(now + timedelta(days=5))
    assert go(now + timedelta(days=5)) == "0 looks"
    prices(now + timedelta(days=10))
    assert go(now + timedelta(days=10)) == "1 looks"
    assert count(ShadowResult) == 0
    [week, *_] = shown(ada)["horizons"]
    assert (week["rounds"], week["missed"]) == (0, 1)


def test_a_card_that_vanished_stays_in_the_record() -> None:
    now = utcnow()
    ranked(now)
    go(now)
    prices(now + timedelta(days=1))
    go(now + timedelta(days=1))
    with session_scope() as session:
        gone = session.scalars(select(ShadowCandidate.product_id).limit(1)).one()
        session.execute(delete(PriceProduct).where(PriceProduct.id == gone))
    prices(now + timedelta(days=7))
    go(now + timedelta(days=7))
    assert count(ShadowCandidate) == 60
    with session_scope() as session:
        mark = session.get_one(ShadowMark, (now.date(), 7, gone))
        assert (mark.price, mark.pay, mark.graded) == (None, None, None)


def test_another_version_chooses_from_what_was_known_and_is_shown_apart(
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = utcnow() - timedelta(days=8)
    prices(now)
    ranked(now)
    go(now)
    for days in (1, 7):
        prices(now + timedelta(days=days), "1.5")
        go(now + timedelta(days=days))
    before = shown(ada)

    def cheapest(cards: Any, _: Any) -> Any:
        return sorted(cards, key=lambda card: (card.pay, card.key))

    monkeypatch.setitem(STRATEGIES, "long_term", Strategy(2, cheapest))
    prices(now + timedelta(days=8))
    go(now + timedelta(days=8))
    after = shown(ada)
    assert record(after, "long_term", version=1) == {
        **record(before, "long_term", version=1),
        "is_in_use": False,
        "holds": None,
    }
    replay = record(after, "long_term", version=2, is_replay=True)
    assert (replay["rounds"], len(replay["performances"])) == (1, 1)
    assert replay["cards"] > record(after, "long_term", version=1)["cards"] - 5


def test_graded_cards_are_asked_about_before_they_are_looked_at() -> None:
    now = utcnow()
    with session_scope() as session:
        session.add(
            ShadowRound(
                made_on=now.date(), made_at=now, versions={}, costs={}, considered=1, closed={}
            )
        )
        session.flush()
        for name, key in (("grading_open", UUID(int=1)), ("random", UUID(int=2))):
            session.add(
                ShadowPortfolio(
                    made_on=now.date(),
                    strategy=name,
                    version=1,
                    budget=500,
                    is_replay=False,
                    cards=[{"id": str(key), "cost": "1"}],
                )
            )
    with session_scope() as session:
        found = [
            shadow_trading.to_look_up(session, now.date() + timedelta(days))
            for days in (7, 30, 90, 100, 172, 173, 183, 184, 358)
        ]
    sent = [UUID(int=1)]
    assert found == [[], [], [], [], [], sent, sent, [], sent]


def test_the_worker_keeps_them_after_each_ranking(at_once: None) -> None:
    rank_the_market()
    assert count(ShadowRound) == 1
    rank_the_market()
    assert count(ShadowRound) == 1


def test_without_a_source_nothing_is_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shadow_trading, "near_mint_source", lambda _: None)
    assert go(utcnow()) == "no source is on"
    assert count(ShadowRound) == 0


def test_only_offered_budgets_can_be_asked_for(ada: TestClient) -> None:  # noqa: F811
    assert ada.get("/api/v1/market-intelligence/shadow", params={"budget": 501}).status_code == 422
    assert shadow_report.SHOWN_AFTER == 7
    assert ranking.JOB != shadow_trading.JOB


def test_a_price_that_the_source_gave_days_ago_is_no_price_of_the_day(
    ada: TestClient,  # noqa: F811
) -> None:
    now = utcnow()
    ranked(now)
    go(now)
    later = now + timedelta(days=7)
    prices(later)
    with session_scope() as session:
        product = session.scalars(select(PriceProduct).order_by(PriceProduct.id)).first()
        assert product
        product.seen_at = now
        silent = product.id
    assert go(later) == "1 looks"
    with session_scope() as session:
        marks = session.scalars(select(ShadowMark).where(ShadowMark.days == 7)).all()
        assert len(marks) == 60
        assert [mark.product_id for mark in marks if mark.price is None] == [silent]


def test_a_price_that_the_sales_contradict_is_never_written_down() -> None:
    now = utcnow()
    ranked(now)
    go(now)
    prices(now + timedelta(days=1))
    with session_scope() as session:
        product = session.scalars(select(PriceProduct).order_by(PriceProduct.id).limit(1)).one()
        keep(session, "pokeinvest", sold(product, "0.5"), now)
        doubted = product.id
    assert go(now + timedelta(days=1)) == "1 looks"
    with session_scope() as session:
        marks = session.scalars(select(ShadowMark)).all()
        assert [mark.product_id for mark in marks if mark.price is None] == [doubted]


def test_the_margin_is_what_a_careful_sale_leaves() -> None:
    route = shadow_trading.standard_buyer().route
    offered = assessed()
    offered.product.low, offered.product.seen_at = Decimal(58), utcnow()
    facts = shadow_trading.facts_of(offered, route)
    low, cost = route.resale(VALUE.low), Decimal(facts["cost"])
    assert VALUE.low < VALUE.amount
    assert Decimal(facts["margin"]) == pytest.approx((low - cost) / cost, abs=Decimal("0.0001"))


def test_chance_draws_other_cards_every_week() -> None:
    now = utcnow()
    for days in (0, 7):
        prices(now + timedelta(days=days))
        ranked(now + timedelta(days=days))
        go(now + timedelta(days=days))
    with session_scope() as session:
        drawn = session.scalars(
            select(ShadowPortfolio.cards).where(
                ShadowPortfolio.strategy == "random", ShadowPortfolio.budget == 1000
            )
        ).all()
        first, second = ([card["id"] for card in cards] for cards in drawn)
        assert len(first) > 5
        assert first != second


def test_results_by_older_rules_are_not_mixed_in(
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = utcnow() - timedelta(days=7)
    for days in (0, 1, 7):
        prices(now + timedelta(days=days))
        if not days:
            ranked(now)
        go(now + timedelta(days=days))
    assert record(shown(ada), "long_term")["performances"]
    monkeypatch.setattr(laboratory, "VERSION", laboratory.VERSION + 1)
    assert record(shown(ada), "long_term")["performances"] == []


def test_the_deepest_fall_of_all_portfolios_is_shown() -> None:
    rows = [
        ShadowResult(made_on=date(2027, 1, day), net=Decimal(net))
        for day, net in ((4, "-0.1"), (11, "-0.4"), (18, "0.2"))
    ]
    assert shadow_report._deepest(rows) == Decimal("0.4")
    assert shadow_report._deepest([]) is None
