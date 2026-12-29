from datetime import date, datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base
from gradeorsell.core.ids import uuid7


class Destination(Base):
    """Where a user wants to get alerts outside the application."""

    __tablename__ = "message_destinations"
    __table_args__ = (
        # Only who works in the workspace. It goes when they leave it.
        ForeignKeyConstraint(
            ["workspace_id", "user_id"],
            ["workspace_members.workspace_id", "workspace_members.user_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("channel IN ('email', 'telegram', 'push')", name="channel"),
        Index(None, "user_id", "channel", "address_hash", unique=True),
        Index(None, "workspace_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    user_id: Mapped[UUID]
    channel: Mapped[str] = mapped_column(String(12))
    # Whoever has one can write to the user, so it is encrypted. The hash finds it again.
    encrypted_address: Mapped[str]
    address_hash: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    told_until: Mapped[datetime] = mapped_column(default=utcnow)
    """The time of the newest alert that was sent here."""
    summary_day: Mapped[date | None]
    """The day of the newest daily summary that was sent here."""
    last_sent_at: Mapped[datetime | None]
    failed_at: Mapped[datetime | None]
    """Of the last attempt, when it failed."""
