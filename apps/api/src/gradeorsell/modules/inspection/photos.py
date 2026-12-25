"""The photo that stands for a card in a list."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from gradeorsell.core.db import one_of
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inspection.models import CardImage


def newest_fronts(session: Session, actor: Actor, card_ids: Sequence[UUID]) -> dict[UUID, UUID]:
    """The ID of the last photo of the front of each card that has one."""
    rows = session.execute(
        select(CardImage.owned_card_id, CardImage.id)
        .where(
            CardImage.workspace_id == actor.workspace_id,
            CardImage.side == "front",
            one_of(CardImage.owned_card_id, card_ids),
        )
        .ext(distinct_on(CardImage.owned_card_id))
        .order_by(CardImage.owned_card_id, CardImage.id.desc())
    )
    return {row[0]: row[1] for row in rows}
