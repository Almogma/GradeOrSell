"""Whether somebody notices that prices stopped, work failed or a ranking makes no sense."""

import contextlib
from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, select, text, update
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.queue import QUEUE
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.intelligence import monitoring, ranking, shadow_trading
from gradeorsell.modules.intelligence.models import MarketHeat, MarketRanking, MarketSignal
from gradeorsell.modules.intelligence.watching import is_unusual, state_of
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.pricing.service import SYNC_JOB
from gradeorsell.modules.system.jobs import run_once
from gradeorsell.modules.system.models import JobRun
from test_market_intelligence import ada, market, ranked, seen  # noqa: F401
from test_notifications import alerts, check
from test_pricing import publish  # noqa: F401

NOW = utcnow()
DAY = timedelta(days=1)


@pytest.mark.parametrize(
    ("kept", "ranked_now", "unusual"),
    [
        ("0.35", 1000, False),
        ("0.3", 750, False),
        ("0.29", 1000, True),
        ("0.9", 749, True),
        ("0.9", 5000, False),
    ],
)
def test_a_ranking_is_unusual_beyond_everything_seen_in_the_past(
    kept: str, ranked_now: int, unusual: bool
) -> None:
    assert is_unusual(Decimal(kept), ranked_now, 1000) is unusual


@pytest.mark.parametrize(
    ("is_on", "last_run", "last_success", "has_failed", "state"),
    [
        (False, 9, 9, True, "off"),
        (True, None, None, False, "waiting"),
        # The first one runs right now.
        (True, 0, None, False, "waiting"),
        (True, 0, None, True, "failing"),
        (True, 1, 1, False, "good"),
        # One failure after a success is no news yet.
        (True, 0, 1, True, "good"),
        (True, 0, 3, True, "failing"),
        (True, 3, 3, False, "late"),
    ],
)
def test_the_state_of_a_job(
    is_on: bool, last_run: int | None, last_success: int | None, has_failed: bool, state: str
) -> None:
    def ago(days: int | None) -> Any:
        return None if days is None else NOW - days * DAY

    assert (
        state_of(
            is_on=is_on,
            last_run=ago(last_run),
            last_success=ago(last_success),
            has_failed=has_failed,
            late_after=2 * DAY,
            now=NOW,
        )
        == state
    )


@pytest.fixture
def admin(ada: TestClient, owner_engine: Engine) -> TestClient:  # noqa: F811
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))
    return ada


@pytest.fixture
def queue() -> Iterator[None]:
    yield
    get_redis().delete(QUEUE)


def health(browser: TestClient) -> Any:
    response = browser.get("/api/v1/market-intelligence/health")
    assert response.status_code == 200, response.text
    return response.json()


def one_piece(found: Any) -> Any:
    """The others have no cards."""
    [found_one] = [one for one in found["markets"] if one["considered"]]
    return found_one


def ran(job: str, *, days_ago: int, works: bool = True) -> None:
    key = f"{days_ago}-{works}"

    def work(_: Session) -> str:
        if not works:
            raise ValueError
        return "done"

    with contextlib.suppress(ValueError):
        run_once(job, key, work)
    then = utcnow() - days_ago * DAY
    with session_scope() as session:
        session.execute(
            update(JobRun)
            .where(JobRun.idempotency_key == f"{job}:{key}")
            .values(started_at=then, finished_at=then)
        )


def turned_around(engine: Engine, high: int = 20) -> None:
    """The ranking of today, moved to the day before, with other cards on top."""
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM market_signals"))
        connection.execute(
            text(
                "UPDATE market_rankings SET ranked_on = ranked_on - 1, high = (SELECT "
                "jsonb_agg(id::text) FROM (SELECT id FROM price_products ORDER BY amount "
                "DESC LIMIT :high) AS dearest) WHERE ranked > 0"
            ),
            {"high": high},
        )


def test_a_ranking_is_compared_with_the_one_before(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ranking, "FEWEST_HIGH", 5)
    ranked(utcnow() - DAY)
    ranked()
    one = one_piece(health(ada))
    assert (one["kept"], one["is_unusual"]) == ("1", False)
    assert one["compared_on"] == str(utcnow().date() - DAY)
    assert (one["ranked"], one["game"], one["language"]) == (60, "one-piece", "en")


def test_too_few_high_cards_are_not_compared(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
    owner_engine: Engine,
) -> None:
    """R5-01: of a dozen cards half can change places in any week."""
    ranked()
    turned_around(owner_engine, high=19)
    ranked()
    one = one_piece(health(ada))
    assert (one["kept"], one["is_unusual"]) == (None, False)


