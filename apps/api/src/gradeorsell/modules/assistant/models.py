from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base
from gradeorsell.core.ids import uuid7


class AssistantQuestion(Base):
    """A question and its answer. Questions with the same conversation follow each other."""

    __tablename__ = "assistant_questions"
    __table_args__ = (
        # Only who works in the workspace. It goes when they leave it.
        ForeignKeyConstraint(
            ["workspace_id", "user_id"],
            ["workspace_members.workspace_id", "workspace_members.user_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("status IN ('waiting', 'answered', 'failed')", name="status"),
        CheckConstraint("(status = 'failed') = (failure IS NOT NULL)", name="failure"),
        Index(None, "workspace_id", "user_id", "created_at"),
        Index(None, "conversation_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    user_id: Mapped[UUID]
    conversation_id: Mapped[UUID]
    question: Mapped[str]
    status: Mapped[str] = mapped_column(String(16), default="waiting")
    answer: Mapped[str] = mapped_column(default="")
    failure: Mapped[str | None] = mapped_column(String(32))
    lookups: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    unsupported: Mapped[list[str]] = mapped_column(JSONB, default=list)
    """Numbers in the answer that were in none of the records."""
    model: Mapped[str] = mapped_column(String(80), default="")
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    finished_at: Mapped[datetime | None]
