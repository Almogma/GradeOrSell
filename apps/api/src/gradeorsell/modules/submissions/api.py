from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self, cast
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy.orm import Session

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.money import Amount, Currency, Result
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardIds, CardOut, describe
from gradeorsell.modules.inventory.values import Grade, GradingCompany
from gradeorsell.modules.recommendations.api import OpportunityOut, with_cards
from gradeorsell.modules.submissions import service
from gradeorsell.modules.submissions.models import Submission
from gradeorsell.modules.submissions.returns import Return, total

router = APIRouter(prefix="/submissions", tags=["submissions"])

Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
MAX_CANDIDATES = 20


class SubmissionInput(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    company: GradingCompany = "PSA"
    currency: Currency
    status: service.Status = "under_review"
    service_level: Line = ""
    tracking_out: Line = ""
    tracking_back: Line = ""
    submitted_on: date | None = None
    expected_on: date | None = None
    completed_on: date | None = None
    actual_cost: Amount | None = None
    """All that was paid for the whole submission."""
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""

    def details(self) -> service.Details:
        return service.Details(
            **{name: getattr(self, name) for name in SubmissionInput.model_fields}
        )


class Totals(BaseModel):
    """Sums of what is known, each with the number of cards behind it."""

    cards: int
    graded: int
    tens: int
    cost: Result | None
    cost_of: int
    expected_gain: Result | None
    expected_of: int
    actual_gain: Result | None
    actual_of: int


class SubmissionOut(SubmissionInput):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company: GradingCompany
    status: service.Status
    created_at: datetime
    is_imported: bool
    """Results of the past from a file. They can only be removed as a whole."""
    totals: Totals


class ItemOut(BaseModel):
    id: UUID
    card: CardOut | None
    """Null when the card was removed from the collection, or never was in it as a graded one."""
    name: str
    number: str
    outcome: service.Outcome
    grade: Grade | None
    grade_label: str
    certification_number: str
    cost: Result | None
    expected_gain: Result | None
    actual_gain: Result | None


class SubmissionPage(BaseModel):
    submission: SubmissionOut
    items: list[ItemOut]


class AddCards(BaseModel):
    ids: CardIds


class ResultInput(BaseModel):
    item_id: UUID
    outcome: service.Outcome
    grade: Grade | None = None
    grade_label: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=40, pattern=r"^[^\n\r\t]*$")
    ] = ""
    certification_number: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=40, pattern=r"^[^\n\r\t]*$")
    ] = ""

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.outcome == "graded":
            if self.grade is None and not self.grade_label:
                raise ValueError("a graded card needs a grade or a label")
        elif self.grade is not None or self.grade_label or self.certification_number:
            raise ValueError("only a graded card has a grade")
        return self


class Results(BaseModel):
    results: Annotated[list[ResultInput], Field(min_length=1, max_length=service.MAX_CARDS)]

    @model_validator(mode="after")
    def check(self) -> Self:
        if len({item.item_id for item in self.results}) != len(self.results):
            raise ValueError("each card can be there once")
        return self


class Candidates(BaseModel):
    items: list[OpportunityOut]
    total: int
    cost: Result
    """Of the cards that fit the budget. Zero without a budget."""


class OwnResult(BaseModel):
    by: Literal["game", "set", "rarity"]
    company: GradingCompany
    name: str
    graded: int
    tens: int


def _totals(submission: Submission, returns: dict[UUID, Return]) -> Totals:
    found = [returns[item.id] for item in submission.items]
    cost, cost_of = total([item.cost for item in found])
    expected, expected_of = total([item.expected_gain for item in found])
    actual, actual_of = total([item.actual_gain for item in found])
    return Totals(
        cards=len(found),
        graded=sum(item.outcome == "graded" for item in submission.items),
        tens=sum(item.grade == 10 for item in submission.items),
        cost=cost,
        cost_of=cost_of,
        expected_gain=expected,
        expected_of=expected_of,
        actual_gain=actual,
        actual_of=actual_of,
    )


def _out(submission: Submission, returns: dict[UUID, Return]) -> SubmissionOut:
    return SubmissionOut.model_validate(
        {name: getattr(submission, name) for name in SubmissionInput.model_fields}
        | {
            "id": submission.id,
            "created_at": submission.created_at,
            "is_imported": submission.is_imported,
            "totals": _totals(submission, returns),
        }
    )


