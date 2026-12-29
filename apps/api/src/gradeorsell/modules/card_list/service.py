"""The owned cards by everything that is known about them, also by what a grade would leave.

The inventory knows the copies and their prices. What grading leaves is calculated, so it is
joined here, above both.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, cast
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings
from gradeorsell.core.money import Currency
from gradeorsell.modules.graded_sales import prices
from gradeorsell.modules.graded_sales.prices import GradePrice
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.inventory.service import CardFilter

Sort = Literal[inventory.SortKey, "return_9", "return_10"]
NINE, TEN = Decimal(9), Decimal(10)
_GRADES: dict[Sort, Decimal] = {"return_9": NINE, "return_10": TEN}
Limits = Mapping[Decimal, Decimal]
"""The least that a sale with a grade must leave, by grade."""


@dataclass(frozen=True)
class _Return:
    """What a grade leaves against selling raw, as a part of what is tied up."""

    rate: Decimal
    is_shown: bool
    """A gain at a price that is not sure is never shown as a gain, so it neither fits a limit
    nor leads the list. A loss is shown, because it raises no hopes."""


def search(
    session: Session,
    actor: Actor,
    settings: Settings,
    cards: CardFilter,
    limits: Limits,
    *,
    sort: Sort,
    descending: bool,
    limit: int,
    offset: int,
) -> tuple[Sequence[OwnedCard], int]:
    grade = _GRADES.get(sort)
    returns = _returns(session, actor, settings) if limits or grade is not None else {}
    return inventory.search(
        session,
        actor,
        cards,
        only=_fitting(returns, limits),
        first=None if grade is None else _ordered(returns, grade, descending=descending),
        # Those without a return follow by their value.
        sort="value" if grade is not None else cast(inventory.SortKey, sort),
        descending=descending or grade is not None,
        limit=limit,
        offset=offset,
    )


def ids_of(
    session: Session,
    actor: Actor,
    settings: Settings,
    cards: CardFilter,
    limits: Limits,
    limit: int,
) -> Sequence[UUID]:
    returns = _returns(session, actor, settings) if limits else {}
    return inventory.ids_of(session, actor, cards, limit, only=_fitting(returns, limits))


_Returns = dict[UUID, dict[Decimal, _Return]]


def _returns(session: Session, actor: Actor, settings: Settings) -> _Returns:
    """Of every raw copy, by grade.

    Always of the whole collection: this is what other pages calculate too, and share.
    """
    currency = cast(Currency, actor.user.preferences.currency)
    everything = CardFilter()
    rows, _ = prices.search(session, actor, settings, everything, currency)
    own, shared = {}, {}
    for row in rows:
        found = {price.grade: known for price in row.prices if (known := _return(price))}
        if row.item.is_shared:
            shared[row.item.variant_id] = found
        else:
            own[row.item.card_id] = found
    return {
        card_id: own[card_id] if card_id in own else shared.get(variant_id, {})
        for card_id, variant_id in inventory.ungraded_cards(session, actor, everything)
    }


def _return(price: GradePrice) -> _Return | None:
    if price.rate is None:
        return None
    return _Return(price.rate, is_shown=price.is_sure or price.rate <= 0)


def _fitting(returns: _Returns, limits: Limits) -> list[UUID] | None:
    """None: every card fits, also those that cannot be graded."""
    if not limits:
        return None

    def fits(found: dict[Decimal, _Return]) -> bool:
        return all(
            (known := found.get(grade)) is not None and known.is_shown and known.rate >= least
            for grade, least in limits.items()
        )

    return [card_id for card_id, found in returns.items() if fits(found)]


def _ordered(returns: _Returns, grade: Decimal, *, descending: bool) -> list[UUID]:
    """Those with a return. What is not sure comes after all that is, in both directions."""
    known = [(card_id, found[grade]) for card_id, found in returns.items() if grade in found]
    sign = -1 if descending else 1
    known.sort(key=lambda item: (not item[1].is_shown, sign * item[1].rate, item[0]))
    return [card_id for card_id, _ in known]
