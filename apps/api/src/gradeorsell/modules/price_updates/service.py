"""One round asks every source of prices for what is new, by itself and at a chosen interval."""

from datetime import datetime
from typing import cast

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.price_updates.models import UpdatePlan
from gradeorsell.modules.price_updates.rules import DEFAULT, EveryHours, is_due
from gradeorsell.modules.system.service import last_success

JOB = "prices.update"
NOW = "now"
"""The argument of the task for somebody who does not want to wait for the next round."""


def interval(session: Session) -> EveryHours:
    plan = session.get(UpdatePlan, 1)
    return cast(EveryHours, plan.every_hours) if plan else DEFAULT


def choose_interval(session: Session, actor: Actor, every: EveryHours) -> None:
    values = {"every_hours": every}
    session.execute(
        insert(UpdatePlan)
        .values(id=1, **values)
        .on_conflict_do_update(index_elements=["id"], set_=values)
    )
    session.expire_all()
    audit.record(session, "prices.interval_changed", actor_user_id=actor.user.id, details=values)


def last_round(session: Session) -> datetime | None:
    return last_success(session, JOB)


def is_round_due(session: Session, now: datetime) -> bool:
    return is_due(last_round(session), interval(session), now)
