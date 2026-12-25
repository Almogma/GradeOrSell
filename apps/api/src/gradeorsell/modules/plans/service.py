"""Plans: limits and feature switches for accounts. There are no payments here.

Every account without a plan of its own has the default one, which starts without limits.
"""

from collections.abc import Sequence
from typing import Literal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity.models import User, WorkspaceMember
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.plans.models import Plan

Feature = Literal["assistant", "photos", "messages"]
MEGABYTE = 1_000_000


class PlanLimitError(AppError):
    status = 403
    code = "plan_limit"
    message = "This is more than the plan of this account allows."


class FeatureOffError(AppError):
    status = 403
    code = "feature_off"
    message = "The plan of this account does not include this."


class PlanNameTakenError(AppError):
    status = 409
    code = "plan_name_taken"
    message = "There is already a plan with this name."


class DefaultPlanError(AppError):
    status = 409
    code = "default_plan"
    message = "The default plan cannot be deleted."


# --- What an account may use


def plan_of(session: Session, workspace_id: UUID) -> Plan:
    """The plan of the workspace's owner, also for others who work in it."""
    found = session.scalar(
        select(Plan)
        .join(User, or_(User.plan_id == Plan.id, User.plan_id.is_(None) & Plan.is_default))
        .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.role == "owner")
        .order_by(WorkspaceMember.created_at)
        .limit(1)
    )
    if found is None:
        raise RuntimeError("every workspace has an owner, and there is always a default plan")
    return found


def includes(session: Session, workspace_id: UUID, feature: Feature) -> bool:
    return feature not in plan_of(session, workspace_id).without


def require_feature(session: Session, actor: Actor, feature: Feature) -> None:
    if not includes(session, actor.workspace_id, feature):
        raise FeatureOffError


def require_room(limit: int | None, wanted: int) -> None:
    """`wanted` is how much there would be. What is already over a new limit stays."""
    if limit is not None and wanted > limit:
        raise PlanLimitError


# --- For administrators


def list_all(session: Session) -> Sequence[Plan]:
    return session.scalars(
        select(Plan).order_by(Plan.is_default.desc(), func.lower(Plan.name))
    ).all()


def _get(session: Session, plan_id: UUID) -> Plan:
    plan = session.get(Plan, plan_id)
    if plan is None:
        raise NotFoundError
    return plan


def save(
    session: Session,
    actor: Actor,
    plan_id: UUID | None,
    *,
    name: str,
    most_copies: int | None,
    most_photo_megabytes: int | None,
    questions_per_day: int | None,
    without: Sequence[Feature],
) -> Plan:
    """Null adds a new plan."""
    plan = Plan() if plan_id is None else _get(session, plan_id)
    plan.name = name
    plan.most_copies = most_copies
    plan.most_photo_megabytes = most_photo_megabytes
    plan.questions_per_day = questions_per_day
    plan.without = sorted(set(without))
    session.add(plan)
    try:
        session.flush()
    except IntegrityError as error:
        raise PlanNameTakenError from error
    _audit(session, actor, "plan.saved", plan)
    return plan


def remove(session: Session, actor: Actor, plan_id: UUID) -> None:
    """Its accounts have the default plan from then on."""
    plan = _get(session, plan_id)
    if plan.is_default:
        raise DefaultPlanError
    _audit(session, actor, "plan.deleted", plan)
    session.delete(plan)


def accounts(session: Session, text: str, *, limit: int) -> tuple[Sequence[User], int]:
    """From the newest."""
    named = or_(
        User.email.icontains(text, autoescape=True),
        User.display_name.icontains(text, autoescape=True),
    )
    total = session.scalar(select(func.count()).select_from(User).where(named)) or 0
    found = session.scalars(select(User).where(named).order_by(User.id.desc()).limit(limit))
    return found.all(), total


def assign(session: Session, actor: Actor, user_id: UUID, plan_id: UUID | None) -> User:
    """Null gives the default plan."""
    user = session.get(User, user_id)
    if user is None:
        raise NotFoundError
    if plan_id is not None:
        _get(session, plan_id)
    user.plan_id = plan_id
    audit.record(
        session,
        "plan.assigned",
        actor_user_id=actor.user.id,
        subject_type="user",
        subject_id=user.id,
        details={"plan_id": str(plan_id) if plan_id else None},
    )
    session.flush()
    return user


def _audit(session: Session, actor: Actor, action: str, plan: Plan) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="plan",
        subject_id=plan.id,
        details={
            "name": plan.name,
            "most_copies": plan.most_copies,
            "most_photo_megabytes": plan.most_photo_megabytes,
            "questions_per_day": plan.questions_per_day,
            "without": plan.without,
        },
    )
