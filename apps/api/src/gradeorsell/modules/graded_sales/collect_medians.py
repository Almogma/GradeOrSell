"""Asks a source of medians about all owned cards that it can know, a few times a week."""

from datetime import timedelta
from itertools import batched

from redis import Redis

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.modules.graded_sales.budget import Budget, SpentError
from gradeorsell.modules.graded_sales.oneprice import OnePrice
from gradeorsell.modules.identity.service import workspace_ids
from gradeorsell.modules.marketplaces.client import AskedToWaitError
from gradeorsell.modules.marketplaces.plausible import (
    ImplausibleAnswerError,
    has_lost_most,
)
from gradeorsell.modules.pricing import medians

JOB = "graded_sales.medians"
SILENT_AFTER = timedelta(hours=26)
ASK_AGAIN = timedelta(days=3)
PER_DAY = 45
"""Calls. The source allows 50."""


def collect(redis: Redis) -> str:
    wanted = _due()
    budget = Budget(redis, OnePrice.key, per_hour=PER_DAY, per_day=PER_DAY)
    asked = priced = 0
    with OnePrice() as source:
        for product_ids in batched(wanted, OnePrice.per_call, strict=False):
            try:
                budget.spend(utcnow())
                found = source.medians(product_ids)
            except SpentError:
                break
            except AskedToWaitError as error:
                budget.wait(error.seconds)
                break
            with session_scope() as session:
                had = medians.count_priced(session, OnePrice.key, product_ids)
                if has_lost_most(had, sum(bool(item.graded) for item in found.values())):
                    raise ImplausibleAnswerError(f"{OnePrice.key}: most prices are gone")
                medians.store(session, OnePrice.key, found, OnePrice.currency, utcnow())
            asked += len(found)
            priced += sum(bool(item.graded) for item in found.values())
    with session_scope() as session:
        medians.count_sales(session, utcnow())
    return f"{asked} cards, {priced} with a price"


def _due() -> list[str]:
    """The ones that were never asked for first, then those that wait the longest."""
    owned: set[str] = set()
    with session_scope() as session:
        workspaces = workspace_ids(session)
        seen = medians.seen(session, OnePrice.key)
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            owned |= medians.owned_products(session, workspace_id, OnePrice.game, OnePrice.language)
    now = utcnow()
    never = sorted(owned - seen.keys())
    again = sorted(
        (item for item in owned & seen.keys() if now - seen[item] >= ASK_AGAIN),
        key=lambda item: seen[item],
    )
    return [*never, *again]
