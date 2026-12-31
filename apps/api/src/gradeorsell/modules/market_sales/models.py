"""Single completed sales on the open market. Nothing here says anything about a user."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.db import Base


class MarketSale(Base):
    """One sale as a source reported it. It counts only when nothing is held against it."""

    __tablename__ = "market_sales"
    __table_args__ = (Index(None, "product_id", "sold_on"),)

    provider: Mapped[str] = mapped_column(String(20), primary_key=True)
    # At the provider, so that a sale never counts twice.
    external_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    product_id: Mapped[UUID] = mapped_column(ForeignKey("price_products.id", ondelete="CASCADE"))
    marketplace: Mapped[str] = mapped_column(String(80))
    listing_id: Mapped[str] = mapped_column(String(80))
    url: Mapped[str]
    title: Mapped[str]
    sold_on: Mapped[date]
    price: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    currency: Mapped[str] = mapped_column(String(3))
    # From here on null means that the source does not say it.
    list_price: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    is_accepted_offer: Mapped[bool | None]
    shipping: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    buyer_premium: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    condition: Mapped[str | None] = mapped_column(String(20))
    grading_company: Mapped[str | None] = mapped_column(String(20))
    grade: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    sale_format: Mapped[str] = mapped_column(String(12))
    # Null: it counts. Else one of `checking.Reason`.
    held_back: Mapped[str | None] = mapped_column(String(20))
    # The answer of the source as it came.
    record: Mapped[dict[str, Any]] = mapped_column(JSONB)
    retrieved_at: Mapped[datetime]


class MarketSaleSearch(Base):
    """When a source was last asked for the raw sales of a product, also when it had none."""

    __tablename__ = "market_sale_searches"

    provider: Mapped[str] = mapped_column(String(20), primary_key=True)
    # TCGplayer's.
    product_number: Mapped[str] = mapped_column(String(40), primary_key=True)
    asked_at: Mapped[datetime] = mapped_column(index=True)
    found: Mapped[int]
