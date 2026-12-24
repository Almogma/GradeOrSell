"""Write the collection as a spreadsheet that the importer reads back without loss."""

import io
from collections.abc import Iterable
from datetime import date
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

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
    }


def write_xlsx(cards: Iterable[OwnedCard]) -> bytes:
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Cards")
    sheet.freeze_panes = "A2"
    sheet.append([HEADERS[name][0].capitalize() for name in _COLUMNS])
    for card in cards:
        values = _values(card)
        line = []
        for name in _COLUMNS:
            # The type stubs leave out dates and Decimal, which openpyxl accepts.
            cell = WriteOnlyCell(sheet, value=values[name])  # type: ignore[arg-type]
            if isinstance(values[name], str):
                # A name that starts with "=" is text, never a formula to run.
                cell.data_type = "s"
            line.append(cell)
        sheet.append(line)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()
