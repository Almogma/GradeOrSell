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
from gradeorsell.modules.catalog.identity import normalize
from gradeorsell.modules.importing.interpreting import (
    CONDITIONS,
    UNGRADED,
    parse_amount,
    parse_date,
    parse_grade,
)
from gradeorsell.modules.importing.printings import (
    CARD_HEADERS,
    CardField,
    OwnedPrinting,
    Printings,
    columns_of,
)
from gradeorsell.modules.pricing.sale_values import Bucket, SaleDetails

SaleField = (
    CardField
    | Literal[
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
)

# Header texts, normalized. The first is the one our own template has. "Price" alone is
# missing on purpose, because in most files that is an asking price or an estimate.
HEADERS: dict[SaleField, tuple[str, ...]] = {
    **CARD_HEADERS,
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
    return columns_of(columns, HEADERS)


def read_rows(
    lines: Mapping[int, Sequence[str]],
    columns: Mapping[SaleField, int],
    printings: Iterable[OwnedPrinting],
    *,
    are_all_sales: bool,
    today: date,
) -> list[SaleRow]:
    owned = Printings(printings)
    rows = []
    for line, cells in lines.items():
        texts = {
            name: cells[index].strip() if index < len(cells) else ""
            for name, index in columns.items()
        }
        row = SaleRow(line, texts)
        if not row.is_empty:
            found = owned.find(row.texts)
            if isinstance(found, OwnedPrinting):
                row.printing = found
            else:
                row.issues.append(found)
            _read_sale(row, are_all_sales=are_all_sales, today=today)
        rows.append(row)
    return rows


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