def test_prices_are_late_after_two_days(admin: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(monitoring, "near_mint_source", lambda _: object())
    for days, state in ((3, "late"), (1, "good")):
        ran(SYNC_JOB, days_ago=days)
        jobs = health(admin)["workers"]["jobs"]
        assert next(job["state"] for job in jobs if job["worker"] == "prices") == state


def test_after_an_unusual_change_nothing_of_the_market_is_recommended(
    market: None,  # noqa: F811
    admin: TestClient,
    owner_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ranking, "FEWEST_HIGH", 5)
    ranked()
    assert "risk" not in health(admin)["trust"]["closed"]
    turned_around(owner_engine)
    ranked()
    found = health(admin)
    one = one_piece(found)
    assert one["is_unusual"], one
    trust = found["trust"]
    assert trust["closed"]["risk"] == trust["cards"] == 60
    shown = trust["suspicious"]
    assert {card["reason"] for card in shown} == {"unusual_ranking"}
    # "OP06-090" costs 30 + 9 + 5.
    numbers = [card["printing"]["number"] for card in shown]
    prices = [29 + int(number[3]) + int(number[-2]) for number in numbers]
    assert (prices[0], prices) == (44, sorted(prices, reverse=True))
    assert len(shown) == 20
    assert one_piece(seen(admin))["is_unusual"]

    assert check() == 1
    assert check() == 0
    [alert] = alerts(admin, kind="health")
    today = str(utcnow().date())
    assert alert["health"] == {
        "problem": "unusual_ranking",
        "subject": "one-piece en",
        "since": today,
    }
    assert alert["card"] is None

    # The next day agrees with this one, so the new order is how the market is now.
    ranked(utcnow() + DAY)
    found = health(admin)
    assert not one_piece(found)["is_unusual"]
    assert "risk" not in found["trust"]["closed"]


def test_a_ranking_with_a_quarter_of_its_cards_gone_is_unusual(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ranking, "FEWEST_HIGH", 1)
    ranked(utcnow() - DAY)
    with session_scope() as session:
        some = session.scalars(
            select(MarketSignal.product_id).order_by(MarketSignal.score).limit(16)
        ).all()
        session.execute(delete(MarketSignal))
        session.execute(
            update(PriceProduct).where(PriceProduct.id.in_(some)).values(currency="EUR")
        )
    ranked()
    one = one_piece(health(ada))
    assert (one["ranked"], one["is_unusual"]) == (44, True)


def test_only_an_administrator_sees_the_services(ada: TestClient) -> None:  # noqa: F811
    found = health(ada)
    assert found["workers"] is None
    assert found["markets"] == []
    assert {one["engine"] for one in found["research"]} >= {"valuation", "heat", "grading"}


def test_work_that_fails_for_days_is_told_once(
    admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def shadow() -> Any:
        return next(job for job in health(admin)["workers"]["jobs"] if job["worker"] == "shadow")

    settings = get_settings().model_copy(update={"near_mint_source": "tcgcsv"})
    monkeypatch.setattr(monitoring, "near_mint_source", lambda _: settings)
    assert shadow()["state"] == "waiting"
    ran(shadow_trading.JOB, days_ago=1)
    ran(shadow_trading.JOB, days_ago=0, works=False)
    assert (shadow()["state"], shadow()["failures"]) == ("good", 1)
    assert check() == 0
    with session_scope() as session:
        session.execute(delete(JobRun))
    ran(shadow_trading.JOB, days_ago=4)
    assert shadow()["state"] == "late"
    ran(shadow_trading.JOB, days_ago=0, works=False)
    assert shadow()["state"] == "failing"
    assert check() == 1
    assert check() == 0
    [alert] = alerts(admin, kind="health")
    assert alert["health"] == {
        "problem": "job",
        "subject": "shadow",
        "since": str(utcnow().date() - 4 * DAY),
    }


def test_work_that_piles_up_is_told(admin: TestClient, queue: None) -> None:
    get_redis().rpush(QUEUE, *range(monitoring.LONG_QUEUE))
    assert not health(admin)["workers"]["is_queue_long"]
    assert check() == 0
    get_redis().rpush(QUEUE, "one more")
    workers = health(admin)["workers"]
    assert (workers["queue"], workers["is_queue_long"]) == (monitoring.LONG_QUEUE + 1, True)
    assert check() == 1
    [alert] = alerts(admin, kind="health")
    assert alert["health"]["problem"] == "queue"


def test_data_that_contradicts_itself_is_told(
    market: None,  # noqa: F811
    admin: TestClient,
) -> None:
    def checks() -> dict[str, int]:
        return {one["check"]: one["count"] for one in health(admin)["workers"]["checks"]}

    ranked()
    assert set(checks().values()) == {0}
    assert check() == 0
    with session_scope() as session:
        some = session.scalars(select(MarketSignal.product_id).limit(3)).all()
        session.execute(
            update(PriceProduct).where(PriceProduct.id.in_(some[:2])).values(fault="stale")
        )
        session.execute(
            update(PriceProduct)
            .where(PriceProduct.id == some[2])
            .values(seen_at=utcnow() + 3 * DAY)
        )
        session.execute(update(MarketRanking).values(ranked=61))
    assert checks() == {
        "ranked_without_ranking": 0,
        "ranked_with_fault": 2,
        "counts_differ": 1,
        "from_the_future": 1,
    }
    assert check() == 3
    assert check() == 0
    with session_scope() as session:
        session.execute(delete(MarketRanking))
    assert checks()["ranked_without_ranking"] == 60


def test_somebody_who_runs_no_server_is_not_told(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    ranked()
    with session_scope() as session:
        session.execute(update(MarketRanking).values(ranked=61, is_unusual=True))
    assert check() == 0


def test_moves_that_nobody_measured_lately_are_not_shown(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    def shown() -> int:
        found = seen(ada)
        return sum(len(one["cards"]) for one in found["movers"]) + len(found["characters"])

    ranked()
    assert shown() > 0
    for days, is_there in ((3, True), (4, False)):
        with session_scope() as session:
            session.execute(update(MarketHeat).values(measured_on=utcnow().date() - days * DAY))
        assert (shown() > 0) is is_there


def test_a_market_says_how_much_of_it_still_moves(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    ranked()
    one = one_piece(health(ada))
    assert Decimal(one["moved"]) == 1
    assert date.fromisoformat(one["priced_on"]) == utcnow().date()