def _page(session: Session, actor: Actor, submission: Submission) -> SubmissionPage:
    returns = service.returns(session, actor, [submission])
    ids = [item.owned_card_id for item in submission.items if item.owned_card_id]
    cards = {
        card.id: card for card in describe(session, actor, inventory.get_many(session, actor, ids))
    }
    names = service.printing_names(session, submission)
    return SubmissionPage.model_construct(
        submission=_out(submission, returns),
        items=[
            ItemOut.model_construct(
                id=item.id,
                card=cards.get(item.owned_card_id) if item.owned_card_id else None,
                name=names[item.variant_id][0],
                number=names[item.variant_id][1],
                outcome=cast(service.Outcome, item.outcome),
                grade=item.grade,
                grade_label=item.grade_label,
                certification_number=item.certification_number,
                cost=returns[item.id].cost,
                expected_gain=returns[item.id].expected_gain,
                actual_gain=returns[item.id].actual_gain,
            )
            for item in submission.items
        ],
    )


@router.get("")
def list_submissions(actor: CurrentActor, db: Db) -> list[SubmissionOut]:
    found = service.list_all(db, actor)
    returns = service.returns(db, actor, found)
    return [_out(item, returns) for item in found]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_submission(body: SubmissionInput, actor: CurrentActor, db: Db) -> SubmissionPage:
    return _page(db, actor, service.create(db, actor, body.details()))


@router.get("/own-results")
def own_results(actor: CurrentActor, db: Db) -> list[OwnResult]:
    """How often the user's own cards came back as a 10. Companies are never mixed."""
    records = service.own_results(db, actor)
    return [
        *_by("game", [(item, item.game) for item in records]),
        *_by("set", [(item, item.set_name) for item in records]),
        *_by("rarity", [(item, item.rarity) for item in records if item.rarity]),
    ]


def _by(
    by: Literal["game", "set", "rarity"], records: Sequence[tuple[service.Record, str]]
) -> list[OwnResult]:
    groups: dict[tuple[str, str], tuple[int, int]] = {}
    for item, name in records:
        graded, tens = groups.get((item.company, name), (0, 0))
        groups[item.company, name] = (graded + item.graded, tens + item.tens)
    return [
        OwnResult(by=by, company=cast(GradingCompany, company), name=name, graded=graded, tens=tens)
        for (company, name), (graded, tens) in sorted(
            groups.items(), key=lambda group: (-group[1][0], group[0])
        )
    ]


@router.get("/{submission_id}")
def get_submission(submission_id: UUID, actor: CurrentActor, db: Db) -> SubmissionPage:
    return _page(db, actor, service.get(db, actor, submission_id))


@router.put("/{submission_id}")
def change_submission(
    submission_id: UUID, body: SubmissionInput, actor: CurrentActor, db: Db
) -> SubmissionPage:
    return _page(db, actor, service.change(db, actor, submission_id, body.details()))


@router.delete("/{submission_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_submission(submission_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.remove(db, actor, submission_id)


@router.get("/{submission_id}/candidates")
def list_candidates(
    submission_id: UUID,
    actor: CurrentActor,
    db: Db,
    q: Annotated[str, Field(max_length=100)] = "",
    budget: Amount | None = None,
) -> Candidates:
    """Cards to add. With a budget for the whole submission, the ones worth grading that fit."""
    found = service.candidates(db, actor, submission_id, q, budget)
    shown = found if budget is not None else found[:MAX_CANDIDATES]
    cost = sum((item.advice.grading_cost or Decimal(0) for item in shown), Decimal(0))
    return Candidates.model_construct(
        items=with_cards(db, actor, shown),
        total=len(found),
        cost=cost if budget is not None else Decimal(0),
    )


@router.post("/{submission_id}/cards")
def add_cards(submission_id: UUID, body: AddCards, actor: CurrentActor, db: Db) -> SubmissionPage:
    return _page(db, actor, service.add_cards(db, actor, submission_id, body.ids))


@router.delete("/{submission_id}/cards/{item_id}")
def remove_card(submission_id: UUID, item_id: UUID, actor: CurrentActor, db: Db) -> SubmissionPage:
    return _page(db, actor, service.remove_item(db, actor, submission_id, item_id))


@router.put("/{submission_id}/results")
def record_results(
    submission_id: UUID, body: Results, actor: CurrentActor, db: Db
) -> SubmissionPage:
    """Record what came back. Each graded card becomes a graded card in the collection."""
    results = [
        service.Result(
            item_id=item.item_id,
            outcome=item.outcome,
            grade=item.grade,
            grade_label=item.grade_label,
            certification_number=item.certification_number,
        )
        for item in body.results
    ]
    return _page(db, actor, service.record_results(db, actor, submission_id, results))
