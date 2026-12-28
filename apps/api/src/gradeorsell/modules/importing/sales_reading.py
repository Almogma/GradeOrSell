"""Decide what each row of a file with completed sales means. Pure functions, no database.

Only sales that went through count. An asking price or an estimate is refused by name, and a
row that does not say how the card was sold needs the user's word for it.
"""

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal, get_args
from uuid import UUID

from gradeorsell.core.money import Currency
from gradeorsell.modules.catalog.identity import normalize, same_name
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.importing.interpreting import (
    CONDITIONS,
    LANGUAGES,
    UNGRADED,
    parse_amount,
    parse_date,
    parse_grade,
)
from gradeorsell.modules.pricing.matching import details_of
from gradeorsell.modules.pricing.sale_values import Bucket, SaleDetails

SaleField = Literal[
    "card",
    "game",
    "set_code",
    "set_name",
    "number",
    "name",
    "language",
    "artwork",
    "detail",
    "sold_on",
    "amount",
    "currency",
    "kind",
    "condition",
    "grading_company",
    "grade",
    "marketplace",
    "url",
]

# Header texts, normalized. The first is the one our own template has. "Price" alone is
# missing on purpose, because in most files that is an asking price or an estimate.
HEADERS: dict[SaleField, tuple[str, ...]] = {
    "card": ("card id",),
    "game": ("game",),
    "set_code": ("set code", "קוד סט"),
    "set_name": ("set", "set name", "סט"),
    "number": ("number", "card number", "מספר", "מספר קלף"),
    "name": ("name", "card name", "שם", "שם הקלף"),
    "language": ("language", "שפה"),
    "artwork": ("artwork", "variant", "איור"),
    "detail": ("detail", "details", "פרטים"),
    "sold_on": ("date sold", "sold on", "sale date", "sold date", "תאריך מכירה"),
    "amount": ("sold price", "sale price", "sold for", "hammer price", "מחיר מכירה"),
    "currency": ("currency", "מטבע"),
    "kind": ("sale type", "how it was sold", "סוג מכירה"),
    "condition": ("condition", "מצב"),
    "grading_company": ("grading company", "grader", "חברת דירוג"),
    "grade": ("grade", "דירוג", "ציון"),
    "marketplace": ("marketplace", "where", "site", "אתר"),
    "url": ("link", "url", "קישור"),
}
SALE_FIELDS: tuple[SaleField, ...] = tuple(HEADERS)
_FILLED_IN: tuple[SaleField, ...] = ("sold_on", "amount", "url")

_KINDS = {
    "completed sale": "completed_sale",
    "completed": "completed_sale",
    "sold": "completed_sale",
    "sale": "completed_sale",
    "מכירה": "completed_sale",
    "auction": "auction_result",
    "auction result": "auction_result",
    "מכירה פומבית": "auction_result",
    "accepted offer": "best_offer_confirmed",
    "best offer confirmed": "best_offer_confirmed",
}
_NOT_SALES = {
    "active",
    "asking",
    "asking price",
    "best offer",  # accepted at a price that the marketplace hides
    "buy it now",
    "estimate",
    "for sale",
    "listed",
    "listing",
    "market price",
    "offer",
    "unsold",
    "מחיר מבוקש",
}

_SIGNS: dict[str, set[str]] = {
    "$": {"USD", "CAD", "AUD"},
    "€": {"EUR"},
    "£": {"GBP"},
    "₪": {"ILS"},
    "¥": {"JPY"},
}

SaleIssue = Literal[
    "unknown_card",
    "unclear_card",
    "not_a_sale",
    "unknown_kind",
    "sale_not_confirmed",
    "no_date",
    "bad_date",
    "future_date",
    "no_amount",
    "bad_amount",
    "unknown_currency",
    "unknown_condition",
    "unknown_grade",
    "bad_link",
    "too_long",
    "link_conflict",
]


