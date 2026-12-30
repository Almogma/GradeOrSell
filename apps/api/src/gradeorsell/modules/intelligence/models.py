"""How the cards of the market stood on the last day, and how they stood each month.

Nothing here says anything about a user, so all workspaces share it.
"""

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Numeric
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.db import Base
from gradeorsell.modules.pricing.models import PriceProduct


class MarketSignal(Base):
    """A card that can be ranked. All rows are replaced together, once a day."""

    __tablename__ = "market_signals"
    __table_args__ = (Index(None, "score"),)

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), primary_key=True
    )
    ranked_on: Mapped[date]
    method: Mapped[int]
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    # The parts of the score, and what each rests on. Written in ranking.py.
    facts: Mapped[dict[str, Any]] = mapped_column(JSONB)
    character: Mapped[str]
    jumped: Mapped[bool]
    # What the price was then, so that a later look compares with the same number.
    price: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    week_ago: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    month_ago: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))

    product: Mapped[PriceProduct] = relationship()

    def change_since(self, before: Decimal | None) -> Decimal | None:
        return self.price / before - 1 if before else None


class MarketRecord(Base):
    """How each card stood on the first ranking of a month. Never changed.

    It says later whether the cards that stood high did better, with weeks that nobody knew when the
    score was made.
    """

    __tablename__ = "market_records"

    ranked_on: Mapped[date] = mapped_column(primary_key=True)
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    method: Mapped[int]
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    price: Mapped[Decimal] = mapped_column(Numeric(19, 4))
