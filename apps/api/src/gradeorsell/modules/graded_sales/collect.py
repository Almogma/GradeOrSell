"""Asks for a few printings every hour, the most useful ones first."""

from collections.abc import Collection, Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

import structlog
from redis import Redis
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, joinedload

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.money import Currency
from gradeorsell.modules.catalog.models import CardDefinition, CardVariant
from gradeorsell.modules.graded_sales import service, set_lists
from gradeorsell.modules.graded_sales.budget import Budget, SpentError
from gradeorsell.modules.graded_sales.models import SaleLink
from gradeorsell.modules.graded_sales.set_lists import OwnSet
from gradeorsell.modules.graded_sales.source import GRADES, SalesSource
from gradeorsell.modules.identity.service import Actor, owner_of, workspace_ids
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.marketplaces.client import SourceUnavailableError
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.recommendations import service as recommendations
from gradeorsell.modules.recommendations.service import Opportunity, Wanted
from gradeorsell.modules.submissions.models import SubmissionItem

log = structlog.get_logger("gradeorsell.graded_sales")

JOB = "graded_sales.collect"
SILENT_AFTER = timedelta(hours=26)
MOST_PER_RUN = 400
"""Printings. It keeps a run within minutes. The budget usually ends it earlier."""
MOST_LISTS = 8
"""Of whole sets, in one run. The rest of the hour is for the sales themselves."""
WORTH_A_LIST = 5
"""Printings of one set. For fewer, searching each of them costs less."""
ASK_AGAIN = timedelta(days=7)
"""For new sales of a printing that the source knows."""
DEAR = Decimal(50)
"""In dollars, raw or as the top grade. A wrong price costs the most here, so these come first."""
DEAR_AGAIN = timedelta(days=4)
"""Often enough to notice a change, and most of a day's requests stay for the other cards."""
SEARCH_AGAIN = timedelta(days=30)
"""For one that it did not know, or that waits for a person."""
MOST_FAILURES = 3
"""In a row. A single card or set that always fails must not hold up the others."""
_CURRENCY: Currency = "USD"


def collect(redis: Redis) -> str:
    """Share the hour among the workspaces. Every printing is saved on its own."""
    with session_scope() as session:
        workspaces = workspace_ids(session)
    asked = added = failures = 0
    kind = service.source_in_use()
    if kind is None:
        return "no source is on"
    budget = service.budget_of(redis, kind, is_background=True)
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            service.restore_choices(session, kind.key, owner_of(session, workspace_id))
    with kind() as source:
        for workspace_id in workspaces:
            with suppress(SpentError):
                failures += _read_lists(source, budget, workspace_id)
            _decide(workspace_id)
        with session_scope() as session:
            medians.count_sales(session, utcnow())
        waiting = {workspace_id: _due(workspace_id) for workspace_id in workspaces}
        while any(waiting.values()) and asked < MOST_PER_RUN and failures < MOST_FAILURES:
            for workspace_id, variants in waiting.items():
                if not variants:
                    continue
                variant_id = variants.pop(0)
                try:
                    added += _collect_one(source, budget, workspace_id, variant_id)
                    asked += 1
                    failures = 0
                except SpentError:
                    return _summary(asked, added)
                except SourceUnavailableError as error:
                    # Tried again by the next run, because nothing was saved.
                    log.warning("graded_sales_failed", error=str(error))
                    failures += 1
    if failures >= MOST_FAILURES or (failures and not asked):
        raise SourceUnavailableError("the source does not answer")
    return _summary(asked, added)


def _summary(asked: int, added: int) -> str:
    return f"{asked} printings, {added} new sales"


def _collect_one(source: SalesSource, budget: Budget, workspace_id: UUID, variant_id: UUID) -> int:
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        variant = session.get(CardVariant, variant_id)
        if variant is None:
            return 0
        question = service.prepare(session, source.key, owner_of(session, workspace_id), variant)
    answer = service.ask(source, budget, question)
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        return service.save(
            session, source.key, owner_of(session, workspace_id), question, answer, utcnow()
        )


