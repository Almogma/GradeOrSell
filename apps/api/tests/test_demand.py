"""How often graded cards sell. Every card and number is invented."""

from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying import collect
from gradeorsell.modules.buying.demand import Demand, Turnover, change_against, demand_of
from gradeorsell.modules.buying.models import MarketCard
from gradeorsell.modules.graded_sales.assetra import Assetra
from gradeorsell.modules.graded_sales.source import Month
from gradeorsell.modules.intelligence import service
from gradeorsell.modules.intelligence.characters import Card, followings
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.worker.app import look_for_cards_to_buy
from test_graded_sales import Source, sold, source  # noqa: F401
from test_market_intelligence import NAMES, SETS, market, ranked, seen  # noqa: F401
from test_pricing import Sync, publish  # noqa: F401
from test_worth_buying import listed, spec

TODAY = date(2027, 1, 15)
SINCE = date(2026, 6, 1)


def months(*sales: int, first: int = 7) -> tuple[Month, ...]:
    """From July 2026 on."""
    return tuple(
        Month(f"{2026 + (first + n - 1) // 12}-{(first + n - 1) % 12 + 1:02}", Decimal(9), count)
        for n, count in enumerate(sales)
    )


@pytest.mark.parametrize(
    ("quarter", "pace"), [(40, "often"), (13, "often"), (12, "steady"), (3, "steady")]
)
def test_how_often_a_card_sells(quarter: int, pace: str) -> None:
    found = demand_of({"10": quarter - 1, "9": 1}, (), TODAY, SINCE)
    assert found
    assert (found.quarter, found.pace, found.turnover) == (quarter, pace, None)


def test_a_card_that_hardly_sells_is_not_one_that_nobody_counted() -> None:
    assert demand_of({}, (), TODAY, SINCE) is None
    none = demand_of({"10": 0}, (), TODAY, SINCE)
    one = demand_of({"10": 1}, (), TODAY, SINCE)
    assert none
    assert one
    assert (none.pace, one.pace) == ("hardly", "seldom")


def test_whole_months_are_compared() -> None:
    # The month that runs has only half of its sales yet.
    found = demand_of({"10": 9}, months(1, 2, 3, 4, 5, 6, 99), TODAY, SINCE)
    assert found
    assert found.turnover == Turnover(recent=15, before=6)
    # A month without a sale is missing in the list.
    gap = demand_of({"10": 9}, months(4, 5, 6, first=10), TODAY, SINCE)
    assert gap
    assert gap.turnover == Turnover(15, 0)


def test_the_first_months_of_the_source_are_no_growth() -> None:
    found = demand_of({"10": 9}, months(0, 0, 0, 4, 5, 6), TODAY, date(2026, 8, 1))
    assert found
    assert found.turnover is None


def test_a_change_is_against_the_whole_market() -> None:
    market_of = Demand(0, Turnover(50, 100))
    # It sold as often as before while all others sold half as often.
    assert change_against(Demand(0, Turnover(20, 20)), market_of) == 1
    assert change_against(Demand(0, Turnover(10, 20)), market_of) == 0
    assert change_against(Demand(0, Turnover(20, 9)), market_of) is None
    assert change_against(Demand(0, None), market_of) is None


def test_characters_are_counted_over_their_cards() -> None:
    def cards(name: str, count: int, *turnover: int) -> list[Card]:
        demand = Demand(5, Turnover(*turnover))
        return [Card("one-piece", f"{name} ({n:03})", demand) for n in range(count)]

    found = followings(
        [
            *cards("Nami", 3, 20, 10),
            *cards("Zoro", 3, 10, 20),
            *cards("Usopp", 2, 9, 9),
            *cards("DON!! Card", 5, 9, 9),
        ]
    )
    assert set(found) == {("one-piece", "nami"), ("one-piece", "roronoa zoro")}
    nami = found["one-piece", "nami"]
    assert (nami.name, nami.cards, nami.demand.quarter) == ("Nami", 3, 15)
    assert nami.demand.turnover == Turnover(60, 30)
    assert nami.change is not None
    assert nami.change > 0


# --- With a source that answers -------------------------------------------------------------


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


@pytest.fixture
def asked(
    market: None,  # noqa: F811
    source: Source,  # noqa: F811
    owner_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Source]:
    """The sets of the ranked cards are older than those of the page What to buy."""
    monkeypatch.setattr(Assetra, "complete_since", date(2020, 1, 1))
    with session_scope() as session:
        for product in session.scalars(select(PriceProduct)):
            product.released_on = utcnow().date() - timedelta(days=365 * 8)
    source.sets = [
        {"set_key": f"set-{column}", "name": f"One Piece Set {column}"} for column in range(SETS)
    ]
    source.lists = {
        f"set-{column}": [
            spec("", 100 * row + column, 30) | {"name": name, "number": f"0{row}0"}
            for row, name in enumerate(NAMES)
        ]
        for column in range(SETS)
    }
    source.sales = {"10": [sold(400, day) for day in range(1, 7)]}
    source.counts = {"10": 40, "9": 2}
    source.months = 10
    ranked()
    yield source
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE market_cards, market_sets"))


def test_the_recommended_cards_are_looked_up(asked: Source, ada: TestClient) -> None:
    assert seen(ada, budget="5000")["opportunities"][0]["sales"] is None
    look_for_cards_to_buy()
    with session_scope() as session:
        wanted = service.to_look_up(session)
        known = set(
            session.scalars(select(MarketCard.product_id).where(MarketCard.facts.is_not(None)))
        )
    # Those with a high score, and none of the others in their sets.
    assert set(wanted) == known
    assert 0 < len(wanted) < len(NAMES) * SETS
    found = seen(ada, budget="5000")
    best = found["opportunities"][0]
    assert best["sales"] == {"quarter": 42, "pace": "often", "recent": 30, "before": 30}
    assert found["counted"] == len(known)
    first = found["characters"][0]
    assert first["sales"]["quarter"] == 42 * first["cards"]
    assert first["change"] == "0"
    assert best["following"]["cards"] >= 3
    # They are too old for the page What to buy, and stay away from it.
    assert listed(ada, with_unsure="true")["total"] == 0


def test_what_was_asked_lately_is_not_asked_again(asked: Source) -> None:
    with session_scope() as session:
        wanted = service.to_look_up(session)
    first = collect.collect(get_redis(), wanted)
    assert first.endswith(f"{len(wanted)} cards")
    # Cards are known now, so what is for sale is looked at once.
    assert collect.collect(get_redis(), wanted) == "0 sets, 0 cards"
    count = len(asked.asked)
    assert collect.collect(get_redis(), wanted) == "0 sets, 0 cards"
    assert len(asked.asked) == count


def test_an_answer_of_an_earlier_version_can_still_be_read(asked: Source, ada: TestClient) -> None:
    with session_scope() as session:
        wanted = service.to_look_up(session)
    collect.collect(get_redis(), wanted)
    with session_scope() as session:
        for card in session.scalars(select(MarketCard).where(MarketCard.facts.is_not(None))):
            facts: dict[str, Any] = dict(card.facts or {})
            del facts["months"]
            card.facts = facts
    sales = seen(ada, budget="5000")["opportunities"][0]["sales"]
    assert (sales["quarter"], sales["recent"]) == (42, None)


def test_a_month_of_another_grade_is_no_month_of_a_ten(asked: Source, ada: TestClient) -> None:
    asked.history_grade = "9"
    look_for_cards_to_buy()
    assert seen(ada, budget="5000")["opportunities"][0]["sales"]["recent"] is None
