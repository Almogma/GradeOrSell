"""Record that copies were sold, take that back, and add up what was earned."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from gradeorsell.core.db import one_of
from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import CardAcquisition, OwnedCard
from gradeorsell.modules.selling.models import CardDisposal
from gradeorsell.modules.selling.results import Money, Result, Totals, result_of, total
from gradeorsell.modules.submissions import service as submissions


class InSubmissionError(AppError):
    status = 409
    code = "in_submission"
    message = "A card is in a grading submission. Take it out or record its result first."


@dataclass(frozen=True)
class Terms:
    """The same for each copy that was sold together."""

    sold_on: date
    price: Decimal
    fees: Decimal
    currency: str
    sold_to: str


@dataclass(frozen=True)
class Sold:
    copy: OwnedCard
    disposal: CardDisposal
    result: Result


def sell(session: Session, actor: Actor, card_ids: set[UUID], terms: Terms) -> None:
    """All of them, or none."""
    inventory.start_change(session, actor)
    if submissions.in_progress(session, actor) & card_ids:
        raise InSubmissionError
    inventory.let_go(session, actor, card_ids, terms.sold_on)
    session.add_all(
        CardDisposal(owned_card_id=card_id, workspace_id=actor.workspace_id, **vars(terms))
        for card_id in card_ids
    )
    session.flush()
    for card_id in card_ids:
        _audit(session, actor, "card.sold", card_id, terms)


def take_back(session: Session, actor: Actor, card_id: UUID) -> None:
    """The sale did not happen, or was entered by mistake."""
    inventory.start_change(session, actor)
    disposal = session.scalar(
        select(CardDisposal).where(
            CardDisposal.owned_card_id == card_id, CardDisposal.workspace_id == actor.workspace_id
        )
    )
    if disposal is None:
        raise NotFoundError
    terms = Terms(
        disposal.sold_on, disposal.price, disposal.fees, disposal.currency, disposal.sold_to
    )
    session.execute(
        delete(CardDisposal).where(
            CardDisposal.owned_card_id == card_id, CardDisposal.workspace_id == actor.workspace_id
        )
    )
    inventory.take_back(session, actor, card_id)
    _audit(session, actor, "card.sale_undone", card_id, terms)


def history(
    session: Session, actor: Actor, currency: str, *, limit: int, offset: int
) -> tuple[list[Sold], Totals]:
    """The newest first, and the totals of all of them."""
    disposals = session.scalars(
        select(CardDisposal)
        .where(CardDisposal.workspace_id == actor.workspace_id)
        .order_by(CardDisposal.sold_on.desc(), CardDisposal.owned_card_id.desc())
    ).all()
    results = _results(session, actor, disposals, currency)
    shown = disposals[offset : offset + limit]
    copies = {
        copy.id: copy
        for copy in inventory.get_many(session, actor, [item.owned_card_id for item in shown])
    }
    return (
        [
            Sold(copies[item.owned_card_id], item, results[item.owned_card_id])
            for item in shown
            if item.owned_card_id in copies
        ],
        total(results.values()),
    )


def get(session: Session, actor: Actor, card_id: UUID, currency: str) -> Sold:
    copy = inventory.get(session, actor, card_id)
    disposal = session.get(CardDisposal, card_id)
    if disposal is None:
        raise NotFoundError
    return Sold(copy, disposal, _results(session, actor, [disposal], currency)[card_id])


def _results(
    session: Session, actor: Actor, disposals: Sequence[CardDisposal], currency: str
) -> dict[UUID, Result]:
    ids = [item.owned_card_id for item in disposals]
    if not ids:
        return {}
    paid = {
        row.owned_card_id: _cost(row)
        for row in session.scalars(
            select(CardAcquisition).where(
                CardAcquisition.workspace_id == actor.workspace_id,
                one_of(CardAcquisition.owned_card_id, ids),
            )
        )
    }
    grading: Mapping[UUID, list[Money | None]] = {
        card_id: [
            None if spent.amount is None else Money(spent.amount, spent.currency, spent.day)
            for spent in found
        ]
        for card_id, found in submissions.spent_on(session, actor, ids).items()
    }
    amounts = [item for item in paid.values() if item is not None]
    amounts += [item for found in grading.values() for item in found if item is not None]
    days = {item.sold_on for item in disposals} | {item.day for item in amounts if item.day}
    rates = currencies.on_days(session, days)
    results = {}
    for item in disposals:

        def convert(money: Money, sold_on: date = item.sold_on) -> Decimal | None:
            day = money.day or sold_on
            return rates.get(day, currencies.NO_RATES).convert(
                money.amount, money.currency, currency
            )

        results[item.owned_card_id] = result_of(
            Money(item.price, item.currency, item.sold_on),
            Money(item.fees, item.currency, item.sold_on),
            paid.get(item.owned_card_id),
            grading.get(item.owned_card_id, []),
            convert,
        )
    return results


def _cost(paid: CardAcquisition) -> Money | None:
    if paid.price is None or paid.currency is None:
        return None
    return Money(paid.price + (paid.expenses or 0), paid.currency, paid.acquired_on)


def _audit(session: Session, actor: Actor, action: str, card_id: UUID, terms: Terms) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="card",
        subject_id=card_id,
        details={name: str(value) for name, value in vars(terms).items()},
    )
