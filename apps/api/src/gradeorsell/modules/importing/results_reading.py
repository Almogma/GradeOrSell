"""Decide what each row of a file with grades from PSA means. Pure functions, no database.

A row counts only when it is certain which printing it is about and what PSA said.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal
from uuid import UUID

from gradeorsell.modules.catalog.identity import normalize
from gradeorsell.modules.importing.interpreting import PSA_LABELS, parse_grade
from gradeorsell.modules.importing.printings import (
    CARD_HEADERS,
    CardField,
    CardIssue,
    OwnedPrinting,
    Printings,
    columns_of,
)

ResultField = CardField | Literal["certification_number", "grading_company", "grade"]
HEADERS: dict[ResultField, tuple[str, ...]] = {
    **CARD_HEADERS,
    "certification_number": (
        "certification number",
        "certificate",
        "certificate number",
        "cert",
        "cert #",
        "cert no",
        "cert no.",
        "cert number",
        "psa cert",
        "תעודה",
        "מספר תעודה",
    ),
    "grading_company": ("grading company", "grader", "חברת דירוג"),
    "grade": ("grade", "psa grade", "דירוג", "ציון"),
}
RESULT_FIELDS: tuple[ResultField, ...] = tuple(HEADERS)
_FILLED_IN: tuple[ResultField, ...] = ("certification_number", "grade")

ResultIssue = (
    CardIssue
    | Literal[
        "no_certification",
        "bad_certification",
        "other_company",
        "no_grade",
        "unknown_grade",
        "other_grade",
        "sealed",
    ]
)

_WORDED = re.compile(r"([A-Za-z][A-Za-z \-+]*?)\s*(\d{1,2}(?:\.\d)?)")
"""Such as "GEM MT 10"."""


@dataclass(frozen=True)
class GradedCopy:
    """A copy in the collection that PSA graded."""

    id: UUID
    printing: UUID
    grade: Decimal | None
    is_recorded: bool
    """Its result is in a submission already."""


@dataclass
class ResultRow:
    line: int
    texts: dict[ResultField, str]
    printing: OwnedPrinting | None = None
    copy_id: UUID | None = None
    grade: Decimal | None = None
    grade_label: str = ""
    issues: list[ResultIssue] = field(default_factory=list)
    is_present: bool = False
    """Recorded already, or earlier in the same file."""

    @property
    def certification_number(self) -> str:
        return self.texts.get("certification_number", "")

    @property
    def is_empty(self) -> bool:
        """A row of the template that nobody filled in."""
        return not any(self.texts.get(name) for name in _FILLED_IN)

    @property
    def is_new(self) -> bool:
        return not self.is_empty and not self.issues and not self.is_present


def map_columns(columns: Sequence[str]) -> dict[ResultField, int]:
    return columns_of(columns, HEADERS)


def read_rows(
    lines: Mapping[int, Sequence[str]],
    columns: Mapping[ResultField, int],
    printings: Iterable[OwnedPrinting],
    copies: Mapping[str, GradedCopy],
    recorded: Iterable[str],
) -> list[ResultRow]:
    """`copies` are by certification number, and `recorded` are the numbers of past results."""
    known = {item.id: item for item in printings}
    owned = Printings(known.values())
    seen = set(recorded)
    rows = []
    for line, cells in lines.items():
        texts = {
            name: cells[index].strip() if index < len(cells) else ""
            for name, index in columns.items()
        }
        row = ResultRow(line, texts)
        rows.append(row)
        if row.is_empty:
            continue
        number = row.certification_number
        if number in seen:
            row.is_present = True
            continue
        _read_grade(row)
        if not number:
            # Without it, the same file read twice would count each card twice.
            row.issues.append("no_certification")
        elif not number.isascii() or not number.isdigit() or len(number) > 20:
            row.issues.append("bad_certification")
        _find_card(row, owned, known, copies.get(number))
        if row.is_new:
            seen.add(number)
    return rows


def _find_card(
    row: ResultRow,
    owned: Printings,
    known: Mapping[UUID, OwnedPrinting],
    copy: GradedCopy | None,
) -> None:
    if copy:
        row.printing = known[copy.printing]
        row.copy_id = copy.id
        row.is_present = copy.is_recorded
        if not row.is_present and row.grade != copy.grade:
            row.issues.append("other_grade")
        return
    found = owned.find(row.texts)
    if not isinstance(found, OwnedPrinting):
        row.issues.append(found)
    elif found.is_sealed:
        row.issues.append("sealed")
    else:
        row.printing = found


def _read_grade(row: ResultRow) -> None:
    text = row.texts.get("grade", "")
    company = row.texts.get("grading_company", "") or "PSA"
    if not text:
        row.issues.append("no_grade")
        return
    worded = _WORDED.fullmatch(text)
    if worded and re.sub(r"[^a-z]", "", worded[1].casefold()) in PSA_LABELS:
        text = worded[2]
    parsed = parse_grade(company, text)
    if parsed is None:
        row.issues.append("unknown_grade")
    elif parsed[0] != "PSA":
        row.issues.append("other_company")
    # Without a number only "Authentic" is a grade. "Pending" and "N/A" are none.
    elif len(parsed[2]) > 40 or (
        parsed[1] is None and not normalize(parsed[2]).startswith("authentic")
    ):
        row.issues.append("unknown_grade")
    else:
        _, row.grade, row.grade_label = parsed
