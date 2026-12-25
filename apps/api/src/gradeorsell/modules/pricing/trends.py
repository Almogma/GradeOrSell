"""How the prices of the cards that someone owns today moved."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ARRAY, DateTime, Integer, Uuid, bindparam, func, select, text
from sqlalchemy.orm import Session

from gradeorsell.modules.catalog.models import CardDefinition, CardVariant
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.inventory.service import CardFilter, conditions_of
from gradeorsell.modules.pricing.history import recent_changes
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.pricing.service import is_match_of_copy

POINTS = 30
MOST_MOVERS = 5


@dataclass(frozen=True)
class Point:
    at: datetime
    amount: Decimal


@dataclass(frozen=True)
class Trend:
    copies: int
    """Those that had a price at the start and have one now. Only they are counted, or a
    card that got its first price later would look like a gain."""
    priced: int
    currency: str
    rate_day: date | None
    points: list[Point]


@dataclass(frozen=True)
class Mover:
    card_id: UUID
    """One of the copies."""
    copies: int
    before: Decimal
    amount: Decimal
    fraction: Decimal
    """In the currency of the source, like every price change."""


@dataclass(frozen=True)
class Movers:
    currency: str
    up: list[Mover]
    down: list[Mover]


@dataclass(frozen=True)
class _Held:
    product: PriceProduct
    card_id: UUID
    copies: int


def _held(session: Session, actor: Actor, wanted: CardFilter) -> list[_Held]:
    """Every product with a price that belongs to an ungraded copy."""
    # PostgreSQL has no min() for UUIDs, and the first copy is as good as any.
    first = func.array_agg(OwnedCard.id).label("cards")
    counted = (
        select(PriceMatch.product_id.label("product_id"), first, func.count().label("copies"))
        .select_from(OwnedCard)
        .join(OwnedCard.variant)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .join(PriceMatch, is_match_of_copy())
        .where(*conditions_of(actor, wanted), OwnedCard.grading_company.is_(None))
        .group_by(PriceMatch.product_id)
        .subquery()
    )
    rows = session.execute(
        select(PriceProduct, counted.c.cards, counted.c.copies)
        .join(counted, counted.c.product_id == PriceProduct.id)
        .where(PriceProduct.amount > 0)
    )
    return [_Held(row[0], min(row[1]), row[2]) for row in rows]


# A gap without a price keeps the one before it, so that it is not a loss.
_VALUES = text(
    """
    WITH held AS (
        SELECT * FROM unnest(:products, :copies) AS held (product_id, copies)
    ), basket AS (
        SELECT held.* FROM held WHERE EXISTS (
            SELECT 1 FROM price_snapshots
            WHERE product_id = held.product_id AND observed_at <= :start AND amount IS NOT NULL
        )
    )
    SELECT moment.at, sum(valid.amount * basket.copies), sum(basket.copies)
    FROM unnest(:moments) AS moment (at)
    CROSS JOIN basket
    CROSS JOIN LATERAL (
        SELECT amount FROM price_snapshots
        WHERE product_id = basket.product_id AND observed_at <= moment.at AND amount IS NOT NULL
        ORDER BY observed_at DESC LIMIT 1
    ) AS valid
    GROUP BY moment.at ORDER BY moment.at
    """
).bindparams(
    bindparam("products", type_=ARRAY(Uuid)),
    bindparam("copies", type_=ARRAY(Integer)),
    bindparam("moments", type_=ARRAY(DateTime(timezone=True))),
)


def value_over_time(
    session: Session, actor: Actor, wanted: CardFilter, days: int, currency: str, now: datetime
) -> Trend:
    """What today's cards were worth before, all at today's exchange rate.

    So the line shows what the market did, not purchases, sales or a moving currency.
    """
    held = _held(session, actor, wanted)
    priced = sum(item.copies for item in held)
    source = next((item.product.currency for item in held if item.product.currency), currency)
    rates = currencies.latest(session)
    # Without a rate, the amounts stay in the currency of the source.
    shown = currency if rates.convert(Decimal(1), source, currency) is not None else source
    start = now - timedelta(days=days)
    rows = session.execute(
        _VALUES,
        {
            "products": [item.product.id for item in held],
            "copies": [item.copies for item in held],
            "start": start,
            "moments": [start + timedelta(days=days) * n / POINTS for n in range(POINTS + 1)],
        },
    ).all()
    return Trend(
        copies=rows[-1][2] if rows else 0,
        priced=priced,
        currency=shown,
        rate_day=rates.day if shown != source else None,
        points=[
            Point(at, rates.convert(amount, source, shown) or Decimal(0)) for at, amount, _ in rows
        ],
    )


def movers(
    session: Session, actor: Actor, wanted: CardFilter, days: int, currency: str, now: datetime
) -> Movers:
    """The largest changes of the price of one copy, in money. Percentages favor cheap cards."""
    held = _held(session, actor, wanted)
    changes = recent_changes(session, [item.product for item in held], [days], now)
    source = next((item.product.currency for item in held if item.product.currency), currency)
    rates = currencies.latest(session)
    shown = currency if rates.convert(Decimal(1), source, currency) is not None else source
    found = []
    for item in held:
        fraction = changes.get(item.product.id, {}).get(days)
        if not fraction or item.product.amount is None:
            continue
        amount = rates.convert(item.product.amount, source, shown) or Decimal(0)
        found.append(Mover(item.card_id, item.copies, amount / (1 + fraction), amount, fraction))
    found.sort(key=lambda item: item.amount - item.before)
    return Movers(
        currency=shown,
        up=_first([item for item in reversed(found) if item.fraction > 0]),
        down=_first([item for item in found if item.fraction < 0]),
    )


def _first(found: Sequence[Mover]) -> list[Mover]:
    return list(found[:MOST_MOVERS])
