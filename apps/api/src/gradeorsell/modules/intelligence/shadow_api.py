"""Shadow portfolios and what became of them. All amounts are in dollars, as they were recorded."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import AfterValidator, BaseModel

from gradeorsell.api_deps import Config, CurrentActor, Db, WholeMarket
from gradeorsell.core.clock import utcnow
from gradeorsell.core.money import Ratio, Result
from gradeorsell.modules.intelligence import service, shadow_report
from gradeorsell.modules.intelligence.gates import Gate
from gradeorsell.modules.intelligence.shadow import (
    BUDGETS,
    HIGH,
    STRATEGIES,
    Outcome,
    StrategyName,
)
from gradeorsell.modules.intelligence.valuation import Confidence

router = APIRouter(tags=["market intelligence"])


def _is_offered(budget: int) -> int:
    if budget not in BUDGETS:
        raise ValueError("Portfolios are kept for other budgets.")
    return budget


class PerformanceRow(BaseModel):
    """After so many days. All changes are parts of the budget."""

    days: int
    portfolios: int
    periods: int
    """That do not overlap."""
    is_enough: bool
    """Whether there are enough of them to say anything about the strategy."""
    net: Ratio
    """If every card was sold on that day, after all costs."""
    marked: Ratio
    """At market prices. Nobody can take this home."""
    ahead: Ratio | None
    """Of the same money in every card that could be bought."""
    positive: Ratio
    """The share of portfolios that won something."""
    lowest: Ratio
    highest: Ratio
    used: Ratio
    fees: Ratio | None
    """Of what was spent, everything that no seller got."""
    bought: int
    missed: int
    """Gone or dearer on the next day."""
    unpriced: int
    lost: Ratio | None
    """The share of the bought cards that lost money."""


class RecordOfStrategy(BaseModel):
    strategy: StrategyName
    version: int
    is_replay: bool
    """It chose later, from what was known then."""
    is_in_use: bool
    is_graded: bool
    has_gates: bool
    holds: int | None
    """Days that it means to keep a card."""
    rounds: int
    cards: int
    spent: Ratio
    performances: list[PerformanceRow]
    drawdown: Ratio | None
    alike: Ratio | None
    """The part of its cards that the next round chose again."""
    sold: float | None
    """Counted sales of its middle card in 90 days."""


class HorizonRow(BaseModel):
    days: int
    rounds: int
    missed: int
    first_on: date | None


class PurchaseRow(BaseModel):
    """What was written down when the card was chosen."""

    id: UUID
    name: str
    number: str
    set_name: str
    rarity: str
    finish: str
    url: str
    market_price: Result
    low: Result
    pay: Result
    cost: Result
    """With shipping and import tax."""
    priced_at: str
    confidence: Confidence
    is_eligible: bool
    sold: int | None
    heat: float | None
    margin: Ratio | None
    grading_rate: Ratio | None
    score: float | None
    outcome: Outcome
    paid: Result | None


class ShadowReport(BaseModel):
    is_on: bool
    rounds: int
    started_on: date | None
    last_on: date | None
    next_on: date | None
    considered: int
    """In the last round."""
    closed: dict[Gate, int]
    """How many of them each gate stopped."""
    budgets: list[int]
    budget: int
    strategy: StrategyName
    high: float
    """The score from which the strategy for the long term buys."""
    horizons: list[HorizonRow]
    records: list[RecordOfStrategy]
    bought_on: date | None
    shown_after: int
    purchases: list[PurchaseRow]


class ShadowQuery(BaseModel):
    budget: Annotated[int, AfterValidator(_is_offered)] = 500
    strategy: StrategyName = "long_term"


@router.get("/market-intelligence/shadow", dependencies=[WholeMarket])
def get_shadow_portfolios(
    query: Annotated[ShadowQuery, Query()], actor: CurrentActor, db: Db, settings: Config
) -> ShadowReport:
    """What the strategies chose with money that does not exist, and how it went."""
    found = shadow_report.report(db, Decimal(query.budget), query.strategy, utcnow().date())
    newest = found.rounds[0] if found.rounds else None
    return ShadowReport(
        is_on=service.is_available(settings),
        rounds=len(found.rounds),
        started_on=found.rounds[-1].made_on if found.rounds else None,
        last_on=newest.made_on if newest else None,
        next_on=found.next_on,
        considered=newest.considered if newest else 0,
        closed=cast(dict[Gate, int], newest.closed) if newest else {},
        budgets=[int(amount) for amount in BUDGETS],
        budget=query.budget,
        strategy=query.strategy,
        high=HIGH,
        horizons=[HorizonRow.model_validate(one, from_attributes=True) for one in found.horizons],
        records=[_record(one) for one in found.records],
        bought_on=found.bought_on,
        shown_after=shadow_report.SHOWN_AFTER,
        purchases=[_purchase(one) for one in found.purchases],
    )


def _record(one: shadow_report.Record) -> RecordOfStrategy:
    strategy = STRATEGIES[one.name]
    return RecordOfStrategy(
        strategy=one.name,
        version=one.version,
        is_replay=one.is_replay,
        is_in_use=one.strategy is not None,
        is_graded=strategy.is_graded,
        has_gates=strategy.has_gates,
        holds=one.strategy.holds if one.strategy else None,
        rounds=one.rounds,
        cards=one.cards,
        spent=one.spent,
        performances=[
            PerformanceRow.model_validate(row, from_attributes=True) for row in one.performances
        ],
        drawdown=one.drawdown,
        alike=one.alike,
        sold=None if one.sold is None else float(one.sold),
    )


def _purchase(one: shadow_report.Acquisition) -> PurchaseRow:
    facts: dict[str, Any] = dict(one.facts)
    seen = facts["seen"]
    return PurchaseRow(
        id=one.product_id,
        **{name: seen[name] for name in ("name", "number", "rarity", "finish", "url")},
        **{name: seen[name] for name in ("market_price", "low", "priced_at", "confidence", "sold")},
        **{name: facts[name] for name in ("set_name", "pay", "cost", "is_eligible")},
        **{name: facts[name] for name in ("margin", "grading_rate", "score")},
        heat=facts["place"],
        outcome=one.outcome,
        paid=one.paid,
    )
