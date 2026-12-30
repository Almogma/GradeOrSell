from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Form, Response, UploadFile, status
from pydantic import BaseModel, Field

from gradeorsell.api_deps import CurrentActor, Db, RedisClient
from gradeorsell.core.rate_limit import enforce
from gradeorsell.modules.importing import results_service as service
from gradeorsell.modules.importing.limits import FILES_PER_USER
from gradeorsell.modules.importing.reading import MAX_BYTES
from gradeorsell.modules.importing.results_reading import ResultIssue, ResultRow
from gradeorsell.modules.importing.sales_service import owned_printings
from gradeorsell.modules.inventory.values import Grade

router = APIRouter(prefix="/submissions/imports", tags=["submissions"])

MAX_PROBLEMS = 200
MAX_SAMPLES = 20
TEN = Decimal(10)


class ResultProblem(BaseModel):
    line: int
    issues: list[ResultIssue]
    description: str


class ResultSample(BaseModel):
    line: int
    name: str
    number: str
    set_name: str
    artwork: str
    detail: str
    grade: Grade | None
    grade_label: str
    certification_number: str


class ResultsPreview(BaseModel):
    added: int
    tens: int
    """Of those that would be added."""
    present: int
    empty: int
    """Lines of the template that were not filled in."""
    problems: int
    problem_rows: list[ResultProblem]
    samples: list[ResultSample]


class ResultsImported(BaseModel):
    submission_id: UUID
    added: int


def _sample(row: ResultRow) -> ResultSample:
    assert row.printing  # noqa: S101
    return ResultSample(
        line=row.line,
        name=row.printing.name,
        number=row.printing.number,
        set_name=row.printing.set_name or row.printing.set_code,
        artwork=row.printing.artwork,
        detail=row.printing.detail,
        grade=row.grade,
        grade_label=row.grade_label,
        certification_number=row.certification_number,
    )


@router.get("/template", response_class=Response)
def get_results_template(actor: CurrentActor, db: Db) -> Response:
    """A spreadsheet with every printing of a card in the collection, to fill in grades."""
    return Response(
        service.write_template(owned_printings(db, actor)),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"content-disposition": 'attachment; filename="gradeorsell-results.xlsx"'},
    )


@router.post("/preview")
def preview_results(
    file: UploadFile, actor: CurrentActor, db: Db, redis: RedisClient
) -> ResultsPreview:
    """Read a file with grades from PSA and say what recording it would do. Saves nothing."""
    enforce(redis, FILES_PER_USER, str(actor.user.id))
    result = service.preview(db, actor, file.file.read(MAX_BYTES + 1))
    problems = [row for row in result.rows if row.issues]
    return ResultsPreview(
        added=len(result.new),
        tens=sum(row.grade == TEN for row in result.new),
        present=sum(row.is_present for row in result.rows),
        empty=sum(row.is_empty for row in result.rows),
        problems=len(problems),
        problem_rows=[
            ResultProblem(line=row.line, issues=row.issues, description=_describe(row))
            for row in problems[:MAX_PROBLEMS]
        ],
        samples=[_sample(row) for row in result.new[:MAX_SAMPLES]],
    )


def _describe(row: ResultRow) -> str:
    return " · ".join(text for name, text in row.texts.items() if text and name != "card")


@router.post("", status_code=status.HTTP_201_CREATED)
def import_results(
    file: UploadFile,
    expected: Annotated[int, Form(), Field(ge=0)],
    actor: CurrentActor,
    db: Db,
    redis: RedisClient,
) -> ResultsImported:
    """Record the new results as one submission. `expected` is the number that was shown."""
    enforce(redis, FILES_PER_USER, str(actor.user.id))
    submission = service.commit(
        db,
        actor,
        filename=file.filename or "",
        content=file.file.read(MAX_BYTES + 1),
        expected=expected,
    )
    return ResultsImported(submission_id=submission.id, added=len(submission.items))
