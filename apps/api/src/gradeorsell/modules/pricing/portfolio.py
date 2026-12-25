"""Totals over the collection. What is unknown is counted, never filled in."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant, Game
from gradeorsell.modules.collections.models import Collection
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import NO_RATES
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import CardAcquisition, OwnedCard
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.pricing.service import is_match_of_copy


@dataclass(frozen=True)
class Slice:
    key: str
    name: str
    copies: int
    priced: int
    amount: Decimal | None
    """In the wanted currency. None when it cannot be converted."""


@dataclass(frozen=True)
class Summary:
    estimates: dict[str, Decimal]
    invested: dict[str, Decimal]
    estimate_total: Decimal | None
    """In the wanted currency at today's rates. None when a part cannot be converted."""
    invested_total: Decimal | None
    """In the wanted currency, each cost at the rate of the day it was paid."""
    rate_day: date | None
    copies: int
    raw: int
    graded: int
    sealed: int
    priced: int
    review: int
    without_cost: int
    by_game: list[Slice]
    by_collection: list[Slice]


def _total(parts: Iterable[Decimal | None]) -> Decimal | None:
    """An incomplete total would look like a complete one, so there is none."""
    total = Decimal(0)
    for part in parts:
        if part is None:
            return None
        total += part
    return total


def summarize(session: Session, actor: Actor, collection_id: UUID | None, currency: str) -> Summary:
    conditions = [OwnedCard.workspace_id == actor.workspace_id]
    if collection_id is not None:
        conditions.append(OwnedCard.collection_id == collection_id)
    is_ungraded = OwnedCard.grading_company.is_(None)
    has_estimate = and_(is_ungraded, PriceProduct.amount.is_not(None))
    priced = func.count().filter(has_estimate)

    def grouped(columns: Sequence[Any], *figures: Any) -> Sequence[Any]:
        query = (
            select(*columns, *figures)
            .select_from(OwnedCard)
            .join(OwnedCard.variant)
            .join(CardVariant.definition)
            .join(CardDefinition.card_set)
            .join(OwnedCard.acquisition)
            .outerjoin(PriceMatch, is_match_of_copy())
            .outerjoin(PriceMatch.product)
            .where(*conditions)
        )
        return session.execute(query.group_by(*columns)).all()

    [counts] = grouped(
        (),
        func.count(),
        func.count().filter(CardDefinition.kind == "sealed"),
        func.count().filter(~is_ungraded),
        priced,
        func.count().filter(and_(is_ungraded, PriceMatch.status == "review")),
        func.count().filter(CardAcquisition.price.is_(None)),
    )
    copies, sealed, graded, with_estimate, review, without_cost = counts

    rates = currencies.latest(session)
    estimates = {
        row[0]: row[1]
        for row in grouped(
            (PriceProduct.currency,), func.sum(PriceProduct.amount).filter(has_estimate)
        )
        if row[0] and row[1] is not None
    }

    def slices(key: InstrumentedAttribute[Any], names: dict[Any, str]) -> list[Slice]:
        # A source has one currency, so its amounts can be added.
        amount = func.coalesce(func.sum(PriceProduct.amount).filter(has_estimate), 0)
        rows = grouped((key,), func.count(), priced, amount)
        source = next(iter(estimates), currency)
        found = [
            Slice(
                str(row[0]),
                names[row[0]],
                row[1],
                row[2],
                rates.convert(row[3], source, currency),
            )
            for row in rows
        ]
        return sorted(found, key=lambda item: (-(item.amount or 0), -item.copies))

    collections = {
        row[0]: row[1]
        for row in session.execute(
            select(Collection.id, Collection.name).where(
                Collection.workspace_id == actor.workspace_id
            )
        )
    }
    costs = [
        (row[0], row[1], row[2] + row[3])
        for row in grouped(
            (CardAcquisition.currency, CardAcquisition.acquired_on),
            func.coalesce(func.sum(CardAcquisition.price), 0),
            func.coalesce(func.sum(CardAcquisition.expenses), 0),
        )
        if row[0]
    ]
    invested: dict[str, Decimal] = {}
    for paid_in, _, amount in costs:
        invested[paid_in] = invested.get(paid_in, Decimal(0)) + amount
    then = currencies.on_days(session, {day for _, day, _ in costs if day is not None})
    games = {row[0]: row[1] for row in session.execute(select(Game.slug, Game.name))}
    return Summary(
        estimates=estimates,
        invested=invested,
        estimate_total=_total(
            rates.convert(amount, paid_in, currency) for paid_in, amount in estimates.items()
        ),
        invested_total=_total(
            then.get(day, NO_RATES).convert(amount, paid_in, currency)
            for paid_in, day, amount in costs
        ),
        rate_day=rates.day if set(estimates) - {currency} else None,
        copies=copies,
        raw=copies - sealed - graded,
        graded=graded,
        sealed=sealed,
        priced=with_estimate,
        review=review,
        without_cost=without_cost,
        by_game=slices(CardSet.game_slug, games),
        by_collection=slices(OwnedCard.collection_id, collections),
    )
