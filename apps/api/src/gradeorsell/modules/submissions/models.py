"""Cards that were sent to a grading company, and what came back."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base, within_workspace
from gradeorsell.core.ids import uuid7


class Submission(Base):
    __tablename__ = "grading_submissions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('under_review', 'ready', 'shipped', 'received', 'grading', "
            "'completed', 'returned')",
            name="status",
        ),
        CheckConstraint("actual_cost >= 0", name="not_negative"),
        UniqueConstraint("id", "workspace_id"),
        Index(None, "workspace_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    company: Mapped[str] = mapped_column(String(20))
    currency: Mapped[str] = mapped_column(String(3))
    status: Mapped[str] = mapped_column(String(20), default="under_review")
    service_level: Mapped[str] = mapped_column(String(80), default="")
    tracking_out: Mapped[str] = mapped_column(String(80), default="")
    tracking_back: Mapped[str] = mapped_column(String(80), default="")
    submitted_on: Mapped[date | None]
    expected_on: Mapped[date | None]
    completed_on: Mapped[date | None]
    # Everything that was paid for the whole submission. Null means not known yet.
    actual_cost: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    notes: Mapped[str] = mapped_column(String(4000), default="")
    # Results of the past from a file. They stand beside the collection and never change it.
    is_imported: Mapped[bool] = mapped_column(default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    items: Mapped[list["SubmissionItem"]] = relationship(
        cascade="all, delete-orphan", order_by="SubmissionItem.id", passive_deletes=True
    )


class SubmissionItem(Base):
    __tablename__ = "grading_submission_items"
    __table_args__ = (
        # Both columns, so that an item can never belong to another workspace's submission.
        ForeignKeyConstraint(
            ["submission_id", "workspace_id"],
            ["grading_submissions.id", "grading_submissions.workspace_id"],
            name="fk_grading_submission_items_submission",
            ondelete="CASCADE",
        ),
        within_workspace("owned_card_id", "owned_cards", ondelete="SET NULL (owned_card_id)"),
        CheckConstraint("outcome IN ('pending', 'graded', 'not_graded')", name="outcome"),
        CheckConstraint("grade BETWEEN 1 AND 10 AND grade * 2 = trunc(grade * 2)", name="grade"),
        CheckConstraint(
            "CASE WHEN outcome = 'graded' THEN grade IS NOT NULL OR grade_label <> '' "
            "ELSE grade IS NULL AND grade_label = '' AND certification_number = '' END",
            name="graded_has_grade",
        ),
        UniqueConstraint("submission_id", "owned_card_id"),
        Index(None, "workspace_id", "outcome"),
        Index(None, "owned_card_id"),
        Index(None, "variant_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    submission_id: Mapped[UUID]
    # Null when the card was removed later. The result still counts in the statistics.
    owned_card_id: Mapped[UUID | None]
    variant_id: Mapped[UUID] = mapped_column(ForeignKey("card_variants.id"))
    # The scenario with all values, as it was when the cards were sent.
    # Null while the submission is still being put together.
    assumptions: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # To restore when a result is taken back.
    condition_before: Mapped[str | None] = mapped_column(String(20))
    outcome: Mapped[str] = mapped_column(String(20), default="pending")
    grade: Mapped[Decimal | None] = mapped_column(Numeric(3, 1))
    grade_label: Mapped[str] = mapped_column(String(40), default="")
    certification_number: Mapped[str] = mapped_column(String(40), default="")
