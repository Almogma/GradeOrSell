"""Prices that a user waits for, of cards that need not be in the collection."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import chain, zip_longest
from typing import Literal, cast
from uuid import UUID

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session, contains_eager

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.core.money import Currency
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.grading.fees import PSA
from gradeorsell.modules.identity.service import Actor, workspace_ids
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.marketplaces.registry import near_mint_source
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.watchlist.models import Watch

MOST = 100
"""Of one user. The sales of each graded one are looked up every day."""
FOUND = 20
SHORTEST = 2
"""One letter fits thousands of cards."""
OLD_SALES = timedelta(days=10)
"""Sales that were read longer ago say nothing about the price of today."""
MOST_SALES = Decimal("0.7")
"""Of the last sales of a PSA 10 have to be at the price that is waited for, or beyond it. By their
middle alone, a watch at 10% below went off by chance for one card in seven within a month. This way
it is one in 25, and a true fall of 25% is still found in six of seven cases."""

Grade = Literal["raw", "10"]
Direction = Literal["above", "below"]


class WatchlistFullError(AppError):
    status = 409
    code = "watchlist_full"
    message = f"At most {MOST} prices can be watched. Remove one first."


@dataclass(frozen=True)
class Now:
    """What a card is worth today, in the currency that was asked for."""

    amount: Decimal
    is_sure: bool
    """Whether an alert may rest on it."""
    sales: int | None
    """That it rests on. None: it is the market price of a raw copy."""
    at: datetime | None
    last_sold_on: date | None = None
    """The newest of these sales."""
    amounts: tuple[Decimal, ...] = ()
    """All of them."""


@dataclass(frozen=True)
class Watched:
    watch: Watch
    now: Now | None
    """None: not known yet."""
    is_unknown: bool = False
    """The source of graded sales has no such card, so waiting does not help."""


@dataclass(frozen=True)
class Listed:
    product: PriceProduct
    raw: Now | None
    ten: Now | None


def list_all(session: Session, actor: Actor) -> list[Watched]:
    """From the newest."""
    return _with_prices(
        session,
        session.scalars(
            select(Watch)
            .join(Watch.product)
            .options(contains_eager(Watch.product))
            .where(Watch.workspace_id == actor.workspace_id)
            .order_by(Watch.created_at.desc(), Watch.id)
        ).all(),
    )


def reached(session: Session, actor: Actor) -> list[Watched]:
    """Those that wait, and whose price is there by a number that can be relied on."""
    waiting = [
        found
        for found in list_all(session, actor)
        if found.watch.reached_at is None and found.now and found.now.is_sure
    ]
    return [found for found in waiting if _is_reached(found)]


def watch(
    session: Session,
    actor: Actor,
    settings: Settings,
    product_id: UUID,
    grade: Grade,
    direction: Direction,
    amount: Decimal,
) -> Watch:
    """Replaces the one that is there, and waits again if it was reached."""
    # One after the other, or two at once would both add it, or pass the limit.
    inventory.start_change(session, actor)
    known = session.scalar(
        select(PriceProduct.id).where(PriceProduct.id == product_id, *_of_market(settings))
    )
    if known is None:
        raise NotFoundError
    mine = select(Watch).where(Watch.workspace_id == actor.workspace_id)
    found = session.scalar(mine.where(Watch.product_id == product_id, Watch.grade == grade))
    if found is None:
        if (session.scalar(select(func.count()).select_from(mine.subquery())) or 0) >= MOST:
            raise WatchlistFullError
        found = Watch(workspace_id=actor.workspace_id, product_id=product_id, grade=grade)
        session.add(found)
    found.direction, found.amount = direction, amount
    found.currency = actor.user.preferences.currency
    found.created_at, found.reached_at = utcnow(), None
    session.flush()
    return found


def remove(session: Session, actor: Actor, watch_id: UUID) -> None:
    actor.require_editor()
    found = session.scalar(
        select(Watch).where(Watch.id == watch_id, Watch.workspace_id == actor.workspace_id)
    )
    if found is None:
        raise NotFoundError
    session.delete(found)


def search(session: Session, settings: Settings, words: str, currency: Currency) -> list[Listed]:
    """Cards of the market by name, number or set, the dearest first."""
    if len(words.strip()) < SHORTEST:
        return []
    query = select(PriceProduct).where(*_of_market(settings), PriceProduct.amount.is_not(None))
    for word in words.split():
        query = query.where(
            or_(
                PriceProduct.name.icontains(word, autoescape=True),
                PriceProduct.number.icontains(word, autoescape=True),
                PriceProduct.set_name.icontains(word, autoescape=True),
            )
        )
    products = session.scalars(
        query.order_by(PriceProduct.amount.desc(), PriceProduct.id).limit(FOUND)
    ).all()
    rates = currencies.latest(session)
    tens = buying.tens_of(session, [product.id for product in products])
    return [
        Listed(
            product=product,
            raw=_raw(product, rates, currency),
            ten=_ten(tens.get(product.id), rates, currency),
        )
        for product in products
    ]


def to_look_up() -> list[UUID]:
    """Cards whose PSA 10 somebody waits for, one of each workspace in turn. Their sales are asked
    about before all others."""
    with session_scope() as session:
        workspaces = workspace_ids(session)
    lists: list[Sequence[UUID]] = []
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            lists.append(
                session.scalars(
                    select(Watch.product_id)
                    .where(
                        Watch.workspace_id == workspace_id,
                        Watch.grade == "10",
                        Watch.reached_at.is_(None),
                    )
                    .order_by(Watch.created_at)
                ).all()
            )
    return list(dict.fromkeys(filter(None, chain.from_iterable(zip_longest(*lists)))))


def _of_market(settings: Settings) -> tuple[ColumnElement[bool], ...]:
    return (
        PriceProduct.provider == (near_mint_source(settings) or ""),
        PriceProduct.kind == "card",
    )


def _with_prices(session: Session, watches: Sequence[Watch]) -> list[Watched]:
    rates = currencies.latest(session)
    graded: Collection[UUID] = {item.product_id for item in watches if item.grade == "10"}
    tens = buying.tens_of(session, graded)

    def now(item: Watch) -> Now | None:
        currency = cast(Currency, item.currency)
        if item.grade == "10":
            return _ten(tens.get(item.product_id), rates, currency)
        return _raw(item.product, rates, currency)

    unknown = buying.unknown_at_source(session, graded)
    return [
        Watched(item, now(item), item.grade == "10" and item.product_id in unknown)
        for item in watches
    ]


def _raw(product: PriceProduct, rates: Rates, currency: Currency) -> Now | None:
    """Always the market price. `product.value` changes over to the sales when the two lie apart,
    and that would look like a fall."""
    value = product.amount and rates.convert(product.amount, product.currency or "", currency)
    if not value:
        return None
    is_new = utcnow() - product.seen_at <= pricing.SILENT_AFTER
    return Now(value, is_sure=is_new and product.is_sound, sales=None, at=product.seen_at)


def _ten(found: buying.Ten | None, rates: Rates, currency: Currency) -> Now | None:
    if found is None:
        return None
    rate = rates.convert(Decimal(1), PSA.currency, currency)
    if rate is None:
        return None
    is_new = utcnow() - found.checked_at <= OLD_SALES
    return Now(
        amount=found.middle * rate,
        is_sure=found.is_sure and is_new,
        sales=len(found.amounts),
        at=found.checked_at,
        last_sold_on=found.last_sold_on,
        amounts=tuple(amount * rate for amount in found.amounts),
    )


def _is_reached(found: Watched) -> bool:
    item, now = found.watch, found.now
    if now is None:
        return False

    def is_there(amount: Decimal) -> bool:
        return amount >= item.amount if item.direction == "above" else amount <= item.amount

    return is_there(now.amount) and (
        sum(map(is_there, now.amounts)) >= len(now.amounts) * MOST_SALES
    )
