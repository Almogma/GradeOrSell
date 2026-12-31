"""Prices from outside sources, and which of our cards they belong to."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ColumnElement,
    ForeignKey,
    Index,
    Numeric,
    String,
    and_,
    case,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base, within_workspace
from gradeorsell.core.ids import uuid7

ABOVE_SALES = Decimal("1.15")
"""A price that is this many times what people paid does not count. They did."""

TOO_FAR = Decimal(2)
"""A price that is more than this many times the sales. One of them is then of another card, and
nobody knows which, so the price stays and is in doubt."""


class PriceProduct(Base):
    """A printing in a source's catalog, with its newest estimate. Holds nothing private."""

    __tablename__ = "price_products"
    __table_args__ = (
        Index("uq_price_products_external", "provider", "external_id", unique=True),
        Index(None, "game_slug", "number_key"),
        Index(None, "game_slug", "language", "set_name"),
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
    # Which card of its set it is. The printings of one card share it. Empty: not such a card.
    card_key: Mapped[str] = mapped_column(server_default="")
    traits: Mapped[dict[str, list[str]]] = mapped_column(JSONB, server_default="{}")
    released_on: Mapped[date | None]
    # At the source. Empty: the source has none.
    picture_url: Mapped[str] = mapped_column(server_default="")
    # Null when the source has no price for it now.
    amount: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    # The median of what raw copies sold for lately, in the same currency. Null: not known.
    # `medians.count_sales` keeps both.
    sold: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    # Of the first and of the corrected print, and nobody knows which were sold. It does not count.
    sold_mixes_prints: Mapped[bool] = mapped_column(default=False, server_default="false")
    low: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    currency: Mapped[str | None] = mapped_column(String(3))
    seen_at: Mapped[datetime]
    # Why the last look at the market found that this price cannot be relied on, see
    # `intelligence/integrity.py`. Null: nothing speaks against it, or nobody looked.
    fault: Mapped[str | None] = mapped_column(String(12))

    @hybrid_property
    def value(self) -> Decimal | None:
        """What a raw copy counts for: the price, or the sales when it is far above them."""
        return self.sold if self.is_by_sales else self.amount

    @value.inplace.expression
    @classmethod
    def _value(cls) -> ColumnElement[Decimal | None]:
        is_by_sales = and_(
            ~cls.sold_mixes_prints,
            cls.amount > cls.sold * ABOVE_SALES,
            cls.amount <= cls.sold * TOO_FAR,
        )
        return case((is_by_sales, cls.sold), else_=cls.amount)

    @property
    def is_above_sales(self) -> bool:
        return (
            self.amount is not None
            and self.sold is not None
            and self.amount > self.sold * ABOVE_SALES
        )

    @property
    def is_sound(self) -> bool:
        """Nothing that is known speaks against the market price."""
        return self.fault is None and not self.is_above_sales

    @property
    def is_by_sales(self) -> bool:
        return (
            self.is_above_sales
            and not self.sold_mixes_prints
            and self.amount is not None
            and self.sold is not None
            and self.amount <= self.sold * TOO_FAR
        )

    @property
    def counted(self) -> Decimal:
        """The part of the price that counts, also for earlier prices, so that they compare."""
        return self.value / self.amount if self.value and self.amount else Decimal(1)


class PriceSnapshot(Base):
    """An estimate from the day it changed until the next one. Never rewritten."""

    __tablename__ = "price_snapshots"

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), primary_key=True
    )
    observed_at: Mapped[datetime] = mapped_column(primary_key=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    currency: Mapped[str | None] = mapped_column(String(3))


class PriceOffer(Base):
    """The cheapest offer on the first look of a week. An asking price, never a sale."""

    __tablename__ = "price_offers"
    __table_args__ = (Index(None, "week"),)

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), primary_key=True
    )
    # Its Monday.
    week: Mapped[date] = mapped_column(primary_key=True)
    low: Mapped[Decimal] = mapped_column(Numeric(19, 4))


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
        ForeignKey("card_variants.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    # Each printing has one source, so it can never count twice.
    provider: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(12))
    product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE")
    )
    # A person decided. The matching job leaves it alone.
    is_manual: Mapped[bool] = mapped_column(default=False)
    # A person said which graded sales are of it, so also which print it is: the first or the
    # corrected one. The product is one for both.
    is_print_known: Mapped[bool] = mapped_column(default=False, server_default="false")
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    product: Mapped[PriceProduct | None] = relationship()


