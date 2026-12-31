"""Asks a source of medians about all owned cards that it can know, a few times a week."""

from collections.abc import Sequence
from datetime import timedelta
from itertools import batched
from uuid import UUID

from redis import Redis

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.modules.graded_sales.budget import Budget, SpentError
from gradeorsell.modules.graded_sales.registry import median_source
from gradeorsell.modules.graded_sales.source import MedianSource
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


def collect(redis: Redis, wanted: Sequence[UUID] = ()) -> str:
    """The owned cards first, and then these: their prices matter somewhere too."""
    kind = median_source(get_settings())
    if kind is None:
        return "no source is on"
    asking = _due(kind, wanted)
    calls = kind.calls_per_day
    budget = Budget(redis, kind.key, per_hour=calls, per_day=calls)
    asked = priced = 0
    with kind() as source:
        for product_ids in batched(asking, kind.per_call, strict=False):
            try:
                budget.spend(utcnow())
                found = source.medians(product_ids)
            except SpentError:
                break
            except AskedToWaitError as error:
                budget.wait(error.seconds)
                break
            with session_scope() as session:
                had = medians.count_priced(session, kind.key, product_ids)
                if has_lost_most(had, sum(bool(item.graded) for item in found.values())):
                    raise ImplausibleAnswerError(f"{kind.key}: most prices are gone")
                medians.store(session, kind.key, found, kind.currency, utcnow())
            asked += len(found)
            priced += sum(bool(item.graded) for item in found.values())
    with session_scope() as session:
        medians.count_sales(session, utcnow())
    return f"{asked} cards, {priced} with a price"


def _due(kind: type[MedianSource], wanted: Sequence[UUID]) -> list[str]:
    """The ones that were never asked for first, then those that wait the longest."""
    owned: set[str] = set()
    with session_scope() as session:
        workspaces = workspace_ids(session)
        seen = medians.seen(session, kind.key)
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            owned |= medians.owned_products(session, workspace_id, kind.game, kind.language)
    with session_scope() as session:
        others = [
            number
            for number in medians.numbers_of(session, wanted, kind.game, kind.language)
            if number not in owned
        ]
    now = utcnow()

    def due(numbers: Sequence[str]) -> list[str]:
        again = [item for item in numbers if item in seen and now - seen[item] >= ASK_AGAIN]
        return [
            *(item for item in numbers if item not in seen),
            *sorted(again, key=lambda item: seen[item]),
        ]

    return [*due(sorted(owned)), *due(others)]
