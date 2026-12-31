"""How the cards of the market stood on the last day, and how they stood each month.

Nothing here says anything about a user, so all workspaces share it.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.clock import utcnow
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


class MarketRanking(Base):
    """What a ranking of one market looked at on a day, and why it left cards out."""

    __tablename__ = "market_rankings"

    ranked_on: Mapped[date] = mapped_column(primary_key=True)
    game_slug: Mapped[str] = mapped_column(primary_key=True)
    language: Mapped[str] = mapped_column(String(8), primary_key=True)
    method: Mapped[int]
    # The newest day of its prices. Null: it has none.
    priced_on: Mapped[date | None]
    considered: Mapped[int]
    ranked: Mapped[int]
    # How many cards for each reason of `signals.left_out`.
    left_out: Mapped[dict[str, int]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class MarketHeat(Base):
    """How the price of a card moved. All rows are replaced together, once a day.

    Also of cards that cannot be ranked because nobody confirms their price: what a price did can be
    said without knowing whether it is right.
    """

    __tablename__ = "market_heat"

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), primary_key=True
    )
    measured_on: Mapped[date]
    version: Mapped[int]
    characters: Mapped[list[str]] = mapped_column(JSONB)
    # Changes since so many days ago. 0.1 is 10% more. Null: there was no price then.
    day: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    week: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    month: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    quarter: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    # Of the month, among all cards of its market. 0 to 100.
    place: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    state: Mapped[str | None] = mapped_column(String(10))

    product: Mapped[PriceProduct] = relationship()
