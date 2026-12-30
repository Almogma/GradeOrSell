"""Printings that anybody could buy, and what a source says about their graded copies.

Nothing here says anything about a user, so all workspaces share it.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.db import Base
from gradeorsell.modules.pricing.models import PriceProduct


class MarketSet(Base):
    """A set of the price source whose graded copies were looked up."""

    __tablename__ = "market_sets"

    game_slug: Mapped[str] = mapped_column(ForeignKey("games.slug"), primary_key=True)
    language: Mapped[str] = mapped_column(String(8), primary_key=True)
    set_name: Mapped[str] = mapped_column(primary_key=True)
    # Null: the source has no set that is surely this one.
    external_key: Mapped[str | None] = mapped_column(String(200))
    read_at: Mapped[datetime]


class MarketCard(Base):
    """A printing of such a set that is surely one entry of the source."""

    __tablename__ = "market_cards"
    __table_args__ = (Index(None, "checked_at"),)

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), primary_key=True
    )
    provider: Mapped[str] = mapped_column(String(20))
    entry: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # The source's own estimate of a PSA 10, in dollars. It only decides what to ask about first.
    ten_estimate: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    # Sales and grades, as in `facts.py`. Null: not asked yet.
    facts: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    checked_at: Mapped[datetime | None]

    product: Mapped[PriceProduct] = relationship()


class MarketOffer(Base):
    """A PSA 10 of such a printing that is for sale. An asking price, and never a sale."""

    __tablename__ = "market_offers"

    # The number of the offer at the source of graded sales.
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str]
    # In dollars, with what the marketplace adds, without shipping and tax.
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    marketplace: Mapped[str] = mapped_column(String(80))
    url: Mapped[str]
    checked_at: Mapped[datetime]
    """By the source."""
    seen_at: Mapped[datetime]
    """By us."""
