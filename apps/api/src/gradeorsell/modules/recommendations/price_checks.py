"""Which graded prices to look up next, and what the user found when there was nothing to record.

Not every card is in a source that we may use, so somebody has to look. This orders the work:
first the cards for which the top grade has to add the least.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal, get_args
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.errors import NotFoundError
from gradeorsell.core.money import Currency
from gradeorsell.modules.grading import service as grading
from gradeorsell.modules.grading.scenario import UsualCosts
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.recommendations import service
from gradeorsell.modules.recommendations.models import PriceCheck
from gradeorsell.modules.recommendations.service import Opportunity, Wanted

Verdict = Literal["sells_for_less", "nothing_sold"]
"""The top grade sells for less than it needs to, or no sale of it was found."""
VERDICTS: tuple[Verdict, ...] = get_args(Verdict)
HOLDS_FOR: Mapping[Verdict, timedelta] = {
    "sells_for_less": timedelta(days=90),
    "nothing_sold": timedelta(days=30),
}
SAME = Decimal("0.8")
"""When the needed price falls below this share of what it was, the answer is open again."""


class NothingToCheckError(NotFoundError):
    message = "This card has no price to look up."


@dataclass(frozen=True)
class Task:
    """One printing whose top grade has no known price."""

    item: Opportunity
    grade: Decimal
    needed: Decimal
    times: Decimal
    """How many times the raw value the top grade has to reach."""


@dataclass(frozen=True)
class Tasks:
    open: Sequence[Task]
    answered: int
    """Printings that the user looked up without finding a price worth recording."""
    needs_costs: bool


def is_settled(
    verdict: Verdict,
    *,
    needed_then: Decimal,
    needed_now: Decimal,
    checked_at: datetime,
    now: datetime,
) -> bool:
    """Whether an earlier answer still holds. A higher needed price only confirms it."""
    if now - checked_at >= HOLDS_FOR[verdict]:
        return False
    return verdict == "nothing_sold" or needed_now >= needed_then * SAME


def task_of(item: Opportunity) -> Task | None:
    needed = item.advice.needed_top_value
    if item.facts.top_value is not None or needed is None or not item.raw_value:
        return None
    grade = max(found.grade for found in item.scenario.outcomes if found.grade is not None)
    return Task(item=item, grade=grade, needed=needed, times=needed / item.raw_value)


def list_open(
    session: Session, actor: Actor, currency: Currency, *, max_times: Decimal | None = None
) -> Tasks:
    found, _ = service.search(session, actor, Wanted(cards=CardFilter()), currency, sort="needed")
    answers = _last_answers(session, actor)
    now = utcnow()
    tasks: list[Task] = []
    seen: set[UUID] = set()
    answered = 0
    for task in filter(None, map(task_of, found)):
        # A price belongs to the printing, also when a copy has a scenario of its own.
        if task.item.variant_id in seen:
            continue
        seen.add(task.item.variant_id)
        if max_times is not None and task.times > max_times:
            continue
        answer = answers.get(task.item.variant_id)
        if answer and _holds(answer, task, now):
            answered += 1
        else:
            tasks.append(task)
    return Tasks(
        open=sorted(tasks, key=lambda task: task.times),
        answered=answered,
        needs_costs=_needs_costs(grading.usual_costs(session, actor, currency)),
    )


def _needs_costs(costs: UsualCosts) -> bool:
    return costs.fees == "own" and costs.grading_fee is None


def answer(
    session: Session, actor: Actor, card_id: UUID, verdict: Verdict, currency: Currency
) -> PriceCheck:
    actor.require_editor()
    task = task_of(service.of_card(session, actor, card_id, currency))
    if task is None:
        raise NothingToCheckError
    check = PriceCheck(
        workspace_id=actor.workspace_id,
        variant_id=task.item.variant_id,
        verdict=verdict,
        needed=task.needed.quantize(Decimal("0.0001")),
        currency=task.item.currency,
        created_at=utcnow(),
    )
    session.add(check)
    session.flush()
    return check


def take_back(session: Session, actor: Actor, check_id: UUID) -> None:
    actor.require_editor()
    check = session.scalar(
        select(PriceCheck).where(
            PriceCheck.id == check_id, PriceCheck.workspace_id == actor.workspace_id
        )
    )
    if check is None:
        raise NotFoundError
    session.delete(check)


def _last_answers(session: Session, actor: Actor) -> dict[UUID, PriceCheck]:
    rows = session.scalars(
        select(PriceCheck)
        .where(PriceCheck.workspace_id == actor.workspace_id)
        .ext(distinct_on(PriceCheck.variant_id))
        .order_by(PriceCheck.variant_id, PriceCheck.id.desc())
    )
    return {row.variant_id: row for row in rows}


def _holds(check: PriceCheck, task: Task, now: datetime) -> bool:
    verdict = next(name for name in VERDICTS if name == check.verdict)
    return check.currency == task.item.currency and is_settled(
        verdict,
        needed_then=check.needed,
        needed_now=task.needed,
        checked_at=check.created_at,
        now=now,
    )
