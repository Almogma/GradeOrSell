from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.db import Base


class ExchangeRate(Base):
    """How much of a currency one euro bought on a day, by the European Central Bank."""

    __tablename__ = "exchange_rates"
    __table_args__ = (CheckConstraint("per_euro > 0", name="positive"),)

    rate_date: Mapped[date] = mapped_column(primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    per_euro: Mapped[Decimal] = mapped_column(Numeric(18, 8))