@dataclass(frozen=True)
class OwnedPrinting:
    """A printing in the user's collection, which a sale can be of."""

    id: UUID
    game: str
    is_sealed: bool
    set_code: str
    set_name: str
    number: str
    name: str
    language: str
    artwork: str
    detail: str


@dataclass
class SaleRow:
    line: int
    texts: dict[SaleField, str]
    printing: OwnedPrinting | None = None
    details: SaleDetails | None = None
    issues: list[SaleIssue] = field(default_factory=list)
    is_present: bool = False
    """Recorded already, by hand or from an earlier file."""

    @property
    def is_empty(self) -> bool:
        """A row of the template that nobody filled in."""
        return not any(self.texts.get(name) for name in _FILLED_IN)

    @property
    def is_new(self) -> bool:
        return self.details is not None and not self.issues and not self.is_present


def map_columns(columns: Sequence[str]) -> dict[SaleField, int]:
    headers = [normalize(column) for column in columns]
    return {
        name: headers.index(text)
        for name, known in HEADERS.items()
        if (text := next((item for item in known if item in headers), None)) is not None
    }


def read_rows(
    lines: Mapping[int, Sequence[str]],
    columns: Mapping[SaleField, int],
    printings: Iterable[OwnedPrinting],
    *,
    are_all_sales: bool,
    today: date,
) -> list[SaleRow]:
    owned = list(printings)
    by_id = {str(item.id): item for item in owned}
    by_number: dict[str, list[OwnedPrinting]] = {}
    for item in owned:
        by_number.setdefault(_letters(item.number or item.name), []).append(item)
    rows = []
    for line, cells in lines.items():
        texts = {
            name: cells[index].strip() if index < len(cells) else ""
            for name, index in columns.items()
        }
        row = SaleRow(line, texts)
        if not row.is_empty:
            _find_card(row, by_id, by_number)
            _read_sale(row, are_all_sales=are_all_sales, today=today)
        rows.append(row)
    return rows


def _letters(text: str) -> str:
    return "".join(character for character in normalize(text) if character.isalnum())


def _find_card(
    row: SaleRow, by_id: Mapping[str, OwnedPrinting], by_number: Mapping[str, list[OwnedPrinting]]
) -> None:
    get = row.texts.get
    name = get("name", "")
    if card_id := get("card"):
        found = by_id.get(card_id.lower())
        # The name is checked, because a sorted column can leave the ids behind.
        if found is None or (name and not same_name(found.name, name)):
            row.issues.append("unknown_card")
        else:
            row.printing = found
        return
    number = get("number", "")
    parts = split_name(name, number)
    details = details_of(parts.artwork, parts.detail, get("artwork", ""), get("detail", ""))
    language = "ja" if parts.is_japanese else LANGUAGES.get(normalize(get("language", "")))
    sets = {_letters(get("set_code", "")), _letters(get("set_name", ""))} - {""}
    same_number = [
        item
        for item in by_number.get(_letters(number or parts.name), [])
        if same_name(item.name, parts.name)
        and (not sets or sets & {_letters(item.set_code), _letters(item.set_name)})
        and (language is None or language == item.language)
    ]
    exact = [item for item in same_number if details_of(item.artwork, item.detail) == details]
    # What the row leaves out must not matter, or the sale could be of another printing.
    if len(exact) == 1 and sets and (language or exact[0].language == "en"):
        row.printing = exact[0]
    else:
        row.issues.append("unclear_card" if same_number else "unknown_card")


def _read_sale(row: SaleRow, *, are_all_sales: bool, today: date) -> None:
    get = row.texts.get
    kind = _read_kind(row, are_all_sales=are_all_sales)
    sold_on = _read_date(row, today)
    amount, currency = _read_amount(row)
    company, grade, condition = _read_grade(row)
    url, marketplace = get("url", ""), get("marketplace", "")
    if url and not re.fullmatch(r"https?://\S+", url):
        row.issues.append("bad_link")
    if len(url) > 1000 or len(marketplace) > 80:
        row.issues.append("too_long")
    if row.issues or sold_on is None or amount is None:
        return
    bucket = Bucket(company, grade, condition, currency)
    row.details = SaleDetails(kind, sold_on, amount, bucket, marketplace, url)


