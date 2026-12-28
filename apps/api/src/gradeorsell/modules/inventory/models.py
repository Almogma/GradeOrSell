"""Physical cards someone owns."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ColumnElement,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    and_,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base, within_workspace
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.catalog.models import CardVariant
from gradeorsell.modules.collections.models import Collection


class OwnedCard(Base):
    """One physical copy. Three copies are three rows, because each has its own future."""

    __tablename__ = "owned_cards"
    __table_args__ = (
        # The target of foreign keys that must stay within one workspace.
        UniqueConstraint("id", "workspace_id"),
        # Both columns, so that a card can never sit in another workspace's collection.
        ForeignKeyConstraint(
            ["collection_id", "workspace_id"],
            ["collections.id", "collections.workspace_id"],
            name="fk_owned_cards_collection",
        ),
        within_workspace("import_row_id", "import_rows", ondelete="SET NULL (import_row_id)"),
        CheckConstraint(
            "condition IN ("
            "'near_mint', 'lightly_played', 'moderately_played', 'heavily_played', 'damaged')",
            name="condition",
        ),
        CheckConstraint("grade BETWEEN 1 AND 10 AND grade * 2 = trunc(grade * 2)", name="grade"),
        CheckConstraint(
            "CASE WHEN grading_company IS NULL "
            "THEN grade IS NULL AND grade_label = '' AND certification_number = '' "
            "ELSE condition IS NULL AND (grade IS NOT NULL OR grade_label <> '') END",
            name="raw_or_graded",
        ),
        Index(
            "uq_owned_cards_certification",
            "workspace_id",
            "grading_company",
            "certification_number",
            unique=True,
            # A graded card can be sold and bought back.
            postgresql_where="certification_number <> '' AND sold_on IS NULL",
        ),
        Index(None, "workspace_id", "created_at"),
        Index(None, "collection_id"),
        Index(None, "variant_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    collection_id: Mapped[UUID]
    variant_id: Mapped[UUID] = mapped_column(ForeignKey("card_variants.id"))
    # Null means "not assessed".
    condition: Mapped[str | None] = mapped_column(String(20))
    grading_company: Mapped[str | None] = mapped_column(String(20))
    # Null for a holder without a number, such as "Authentic".
    grade: Mapped[Decimal | None] = mapped_column(Numeric(3, 1))
    grade_label: Mapped[str] = mapped_column(String(40), default="")
    certification_number: Mapped[str] = mapped_column(String(40), default="")
    notes: Mapped[str] = mapped_column(String(4000), default="")
    import_row_id: Mapped[UUID | None] = mapped_column(index=True)
    # Null while the copy is here. A sold one keeps its photos, grade and cost, but it is in no
    # list and no total. See `held_by`.
    sold_on: Mapped[date | None]
    # What the imported file called this copy. Recognizes it in the next file, even
    # after it was corrected or graded here.
    import_key: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    variant: Mapped[CardVariant] = relationship()
    collection: Mapped[Collection] = relationship(viewonly=True)
    acquisition: Mapped["CardAcquisition"] = relationship(
        cascade="all, delete-orphan", back_populates="card"
    )


class CardAcquisition(Base):
    """What one copy cost, in the currency that was paid. Null means unknown, not free."""

    __tablename__ = "card_acquisitions"
    __table_args__ = (
        within_workspace("owned_card_id", "owned_cards", ondelete="CASCADE"),
        CheckConstraint("price >= 0 AND expenses >= 0", name="not_negative"),
        CheckConstraint(
            "currency IS NOT NULL OR (price IS NULL AND expenses IS NULL)", name="has_currency"
        ),
    )

    owned_card_id: Mapped[UUID] = mapped_column(primary_key=True)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    acquired_on: Mapped[date | None]
    price: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    expenses: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    currency: Mapped[str | None] = mapped_column(String(3))
    source: Mapped[str] = mapped_column(String(160), default="")

    card: Mapped[OwnedCard] = relationship(back_populates="acquisition")


def held_by(workspace_id: UUID) -> ColumnElement[bool]:
    """The copies that are here now. For everything that lists, counts or adds up."""
    return and_(OwnedCard.workspace_id == workspace_id, OwnedCard.sold_on.is_(None))


def ever_held_by(workspace_id: UUID) -> ColumnElement[bool]:
    """Also the sold ones. For looking one up by its id, and for its history."""
    return OwnedCard.workspace_id == workspace_id
