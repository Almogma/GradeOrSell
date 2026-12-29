"""Totals over the collection. What is unknown is counted, never filled in."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant, Game
from gradeorsell.modules.collections.models import Collection
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import NO_RATES
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import CardAcquisition, OwnedCard
from gradeorsell.modules.inventory.service import CardFilter, conditions_of, has_stale_price
from gradeorsell.modules.pricing import graded_holdings
from gradeorsell.modules.pricing.graded_holdings import GradedHoldings
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.pricing.service import is_match_of_copy

LARGEST = 8


@dataclass(frozen=True)
class Slice:
    key: str | None
    """None: everything that is not among the largest."""
    name: str
    copies: int
    priced: int
    amount: Decimal | None
    """In the wanted currency. None when it cannot be converted."""


@dataclass(frozen=True)
class Gain:
    """Of the copies that have both a known cost and an estimate. Nothing was sold."""

    amount: Decimal
    cost: Decimal
    copies: int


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
    stale: int
    """Copies whose price the source has not confirmed for two weeks."""
    by_game: list[Slice]
    by_collection: list[Slice]
    by_set: list[Slice]
    by_rarity: list[Slice]
    by_kind: list[Slice]
    gain: Gain | None
    graded_holdings: GradedHoldings


def _total(parts: Iterable[Decimal | None]) -> Decimal | None:
    """An incomplete total would look like a complete one, so there is none."""
    total = Decimal(0)
    for part in parts:
        if part is None:
            return None
        total += part
    return total


def _largest(slices: list[Slice]) -> list[Slice]:
    if len(slices) <= LARGEST:
        return slices
    rest = slices[LARGEST:]
    others = Slice(
        key=None,
        name="",
        copies=sum(item.copies for item in rest),
        priced=sum(item.priced for item in rest),
        amount=_total(item.amount for item in rest),
    )
    return [*slices[:LARGEST], others]


def summarize(session: Session, actor: Actor, wanted: CardFilter, currency: str) -> Summary:
    conditions = conditions_of(actor, wanted)
    is_ungraded = OwnedCard.grading_company.is_(None)
    has_estimate = and_(is_ungraded, PriceProduct.amount.is_not(None))
    priced = func.count().filter(has_estimate)

    def grouped(
        columns: Sequence[Any], *figures: Any, only: Sequence[ColumnElement[bool]] = ()
    ) -> Sequence[Any]:
        query = (
            select(*columns, *figures)
            .select_from(OwnedCard)
            .join(OwnedCard.variant)
            .join(CardVariant.definition)
            .join(CardDefinition.card_set)
            .join(OwnedCard.acquisition)
            .outerjoin(PriceMatch, is_match_of_copy())
            .outerjoin(PriceMatch.product)
            .where(*conditions, *only)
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
        func.count().filter(has_stale_price()),
    )
    copies, sealed, graded, with_estimate, review, without_cost, stale = counts

    rates = currencies.latest(session)
    estimates = {
        row[0]: row[1]
        for row in grouped(
            (PriceProduct.currency,), func.sum(PriceProduct.amount).filter(has_estimate)
        )
        if row[0] and row[1] is not None
    }

    def slices(
        key: InstrumentedAttribute[Any],
        names: dict[Any, str] | None = None,
        *only: ColumnElement[bool],
    ) -> list[Slice]:
        # One part can have prices of several sources, and so in several currencies.
        amount = func.coalesce(func.sum(PriceProduct.amount).filter(has_estimate), 0)
        parts: dict[Any, list[Any]] = {}
        for row in grouped((key, PriceProduct.currency), func.count(), priced, amount, only=only):
            parts.setdefault(row[0], []).append(row)
        found = [
            Slice(
                str(part),
                names[part] if names else str(part),
                sum(row[2] for row in rows),
                sum(row[3] for row in rows),
                _total(rates.convert(row[4], row[1] or currency, currency) for row in rows),
            )
            for part, rows in parts.items()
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
    both = and_(has_estimate, CardAcquisition.price.is_not(None))
    compared = [
        tuple(row)
        for row in grouped(
            (CardAcquisition.currency, CardAcquisition.acquired_on, PriceProduct.currency),
            func.count().filter(both),
            func.sum(CardAcquisition.price + func.coalesce(CardAcquisition.expenses, 0)).filter(
                both
            ),
            func.sum(PriceProduct.amount).filter(both),
        )
        if row[3]
    ]
    invested: dict[str, Decimal] = {}
    for paid_in, _, amount in costs:
        invested[paid_in] = invested.get(paid_in, Decimal(0)) + amount
    then = currencies.on_days(session, {day for _, day, _ in costs if day is not None})

    def gain() -> Gain | None:
        cost, value, counted = Decimal(0), Decimal(0), 0
        for paid_in, day, source, count, paid, estimate in compared:
            paid_then = then.get(day, NO_RATES).convert(paid, paid_in, currency)
            worth_now = rates.convert(estimate, source, currency)
            if paid_then is not None and worth_now is not None:
                cost, value, counted = cost + paid_then, value + worth_now, counted + count
        return Gain(value - cost, cost, counted) if counted else None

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
        stale=stale,
        by_game=slices(CardSet.game_slug, games),
        by_collection=slices(OwnedCard.collection_id, collections),
        by_set=_largest(slices(CardSet.name)),
        by_rarity=_largest(slices(CardVariant.rarity, None, CardDefinition.kind == "card")),
        by_kind=slices(CardDefinition.kind, None, is_ungraded),
        gain=gain(),
        graded_holdings=graded_holdings.value(session, actor, conditions, currency),
    )
