"""The card catalog. See ADR 0005 for definition, variant and copy, and ADR 0009 for ownership.

A row without a workspace is shared by everyone. A row with one was entered by that
workspace and only it can see it.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base
from gradeorsell.core.ids import uuid7


class Game(Base):
    """Read-only for the application. A migration adds a game."""

    __tablename__ = "games"

    slug: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    position: Mapped[int]
    # Suggestions for the entry form. Other values are allowed.
    options: Mapped[dict[str, Any]] = mapped_column(JSONB)


class CardSet(Base):
    __tablename__ = "card_sets"
    __table_args__ = (
        Index(
            "uq_card_sets_identity",
            "game_slug",
            "identity_key",
            "workspace_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    game_slug: Mapped[str] = mapped_column(ForeignKey("games.slug"))
    identity_key: Mapped[str]
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    game: Mapped[Game] = relationship()


class CardDefinition(Base):
    __tablename__ = "card_definitions"
    __table_args__ = (
        Index(
            "uq_card_definitions_identity",
            "set_id",
            "identity_key",
            "workspace_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint("kind IN ('card', 'sealed')", name="kind"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    set_id: Mapped[UUID] = mapped_column(ForeignKey("card_sets.id"))
    identity_key: Mapped[str]
    kind: Mapped[str] = mapped_column(String(8))
    number: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    card_set: Mapped[CardSet] = relationship()


class CardVariant(Base):
    """One exact printing: the thing that has a market price."""

    __tablename__ = "card_variants"
    __table_args__ = (
        Index(
            "uq_card_variants_identity",
            "definition_id",
            "identity_key",
            "workspace_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    definition_id: Mapped[UUID] = mapped_column(ForeignKey("card_definitions.id"))
    identity_key: Mapped[str]
    language: Mapped[str] = mapped_column(String(8))
    rarity: Mapped[str] = mapped_column(String(60))
    edition: Mapped[str] = mapped_column(String(60))
    finish: Mapped[str] = mapped_column(String(60))
    artwork: Mapped[str] = mapped_column(String(60))
    detail: Mapped[str] = mapped_column(String(120))
    is_promo: Mapped[bool]
    is_reprint: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    definition: Mapped[CardDefinition] = relationship()
