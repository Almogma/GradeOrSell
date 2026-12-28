"""What the user's own copies were sold for."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base, within_workspace


class CardDisposal(Base):
    """The end of one copy's stay, as `CardAcquisition` is its start.

    Not a `Sale`: that is what the market paid for a printing, whoever owned it.
    """

    __tablename__ = "card_disposals"
    __table_args__ = (
        within_workspace("owned_card_id", "owned_cards", ondelete="CASCADE"),
        CheckConstraint("price >= 0 AND fees >= 0", name="not_negative"),
        Index(None, "workspace_id", "sold_on"),
    )

    owned_card_id: Mapped[UUID] = mapped_column(primary_key=True)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    sold_on: Mapped[date]
    price: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    # Marketplace, payment and shipping, as far as the seller paid them.
    fees: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    currency: Mapped[str] = mapped_column(String(3))
    sold_to: Mapped[str] = mapped_column(String(160), default="")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
