"""Amounts in another currency. The original amount is never replaced."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gradeorsell.core.money import storable
from gradeorsell.modules.currencies.models import ExchangeRate

EURO = "EUR"
_ONE = Decimal(1)
# There are no rates on weekends and holidays. The last one before them counts.
LONGEST_GAP = timedelta(days=7)


@dataclass(frozen=True)
class Rates:
    """The rates of one day. Without rates, only the same currency can be converted."""

    day: date | None = None
    per_euro: Mapping[str, Decimal] = field(default_factory=dict)

    def convert(self, amount: Decimal, source: str, target: str) -> Decimal | None:
        """None when a rate is missing. It is never taken as 1."""
        if source == target:
            return amount
        wanted, given = self._rate(target), self._rate(source)
        if self.day is None or wanted is None or given is None:
            return None
        return storable(amount * wanted / given)

    def _rate(self, currency: str) -> Decimal | None:
        return self.per_euro.get(currency, _ONE if currency == EURO else None)


NO_RATES = Rates()


def latest(session: Session) -> Rates:
    newest = select(func.max(ExchangeRate.rate_date)).scalar_subquery()
    return _rates(
        session.scalars(select(ExchangeRate).where(ExchangeRate.rate_date == newest)).all()
    )


def count(session: Session) -> int:
    return session.scalars(select(func.count()).select_from(ExchangeRate)).one()


def on_days(session: Session, days: Collection[date]) -> dict[date, Rates]:
    """The rates that were valid on each of these days. Leaves out days without any."""
    if not days:
        return {}
    # Not before the first day that a date can have.
    first = max(min(days), date.min + LONGEST_GAP) - LONGEST_GAP
    published = session.scalars(
        select(ExchangeRate.rate_date)
        .where(ExchangeRate.rate_date.between(first, max(days)))
        .distinct()
    ).all()
    valid = {}
    for day in days:
        earlier = [item for item in published if timedelta(0) <= day - item <= LONGEST_GAP]
        if earlier:
            valid[day] = max(earlier)
    rows: dict[date, list[ExchangeRate]] = {}
    for row in session.scalars(
        select(ExchangeRate).where(ExchangeRate.rate_date.in_(set(valid.values())))
    ):
        rows.setdefault(row.rate_date, []).append(row)
    return {day: _rates(rows[found]) for day, found in valid.items()}


def _rates(rows: Collection[ExchangeRate]) -> Rates:
    per_euro = {row.currency: row.per_euro for row in rows}
    return Rates(next(iter(rows)).rate_date, per_euro) if rows else NO_RATES
