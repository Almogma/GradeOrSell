"""Find the copies without a price, and record what several of them cost together."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, delete, select
from sqlalchemy.orm import Session

from gradeorsell.core.db import one_of
from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.models import CardDefinition, CardVariant
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import CardAcquisition, OwnedCard, ever_held_by
from gradeorsell.modules.inventory.service import CardFilter, conditions_of
from gradeorsell.modules.pricing import graded_holdings
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.pricing.service import is_match_of_copy
from gradeorsell.modules.purchases.models import Purchase, PurchaseShare
from gradeorsell.modules.purchases.split import Method, split


class CostKnownError(AppError):
    status = 409
    code = "cost_known"
    message = "What one of the cards cost is already known."


class NoValueToSplitError(AppError):
    status = 409
    code = "no_value_to_split"
    message = "One of the cards has no known value, so the total cannot be divided by value."


@dataclass(frozen=True)
class Terms:
    """What the user knows about a purchase."""

    total: Decimal
    currency: str
    acquired_on: date | None
    source: str
    method: Method


@dataclass(frozen=True)
class _Copy:
    id: UUID
    name: str
    paid: CardAcquisition
    printing: tuple[Any, ...]
    """Copies that share it are the same to a buyer."""
    value: Decimal | None
    """What one sells for today, in the currency of the user."""


@dataclass
class Group:
    """Equal copies without a price."""

    name: str
    value: Decimal | None
    ids: list[UUID] = field(default_factory=list)


@dataclass(frozen=True)
class Missing:
    groups: list[Group]
    """The most valuable first, because their price says the most about the profit."""
    copies: int
    without_cost: int
    value: Decimal
    """Of all copies that have one."""
    value_with_cost: Decimal


@dataclass(frozen=True)
class Division:
    parts: dict[UUID, Decimal]
    """Empty when it cannot be divided this way."""
    without_value: list[UUID]


def _copies(
    session: Session, actor: Actor, conditions: Sequence[ColumnElement[bool]]
) -> list[_Copy]:
    wanted = actor.user.preferences.currency
    rates = currencies.latest(session)
    graded = graded_holdings.values(session, actor, conditions, wanted)
    rows = session.execute(
        select(
            OwnedCard.id,
            OwnedCard.variant_id,
            OwnedCard.grading_company,
            OwnedCard.grade,
            OwnedCard.grade_label,
            CardDefinition.name,
            CardAcquisition,
            PriceProduct.amount,
            PriceProduct.currency,
        )
        .join(OwnedCard.variant)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .join(OwnedCard.acquisition)
        .outerjoin(PriceMatch, is_match_of_copy())
        .outerjoin(PriceMatch.product)
        .where(*conditions)
        .order_by(OwnedCard.created_at, OwnedCard.id)
    )
    found = []
    for card_id, variant_id, company, grade, label, name, paid, amount, currency in rows:
        if company is not None:
            value = graded.get((variant_id, company, grade))
        else:
            value = rates.convert(amount, currency, wanted) if amount and currency else None
        # Expenses that are known keep their currency, so those copies stand apart.
        printing = (variant_id, company, grade, label, paid.currency)
        found.append(_Copy(card_id, name, paid, printing, value or None))
    return found


def missing(session: Session, actor: Actor, wanted: CardFilter) -> Missing:
    copies = _copies(session, actor, conditions_of(actor, wanted))
    groups: dict[tuple[Any, ...], Group] = {}
    for copy in copies:
        if copy.paid.price is None:
            groups.setdefault(copy.printing, Group(copy.name, copy.value)).ids.append(copy.id)
    return Missing(
        groups=sorted(
            groups.values(),
            key=lambda group: (-(group.value or 0), group.name.casefold(), group.ids[0]),
        ),
        copies=len(copies),
        without_cost=sum(len(group.ids) for group in groups.values()),
        value=_sum(copy.value for copy in copies),
        value_with_cost=_sum(copy.value for copy in copies if copy.paid.price is not None),
    )


def _sum(amounts: Iterable[Decimal | None]) -> Decimal:
    return sum((amount for amount in amounts if amount is not None), Decimal(0))


def _bought_together(
    session: Session, actor: Actor, card_ids: set[UUID], currency: str
) -> list[_Copy]:
    """All of them, or an error. A price that is known is never replaced."""
    copies = _copies(
        session, actor, [ever_held_by(actor.workspace_id), one_of(OwnedCard.id, card_ids)]
    )
    if len(copies) != len(card_ids):
        raise NotFoundError
    for copy in copies:
        paid = copy.paid
        if paid.price is not None or (paid.expenses is not None and paid.currency != currency):
            raise CostKnownError
    return copies


def _divide(copies: Sequence[_Copy], terms: Terms) -> Division:
    without_value = [copy.id for copy in copies if copy.value is None]
    if terms.method == "value" and without_value:
        return Division({}, without_value)
    weights = [
        copy.value if terms.method == "value" and copy.value else Decimal(1) for copy in copies
    ]
    parts = split(terms.total, weights, terms.currency)
    return Division(
        {copy.id: part for copy, part in zip(copies, parts, strict=True)}, without_value
    )


def preview(session: Session, actor: Actor, card_ids: set[UUID], terms: Terms) -> Division:
    """What `record` would do."""
    return _divide(_bought_together(session, actor, card_ids, terms.currency), terms)


def record(session: Session, actor: Actor, card_ids: set[UUID], terms: Terms) -> UUID:
    """All of them, or none. Only what was unknown is filled in."""
    inventory.start_change(session, actor)
    copies = _bought_together(session, actor, card_ids, terms.currency)
    parts = _divide(copies, terms).parts
    if not parts:
        raise NoValueToSplitError
    purchase = Purchase(
        id=uuid7(), workspace_id=actor.workspace_id, copies=len(copies), **vars(terms)
    )
    session.add(purchase)
    session.flush()
    changes = {copy.id: _unknown_of(copy.paid, terms, parts[copy.id]) for copy in copies}
    inventory.change_each(session, actor, changes)
    session.add_all(
        PurchaseShare(
            purchase_id=purchase.id,
            owned_card_id=card_id,
            workspace_id=actor.workspace_id,
            amount=parts[card_id],
            filled=sorted(change),
        )
        for card_id, change in changes.items()
    )
    session.flush()
    _audit(session, actor, "purchase.recorded", purchase)
    return purchase.id


def _unknown_of(paid: CardAcquisition, terms: Terms, part: Decimal) -> dict[str, Any]:
    change: dict[str, Any] = {"price": part}
    if paid.currency is None:
        change["currency"] = terms.currency
    if paid.acquired_on is None and terms.acquired_on is not None:
        change["acquired_on"] = terms.acquired_on
    if not paid.source and terms.source:
        change["source"] = terms.source
    return change


def _still_holds() -> ColumnElement[bool]:
    """Nobody changed the price of the copy since. Joins the share, its purchase and the copy."""
    return and_(
        CardAcquisition.price == PurchaseShare.amount,
        CardAcquisition.currency == Purchase.currency,
    )


def undo(session: Session, actor: Actor, purchase_id: UUID) -> None:
    """Forget the purchase, and what it filled in. A price that was changed since stays."""
    inventory.start_change(session, actor)
    purchase = session.scalar(
        select(Purchase).where(
            Purchase.id == purchase_id, Purchase.workspace_id == actor.workspace_id
        )
    )
    if purchase is None:
        raise NotFoundError
    rows = session.execute(
        select(PurchaseShare, CardAcquisition)
        .join(Purchase, Purchase.id == PurchaseShare.purchase_id)
        .join(CardAcquisition, CardAcquisition.owned_card_id == PurchaseShare.owned_card_id)
        .where(PurchaseShare.purchase_id == purchase_id, _still_holds())
    )
    changes = {}
    for share, paid in rows:
        change: dict[str, Any] = {"price": None}
        # Expenses that were added since still need their currency.
        if "currency" in share.filled and paid.expenses is None:
            change["currency"] = None
        if "acquired_on" in share.filled and paid.acquired_on == purchase.acquired_on:
            change["acquired_on"] = None
        if "source" in share.filled and paid.source == purchase.source:
            change["source"] = ""
        changes[share.owned_card_id] = change
    if changes:
        inventory.change_each(session, actor, changes)
    _audit(session, actor, "purchase.undone", purchase)
    session.execute(
        delete(Purchase).where(
            Purchase.id == purchase_id, Purchase.workspace_id == actor.workspace_id
        )
    )


def recent(session: Session, actor: Actor, limit: int) -> Sequence[Purchase]:
    return session.scalars(
        select(Purchase)
        .where(Purchase.workspace_id == actor.workspace_id)
        .order_by(Purchase.created_at.desc(), Purchase.id.desc())
        .limit(limit)
    ).all()


def origin_of(session: Session, actor: Actor, card_id: UUID) -> Purchase | None:
    """The purchase that the price of a copy is a part of.

    None when the price was entered for this copy, or is not known.
    """
    inventory.get(session, actor, card_id)
    return session.scalars(
        select(Purchase)
        .join(PurchaseShare, PurchaseShare.purchase_id == Purchase.id)
        .join(CardAcquisition, CardAcquisition.owned_card_id == PurchaseShare.owned_card_id)
        .where(
            PurchaseShare.owned_card_id == card_id,
            PurchaseShare.workspace_id == actor.workspace_id,
            _still_holds(),
        )
        .order_by(Purchase.created_at.desc())
        .limit(1)
    ).first()


def _audit(session: Session, actor: Actor, action: str, purchase: Purchase) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="purchase",
        subject_id=purchase.id,
        details={
            name: str(getattr(purchase, name))
            for name in ("total", "currency", "acquired_on", "source", "method", "copies")
        },
    )
