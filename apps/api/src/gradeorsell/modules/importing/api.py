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
from gradeorsell.modules.importing.updating import CopyValues, replaces

router = APIRouter(prefix="/imports", tags=["imports"])

MAX_PROBLEMS = 200
MAX_SAMPLES = 20
MAX_CHANGES = 200


class ImportReport(BaseModel):
    # An import from before a number existed did none of it.
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    added: int
    present: int
    in_other_list: int
    changed: int = 0
    """Copies that are here and get values from the file."""
    differ: int = 0
    """Copies for which the file has another value, that keep the one they have."""
    other_card: int = 0
    """Rows that name a copy and describe another card, so they change nothing."""
    rows: dict[RowStatus, int]
    # Only after undoing.
    removed: int | None = None
    restored: int | None = None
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


class ChangedRow(BaseModel):
    line: int
    name: str
    number: str
    set_name: str
    before: CopyValues
    after: CopyValues


class ImportReview(BaseModel):
    """What would happen, worked out from the current plan and collection."""

    job: ImportOut
    plan: ImportPlan
    collections: list[str]
    example_cells: list[list[str]]
    report: ImportReport
    problems: list[ProblemRow]
    samples: list[SampleRow]
    changes: list[ChangedRow]
    """The first ones, and those that replace a value before those that only fill one in."""
    changes_fingerprint: str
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
        report=ImportReport(**result.counts),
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
        changes=_changes(result.rows),
        changes_fingerprint=result.fingerprint,
        imported_before_at=earlier.committed_at if earlier else None,
    )


def _changes(rows: list[PlannedRow]) -> list[ChangedRow]:
    changed = [
        (row, change, item) for row in rows if (change := row.change) and (item := row.reading.item)
    ]
    changed.sort(key=lambda each: not replaces(each[1].before, each[1].after))
    return [
        ChangedRow(
            line=row.line,
            name=item.card.name,
            number=item.card.number,
            set_name=item.card.set_name or item.card.set_code,
            before=change.before,
            after=change.after,
        )
        for row, change, item in changed[:MAX_CHANGES]
    ]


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
    expected_changes: Annotated[str, Field(max_length=64)] = ""
    """The review's `changes_fingerprint`. The same rule."""


@router.post("/{job_id}/commit", response_model=ImportOut)
def commit_import(job_id: UUID, body: CommitInput, actor: CurrentActor, db: Db) -> ImportJob:
    return service.commit(
        db,
        actor,
        job_id,
        expected_copies=body.expected_copies,
        expected_changes=body.expected_changes,
    )


@router.post("/{job_id}/undo", response_model=ImportOut)
def undo_import(job_id: UUID, actor: CurrentActor, db: Db) -> ImportJob:
    """Remove what this import added and take back what it changed, except changes since."""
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
