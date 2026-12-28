"""Write the collection as a spreadsheet that the importer reads back without loss."""

import io
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Any

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.worksheet._write_only import WriteOnlyWorksheet

from gradeorsell.modules.importing.interpreting import HEADERS, FieldName
from gradeorsell.modules.inventory.models import OwnedCard

_COLUMNS: tuple[FieldName, ...] = tuple(
    name for name in HEADERS if name not in ("quantity", "watchlist")
)


def _values(copy: OwnedCard) -> dict[FieldName, str | Decimal | date | None]:
    variant, paid = copy.variant, copy.acquisition
    definition = variant.definition
    card_set = definition.card_set
    return {
        "collection": copy.collection.name,
        "kind": definition.kind,
        "game": card_set.game.name,
        "set_code": card_set.code,
        "set_name": card_set.name,
        "name": definition.name,
        "number": definition.number,
        "language": variant.language,
        "rarity": variant.rarity,
        "edition": variant.edition,
        "finish": variant.finish,
        "artwork": variant.artwork,
        "detail": variant.detail,
        "is_promo": "yes" if variant.is_promo else "",
        "is_reprint": "yes" if variant.is_reprint else "",
        "condition": (copy.condition or "").replace("_", " "),
        "grading_company": copy.grading_company,
        "grade": f"{copy.grade or ''} {copy.grade_label}".strip(),
        "certification_number": copy.certification_number,
        "acquired_on": paid.acquired_on,
        "price": paid.price,
        "expenses": paid.expenses,
        "currency": paid.currency,
        "source": paid.source,
        "notes": copy.notes,
        "copy_id": str(copy.id),
    }


def cell_of(sheet: WriteOnlyWorksheet, value: object) -> Any:
    """What to append for a value. Cells of their own are slow, so only for special texts."""
    if isinstance(value, str) and value.startswith(("=", "#")):
        # Text, never a formula to run or an error.
        cell = WriteOnlyCell(sheet, value=value)
        cell.data_type = "s"
        return cell
    return None if value == "" else value


def write_xlsx(cards: Iterable[OwnedCard]) -> bytes:
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Cards")
    sheet.freeze_panes = "A2"
    sheet.append([HEADERS[name][0].capitalize() for name in _COLUMNS])
    for card in cards:
        values = _values(card)
        sheet.append([cell_of(sheet, values[name]) for name in _COLUMNS])
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()
