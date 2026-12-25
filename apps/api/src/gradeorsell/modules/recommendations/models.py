from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base
from gradeorsell.core.ids import uuid7


class PastAdvice(Base):
    """What the rules said from this moment until the next row. Never rewritten.

    The facts are everything the rules look at, so the advice can be worked out again.
    """

    __tablename__ = "recommendations"
    __table_args__ = (Index(None, "workspace_id", "variant_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    variant_id: Mapped[UUID] = mapped_column(
        ForeignKey("card_variants.id", ondelete="CASCADE"), index=True
    )
    # Null for the advice that copies of a printing share.
    owned_card_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("owned_cards.id", ondelete="CASCADE"), index=True
    )
    method: Mapped[str] = mapped_column(String(8))
    category: Mapped[str] = mapped_column(String(24))
    currency: Mapped[str] = mapped_column(String(3))
    scenario: Mapped[dict[str, Any]] = mapped_column(JSONB)
    facts: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