def _read_lists(source: SalesSource, budget: Budget, workspace_id: UUID) -> int:
    """Return how many could not be read."""
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        wanted = _lists_to_read(session, owner_of(session, workspace_id), utcnow())
    failures = 0
    for own in wanted[:MOST_LISTS]:
        try:
            found = service.read_list(source, budget, own)
        except SourceUnavailableError as error:
            log.warning("graded_set_list_failed", card_set=str(own.id), error=str(error))
            failures += 1
            if failures == MOST_FAILURES:
                break
            continue
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            set_lists.store(session, source.key, own, found, utcnow())
    return failures


def _decide(workspace_id: UUID) -> None:
    source = service.source_in_use()
    if source is None:
        return
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        actor = owner_of(session, workspace_id)
        links = _links(session, actor)
        for own, variants in _by_set(session, actor).items():
            if known := set_lists.of(session, source.key, own):
                service.decide(session, actor, known, variants, links)
                service.mark_prints(session, actor, known, variants)
                service.compare_tens(session, actor, known, variants)


def _due(workspace_id: UUID) -> list[UUID]:
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        return due(session, owner_of(session, workspace_id), utcnow())[:MOST_PER_RUN]


def due(session: Session, actor: Actor, now: datetime) -> list[UUID]:
    """The printings to ask about, in order: dear ones with old sales, then what was never asked."""
    dear_again: list[tuple[datetime, UUID]] = []
    never: list[UUID] = []
    again: list[tuple[datetime, UUID]] = []
    links = _links(session, actor)
    read_times = _read_times(session)
    # Their list answers all of them soon. Searching each one now would be a waste.
    later = {
        variant.id
        for own, variants in _by_set(session, actor).items()
        if _needs_list(own, variants, read_times, now)
        for variant in variants
    }
    order, dear = _in_order(session, actor)
    for variant_id in order:
        link = links.get(variant_id)
        if link and link.is_manual and link.entry is None:
            continue
        if variant_id in later and not (link and link.entry):
            continue
        if link is None or link.checked_at is None:
            never.append(variant_id)
        elif link.entry and (link.graded is None or (link.graded and "grades" not in link.graded)):
            # Asked before the number of copies in each grade was kept.
            never.append(variant_id)
        elif link.entry and variant_id in dear:
            if now - link.checked_at >= DEAR_AGAIN:
                dear_again.append((link.checked_at, variant_id))
        elif now - link.checked_at >= (ASK_AGAIN if link.entry else SEARCH_AGAIN):
            again.append((link.checked_at, variant_id))
    return [
        *(variant_id for _, variant_id in sorted(dear_again)),
        *never,
        *(variant_id for _, variant_id in sorted(again)),
    ]


def _read_times(session: Session) -> dict[tuple[UUID, str], datetime]:
    source = service.source_in_use()
    return set_lists.read_times(session, source.key) if source else {}


def _links(session: Session, actor: Actor) -> dict[UUID, SaleLink]:
    rows = session.scalars(
        select(SaleLink).where(SaleLink.workspace_id == actor.workspace_id, service.is_in_use())
    )
    return {link.variant_id: link for link in rows}


def _by_set(session: Session, actor: Actor) -> dict[OwnSet, list[CardVariant]]:
    """The owned printings that have a number."""
    found: dict[OwnSet, list[CardVariant]] = {}
    for variant in session.scalars(
        select(CardVariant)
        .where(or_(CardVariant.id.in_(_printings(actor)), CardVariant.id.in_(_returned(actor))))
        .options(joinedload(CardVariant.definition).joinedload(CardDefinition.card_set))
    ):
        found.setdefault(service.own_set(variant), []).append(variant)
    return found