class PriceChoice(Base):
    """What a person chose at one source. The match follows it whenever that source is in use."""

    __tablename__ = "price_choices"

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    variant_id: Mapped[UUID] = mapped_column(
        ForeignKey("card_variants.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    provider: Mapped[str] = mapped_column(String(20), primary_key=True)
    # Null: none of its products is this card.
    product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), index=True
    )


class Sale(Base):
    """A completed sale that a user recorded or a source reported. Never an asking price or an
    estimate."""

    __tablename__ = "sales"
    __table_args__ = (
        within_workspace("import_id", "sale_imports", ondelete="CASCADE"),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(
            "CASE WHEN grading_company IS NULL THEN grade IS NULL AND condition IS NOT NULL "
            "ELSE grade IS NOT NULL AND condition IS NULL END",
            name="raw_or_graded",
        ),
        CheckConstraint(
            "kind IN ('completed_sale', 'auction_result', 'best_offer_confirmed')", name="kind"
        ),
        # The same page twice is the same sale.
        Index(
            "uq_sales_url",
            "workspace_id",
            "variant_id",
            "url",
            unique=True,
            postgresql_where="url <> ''",
        ),
        Index(None, "variant_id", "sold_on"),
        Index(None, "import_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    variant_id: Mapped[UUID] = mapped_column(ForeignKey("card_variants.id"))
    kind: Mapped[str] = mapped_column(String(24))
    sold_on: Mapped[date]
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    currency: Mapped[str] = mapped_column(String(3))
    condition: Mapped[str | None] = mapped_column(String(20))
    grading_company: Mapped[str | None] = mapped_column(String(20))
    grade: Mapped[Decimal | None] = mapped_column(Numeric(3, 1))
    marketplace: Mapped[str] = mapped_column(String(80), default="")
    url: Mapped[str] = mapped_column(String(1000), default="")
    # The file that it came from. Null: recorded by hand.
    import_id: Mapped[UUID | None]
    # The source that it was collected from. Empty: a person recorded it, by hand or in a file.
    provider: Mapped[str] = mapped_column(String(20), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class DismissedSale(Base):
    """A collected sale that a person removed, so that it is not collected again."""

    __tablename__ = "dismissed_sales"

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    variant_id: Mapped[UUID] = mapped_column(
        ForeignKey("card_variants.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    url: Mapped[str] = mapped_column(String(1000), primary_key=True)


class GradedMedian(Base):
    """What a source says that a product sells for at PSA's grades. Holds nothing private.

    These are medians of sales that we cannot see, so they are never sales of ours.
    """

    __tablename__ = "graded_medians"

    provider: Mapped[str] = mapped_column(String(20), primary_key=True)
    # The product's id at TCGplayer, by which the source knows it.
    product_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    # By grade: value, sales, days. Empty: the source has too few sales, or not this product.
    grades: Mapped[dict[str, dict[str, Any]]] = mapped_column(JSONB, server_default="{}")
    # The same for the ungraded card. Empty: too few sales. Null: not asked for yet.
    ungraded: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # The first and the corrected print are one product at TCGplayer, and sell for other prices.
    mixes_prints: Mapped[bool] = mapped_column(default=False, server_default="false")
    # What the source of sales thinks that a PSA 10 is worth, in dollars. Null: it does not say.
    other_ten: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    currency: Mapped[str] = mapped_column(String(3))
    seen_at: Mapped[datetime]
