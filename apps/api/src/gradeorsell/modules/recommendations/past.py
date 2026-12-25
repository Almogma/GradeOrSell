"""What the advice was before, and which changes the market caused."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import cast
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.recommendations.models import PastAdvice
from gradeorsell.modules.recommendations.rules import METHOD, Advice, Category, Facts, advise
from gradeorsell.modules.recommendations.service import Opportunity

SHOWN = 20
_FACTS = TypeAdapter(Facts)


@dataclass(frozen=True)
class Past:
    created_at: datetime
    method: str
    currency: str
    facts: Facts
    advice: Advice


@dataclass(frozen=True)
class Compared:
    """An advice next to the last one that was kept, when only the market is different."""

    now: Opportunity
    before: Past

    @property
    def is_new_category(self) -> bool:
        return self.now.advice.category != self.before.advice.category


def record(
    session: Session, actor: Actor, found: Iterable[Opportunity], now: datetime
) -> list[Compared]:
    """Keep each advice that is new or different. Return what only the market can have changed.

    A first advice, new rules, or something that the user filled in is kept as well, but it
    is not news to the user.
    """
    last = {
        (item.variant_id, item.owned_card_id): item
        for item in session.scalars(
            select(PastAdvice)
            .where(PastAdvice.workspace_id == actor.workspace_id)
            .ext(distinct_on(PastAdvice.variant_id, PastAdvice.owned_card_id))
            .order_by(PastAdvice.variant_id, PastAdvice.owned_card_id, PastAdvice.id.desc())
        )
    }
    compared = []
    for item in found:
        card_id = None if item.is_shared else item.card_id
        before = last.get((item.variant_id, card_id))
        is_comparable = before is not None and _has_same_inputs(before, item)
        if before and is_comparable:
            compared.append(Compared(item, _restored(before)))
            if before.category == item.advice.category:
                continue
        session.add(
            PastAdvice(
                workspace_id=actor.workspace_id,
                variant_id=item.variant_id,
                owned_card_id=card_id,
                method=METHOD,
                category=item.advice.category,
                currency=item.currency,
                scenario=item.scenario.model_dump(mode="json"),
                facts=_FACTS.dump_python(item.facts, mode="json"),
                created_at=now,
            )
        )
    return compared


def _has_same_inputs(before: PastAdvice, item: Opportunity) -> bool:
    """Everything but the market is as it was."""
    earlier = _FACTS.validate_python(before.facts)
    return (
        before.method == METHOD
        and before.scenario == item.scenario.model_dump(mode="json")
        and earlier.condition_checked == item.facts.condition_checked
        and earlier.has_major_defect == item.facts.has_major_defect
    )


def of_card(session: Session, actor: Actor, card_id: UUID) -> list[Past]:
    """From the newest, with what it shared with other copies of its printing."""
    card = inventory.get(session, actor, card_id)
    rows: Sequence[PastAdvice] = session.scalars(
        select(PastAdvice)
        .where(
            PastAdvice.workspace_id == actor.workspace_id,
            PastAdvice.variant_id == card.variant_id,
            or_(PastAdvice.owned_card_id.is_(None), PastAdvice.owned_card_id == card.id),
        )
        .order_by(PastAdvice.id.desc())
        .limit(SHOWN)
    ).all()
    return [_restored(row) for row in rows]


def _restored(row: PastAdvice) -> Past:
    facts = _FACTS.validate_python(row.facts)
    # Newer rules may judge the same facts differently. The category is what was said then.
    advice = replace(advise(facts), category=cast(Category, row.category))
    return Past(row.created_at, row.method, row.currency, facts, advice)