def _needs_list(
    own: OwnSet,
    variants: Collection[CardVariant],
    read_times: Mapping[tuple[UUID, str], datetime],
    now: datetime,
) -> bool:
    read_at = read_times.get((own.id, own.language))
    return (
        len(variants) >= WORTH_A_LIST
        and (source := service.source_in_use()) is not None
        and source.has_lists_of(own.game, own.language)
        and (read_at is None or now - read_at >= set_lists.FRESH)
    )


def _lists_to_read(session: Session, actor: Actor, now: datetime) -> list[OwnSet]:
    """First the sets with the most useful printings."""
    read_times = _read_times(session)
    own_sets = {
        variant.id: own
        for own, variants in _by_set(session, actor).items()
        if _needs_list(own, variants, read_times, now)
        for variant in variants
    }
    return list(
        dict.fromkeys(
            own_sets[variant_id]
            for variant_id in _in_order(session, actor)[0]
            if variant_id in own_sets
        )
    )


def _in_order(session: Session, actor: Actor) -> tuple[list[UUID], set[UUID]]:
    """Each owned printing that has a number, once, and which of them are dear."""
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
    dear = {item.variant_id for item in found if _worth(item) >= DEAR}
    returned = session.scalars(_returned(actor)).all()
    numbered.update(returned)
    order = dict.fromkeys([*graded, *ungraded, *returned])
    return [item for item in order if item in numbered], dear


def _worth(item: Opportunity) -> Decimal:
    return max(item.raw_value or Decimal(0), item.facts.top_value or Decimal(0))


def _usefulness(item: Opportunity) -> tuple[int, Decimal, Decimal]:
    """Dear cards, the dearest first.

    Then cards that pay by a price we have, to see how often PSA gives the grade that it takes, and
    those without a price: the smallest rise that makes grading pay, then the dearest card.
    """
    if (worth := _worth(item)) >= DEAR:
        return -1, Decimal(0), -worth
    top = item.facts.top_value
    pays = item.advice.upside is not None and item.advice.upside > 0
    needed, raw = item.advice.needed_top_value, item.raw_value or Decimal(0)
    times = needed / raw if needed is not None and raw else Decimal("Infinity")
    return 1 if top is None else 0 if pays else 2, times, -raw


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


def _returned(actor: Actor) -> Select[UUID]:
    """With a grade in a submission, and never asked about: mostly cards that are sold by now.

    How often PSA gives them a 10 is needed to judge the user's own results. Once is enough.
    """
    return (
        select(SubmissionItem.variant_id)
        .join(CardVariant, CardVariant.id == SubmissionItem.variant_id)
        .join(CardVariant.definition)
        .outerjoin(
            SaleLink,
            and_(
                SaleLink.workspace_id == SubmissionItem.workspace_id,
                SaleLink.variant_id == SubmissionItem.variant_id,
            ),
        )
        .where(
            SubmissionItem.workspace_id == actor.workspace_id,
            SubmissionItem.outcome == "graded",
            SaleLink.checked_at.is_(None),
            CardDefinition.kind == "card",
            CardDefinition.number != "",
        )
        .group_by(SubmissionItem.variant_id)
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
        .where(SaleLink.workspace_id == actor.workspace_id, service.is_in_use())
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
    """One copy of each printing that needs a person, the dearest first."""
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
        .where(
            SaleLink.workspace_id == actor.workspace_id,
            SaleLink.status == "review",
            service.is_in_use(),
        )
        .order_by(SaleLink.variant_id)
    ).all()
    if not limit or not rows:
        return []
    place = {variant_id: index for index, variant_id in enumerate(_in_order(session, actor)[0])}
    found = sorted(rows, key=lambda row: place.get(row[1].variant_id, len(place)))
    return [(card_id, link) for card_id, link in found[offset : offset + limit]]


def purge() -> int:
    """For when the source may no longer be used. What people recorded themselves stays."""
    with session_scope() as session:
        workspaces = workspace_ids(session)
    removed = 0
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            removed += service.purge(session, workspace_id)
    with session_scope() as session:
        set_lists.purge(session)
        medians.purge(session)
    return removed
