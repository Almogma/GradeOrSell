"""Past prices: filling them in once, and what changed since."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ARRAY, Integer, Numeric, String, Uuid, bindparam, select, text
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.modules.marketplaces.provider import HasPastPrices, PastPrices, PriceProvider
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot
from gradeorsell.modules.pricing.service import HISTORY_JOB
from gradeorsell.modules.system.jobs import run_once

PERIODS = (7, 30, 90, 180, 365)


def fill(provider: PriceProvider, *, limit: int) -> int:
    """Fetch up to `limit` past days that are not here yet. Return how many were fetched.

    The oldest day comes first. Each day is one job run, so an interruption loses at most
    one day and nothing is fetched twice.
    """
    if not isinstance(provider, HasPastPrices):
        return 0
    source, fetched = provider, 0
    for day in provider.past_days(utcnow().date()):
        if fetched == limit:
            break

        def work(session: Session, day: date = day) -> str:
            past = source.past_prices(day)
            if past is None:
                return "the source has nothing for this day"
            return f"{save_past(session, provider.key, past)} price changes"

        fetched += run_once(HISTORY_JOB, f"{provider.key}:{day}", work)
    return fetched


# A row only where the price differs from the one before it, like in a sync.
_SAVE = text(
    """
    INSERT INTO price_snapshots (product_id, observed_at, amount, currency)
    SELECT product.id, :observed_at, past.amount, past.currency
    FROM unnest(:external_ids, :amounts, :currencies) AS past (external_id, amount, currency)
    JOIN price_products AS product
      ON product.provider = :provider AND product.external_id = past.external_id
    LEFT JOIN LATERAL (
        SELECT amount FROM price_snapshots
        WHERE product_id = product.id AND observed_at < :observed_at
        ORDER BY observed_at DESC LIMIT 1
    ) AS earlier ON true
    WHERE past.amount IS DISTINCT FROM earlier.amount
    ON CONFLICT DO NOTHING
    RETURNING 1
    """
).bindparams(
    bindparam("external_ids", type_=ARRAY(String)),
    bindparam("amounts", type_=ARRAY(Numeric)),
    bindparam("currencies", type_=ARRAY(String)),
)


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
    return len(rows.all())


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


def recent_changes(
    session: Session, products: Sequence[PriceProduct], periods: Sequence[int], now: datetime
) -> dict[UUID, dict[int, Decimal]]:
    """The change over each period in days, for many products at once. 0.1 is 10% more."""
    current = {item.id: item.amount for item in products if item.amount is not None}
    found: dict[UUID, dict[int, Decimal]] = {}
    for product_id, days, before in session.execute(
        _BEFORE, {"product_ids": list(current), "periods": list(periods), "now": now}
    ):
        found.setdefault(product_id, {})[days] = current[product_id] / before - 1
    return found
