"""Record many completed sales from a file, and take them back."""

import hashlib
import io
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePath
from uuid import UUID

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.importing.models import SaleImport
from gradeorsell.modules.importing.reading import read_lines
from gradeorsell.modules.importing.sales_reading import (
    HEADERS,
    SALE_FIELDS,
    OwnedPrinting,
    RecordedSale,
    SaleField,
    SaleRow,
    map_columns,
    mark_present,
    read_rows,
)
from gradeorsell.modules.importing.service import ImportChangedError
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.pricing.models import Sale
from gradeorsell.modules.pricing.sales import bucket_of


class NoSoldPriceError(AppError):
    status = 422
    code = "no_sold_price"
    message = "The file has no column for the price that a card was sold for."


def owned_printings(session: Session, actor: Actor) -> list[OwnedPrinting]:
    owned = select(OwnedCard.variant_id).where(OwnedCard.workspace_id == actor.workspace_id)
    rows = session.execute(
        select(CardVariant, CardDefinition, CardSet)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .where(CardVariant.id.in_(owned))
        .order_by(CardSet.game_slug, CardSet.name, CardDefinition.number, CardDefinition.name)
        .order_by(CardVariant.language, CardVariant.artwork, CardVariant.id)
    )
    return [
        OwnedPrinting(
            id=variant.id,
            game=card_set.game_slug,
            is_sealed=definition.kind == "sealed",
            set_code=card_set.code,
            set_name=card_set.name,
            number=definition.number,
            name=definition.name,
            language=variant.language,
            artwork=variant.artwork,
            detail=variant.detail,
        )
        for variant, definition, card_set in rows
    ]


def write_template(printings: Sequence[OwnedPrinting]) -> bytes:
    """One line for each printing, to fill in and copy. The id makes a match certain."""
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Sales")
    sheet.freeze_panes = "A2"
    sheet.append([HEADERS[name][0].capitalize() for name in SALE_FIELDS])
    for item in printings:
        known: dict[SaleField, str] = {
            "card": str(item.id),
            "game": item.game,
            "set_code": item.set_code,
            "set_name": item.set_name,
            "number": item.number,
            "name": item.name,
            "language": item.language,
            "artwork": item.artwork,
            "detail": item.detail,
        }
        line = []
        for name in SALE_FIELDS:
            cell = WriteOnlyCell(sheet, value=known.get(name))
            if known.get(name):
                # A name that starts with "=" is text, never a formula to run.
                cell.data_type = "s"
            line.append(cell)
        sheet.append(line)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


@dataclass(frozen=True)
class SalesPreview:
    rows: list[SaleRow]

    @property
    def new(self) -> list[SaleRow]:
        return [row for row in self.rows if row.is_new]


def preview(session: Session, actor: Actor, content: bytes, *, are_all_sales: bool) -> SalesPreview:
    """What recording this file would do now. Saves nothing."""
    actor.require_editor()
    lines = read_lines(content)
    # A title can stand above the table.
    header = max(list(lines)[:10], key=lambda number: len(map_columns(lines[number])))
    columns = map_columns(lines[header])
    if "amount" not in columns:
        raise NoSoldPriceError
    rows = read_rows(
        {number: cells for number, cells in lines.items() if number > header},
        columns,
        owned_printings(session, actor),
        are_all_sales=are_all_sales,
        today=utcnow().date(),
    )
    recorded = session.scalars(select(Sale).where(Sale.workspace_id == actor.workspace_id))
    mark_present(
        rows,
        [
            RecordedSale(sale.variant_id, sale.sold_on, sale.amount, bucket_of(sale), sale.url)
            for sale in recorded
        ],
    )
    return SalesPreview(rows)


def commit(
    session: Session,
    actor: Actor,
    *,
    filename: str,
    content: bytes,
    are_all_sales: bool,
    expected: int,
) -> SaleImport:
    """Record the new sales, all or none. Refused if it would do something else than shown."""
    inventory.start_change(session, actor)
    new = preview(session, actor, content, are_all_sales=are_all_sales).new
    if len(new) != expected or not new:
        raise ImportChangedError
    job = SaleImport(
        id=uuid7(),
        workspace_id=actor.workspace_id,
        filename=PurePath(filename.replace("\\", "/")).name[-255:] or "sales",
        checksum=hashlib.sha256(content).hexdigest(),
        added=len(new),
    )
    session.add(job)
    session.flush()
    session.execute(
        insert(Sale),
        [
            {
                "id": uuid7(),
                "workspace_id": actor.workspace_id,
                "variant_id": row.printing.id,
                "kind": row.details.kind,
                "sold_on": row.details.sold_on,
                "amount": row.details.amount,
                "currency": row.details.bucket.currency,
                "condition": row.details.bucket.condition,
                "grading_company": row.details.bucket.grading_company,
                "grade": row.details.bucket.grade,
                "marketplace": row.details.marketplace,
                "url": row.details.url,
                "import_id": job.id,
            }
            for row in new
            if row.printing and row.details
        ],
    )
    _audit(session, actor, "sales.imported", job, len(new))
    return job


def list_all(session: Session, actor: Actor) -> list[tuple[SaleImport, int]]:
    """Each import with the number of its sales that are still there."""
    remaining = (
        select(func.count()).where(Sale.import_id == SaleImport.id).correlate(SaleImport)
    ).scalar_subquery()
    rows = session.execute(
        select(SaleImport, remaining)
        .where(SaleImport.workspace_id == actor.workspace_id)
        .order_by(SaleImport.created_at.desc())
        .limit(50)
    )
    return [(row[0], row[1]) for row in rows]


def undo(session: Session, actor: Actor, import_id: UUID) -> None:
    """Remove the sales that this file added. Sales that were there before stay."""
    inventory.start_change(session, actor)
    job = session.scalar(
        select(SaleImport).where(
            SaleImport.id == import_id, SaleImport.workspace_id == actor.workspace_id
        )
    )
    if job is None:
        raise NotFoundError
    removed = session.execute(delete(Sale).where(Sale.import_id == job.id).returning(Sale.id)).all()
    _audit(session, actor, "sales.import_undone", job, len(removed))
    session.delete(job)


def _audit(session: Session, actor: Actor, action: str, job: SaleImport, count: int) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="sale_import",
        subject_id=job.id,
        details={"filename": job.filename, "checksum": job.checksum, "sales": count},
    )
