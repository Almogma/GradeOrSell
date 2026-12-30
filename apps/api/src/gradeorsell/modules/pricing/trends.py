"""How the prices of the cards that someone owns today moved."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    DateTime,
    Integer,
    Numeric,
    String,
    Uuid,
    bindparam,
    func,
    select,
    text,
)
from sqlalchemy.orm import Session

from gradeorsell.modules.catalog.models import CardDefinition, CardVariant
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.inventory.service import CardFilter, conditions_of
from gradeorsell.modules.pricing.history import earlier_prices, recent_changes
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
class Move(Mover):
    """A price that is another one than at some moment, with what helps to believe it."""

    price: Decimal
    """In the currency of the source."""
    seen_at: datetime
    changes: dict[int, Decimal]
    """How it changed over the periods that were asked for, by days."""


@dataclass(frozen=True)
class Moves:
    currency: str
    priced: int
    """All copies that have a price, moved or not."""
    moves: list[Move]


@dataclass(frozen=True)
class _Held:
    product: PriceProduct
    card_id: UUID
    copies: int

    @property
    def weight(self) -> Decimal:
        """Copies, less where only a part of the price counts. Earlier prices get it too."""
        return self.copies * self.product.counted

    @property
    def currency(self) -> str:
        """Every price has one, the database just cannot promise it."""
        return self.product.currency or ""


def _in_one_currency(held: list[_Held], rates: Rates, wanted: str) -> tuple[str, list[_Held]]:
    """The currency to show, and what can be shown in it.

    Without rates that is the currency of most copies, and the others are left out.
    """
    sources: Counter[str] = Counter()
    for item in held:
        sources[item.currency] += item.copies

    def convertible(target: str) -> list[_Held]:
        return [
            item for item in held if rates.convert(Decimal(1), item.currency, target) is not None
        ]

    found = convertible(wanted)
    if found or not sources:
        return wanted, found
    [(most, _)] = sources.most_common(1)
    return most, convertible(most)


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


# The value at the first moment, and from then on only what each new price changes. Reading a
# price again for every moment takes several times as long.
# A gap without a price keeps the one before it, so that it is not a loss.
_STEPS = text(
    """
    WITH held AS (
        SELECT * FROM unnest(:products, :copies, :weights, :currencies)
          AS held (product_id, copies, weight, currency)
    ), basket AS (
        SELECT held.*, first.amount FROM held CROSS JOIN LATERAL (
            SELECT amount FROM price_snapshots
            WHERE product_id = held.product_id AND observed_at <= :start AND amount IS NOT NULL
            ORDER BY observed_at DESC LIMIT 1
        ) AS first
    ), steps AS (
        SELECT 0 AS moment, currency, amount * weight AS value, copies FROM basket
        UNION ALL
        -- The first moment at or after the new price. The buckets count from one.
        SELECT width_bucket(later.observed_at, :moments)
                 - (later.observed_at = ANY(:moments))::integer,
               basket.currency, (later.amount - later.before) * basket.weight, 0
        FROM basket CROSS JOIN LATERAL (
            SELECT observed_at, amount,
                   lag(amount, 1, basket.amount) OVER (ORDER BY observed_at) AS before
            FROM price_snapshots
            WHERE product_id = basket.product_id AND amount IS NOT NULL
              AND observed_at > :start AND observed_at <= :end
        ) AS later
    )
    SELECT moment, currency, sum(value), sum(copies)
    FROM steps GROUP BY moment, currency
    """
).bindparams(
    bindparam("products", type_=ARRAY(Uuid)),
    bindparam("copies", type_=ARRAY(Integer)),
    bindparam("weights", type_=ARRAY(Numeric)),
    bindparam("currencies", type_=ARRAY(String)),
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
    rates = currencies.latest(session)
    shown, held = _in_one_currency(held, rates, currency)
    start = now - timedelta(days=days)
    moments = [start + timedelta(days=days) * n / POINTS for n in range(POINTS + 1)]
    rows = session.execute(
        _STEPS,
        {
            "products": [item.product.id for item in held],
            "copies": [item.copies for item in held],
            "weights": [item.weight for item in held],
            "currencies": [item.currency for item in held],
            "start": start,
            "end": moments[-1],
            "moments": moments,
        },
    ).all()
    steps = {(moment, source): amount for moment, source, amount, _ in rows}
    counted = {source: copies for moment, source, _, copies in rows if moment == 0}
    values = dict.fromkeys(counted, Decimal(0))
    points = []
    for moment, at in enumerate(moments if counted else ()):
        for source in values:
            values[source] += steps.get((moment, source), Decimal(0))
        amounts = (rates.convert(value, source, shown) for source, value in values.items())
        points.append(Point(at, sum((amount or Decimal(0) for amount in amounts), Decimal(0))))
    return Trend(
        copies=sum(counted.values()),
        priced=priced,
        currency=shown,
        rate_day=rates.day if {item.currency for item in held} - {shown} else None,
        points=points,
    )


def movers(
    session: Session, actor: Actor, wanted: CardFilter, days: int, currency: str, now: datetime
) -> Movers:
    """The largest changes of the price of one copy, in money. Percentages favor cheap cards."""
    held = _held(session, actor, wanted)
    rates = currencies.latest(session)
    shown, held = _in_one_currency(held, rates, currency)
    changes = recent_changes(session, [item.product for item in held], [days], now)
    found = []
    for item in held:
        fraction = changes.get(item.product.id, {}).get(days)
        if not fraction or item.product.value is None:
            continue
        amount = rates.convert(item.product.value, item.currency, shown) or Decimal(0)
        found.append(Mover(item.card_id, item.copies, amount / (1 + fraction), amount, fraction))
    found.sort(key=lambda item: item.amount - item.before)
    return Movers(
        currency=shown,
        up=_first([item for item in reversed(found) if item.fraction > 0]),
        down=_first([item for item in found if item.fraction < 0]),
    )


def moves_since(
    session: Session,
    actor: Actor,
    since: datetime,
    periods: Sequence[int],
    currency: str,
    now: datetime,
) -> Moves:
    """Every price that differs from the one that was valid at that moment."""
    held = _held(session, actor, CardFilter())
    rates = currencies.latest(session)
    shown, held = _in_one_currency(held, rates, currency)
    products = [item.product for item in held]
    earlier = earlier_prices(session, products, [0], since)
    changes = recent_changes(session, products, periods, now)
    moves = []
    for item in held:
        price, before = item.product.amount, earlier.get(item.product.id, {}).get(0)
        if price is None or before is None or price == before:
            continue
        rate = rates.convert(item.product.counted, item.currency, shown) or Decimal(0)
        moves.append(
            Move(
                card_id=item.card_id,
                copies=item.copies,
                before=before * rate,
                amount=price * rate,
                fraction=price / before - 1,
                price=price,
                seen_at=item.product.seen_at,
                changes=changes.get(item.product.id, {}),
            )
        )
    return Moves(shown, sum(item.copies for item in held), moves)


def _first(found: Sequence[Mover]) -> list[Mover]:
    return list(found[:MOST_MOVERS])
