from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base


class DailySummary(Base):
    """What a workspace was told on one day. The day is that of its owner's time zone."""

    __tablename__ = "daily_summaries"

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(primary_key=True)
    contents: Mapped[dict[str, Any]] = mapped_column(JSONB)
    listed: Mapped[dict[str, list[str]]] = mapped_column(JSONB)
    """All printings that were worth grading or selling, so that later days know what is new."""
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
