from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.pricing.models import PriceProduct


class Watch(Base):
    """A price that the user waits for, of any card of the market, raw or with a PSA 10."""

    __tablename__ = "watches"
    __table_args__ = (
        CheckConstraint("grade IN ('raw', '10')", name="grade"),
        CheckConstraint("direction IN ('above', 'below')", name="direction"),
        CheckConstraint("amount > 0", name="positive"),
        UniqueConstraint("workspace_id", "product_id", "grade"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("price_products.id", ondelete="CASCADE"), index=True
    )
    grade: Mapped[str] = mapped_column(String(3))
    direction: Mapped[str] = mapped_column(String(5))
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4))
    currency: Mapped[str] = mapped_column(String(3))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    # Told once. The user can then wait for another price.
    reached_at: Mapped[datetime | None]

    product: Mapped[PriceProduct] = relationship()
