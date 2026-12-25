from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from gradeorsell.api_deps import AdminActor, Config, CurrentActor, Db
from gradeorsell.modules.assistant import service as assistant
from gradeorsell.modules.inspection import service as inspection
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.plans import service
from gradeorsell.modules.plans.models import Plan

router = APIRouter(tags=["plans"])

MOST_ACCOUNTS = 100
Limit = Annotated[int, Field(ge=0, le=2_000_000_000)] | None
"""Null means without a limit."""


class Used(BaseModel):
    used: int
    limit: Limit


class Usage(BaseModel):
    plan: str
    copies: Used
    photo_bytes: Used
    questions_today: Used | None
    """Null when this server has no assistant."""
    without: list[service.Feature]


class PlanInput(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    most_copies: Limit = None
    most_photo_megabytes: Limit = None
    questions_per_day: Limit = None
    without: list[service.Feature] = []
    """The features that are off."""


class PlanOut(PlanInput):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_default: bool

    @classmethod
    def of(cls, plan: Plan) -> Self:
        return cls.model_validate(plan)


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str
    role: Literal["user", "admin"]
    created_at: datetime
    plan_id: UUID | None
    """Null means the default plan."""


class Accounts(BaseModel):
    items: list[Account]
    total: int


class PlanChoice(BaseModel):
    plan_id: UUID | None


@router.get("/me/usage")
def my_usage(actor: CurrentActor, db: Db, settings: Config) -> Usage:
    plan = service.plan_of(db, actor.workspace_id)
    megabytes = plan.most_photo_megabytes
    return Usage(
        plan=plan.name,
        copies=Used(used=inventory.count_copies(db, actor), limit=plan.most_copies),
        photo_bytes=Used(
            used=inspection.photo_bytes(db, actor),
            limit=None if megabytes is None else megabytes * service.MEGABYTE,
        ),
        questions_today=Used(
            used=assistant.asked_today(db, actor),
            limit=assistant.questions_per_day(settings, plan),
        )
        if settings.has_assistant
        else None,
        without=PlanOut.of(plan).without,
    )


@router.get("/admin/plans")
def list_plans(_: AdminActor, db: Db) -> list[PlanOut]:
    """The default plan first."""
    return [PlanOut.of(plan) for plan in service.list_all(db)]


@router.post("/admin/plans", status_code=status.HTTP_201_CREATED)
def add_plan(body: PlanInput, actor: AdminActor, db: Db) -> PlanOut:
    return PlanOut.of(service.save(db, actor, None, **body.model_dump()))


@router.put("/admin/plans/{plan_id}")
def change_plan(plan_id: UUID, body: PlanInput, actor: AdminActor, db: Db) -> PlanOut:
    return PlanOut.of(service.save(db, actor, plan_id, **body.model_dump()))


@router.delete("/admin/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(plan_id: UUID, actor: AdminActor, db: Db) -> None:
    service.remove(db, actor, plan_id)


@router.get("/admin/accounts")
def list_accounts(
    _: AdminActor, db: Db, text: Annotated[str, Query(max_length=100)] = ""
) -> Accounts:
    """The newest that match. Nothing about their collections."""
    found, total = service.accounts(db, text.strip(), limit=MOST_ACCOUNTS)
    return Accounts(items=[Account.model_validate(user) for user in found], total=total)


@router.put("/admin/accounts/{user_id}/plan")
def assign_plan(user_id: UUID, body: PlanChoice, actor: AdminActor, db: Db) -> Account:
    return Account.model_validate(service.assign(db, actor, user_id, body.plan_id))
