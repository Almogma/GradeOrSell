"""Record many grades from PSA from a file, as one submission of the past."""

import io
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePath
from uuid import UUID

from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from gradeorsell.core.errors import AppError
from gradeorsell.modules.grading.fees import PSA
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.importing.exporting import cell_of
from gradeorsell.modules.importing.printings import OwnedPrinting
from gradeorsell.modules.importing.reading import read_lines
from gradeorsell.modules.importing.results_reading import (
    HEADERS,
    RESULT_FIELDS,
    GradedCopy,
    ResultField,
    ResultRow,
    map_columns,
    read_rows,
)
from gradeorsell.modules.importing.sales_service import owned_printings
from gradeorsell.modules.importing.service import ImportChangedError
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard, ever_held_by
from gradeorsell.modules.submissions import service as submissions
from gradeorsell.modules.submissions.models import Submission
from gradeorsell.modules.submissions.service import PastResult


class NoGradeColumnError(AppError):
    status = 422
    code = "no_grade_column"
    message = "The file needs a column with the grade and one with the certification number."


@dataclass(frozen=True)
class ResultsPreview:
    rows: list[ResultRow]

    @property
    def new(self) -> list[ResultRow]:
        return [row for row in self.rows if row.is_new]


def write_template(printings: Sequence[OwnedPrinting]) -> bytes:
    """One line for each printing of a card. The id makes a match certain."""
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Results")
    sheet.freeze_panes = "A2"
    sheet.append([HEADERS[name][0].capitalize() for name in RESULT_FIELDS])
    for item in printings:
        if item.is_sealed:
            continue
        known: dict[ResultField, str] = {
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
        sheet.append([cell_of(sheet, known.get(name)) for name in RESULT_FIELDS])
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def preview(session: Session, actor: Actor, content: bytes) -> ResultsPreview:
    """What recording this file would do now. Saves nothing."""
    actor.require_editor()
    lines = read_lines(content)
    # A title can stand above the table.
    header = max(list(lines)[:10], key=lambda number: len(map_columns(lines[number])))
    columns = map_columns(lines[header])
    if not {"grade", "certification_number"} <= columns.keys():
        raise NoGradeColumnError
    recorded = submissions.recorded_results(session, actor, PSA.company)
    return ResultsPreview(
        read_rows(
            {number: cells for number, cells in lines.items() if number > header},
            columns,
            owned_printings(session, actor),
            _graded_copies(session, actor, recorded.card_ids),
            recorded.certification_numbers,
        )
    )


def commit(
    session: Session, actor: Actor, *, filename: str, content: bytes, expected: int
) -> Submission:
    """Record the new results, all or none. Refused if it would do something else than shown."""
    inventory.start_change(session, actor)
    new = preview(session, actor, content).new
    if len(new) != expected or not new:
        raise ImportChangedError
    return submissions.record_past(
        session,
        actor,
        PurePath(filename.replace("\\", "/")).stem[:120].strip() or "PSA",
        [
            PastResult(
                variant_id=row.printing.id,
                card_id=row.copy_id,
                grade=row.grade,
                grade_label=row.grade_label,
                certification_number=row.certification_number,
            )
            for row in new
            if row.printing
        ],
    )


def _graded_copies(
    session: Session, actor: Actor, recorded: frozenset[UUID]
) -> dict[str, GradedCopy]:
    rows = session.scalars(
        select(OwnedCard).where(
            ever_held_by(actor.workspace_id),
            OwnedCard.grading_company == PSA.company,
            OwnedCard.certification_number != "",
        )
    )
    return {
        copy.certification_number: GradedCopy(
            copy.id, copy.variant_id, copy.grade, copy.id in recorded
        )
        for copy in rows
    }
