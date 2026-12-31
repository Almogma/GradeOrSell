"""Whether prices came, jobs ran and what they left fits together."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from redis import Redis
from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings
from gradeorsell.core.queue import QUEUE
from gradeorsell.modules.buying import collect as buying
from gradeorsell.modules.currencies.sync import SYNC_JOB as RATES_JOB
from gradeorsell.modules.graded_sales import collect as graded_sales
from gradeorsell.modules.graded_sales import collect_medians
from gradeorsell.modules.graded_sales.budget import Budget
from gradeorsell.modules.graded_sales.registry import median_source, sales_source
from gradeorsell.modules.graded_sales.service import budget_of
from gradeorsell.modules.intelligence import ranking, shadow_trading
from gradeorsell.modules.intelligence.assessment import Assessed
from gradeorsell.modules.intelligence.gates import GATES, Gate, Status
from gradeorsell.modules.intelligence.markets import MARKETS, Market
from gradeorsell.modules.intelligence.models import MarketHeat, MarketRanking, MarketSignal
from gradeorsell.modules.intelligence.valuation import Confidence
from gradeorsell.modules.intelligence.watching import JobState, state_of
from gradeorsell.modules.market_sales import collect as market_sales
from gradeorsell.modules.market_sales.models import MarketSale
from gradeorsell.modules.market_sales.registry import transaction_source
from gradeorsell.modules.marketplaces.registry import near_mint_source
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.pricing.service import SYNC_JOB as PRICES_JOB
from gradeorsell.modules.system import service as system

LONG_QUEUE = 500
"""Work that waits. An hour starts a few dozen tasks."""
HELD_BACK_DAYS = timedelta(days=30)
SHOWN = 20

Worker = Literal[
    "prices", "raw_sales", "graded_sales", "graded_medians", "grading", "ranking", "shadow", "rates"
]


@dataclass(frozen=True)
class Job:
    worker: Worker
    state: JobState
    last_run: datetime | None
    last_success: datetime | None
    late_after: timedelta
    failures: int
    """Runs of the last week that failed and did not succeed later."""


@dataclass(frozen=True)
class Usage:
    """Requests to a source that allows only so many."""

    source: str
    used: int
    allowed: int
    is_waiting: bool
    """It asked for a pause."""


Check = Literal["ranked_without_ranking", "ranked_with_fault", "counts_differ", "from_the_future"]


@dataclass(frozen=True)
class Workers:
    jobs: list[Job]
    queue: int | None
    """Tasks that wait. None: nobody knows, because the queue does not answer."""
    usage: list[Usage]
    checks: Mapping[Check, int]
    """How many rows contradict each other. All of them have to be 0."""


@dataclass(frozen=True)
class MarketHealth:
    market: Market
    ranking: MarketRanking
    moved: Decimal | None
    """The share of its cards whose price changed within a week. The source answers every day also
    when nothing was sold."""


@dataclass(frozen=True)
class Trust:
    """How far the ranked cards can be relied on."""

    cards: int
    confidence: Mapping[Confidence, int]
    closed: Mapping[Gate, int]
    statuses: Mapping[Status, int]
    suspicious: list[Assessed]
    """Whose price looks pushed or mistaken, the dearest first."""
    held_back: Mapping[str, int]
    """Sales of a month that count for nothing, by the reason."""


def latest_unusual(session: Session) -> list[MarketRanking]:
    """Of each market's last ranking."""
    return [one.ranking for one in markets(session) if one.ranking.is_unusual]


def workers(session: Session, redis: Redis, settings: Settings, now: datetime) -> Workers:
    return Workers(
        jobs=jobs(session, settings, now),
        queue=waiting(redis),
        usage=_usage(redis, settings, now),
        checks=checks(session, now),
    )


def waiting(redis: Redis) -> int | None:
    if not system.redis_is_ready(redis):
        return None
    return int(str(redis.llen(QUEUE)))


def jobs(session: Session, settings: Settings, now: datetime) -> list[Job]:
    has_prices = near_mint_source(settings) is not None
    has_graded = sales_source(settings) is not None
    day = timedelta(days=1)
    known: tuple[tuple[Worker, str, bool, timedelta], ...] = (
        ("prices", PRICES_JOB, has_prices, 2 * day),
        (
            "raw_sales",
            market_sales.JOB,
            transaction_source(settings) is not None,
            market_sales.SILENT_AFTER,
        ),
        ("graded_sales", graded_sales.JOB, has_graded, graded_sales.SILENT_AFTER),
        (
            "graded_medians",
            collect_medians.JOB,
            median_source(settings) is not None,
            collect_medians.SILENT_AFTER,
        ),
        ("grading", buying.JOB, has_graded, day / 4),
        # They follow the prices, which come once a day.
        ("ranking", ranking.JOB, has_prices, 2 * day),
        ("shadow", shadow_trading.JOB, has_prices, 2 * day),
        ("rates", RATES_JOB, settings.exchange_rates, day),
    )
    failures = Counter(run.job for run in system.failed_jobs(session, limit=1000))
    found = []
    for worker, job, is_on, late_after in known:
        last_run, last_success = system.last_run(session, job), system.last_success(session, job)
        state = state_of(
            is_on=is_on,
            last_run=last_run,
            last_success=last_success,
            has_failed=system.last_run_failed(session, job),
            late_after=late_after,
            now=now,
        )
        found.append(Job(worker, state, last_run, last_success, late_after, failures[job]))
    return found


