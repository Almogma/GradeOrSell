"""How the cards of the market stood, and what would have become of those that were chosen.

Nothing here says anything about a user, so all workspaces share it.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, Numeric, String, false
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
    # Products that stood high. Only of the last weeks, to compare the next ranking with.
    high: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    # The part of those of an earlier day that still stand high. Null: there is none to compare.
    kept: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    compared_on: Mapped[date | None]
    is_unusual: Mapped[bool] = mapped_column(default=False, server_default=false())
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


class ShadowRound(Base):
    """A week in which every strategy bought cards without real money. Never changed."""

    __tablename__ = "shadow_rounds"

    made_on: Mapped[date] = mapped_column(primary_key=True)
    made_at: Mapped[datetime]
    # Of every calculation that the candidates rest on.
    versions: Mapped[dict[str, int]] = mapped_column(JSONB)
    # Shipping, tax and the costs of a sale, so that a later change of them changes no result.
    costs: Mapped[dict[str, str]] = mapped_column(JSONB)
    # Cards with a price, and how many of them each gate stopped.
    considered: Mapped[int]
    closed: Mapped[dict[str, int]] = mapped_column(JSONB)


class ShadowCandidate(Base):
    """A card that could be bought in a round, and everything that was known about it then.

    There is no foreign key to the product: a card that vanished from the source must not vanish
    from the record of who bought it.
    """

    __tablename__ = "shadow_candidates"

    made_on: Mapped[date] = mapped_column(
        ForeignKey("shadow_rounds.made_on", ondelete="CASCADE"), primary_key=True
    )
    product_id: Mapped[UUID] = mapped_column(primary_key=True)
    # Of `shadow.Candidate`, with what a reader needs to find the card and to check the numbers.
    facts: Mapped[dict[str, Any]] = mapped_column(JSONB)


class ShadowPortfolio(Base):
    __tablename__ = "shadow_portfolios"

    made_on: Mapped[date] = mapped_column(
        ForeignKey("shadow_rounds.made_on", ondelete="CASCADE"), primary_key=True
    )
    strategy: Mapped[str] = mapped_column(String(20), primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    budget: Mapped[Decimal] = mapped_column(Numeric(10, 2), primary_key=True)
    # A rule that was written after that week chose from what was known in it. It could have been
    # fitted to what came later, so it is shown apart.
    is_replay: Mapped[bool]
    # The products, the best first, and what each was to cost.
    cards: Mapped[list[dict[str, str]]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class ShadowLook(Base):
    """A later day on which the prices of all candidates of a round were written down."""

    __tablename__ = "shadow_looks"

    made_on: Mapped[date] = mapped_column(
        ForeignKey("shadow_rounds.made_on", ondelete="CASCADE"), primary_key=True
    )
    # 1, 7, 30 and so on.
    days: Mapped[int] = mapped_column(primary_key=True)
    looked_on: Mapped[date]


class ShadowMark(Base):
    __tablename__ = "shadow_marks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["made_on", "days"],
            ["shadow_looks.made_on", "shadow_looks.days"],
            ondelete="CASCADE",
        ),
    )

    made_on: Mapped[date] = mapped_column(primary_key=True)
    days: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[UUID] = mapped_column(primary_key=True)
    # As in `laboratory.Mark`.
    price: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    pay: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    graded: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))


class ShadowResult(Base):
    """How a portfolio stood on a look. As in `laboratory.Result`."""

    __tablename__ = "shadow_results"
    __table_args__ = (
        ForeignKeyConstraint(
            ["made_on", "strategy", "version", "budget"],
            [
                "shadow_portfolios.made_on",
                "shadow_portfolios.strategy",
                "shadow_portfolios.version",
                "shadow_portfolios.budget",
            ],
            ondelete="CASCADE",
        ),
    )

    made_on: Mapped[date] = mapped_column(primary_key=True)
    strategy: Mapped[str] = mapped_column(String(20), primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    budget: Mapped[Decimal] = mapped_column(Numeric(10, 2), primary_key=True)
    days: Mapped[int] = mapped_column(primary_key=True)
    # Of the rules in laboratory.py.
    rules: Mapped[int] = mapped_column(primary_key=True)
    net: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    marked: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    used: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    fees: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    bought: Mapped[int]
    missed: Mapped[int]
    unpriced: Mapped[int]
    lost: Mapped[int]
