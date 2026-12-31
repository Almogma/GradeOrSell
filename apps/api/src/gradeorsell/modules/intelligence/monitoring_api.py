"""How far the data can be trusted, and whether the work behind it is done."""

from datetime import date, datetime
from decimal import Decimal
from typing import cast

from fastapi import APIRouter
from pydantic import BaseModel

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient, WholeMarket
from gradeorsell.core.clock import utcnow
from gradeorsell.core.money import Ratio
from gradeorsell.modules.intelligence import monitoring, service
from gradeorsell.modules.intelligence.api import RankedPrinting, printing_of
from gradeorsell.modules.intelligence.gates import Gate, Status
from gradeorsell.modules.intelligence.monitoring import Check, Worker
from gradeorsell.modules.intelligence.registry import MODELS, Engine, Kind, State
from gradeorsell.modules.intelligence.valuation import Confidence
from gradeorsell.modules.intelligence.watching import JobState
from gradeorsell.modules.inventory.api import Language

router = APIRouter(tags=["market intelligence"])


class MarketHealthRow(BaseModel):
    game: str
    language: Language
    priced_on: date | None
    """The newest day on which the source gave prices."""
    moved: Ratio | None
    """The share of cards whose price changed within a week. The source answers each day also when
    nothing was sold, so this says more about the market than the day of the prices."""
    ranked_on: date
    considered: int
    ranked: int
    left_out: dict[str, int]
    kept: Ratio | None
    """The share of the cards that stood high on the day it was compared with, and still do."""
    compared_on: date | None
    is_unusual: bool
    """It changed more than any did in the past, so its cards pass no gate for a day."""


class Suspicious(BaseModel):
    printing: RankedPrinting
    reason: str


class TrustRow(BaseModel):
    cards: int
    confidence: dict[Confidence, int]
    closed: dict[Gate, int]
    """How many cards each gate stops. One can be stopped by several."""
    statuses: dict[Status, int]
    suspicious: list[Suspicious]
    held_back: dict[str, int]
    """Sales of 30 days that count for nothing, by the reason."""


class JobRow(BaseModel):
    worker: Worker
    state: JobState
    last_run: datetime | None
    last_success: datetime | None
    late_after_hours: int
    failures: int
    """Of the last week, without those that succeeded later."""


class UsageRow(BaseModel):
    source: str
    used: int
    """Requests today."""
    allowed: int
    is_waiting: bool


class CheckRow(BaseModel):
    check: Check
    count: int
    """How many rows contradict each other. More than 0 is a defect."""


class WorkersRow(BaseModel):
    jobs: list[JobRow]
    queue: int | None
    is_queue_long: bool
    usage: list[UsageRow]
    checks: list[CheckRow]


class ResearchRow(BaseModel):
    """A calculation, how far it is proven, and the report about it."""

    engine: Engine
    version: int
    kind: Kind
    state: State
    document: str


class Health(BaseModel):
    checked_at: datetime
    is_paused: bool
    markets: list[MarketHealthRow]
    trust: TrustRow
    research: list[ResearchRow]
    workers: WorkersRow | None
    """Only for administrators."""


@router.get("/market-intelligence/health", dependencies=[WholeMarket])
def get_health(actor: CurrentActor, db: Db, redis: RedisClient, settings: Config) -> Health:
    now = utcnow()
    trust = monitoring.trust(db, service.all_ranked(db, actor), now.date())
    return Health(
        checked_at=now,
        is_paused=service.IS_PAUSED,
        markets=[_market(one) for one in monitoring.markets(db)],
        trust=TrustRow(
            cards=trust.cards,
            confidence=dict(trust.confidence),
            closed=dict(trust.closed),
            statuses=dict(trust.statuses),
            suspicious=[
                Suspicious(
                    printing=printing_of(card.product), reason=str(card.verdict.closed["risk"])
                )
                for card in trust.suspicious
            ],
            held_back=dict(trust.held_back),
        ),
        research=[
            ResearchRow(
                engine=name,
                version=model.version,
                kind=model.kind,
                state=model.state,
                document=model.document,
            )
            for name, model in MODELS.items()
        ],
        workers=_workers(monitoring.workers(db, redis, settings, now)) if actor.is_admin else None,
    )


def _market(one: monitoring.MarketHealth) -> MarketHealthRow:
    ranking = one.ranking
    return MarketHealthRow(
        game=one.market[0],
        language=cast(Language, one.market[1]),
        priced_on=ranking.priced_on,
        moved=None if one.moved is None else Decimal(one.moved),
        ranked_on=ranking.ranked_on,
        considered=ranking.considered,
        ranked=ranking.ranked,
        left_out=ranking.left_out,
        kept=ranking.kept,
        compared_on=ranking.compared_on,
        is_unusual=ranking.is_unusual,
    )


def _workers(found: monitoring.Workers) -> WorkersRow:
    return WorkersRow(
        jobs=[
            JobRow(
                worker=job.worker,
                state=job.state,
                last_run=job.last_run,
                last_success=job.last_success,
                late_after_hours=round(job.late_after.total_seconds() / 3600),
                failures=job.failures,
            )
            for job in found.jobs
        ],
        queue=found.queue,
        is_queue_long=found.queue is not None and found.queue > monitoring.LONG_QUEUE,
        usage=[UsageRow.model_validate(one, from_attributes=True) for one in found.usage],
        checks=[CheckRow(check=check, count=count) for check, count in found.checks.items()],
    )
