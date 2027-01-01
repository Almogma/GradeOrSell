"""Asks a source for single raw sales, a few cards a day, the most useful ones first."""

from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID

import structlog
from redis import Redis
from sqlalchemy import select
from sqlalchemy.exc import DataError

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.modules.buying.offers import described_all
from gradeorsell.modules.graded_sales.budget import Budget, SpentError
from gradeorsell.modules.market_sales import service
from gradeorsell.modules.market_sales.checking import check
from gradeorsell.modules.market_sales.registry import transaction_source
from gradeorsell.modules.market_sales.source import Transaction, TransactionSource
from gradeorsell.modules.marketplaces.client import AskedToWaitError, SourceUnavailableError
from gradeorsell.modules.marketplaces.registry import with_product_ids_of
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.models import PriceProduct

JOB = "market_sales.collect"
SILENT_AFTER = timedelta(days=1)
"""It runs every six hours."""
ASK_AGAIN = timedelta(days=28)
FAILED_AGAIN = timedelta(days=1)
"""A card whose answer could not be read waits, and the others get their turn."""
MOST_FAILURES = 3
"""In a row. Then the source itself has a problem."""
_FAILED = "market_sales:failed:{}:{}"

log = structlog.get_logger("gradeorsell.market_sales")


def collect(redis: Redis, wanted: Sequence[UUID]) -> str:
    """`wanted` are products whose value matters somewhere, the most important first."""
    settings = get_settings()
    source = transaction_source(settings)
    if source is None:
        return "no source is on"
    has_key = bool(settings.market_sales_key.get_secret_value())
    calls = source.calls_per_day(has_key=has_key)
    budget = Budget(redis, source.key, per_hour=calls, per_day=calls)
    asked = kept = failures = 0
    with source:
        for number in _due(source, wanted):
            failed = _FAILED.format(source.key, number)
            if redis.exists(failed):
                continue
            try:
                budget.spend(utcnow())
                kept += _keep(source, number, source.raw_sales(number))
            except SpentError:
                break
            except AskedToWaitError as error:
                budget.wait(error.seconds)
                break
            except SourceUnavailableError as error:
                log.warning("market_sales_failed", card=number, error=str(error))
                redis.set(failed, 1, ex=FAILED_AGAIN)
                failures += 1
                if failures >= MOST_FAILURES:
                    break
                continue
            failures = 0
            asked += 1
    if failures >= MOST_FAILURES or (failures and not asked):
        raise SourceUnavailableError("the source does not answer")
    return f"{asked} cards, {kept} sales"


def _keep(source: TransactionSource, number: str, found: Sequence[Transaction]) -> int:
    now = utcnow()
    try:
        with session_scope() as session:
            products = session.scalars(
                select(PriceProduct)
                .where(
                    PriceProduct.provider.in_(with_product_ids_of("tcgplayer")),
                    PriceProduct.external_id.startswith(f"{number}:", autoescape=True),
                )
                .order_by(PriceProduct.external_id)
            ).all()
            checked = check(found, described_all(session, products), now.date())
            kept = service.keep(session, source.key, checked, now)
            service.note_search(session, source.key, number, len(found), now)
            return kept
    except (ArithmeticError, DataError) as error:
        # Of the right shape, with a name that is too long or a number that is none.
        raise SourceUnavailableError(f"cannot be stored: {type(error).__name__}") from error


def _due(source: TransactionSource, wanted: Sequence[UUID]) -> list[str]:
    """In the order that is wanted, what was never asked for before what is a month old."""
    now = utcnow()
    with session_scope() as session:
        numbers = medians.numbers_of(session, wanted, source.game, source.language)
        seen = service.searched(session, source.key)
    never = [number for number in numbers if number not in seen]
    again = [number for number in numbers if number in seen and now - seen[number] >= ASK_AGAIN]
    return [*never, *sorted(again, key=lambda number: seen[number])]
