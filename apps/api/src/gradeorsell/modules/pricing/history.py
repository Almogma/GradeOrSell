"""Past prices: filling them in once, and what changed since."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import batched
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    Integer,
    Numeric,
    String,
    Uuid,
    any_,
    bindparam,
    delete,
    func,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.modules.marketplaces.provider import HasPastPrices, PastPrices, PriceProvider
from gradeorsell.modules.pricing.models import PriceOffer, PriceProduct, PriceSnapshot
from gradeorsell.modules.pricing.service import HISTORY_JOB
from gradeorsell.modules.system.jobs import run_once

PERIODS = (7, 30, 90, 180, 365)
MOST_ATTEMPTS = 5
"""To read the file of one past day. After that it is given up."""
OFFERS_KEPT = timedelta(weeks=52)


def fill(provider: PriceProvider, *, limit: int) -> int:
    """Fetch up to `limit` past days that are not here yet. Return how many were fetched.

    The latest day comes first. The other way around, "30 days ago" would be a price of
    years ago until the last day is here. Each day is one job run, so an interruption loses
    at most one day and nothing is fetched twice.
    """
    if not isinstance(provider, HasPastPrices):
        return 0
    source, fetched, tried = provider, 0, 0
    failure: Exception | None = None
    for day in sorted(provider.past_days(utcnow().date()), reverse=True):
        if tried == limit:
            break

        def work(session: Session, day: date = day) -> str:
            past = source.past_prices(day)
            if past is None:
                return "the source has nothing for this day"
            return f"{save_past(session, provider.key, past)} price changes"

        try:
            ran = run_once(HISTORY_JOB, f"{provider.key}:{day}", work, most_attempts=MOST_ATTEMPTS)
        except Exception as error:
            # One damaged file must not keep the days before it away. Its run says what happened.
            failure, ran = error, False
            tried += 1
        fetched += ran
        tried += ran
    if failure and not fetched:
        raise failure
    return fetched


# A row only where the price differs from the one before it, like in a sync. "No price" is
# also kept, or the price of a still earlier day would seem to last through this one.
_SAVE = text(
    """
    INSERT INTO price_snapshots (product_id, observed_at, amount, currency)
    SELECT product.id, :observed_at, past.amount, past.currency
    FROM unnest(:external_ids, :amounts, :currencies) AS past (external_id, amount, currency)
    JOIN price_products AS product
      ON product.provider = :provider AND product.external_id = past.external_id
    LEFT JOIN LATERAL (
        SELECT product_id, amount FROM price_snapshots
        WHERE product_id = product.id AND observed_at < :observed_at
        ORDER BY observed_at DESC LIMIT 1
    ) AS earlier ON true
    WHERE earlier.product_id IS NULL OR past.amount IS DISTINCT FROM earlier.amount
    ON CONFLICT DO NOTHING
    RETURNING 1
    """
).bindparams(
    bindparam("external_ids", type_=ARRAY(String)),
    bindparam("amounts", type_=ARRAY(Numeric)),
    bindparam("currencies", type_=ARRAY(String)),
)


# The row after it says nothing new if it has the same price. The last row stays, because
# it tells until when the price is known.
_DROP_REPEATED = text(
    """
    DELETE FROM price_snapshots AS repeated
    USING unnest(:external_ids) AS past (external_id)
    JOIN price_products AS product
      ON product.provider = :provider AND product.external_id = past.external_id
    JOIN price_snapshots AS saved
      ON saved.product_id = product.id AND saved.observed_at = :observed_at
    CROSS JOIN LATERAL (
        SELECT observed_at, amount FROM price_snapshots
        WHERE product_id = product.id AND observed_at > :observed_at
        ORDER BY observed_at LIMIT 1
    ) AS next
    WHERE repeated.product_id = product.id AND repeated.observed_at = next.observed_at
      AND next.amount IS NOT DISTINCT FROM saved.amount
      AND EXISTS (
          SELECT 1 FROM price_snapshots
          WHERE product_id = product.id AND observed_at > next.observed_at
      )
    """
).bindparams(bindparam("external_ids", type_=ARRAY(String)))


def save_past(session: Session, provider: str, past: PastPrices) -> int:
    quotes = past.quotes
    rows = session.execute(
        _SAVE,
        {
            "provider": provider,
            "observed_at": past.observed_at,
            "external_ids": list(quotes),
            "amounts": [quote and quote.amount for quote in quotes.values()],
            "currencies": [quote and quote.currency for quote in quotes.values()],
        },
    )
    saved = len(rows.all())
    session.execute(
        _DROP_REPEATED,
        {"provider": provider, "observed_at": past.observed_at, "external_ids": list(quotes)},
    )
    return saved


def has_products(session: Session, provider: str) -> bool:
    return bool(
        session.scalar(select(PriceProduct.id).where(PriceProduct.provider == provider).limit(1))
    )


@dataclass(frozen=True)
class Change:
    days: int
    before: Decimal
    fraction: Decimal
    """0.1 is 10% more than before."""


def changes(
    history: Sequence[PriceSnapshot], current: Decimal | None, now: datetime
) -> list[Change]:
    """Compare with the price that was valid so many days ago. Leaves out what is not known."""
    found = []
    for days in PERIODS:
        earlier = [item for item in history if item.observed_at <= now - timedelta(days=days)]
        before = earlier[-1].amount if earlier else None
        if before and current is not None:
            found.append(Change(days, before, current / before - 1))
    return found


_BEFORE = text(
    """
    SELECT product.id, period.days, earlier.amount
    FROM unnest(:product_ids) AS product (id)
    CROSS JOIN unnest(:periods) AS period (days)
    CROSS JOIN LATERAL (
        SELECT amount FROM price_snapshots
        WHERE product_id = product.id
          AND observed_at <= :now - make_interval(days => period.days)
        ORDER BY observed_at DESC LIMIT 1
    ) AS earlier
    WHERE earlier.amount > 0
    """
).bindparams(
    bindparam("product_ids", type_=ARRAY(Uuid)),
    bindparam("periods", type_=ARRAY(Integer)),
)


def earlier_prices(
    session: Session, products: Sequence[PriceProduct], periods: Sequence[int], now: datetime
) -> dict[UUID, dict[int, Decimal]]:
    """What was valid so many days ago, for many products at once. Leaves out what is not known."""
    ids = [item.id for item in products]
    found: dict[UUID, dict[int, Decimal]] = {}
    for product_id, days, before in session.execute(
        _BEFORE, {"product_ids": ids, "periods": list(periods), "now": now}
    ):
        found.setdefault(product_id, {})[days] = before
    return found


def first_priced(session: Session, products: Sequence[PriceProduct]) -> dict[UUID, date]:
    """The day of the first price of each that is known here."""
    ids = [item.id for item in products]
    rows = session.execute(
        select(PriceSnapshot.product_id, func.min(PriceSnapshot.observed_at))
        .where(PriceSnapshot.product_id == any_(bindparam("ids", type_=ARRAY(Uuid))))
        .where(PriceSnapshot.amount > 0)
        .group_by(PriceSnapshot.product_id),
        {"ids": ids},
    )
    return {product_id: first.date() for product_id, first in rows}


# Since the row after the last other price. Prices of past days are filled in later, so the same
# price can have several rows.
_MOVED = text(
    """
    SELECT product.id, min(same.observed_at)
    FROM price_products AS product
    LEFT JOIN LATERAL (
        SELECT observed_at FROM price_snapshots
        WHERE product_id = product.id AND amount IS DISTINCT FROM product.amount
        ORDER BY observed_at DESC LIMIT 1
    ) AS other ON true
    JOIN price_snapshots AS same
      ON same.product_id = product.id
     AND (other.observed_at IS NULL OR same.observed_at > other.observed_at)
    WHERE product.id = ANY(:product_ids)
    GROUP BY product.id
    """
).bindparams(bindparam("product_ids", type_=ARRAY(Uuid)))


def moved_on(session: Session, products: Sequence[PriceProduct]) -> dict[UUID, date]:
    """Since when each has the price of today. With few past days it is later than the truth."""
    rows = session.execute(_MOVED, {"product_ids": [item.id for item in products]})
    return {product_id: since.date() for product_id, since in rows}


def week_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def keep_offers(session: Session, products: Sequence[PriceProduct], today: date) -> None:
    """The first look of a week counts, so that nobody can change it later in that week."""
    rows = [
        {"product_id": item.id, "week": week_of(today), "low": item.low}
        for item in products
        if item.low
    ]
    for some in batched(rows, 5000, strict=False):
        session.execute(insert(PriceOffer).on_conflict_do_nothing(), list(some))
    session.execute(delete(PriceOffer).where(PriceOffer.week < today - OFFERS_KEPT))


def weekly_offers(
    session: Session, products: Sequence[PriceProduct], today: date, weeks: int
) -> dict[UUID, tuple[Decimal, ...]]:
    """The cheapest offers of the last weeks with this one, the newest last."""
    found: dict[UUID, tuple[Decimal, ...]] = {}
    for product_id, low in session.execute(
        select(PriceOffer.product_id, PriceOffer.low)
        .where(PriceOffer.product_id == any_(bindparam("ids", type_=ARRAY(Uuid))))
        .where(PriceOffer.week > week_of(today) - timedelta(weeks=weeks))
        .where(PriceOffer.week <= today)
        .order_by(PriceOffer.week),
        {"ids": [item.id for item in products]},
    ):
        found[product_id] = (*found.get(product_id, ()), low)
    return found


# The price at the start of the year counts too. Without one the year is not known.
_YEAR = text(
    """
    SELECT product.id, least(first.amount, min(later.amount)),
           greatest(first.amount, max(later.amount)), product.amount
    FROM price_products AS product
    CROSS JOIN LATERAL (
        SELECT amount FROM price_snapshots
        WHERE product_id = product.id AND observed_at <= :start AND amount IS NOT NULL
        ORDER BY observed_at DESC LIMIT 1
    ) AS first
    LEFT JOIN price_snapshots AS later
      ON later.product_id = product.id AND later.observed_at > :start
    WHERE product.id = ANY(:product_ids) AND product.amount > 0
    GROUP BY product.id, first.amount
    """
).bindparams(bindparam("product_ids", type_=ARRAY(Uuid)))


def of_last_year(
    session: Session, product_ids: Sequence[UUID], now: datetime
) -> dict[UUID, tuple[Decimal, Decimal, Decimal]]:
    """The lowest, the highest and the current price. Only where the whole year is known."""
    start = now - timedelta(days=365)
    rows = session.execute(_YEAR, {"product_ids": list(product_ids), "start": start})
    return {row[0]: (row[1], row[2], row[3]) for row in rows}


def recent_changes(
    session: Session, products: Sequence[PriceProduct], periods: Sequence[int], now: datetime
) -> dict[UUID, dict[int, Decimal]]:
    """The change over each period in days, for many products at once. 0.1 is 10% more."""
    current = {item.id: item.amount for item in products if item.amount is not None}
    priced = [item for item in products if item.amount is not None]
    return {
        product_id: {days: current[product_id] / before - 1 for days, before in found.items()}
        for product_id, found in earlier_prices(session, priced, periods, now).items()
    }
