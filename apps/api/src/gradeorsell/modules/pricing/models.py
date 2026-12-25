"""Prices from outside sources, and which of our cards they belong to."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base
from gradeorsell.core.ids import uuid7


class PriceProduct(Base):
    """A printing in a source's catalog, with its newest estimate. Holds nothing private."""

    __tablename__ = "price_products"
    __table_args__ = (
        Index("uq_price_products_external", "provider", "external_id", unique=True),
        Index(None, "game_slug", "number_key"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    provider: Mapped[str] = mapped_column(String(20))
    external_id: Mapped[str] = mapped_column(String(80))
    game_slug: Mapped[str] = mapped_column(ForeignKey("games.slug"))
    kind: Mapped[str] = mapped_column(String(8))
    language: Mapped[str] = mapped_column(String(8))
    set_code: Mapped[str]
    set_name: Mapped[str]
    name: Mapped[str]
    number: Mapped[str]
    # The number for a card that has one, else the name. Finds candidates quickly.
    number_key: Mapped[str]
    rarity: Mapped[str]
    finish: Mapped[str]
    url: Mapped[str]
    # Null when the source has no price for it now.
    amount: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    low: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    currency: Mapped[str | None] = mapped_column(String(3))
    seen_at: Mapped[datetime]


class PriceSnapshot(Base):
    """An estimate from the day it changed until the next one. Never rewritten."""

    __tablename__ = "price_snapshots"

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), primary_key=True
    )
    observed_at: Mapped[datetime] = mapped_column(primary_key=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    currency: Mapped[str | None] = mapped_column(String(3))


class PriceMatch(Base):
    """Which product a workspace's card variant is. Private, like the variant."""

    __tablename__ = "price_matches"
    __table_args__ = (
        CheckConstraint("status IN ('automatic', 'review', 'confirmed', 'none')", name="status"),
        CheckConstraint(
            "(product_id IS NOT NULL) = (status IN ('automatic', 'confirmed'))",
            name="matched_has_product",
        ),
        Index(None, "product_id"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    variant_id: Mapped[UUID] = mapped_column(
        ForeignKey("card_variants.id", ondelete="CASCADE"), primary_key=True
    )
    provider: Mapped[str] = mapped_column(String(20), primary_key=True)
    status: Mapped[str] = mapped_column(String(12))
    product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE")
    )
    # A person decided. The matching job leaves it alone.
    is_manual: Mapped[bool] = mapped_column(default=False)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    product: Mapped[PriceProduct | None] = relationship()
