from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Form, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field

from gradeorsell.api_deps import CurrentActor, Db, RedisClient
from gradeorsell.core.money import Amount, Currency
from gradeorsell.core.rate_limit import enforce
from gradeorsell.modules.importing import sales_service as service
from gradeorsell.modules.importing.limits import FILES_PER_USER
from gradeorsell.modules.importing.reading import MAX_BYTES
from gradeorsell.modules.importing.sales_reading import SaleIssue, SaleRow

router = APIRouter(prefix="/sales/imports", tags=["sales"])

MAX_PROBLEMS = 200
MAX_SAMPLES = 20

AllSales = Annotated[bool, Form()]
"""The user's word that rows without a sale type are completed sales."""


class SaleProblem(BaseModel):
    line: int
    issues: list[SaleIssue]
    description: str


class SaleSample(BaseModel):
    line: int
    name: str
    number: str
    set_name: str
    artwork: str
    detail: str
    is_sealed: bool
    sold_on: date
    amount: Amount
    currency: Currency
    grading_company: str | None
    grade: Amount | None


class SalesPreview(BaseModel):
    added: int
    present: int
    empty: int
    """Lines of the template that were not filled in."""
    problems: int
    unconfirmed: int
    """Rows that do not say how the card was sold."""
    problem_rows: list[SaleProblem]
    samples: list[SaleSample]


class SaleImportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    added: int
    created_at: datetime


class PastSaleImport(SaleImportOut):
    remaining: int


def _sample(row: SaleRow) -> SaleSample:
    assert row.printing and row.details  # noqa: S101, PT018
    return SaleSample.model_validate(
        {
            "line": row.line,
            "name": row.printing.name,
            "number": row.printing.number,
            "set_name": row.printing.set_name or row.printing.set_code,
            "artwork": row.printing.artwork,
            "detail": row.printing.detail,
            "is_sealed": row.printing.is_sealed,
            "sold_on": row.details.sold_on,
            "amount": row.details.amount,
            "currency": row.details.bucket.currency,
            "grading_company": row.details.bucket.grading_company,
            "grade": row.details.bucket.grade,
        }
    )


@router.get("")
def list_sale_imports(actor: CurrentActor, db: Db) -> list[PastSaleImport]:
    return [
        PastSaleImport(**SaleImportOut.model_validate(job).model_dump(), remaining=remaining)
        for job, remaining in service.list_all(db, actor)
    ]


@router.get("/template", response_class=Response)
def get_template(actor: CurrentActor, db: Db) -> Response:
    """A spreadsheet with every printing in the collection, to fill in sales."""
    return Response(
        service.write_template(service.owned_printings(db, actor)),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"content-disposition": 'attachment; filename="gradeorsell-sales.xlsx"'},
    )


@router.post("/preview")
def preview_sales(
    file: UploadFile,
    actor: CurrentActor,
    db: Db,
    redis: RedisClient,
    are_all_sales: AllSales = False,
) -> SalesPreview:
    """Read a file with completed sales and say what recording it would do. Saves nothing."""
    enforce(redis, FILES_PER_USER, str(actor.user.id))
    content = file.file.read(MAX_BYTES + 1)
    result = service.preview(db, actor, content, are_all_sales=are_all_sales)
    problems = [row for row in result.rows if row.issues]
    return SalesPreview(
        added=len(result.new),
        present=sum(row.is_present for row in result.rows),
        empty=sum(row.is_empty for row in result.rows),
        problems=len(problems),
        unconfirmed=sum("sale_not_confirmed" in row.issues for row in problems),
        problem_rows=[
            SaleProblem(line=row.line, issues=row.issues, description=_describe(row))
            for row in problems[:MAX_PROBLEMS]
        ],
        samples=[_sample(row) for row in result.new[:MAX_SAMPLES]],
    )


def _describe(row: SaleRow) -> str:
    return " · ".join(text for name, text in row.texts.items() if text and name != "card")


@router.post("", status_code=status.HTTP_201_CREATED)
def import_sales(
    file: UploadFile,
    expected: Annotated[int, Form(), Field(ge=0)],
    actor: CurrentActor,
    db: Db,
    redis: RedisClient,
    are_all_sales: AllSales = False,
) -> SaleImportOut:
    """Record the new sales. `expected` is the number that the preview showed."""
    enforce(redis, FILES_PER_USER, str(actor.user.id))
    job = service.commit(
        db,
        actor,
        filename=file.filename or "",
        content=file.file.read(MAX_BYTES + 1),
        are_all_sales=are_all_sales,
        expected=expected,
    )
    return SaleImportOut.model_validate(job)


@router.delete("/{import_id}", status_code=status.HTTP_204_NO_CONTENT)
def undo_sale_import(import_id: UUID, actor: CurrentActor, db: Db) -> None:
    """Remove the sales that this file added."""
    service.undo(db, actor, import_id)
