"""Several copies that were bought together for one amount."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base, within_workspace
from gradeorsell.core.ids import uuid7


class Purchase(Base):
    """What the user paid for all of them. Only this amount is known, the parts are calculated."""

    __tablename__ = "purchases"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id"),
        CheckConstraint("total >= 0", name="not_negative"),
        CheckConstraint("method IN ('value', 'equal')", name="method"),
        Index(None, "workspace_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    total: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    currency: Mapped[str] = mapped_column(String(3))
    acquired_on: Mapped[date | None]
    source: Mapped[str] = mapped_column(String(160), default="")
    method: Mapped[str] = mapped_column(String(10))
    copies: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class PurchaseShare(Base):
    """The part of one copy. It holds as long as the price of the copy is still this amount."""

    __tablename__ = "purchase_shares"
    __table_args__ = (
        within_workspace("purchase_id", "purchases", ondelete="CASCADE"),
        within_workspace("owned_card_id", "owned_cards", ondelete="CASCADE"),
        CheckConstraint("amount >= 0", name="not_negative"),
        Index(None, "owned_card_id"),
    )

    purchase_id: Mapped[UUID] = mapped_column(primary_key=True)
    owned_card_id: Mapped[UUID] = mapped_column(primary_key=True)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    # The values of the copy that were unknown before, so that undoing takes back only those.
    filled: Mapped[list[str]] = mapped_column(JSONB)
