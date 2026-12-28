from collections import Counter
from datetime import datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from gradeorsell.api_deps import CurrentActor, Db, RedisClient
from gradeorsell.core.money import Amount, Currency
from gradeorsell.core.rate_limit import enforce
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.importing import service
from gradeorsell.modules.importing.interpreting import FieldName, ImportPlan, Issue, cell_texts
from gradeorsell.modules.importing.limits import FILES_PER_USER
from gradeorsell.modules.importing.models import ImportJob
from gradeorsell.modules.importing.planning import PlannedRow, RowStatus
from gradeorsell.modules.importing.reading import MAX_BYTES

router = APIRouter(prefix="/imports", tags=["imports"])

MAX_PROBLEMS = 200
MAX_SAMPLES = 20


class ImportReport(BaseModel):
    added: int
    present: int
    in_other_list: int
    rows: dict[RowStatus, int]
    # Only after undoing.
    removed: int | None = None
    kept: int | None = None


class ImportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    status: Literal["draft", "committed", "undone"]
    columns: list[str]
    report: ImportReport | None
    created_at: datetime
    committed_at: datetime | None


class ProblemRow(BaseModel):
    line: int
    issues: list[Issue]
    values: dict[FieldName, str]
    """What the file or a correction says, for the fields that have a column."""
    conflicting_name: str | None = None


class SampleRow(BaseModel):
    line: int
    status: RowStatus
    name: str
    number: str
    set_name: str
    language: str
    artwork: str
    detail: str
    collection: str
    quantity: int
    grading_company: str | None
    grade: Amount | None
    grade_label: str


class ImportReview(BaseModel):
    """What would happen, worked out from the current plan and collection."""

    job: ImportOut
    plan: ImportPlan
    collections: list[str]
    example_cells: list[list[str]]
    report: ImportReport
    problems: list[ProblemRow]
    samples: list[SampleRow]
    imported_before_at: datetime | None


def _review(session: Session, actor: Actor, job: ImportJob) -> ImportReview:
    result = service.preview(session, actor, job)
    plan = ImportPlan.model_validate(job.plan)
    earlier = service.earlier_import(session, job)
    return ImportReview(
        job=ImportOut.model_validate(job),
        plan=plan,
        collections=result.collections,
        example_cells=list(result.cells.values())[:3],
        report=ImportReport(
            added=result.copies,
            present=sum(row.present for row in result.rows),
            in_other_list=sum(row.in_other_list for row in result.rows),
            rows=dict(Counter(row.status for row in result.rows)),
        ),
        problems=[
            ProblemRow(
                line=row.line,
                issues=row.issues,
                values=cell_texts(result.cells[row.line], plan, row.line),
                conflicting_name=row.conflicting_name,
            )
            for row in result.rows
            if row.issues
        ][:MAX_PROBLEMS],
        samples=[_sample(row) for row in result.rows if row.reading.item][:MAX_SAMPLES],
        imported_before_at=earlier.committed_at if earlier else None,
    )


def _sample(row: PlannedRow) -> SampleRow:
    assert row.reading.item is not None  # noqa: S101
    item = row.reading.item
    return SampleRow(
        line=row.line,
        status=row.status,
        name=item.card.name,
        number=item.card.number,
        set_name=item.card.set_name or item.card.set_code,
        language=item.card.language,
        artwork=item.card.artwork,
        detail=item.card.detail,
        collection=item.collection,
        quantity=item.quantity,
        grading_company=item.grading_company,
        grade=item.grade,
        grade_label=item.grade_label,
    )


@router.get("", response_model=list[ImportOut])
def list_imports(actor: CurrentActor, db: Db) -> list[ImportJob]:
    return list(service.list_all(db, actor))


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_file(file: UploadFile, actor: CurrentActor, db: Db, redis: RedisClient) -> ImportReview:
    """Read a CSV or XLSX file and propose how to import it. Adds no cards."""
    enforce(redis, FILES_PER_USER, str(actor.user.id))
    job = service.upload(
        db,
        actor,
        filename=file.filename or "",
        # One byte more than allowed is enough to notice that it is too large.
        content=file.file.read(MAX_BYTES + 1),
        currency=cast(Currency, actor.user.preferences.currency),
    )
    return _review(db, actor, job)


@router.get("/{job_id}", response_model=ImportOut)
def get_import(job_id: UUID, actor: CurrentActor, db: Db) -> ImportJob:
    return service.get(db, actor, job_id)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def discard_import(job_id: UUID, actor: CurrentActor, db: Db) -> None:
    """Delete an upload that was not saved."""
    service.discard(db, actor, job_id)


@router.get("/{job_id}/review")
def review_import(job_id: UUID, actor: CurrentActor, db: Db) -> ImportReview:
    return _review(db, actor, service.get_draft(db, actor, job_id))


@router.put("/{job_id}/plan")
def change_plan(job_id: UUID, body: ImportPlan, actor: CurrentActor, db: Db) -> ImportReview:
    return _review(db, actor, service.set_plan(db, actor, job_id, body))


class CommitInput(BaseModel):
    expected_copies: Annotated[int, Field(ge=0)]
    """The number that the review showed. If it changed since, nothing is saved."""


@router.post("/{job_id}/commit", response_model=ImportOut)
def commit_import(job_id: UUID, body: CommitInput, actor: CurrentActor, db: Db) -> ImportJob:
    return service.commit(db, actor, job_id, expected_copies=body.expected_copies)


@router.post("/{job_id}/undo", response_model=ImportOut)
def undo_import(job_id: UUID, actor: CurrentActor, db: Db) -> ImportJob:
    """Remove the copies this import added, except those changed since."""
    return service.undo(db, actor, job_id)


class FinishedRow(BaseModel):
    line: int
    issues: list[Issue]
    cells: list[str]


@router.get("/{job_id}/rows")
def list_rows(
    job_id: UUID,
    row_status: Annotated[RowStatus, Query(alias="status")],
    actor: CurrentActor,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[FinishedRow]:
    """The file's rows with this outcome, after the import was saved."""
    rows = service.finished_rows(db, actor, job_id, row_status, limit=limit, offset=offset)
    return [_finished(row.position, row.cells, row.outcome or {}) for row in rows]


def _finished(line: int, cells: list[str], outcome: dict[str, Any]) -> FinishedRow:
    return FinishedRow(line=line, cells=cells, issues=outcome.get("issues", []))
