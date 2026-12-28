"""What a row of our own export says about the copy it came from. No database.

The export names each copy. When the file comes back with a price filled in, that price
belongs to that copy. A value is only ever filled in, or replaced if the user asks for
it. An empty cell says nothing, so a file never clears a value.
"""

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from gradeorsell.core.money import Amount
from gradeorsell.modules.importing.interpreting import Item, Updates

COST = ("price", "expenses", "currency")
# An amount means nothing without its currency, so a cost changes and returns as one.
GROUPS = (("condition",), ("acquired_on",), COST, ("source",), ("notes",))


class CopyValues(BaseModel):
    """The values of a copy that a file can change."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    condition: str | None = None
    acquired_on: date | None = None
    price: Amount | None = None
    expenses: Amount | None = None
    currency: str | None = None
    source: str = ""
    notes: str = ""


class MixedCurrencyError(ValueError):
    """The row changes the currency and leaves out an amount in the old one."""


@dataclass(frozen=True)
class Comparison:
    after: CopyValues
    """The copy as it would become."""
    differs: bool
    """The file has another value for something that is known, and it is left as it is."""


def compare(now: CopyValues, item: Item, updates: Updates) -> Comparison:
    file = _values_of(now, item)
    filled: dict[str, Any] = {}
    replaced: dict[str, Any] = {}
    for name in ("condition", "acquired_on", "source", "notes"):
        before, after = getattr(now, name), getattr(file, name)
        if after and not _same(before, after):
            (replaced if before else filled)[name] = after

    amounts = {
        name: getattr(file, name)
        for name in ("price", "expenses")
        if getattr(file, name) is not None and getattr(file, name) != getattr(now, name)
    }
    known = [name for name in ("price", "expenses") if getattr(now, name) is not None]
    if known and file.currency not in (None, now.currency):
        if any(getattr(file, name) is None for name in known):
            raise MixedCurrencyError
        replaced |= amounts | {"currency": file.currency}
    else:
        for name, amount in amounts.items():
            (replaced if name in known else filled)[name] = amount
        if amounts:
            filled["currency"] = file.currency

    changes = {"none": {}, "fill": filled, "replace": filled | replaced}[updates]
    return Comparison(
        after=now.model_copy(update=changes),
        differs=bool(replaced) and updates != "replace",
    )


def _values_of(now: CopyValues, item: Item) -> CopyValues:
    has_amount = item.price is not None or item.expenses is not None
    currency = item.currency if has_amount else None
    if item.currency_is_assumed and now.currency:
        currency = now.currency
    return CopyValues(
        condition=item.condition,
        acquired_on=item.acquired_on,
        price=item.price,
        expenses=item.expenses,
        currency=currency if has_amount else None,
        source=item.source,
        notes=item.notes,
    )


def _same(before: object, after: object) -> bool:
    if isinstance(before, str) and isinstance(after, str):
        # Spreadsheets rewrite line breaks and drop spaces at the ends.
        return before.split() == after.split()
    return before == after


def changed_names(before: CopyValues, after: CopyValues) -> dict[str, Any]:
    """The new value of everything that changes."""
    return {
        name: getattr(after, name)
        for name in CopyValues.model_fields
        if getattr(before, name) != getattr(after, name)
    }


def replaces(before: CopyValues, after: CopyValues) -> bool:
    return any(getattr(before, name) not in (None, "") for name in changed_names(before, after))


def give_back(now: CopyValues, before: CopyValues, after: CopyValues) -> CopyValues:
    """Undo one row. What someone has changed since stays."""
    values: dict[str, Any] = {}
    for group in GROUPS:
        if all(getattr(now, name) == getattr(after, name) for name in group):
            values |= {name: getattr(before, name) for name in group}
    return now.model_copy(update=values)


def fingerprint(changes: Iterable[tuple[UUID, CopyValues, CopyValues]]) -> str:
    """Identifies exactly these changes. Empty when there are none."""
    texts = sorted(
        f"{copy_id}{before.model_dump_json()}{after.model_dump_json()}"
        for copy_id, before, after in changes
    )
    return hashlib.sha256("\n".join(texts).encode()).hexdigest() if texts else ""