def _usage(redis: Redis, settings: Settings, now: datetime) -> list[Usage]:
    found: list[tuple[str, Budget, int]] = []
    if graded := sales_source(settings):
        whole = budget_of(redis, graded, is_background=False)
        found.append((graded.name, whole, graded.limits.whole.per_day))
    if medians := median_source(settings):
        calls = medians.calls_per_day
        budget = Budget(redis, medians.key, per_hour=calls, per_day=calls)
        found.append((medians.name, budget, calls))
    if raw := transaction_source(settings):
        calls = raw.calls_per_day(has_key=bool(settings.market_sales_key.get_secret_value()))
        found.append((raw.name, Budget(redis, raw.key, per_hour=calls, per_day=calls), calls))
    return [
        Usage(name, budget.used_today(now), allowed, budget.is_waiting())
        for name, budget, allowed in found
    ]


def checks(session: Session, now: datetime) -> dict[Check, int]:
    """Things that cannot be, whatever the market does."""
    of_market = (
        PriceProduct.game_slug == MarketRanking.game_slug,
        PriceProduct.language == MarketRanking.language,
        MarketRanking.ranked_on == MarketSignal.ranked_on,
    )
    signals = select(func.count()).select_from(MarketSignal).join(MarketSignal.product)
    counted = (
        select(MarketRanking.ranked, func.count(MarketSignal.product_id).label("signals"))
        .select_from(MarketSignal)
        .join(MarketSignal.product)
        .join(MarketRanking, of_market[0] & of_market[1] & of_market[2])
        .group_by(
            MarketRanking.ranked_on,
            MarketRanking.game_slug,
            MarketRanking.language,
            MarketRanking.ranked,
        )
        .subquery()
    )
    tomorrow = now + timedelta(days=1)
    return {
        "ranked_without_ranking": _count(
            session,
            signals.where(~select(MarketRanking.ranked_on).where(*of_market).exists()),
        ),
        "ranked_with_fault": _count(session, signals.where(PriceProduct.fault.is_not(None))),
        "counts_differ": _count(
            session,
            select(func.count()).select_from(counted).where(counted.c.ranked != counted.c.signals),
        ),
        "from_the_future": _count(
            session,
            select(func.count()).select_from(PriceProduct).where(PriceProduct.seen_at > tomorrow),
        )
        + _count(
            session,
            select(func.count()).select_from(MarketSale).where(MarketSale.sold_on > tomorrow),
        ),
    }


def _count(session: Session, query: Select[int]) -> int:
    return session.scalar(query) or 0


def markets(session: Session) -> list[MarketHealth]:
    newest: dict[Market, MarketRanking] = {}
    for one in session.scalars(select(MarketRanking).order_by(MarketRanking.ranked_on)):
        newest[one.game_slug, one.language] = one
    moved: dict[Market, Decimal] = {}
    for game, language, share in session.execute(
        select(
            PriceProduct.game_slug,
            PriceProduct.language,
            func.avg(case((MarketHeat.week != 0, 1), else_=0)),
        )
        .join(PriceProduct, PriceProduct.id == MarketHeat.product_id)
        .where(MarketHeat.week.is_not(None))
        .group_by(PriceProduct.game_slug, PriceProduct.language)
    ):
        moved[game, language] = share
    return [
        MarketHealth(market, newest[market], moved.get(market))
        for market in MARKETS
        if market in newest
    ]


def trust(session: Session, cards: Sequence[Assessed], today: date) -> Trust:
    suspicious = sorted(
        (card for card in cards if "risk" in card.verdict.closed),
        key=lambda card: (-(card.product.amount or 0), card.product.id),
    )
    held = session.execute(
        select(MarketSale.held_back, func.count())
        .where(MarketSale.held_back.is_not(None), MarketSale.sold_on > today - HELD_BACK_DAYS)
        .group_by(MarketSale.held_back)
        .order_by(func.count().desc(), MarketSale.held_back)
    )
    return Trust(
        cards=len(cards),
        confidence=Counter(card.confidence for card in cards),
        closed={
            gate: count
            for gate in GATES
            if (count := sum(gate in card.verdict.closed for card in cards))
        },
        statuses=Counter(card.for_resale for card in cards),
        suspicious=suspicious[:SHOWN],
        held_back={reason: count for reason, count in held if reason},
    )
