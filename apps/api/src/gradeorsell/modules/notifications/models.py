from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base, within_workspace
from gradeorsell.core.ids import uuid7


class Alert(Base):
    """Something that happened and may need attention. The details depend on the kind."""

    __tablename__ = "alerts"
    __table_args__ = (
        within_workspace("owned_card_id", "owned_cards", ondelete="CASCADE"),
        CheckConstraint(
            "kind IN ('price', 'graded', 'gain', 'advice', 'source', 'server')",
            name="kind",
        ),
        CheckConstraint(
            "(kind IN ('source', 'server')) = (owned_card_id IS NULL)", name="has_subject"
        ),
        Index(None, "workspace_id", "created_at"),
        Index(None, "owned_card_id"),
        Index(None, "variant_id"),
        Index("ix_alerts_unread", "workspace_id", postgresql_where="read_at IS NULL", unique=False),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(12))
    # One copy stands for all copies of its printing.
    owned_card_id: Mapped[UUID | None]
    variant_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("card_variants.id", ondelete="CASCADE")
    )
    details: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    read_at: Mapped[datetime | None]


class AlertPreferences(Base):
    __tablename__ = "alert_preferences"

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    inputs: Mapped[dict[str, Any]] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
