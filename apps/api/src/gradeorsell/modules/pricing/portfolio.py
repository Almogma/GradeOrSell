"""Totals over the collection. What is unknown is counted, never filled in."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant, Game
from gradeorsell.modules.collections.models import Collection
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
    amount: Decimal


@dataclass(frozen=True)
class Summary:
    estimates: dict[str, Decimal]
    invested: dict[str, Decimal]
    copies: int
    raw: int
    graded: int
    sealed: int
    priced: int
    review: int
    without_cost: int
    by_game: list[Slice]
    by_collection: list[Slice]


def summarize(session: Session, actor: Actor, collection_id: UUID | None) -> Summary:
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

    def slices(key: InstrumentedAttribute[Any], names: dict[Any, str]) -> list[Slice]:
        # A source has one currency, so its amounts can be added.
        amount = func.coalesce(func.sum(PriceProduct.amount).filter(has_estimate), 0)
        rows = grouped((key,), func.count(), priced, amount)
        found = [Slice(str(row[0]), names[row[0]], row[1], row[2], row[3]) for row in rows]
        return sorted(found, key=lambda item: (-item.amount, -item.copies))

    collections = {
        row[0]: row[1]
        for row in session.execute(
            select(Collection.id, Collection.name).where(
                Collection.workspace_id == actor.workspace_id
            )
        )
    }
    games = {row[0]: row[1] for row in session.execute(select(Game.slug, Game.name))}
    return Summary(
        estimates={
            row[0]: row[1]
            for row in grouped(
                (PriceProduct.currency,), func.sum(PriceProduct.amount).filter(has_estimate)
            )
            if row[0] and row[1] is not None
        },
        invested={
            row[0]: row[1] + row[2]
            for row in grouped(
                (CardAcquisition.currency,),
                func.coalesce(func.sum(CardAcquisition.price), 0),
                func.coalesce(func.sum(CardAcquisition.expenses), 0),
            )
            if row[0]
        },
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
