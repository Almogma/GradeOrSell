"""Asks for a few printings every hour, the most useful ones first."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

import structlog
from redis import Redis
from sqlalchemy import Select, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.money import Currency
from gradeorsell.modules.catalog.models import CardDefinition, CardVariant
from gradeorsell.modules.graded_sales import service
from gradeorsell.modules.graded_sales.assetra import Assetra
from gradeorsell.modules.graded_sales.budget import Budget, SpentError
from gradeorsell.modules.graded_sales.models import SaleLink
from gradeorsell.modules.graded_sales.source import GRADES
from gradeorsell.modules.identity.service import Actor, owner_of, workspace_ids
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.marketplaces.client import SourceUnavailableError
from gradeorsell.modules.recommendations import service as recommendations
from gradeorsell.modules.recommendations.service import Opportunity, Wanted

log = structlog.get_logger("gradeorsell.graded_sales")

JOB = "graded_sales.collect"
SILENT_AFTER = timedelta(hours=26)
MOST_PER_RUN = 60
"""Printings. It keeps a run within minutes. The budget usually ends it earlier."""
ASK_AGAIN = timedelta(days=7)
"""For new sales of a printing that the source knows."""
SEARCH_AGAIN = timedelta(days=30)
"""For one that it did not know, or that waits for a person."""
MOST_FAILURES = 3
_CURRENCY: Currency = "USD"


def collect(redis: Redis) -> str:
    """Share the hour among the workspaces. Every printing is saved on its own."""
    with session_scope() as session:
        workspaces = workspace_ids(session)
    waiting = {workspace_id: _due(workspace_id) for workspace_id in workspaces}
    asked = added = failures = 0
    budget = Budget(redis, Assetra.key, is_background=True)
    with Assetra() as source:
        while any(waiting.values()) and asked < MOST_PER_RUN and failures < MOST_FAILURES:
            for workspace_id, variants in waiting.items():
                if not variants:
                    continue
                variant_id = variants.pop(0)
                try:
                    added += _collect_one(source, budget, workspace_id, variant_id)
                    asked += 1
                except SpentError:
                    return _summary(asked, added)
                except SourceUnavailableError as error:
                    # Tried again by the next run, because nothing was saved.
                    log.warning("graded_sales_failed", error=str(error))
                    failures += 1
    if failures == MOST_FAILURES:
        raise SourceUnavailableError("the source does not answer")
    return _summary(asked, added)


def _summary(asked: int, added: int) -> str:
    return f"{asked} printings, {added} new sales"


def _collect_one(source: Assetra, budget: Budget, workspace_id: UUID, variant_id: UUID) -> int:
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        variant = session.get(CardVariant, variant_id)
        if variant is None:
            return 0
        question = service.prepare(session, owner_of(session, workspace_id), variant)
    answer = service.ask(source, budget, question)
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        return service.save(session, owner_of(session, workspace_id), question, answer, utcnow())


def _due(workspace_id: UUID) -> list[UUID]:
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        return due(session, owner_of(session, workspace_id), utcnow())[:MOST_PER_RUN]


def due(session: Session, actor: Actor, now: datetime) -> list[UUID]:
    """The printings to ask about, in order: what was never asked first."""
    never: list[UUID] = []
    again: list[tuple[datetime, UUID]] = []
    links = {
        link.variant_id: link
        for link in session.scalars(
            select(SaleLink).where(SaleLink.workspace_id == actor.workspace_id)
        )
    }
    for variant_id in _in_order(session, actor):
        link = links.get(variant_id)
        if link and link.is_manual and link.entry is None:
            continue
        if link is None or link.checked_at is None:
            never.append(variant_id)
        elif now - link.checked_at >= (ASK_AGAIN if link.entry else SEARCH_AGAIN):
            again.append((link.checked_at, variant_id))
    return [*never, *(variant_id for _, variant_id in sorted(again))]


def _in_order(session: Session, actor: Actor) -> list[UUID]:
    """Each owned printing that has a number, once."""
    graded = session.scalars(
        _printings(actor).where(
            OwnedCard.grading_company == "PSA", OwnedCard.grade.in_([Decimal(g) for g in GRADES])
        )
    ).all()
    found, _ = recommendations.search(
        session, actor, Wanted(cards=CardFilter()), _CURRENCY, sort="needed"
    )
    numbered = set(session.scalars(_printings(actor)).all())
    ungraded = [item.variant_id for item in sorted(found, key=_usefulness)]
    return [item for item in dict.fromkeys([*graded, *ungraded]) if item in numbered]


def _usefulness(item: Opportunity) -> tuple[Decimal, Decimal]:
    """The smallest rise that makes grading pay, then the most valuable card."""
    needed, raw = item.advice.needed_top_value, item.raw_value or Decimal(0)
    return (needed / raw if needed is not None and raw else Decimal("Infinity"), -raw)


def _printings(actor: Actor) -> Select[UUID]:
    return (
        select(OwnedCard.variant_id)
        .join(OwnedCard.variant)
        .join(CardVariant.definition)
        .where(
            held_by(actor.workspace_id),
            CardDefinition.kind == "card",
            CardDefinition.number != "",
        )
        .group_by(OwnedCard.variant_id)
    )


@dataclass(frozen=True)
class Progress:
    printings: int
    """Owned, with a number."""
    found: int
    review: int
    unknown: int
    """The source does not know them, or a person said so."""


def progress(session: Session, actor: Actor) -> Progress:
    owned = _printings(actor).subquery()
    rows = session.execute(
        select(SaleLink.status, func.count())
        .join(owned, owned.c.variant_id == SaleLink.variant_id)
        .where(SaleLink.workspace_id == actor.workspace_id)
        .group_by(SaleLink.status)
    )
    counts = {row[0]: row[1] for row in rows}
    return Progress(
        printings=session.scalar(select(func.count()).select_from(owned)) or 0,
        found=counts.get("automatic", 0) + counts.get("confirmed", 0),
        review=counts.get("review", 0),
        unknown=counts.get("none", 0),
    )


def waiting_for_choice(
    session: Session, actor: Actor, *, limit: int, offset: int
) -> list[tuple[UUID, SaleLink]]:
    """One copy of each printing that needs a person, in the order in which they were asked."""
    first = (
        select(OwnedCard.id, OwnedCard.variant_id)
        .where(held_by(actor.workspace_id))
        .ext(distinct_on(OwnedCard.variant_id))
        .order_by(OwnedCard.variant_id, OwnedCard.id)
        .subquery()
    )
    rows = session.execute(
        select(first.c.id, SaleLink)
        .join(first, first.c.variant_id == SaleLink.variant_id)
        .where(SaleLink.workspace_id == actor.workspace_id, SaleLink.status == "review")
        .order_by(SaleLink.checked_at, SaleLink.variant_id)
        .limit(limit)
        .offset(offset)
    )
    return [(card_id, link) for card_id, link in rows]


def purge() -> int:
    """For when the source may no longer be used. What people recorded themselves stays."""
    with session_scope() as session:
        workspaces = workspace_ids(session)
    removed = 0
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            removed += service.purge(session, workspace_id)
    return removed