def _read_kind(row: SaleRow, *, are_all_sales: bool) -> str:
    text = normalize(row.texts.get("kind", "")).replace("_", " ")
    if text in _NOT_SALES:
        row.issues.append("not_a_sale")
    elif text and text not in _KINDS:
        row.issues.append("unknown_kind")
    elif not text and not are_all_sales:
        row.issues.append("sale_not_confirmed")
    return _KINDS.get(text, "completed_sale")


def _read_date(row: SaleRow, today: date) -> date | None:
    text = row.texts.get("sold_on", "")
    sold_on = parse_date(text) if text else None
    if not text:
        row.issues.append("no_date")
    elif sold_on is None:
        row.issues.append("bad_date")
    # One day of slack, because the user can be ahead of UTC.
    elif sold_on > today + timedelta(days=1):
        row.issues.append("future_date")
    return sold_on


def _read_amount(row: SaleRow) -> tuple[Decimal | None, str]:
    text, currency = row.texts.get("amount", ""), row.texts.get("currency", "").upper()
    amount = parse_amount(text) if text else None
    if not text:
        row.issues.append("no_amount")
    elif not amount:
        row.issues.append("bad_amount")
    possible = set.intersection(
        set(get_args(Currency)), *(names for sign, names in _SIGNS.items() if sign in text)
    )
    if not currency and len(possible) == 1:
        [currency] = possible
    if currency not in possible:
        # Not guessed: "$" can be three currencies, and no sign any of them.
        row.issues.append("unknown_currency")
    return amount, currency


def _read_grade(row: SaleRow) -> tuple[str | None, Decimal | None, str | None]:
    get = row.texts.get
    company, grade = get("grading_company", ""), get("grade", "")
    if row.printing and row.printing.is_sealed:
        return None, None, "near_mint"
    if company or normalize(grade) not in UNGRADED:
        parsed = parse_grade(company, grade)
        # A qualifier such as "OC" is another price, and we have no place for it.
        if parsed is None or parsed[1] is None or parsed[2]:
            row.issues.append("unknown_grade")
            return None, None, None
        return parsed[0], parsed[1], None
    condition = CONDITIONS.get(normalize(get("condition", "")).replace("_", " "))
    if condition is None:
        row.issues.append("unknown_condition")
    return None, None, condition


SaleKey = tuple[UUID, date, Decimal, Bucket]


@dataclass(frozen=True)
class RecordedSale:
    printing: UUID
    sold_on: date
    amount: Decimal
    bucket: Bucket
    url: str

    @property
    def key(self) -> SaleKey:
        return self.printing, self.sold_on, self.amount, self.bucket


def mark_present(rows: Iterable[SaleRow], recorded: Iterable[RecordedSale]) -> None:
    """Find the rows that are recorded already. Two equal rows in a file are two sales.

    A link stands for one sale. If a file says something else about it, neither wins.
    """
    by_link = {}
    linked: Counter[SaleKey] = Counter()
    unlinked: Counter[SaleKey] = Counter()
    for sale in recorded:
        if sale.url:
            by_link[sale.printing, sale.url] = sale.key
            linked[sale.key] += 1
        else:
            unlinked[sale.key] += 1
    for row in rows:
        if row.details is None or row.printing is None:
            continue
        details = row.details
        key = (row.printing.id, details.sold_on, details.amount, details.bucket)
        link = (row.printing.id, details.url)
        if link in by_link:
            row.is_present = by_link[link] == key
            if not row.is_present:
                row.issues.append("link_conflict")
        elif unlinked[key] > 0:
            unlinked[key] -= 1
            row.is_present = True
        elif not details.url and linked[key] > 0:
            linked[key] -= 1
            row.is_present = True
        elif details.url:
            by_link[link] = key
