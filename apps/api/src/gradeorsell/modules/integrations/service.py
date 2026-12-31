"""The sources of outside data, with what they last delivered."""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Literal

from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies import sync as rates_sync
from gradeorsell.modules.graded_sales import collect, collect_medians
from gradeorsell.modules.graded_sales.registry import (
    MEDIANS,
    SALES,
    median_source,
    sales_source,
)
from gradeorsell.modules.graded_sales.source import MedianSource, SalesSource
from gradeorsell.modules.integrations.rules import State, state_of
from gradeorsell.modules.market_sales import collect as collect_raw
from gradeorsell.modules.market_sales import service as market_sales
from gradeorsell.modules.market_sales.registry import TRANSACTIONS, transaction_source
from gradeorsell.modules.marketplaces.provider import HasPastPrices, PriceProvider
from gradeorsell.modules.marketplaces.registry import PROVIDERS
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.system import service as system

SourceKind = Literal["prices", "raw_sales", "graded_sales", "exchange_rates"]


@dataclass(frozen=True)
class PastDays:
    filled: int
    wanted: int


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    kind: SourceKind
    state: State
    delivered_at: datetime | None
    records: int | None
    """None when nobody may count them, because they are private to each user."""
    errors: list[str]
    """Types of the errors in the newest attempts that failed."""
    past_days: PastDays | None
    """None when the source has no past prices to fill in."""


def sources(session: Session, settings: Settings, now: datetime) -> list[Source]:
    prices = [_prices(session, settings, create(), now) for create in PROVIDERS.values()]
    return [
        *prices,
        *(_raw_sales(session, settings, key, now) for key in TRANSACTIONS),
        *(
            _graded_sales(
                session, source, sales_source(settings), collect.JOB, collect.SILENT_AFTER, now
            )
            for source in SALES.values()
        ),
        *(
            _graded_sales(
                session,
                source,
                median_source(settings),
                collect_medians.JOB,
                collect_medians.SILENT_AFTER,
                now,
            )
            for source in MEDIANS.values()
        ),
        _exchange_rates(session, settings, now),
    ]


def _prices(session: Session, settings: Settings, provider: PriceProvider, now: datetime) -> Source:
    errors = system.current_errors(session, pricing.SYNC_JOB, provider.key)
    delivered_at = pricing.last_seen(session, provider.key)
    past = None
    if isinstance(provider, HasPastPrices):
        filled = system.succeeded(session, pricing.HISTORY_JOB, provider.key)
        past = PastDays(filled=filled, wanted=max(filled, len(provider.past_days(now.date()))))
    return Source(
        key=provider.key,
        name=provider.name,
        kind="prices",
        state=state_of(
            is_enabled=provider.key in settings.enabled_price_providers,
            has_failed=bool(errors),
            delivered_at=delivered_at,
            silent_after=pricing.SILENT_AFTER,
            now=now,
        ),
        delivered_at=delivered_at,
        records=pricing.count_products(session, provider.key),
        errors=errors,
        past_days=past,
    )


def _raw_sales(session: Session, settings: Settings, key: str, now: datetime) -> Source:
    in_use = transaction_source(settings)
    is_enabled = in_use is not None and in_use.key == key
    errors = system.current_errors(session, collect_raw.JOB)
    delivered_at = system.last_success(session, collect_raw.JOB)
    return Source(
        key=key,
        name=TRANSACTIONS[key].name,
        kind="raw_sales",
        state=state_of(
            is_enabled=is_enabled,
            has_failed=bool(errors),
            delivered_at=delivered_at,
            silent_after=collect_raw.SILENT_AFTER,
            now=now,
        ),
        delivered_at=delivered_at,
        records=market_sales.count(session, key),
        errors=errors,
        past_days=None,
    )


def _graded_sales(
    session: Session,
    source: type[SalesSource] | type[MedianSource],
    in_use: type[SalesSource] | type[MedianSource] | None,
    job: str,
    silent_after: timedelta,
    now: datetime,
) -> Source:
    # The runs do not say whose they were. They are of the source that is on, or was.
    is_mine = in_use is None or in_use.key == source.key
    errors = system.current_errors(session, job) if is_mine else []
    delivered_at = system.last_success(session, job) if is_mine else None
    return Source(
        key=source.key,
        name=source.name,
        kind="graded_sales",
        state=state_of(
            is_enabled=in_use is not None and in_use.key == source.key,
            has_failed=bool(errors),
            delivered_at=delivered_at,
            silent_after=silent_after,
            now=now,
        ),
        delivered_at=delivered_at,
        records=None,
        errors=errors,
        past_days=None,
    )


def _exchange_rates(session: Session, settings: Settings, now: datetime) -> Source:
    errors = system.current_errors(session, rates_sync.SYNC_JOB)
    day = currencies.latest(session).day
    delivered_at = datetime.combine(day, time(), UTC) if day else None
    return Source(
        key="ecb",
        name="European Central Bank (frankfurter.dev)",
        kind="exchange_rates",
        state=state_of(
            is_enabled=settings.exchange_rates,
            has_failed=bool(errors),
            delivered_at=delivered_at,
            # The day of the rates starts at midnight, so one more day.
            silent_after=currencies.LONGEST_GAP + timedelta(days=1),
            now=now,
        ),
        delivered_at=delivered_at,
        records=currencies.count(session),
        errors=errors,
        past_days=None,
    )
