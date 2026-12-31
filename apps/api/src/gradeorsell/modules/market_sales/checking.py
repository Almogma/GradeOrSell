"""Which of the reported sales count. Pure functions.

A sale that is not surely one ordinary copy of the card is kept and held back, with the reason. It
is never deleted, so that a rule that turns out wrong can be corrected and read again.
"""

import re
from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Literal

from gradeorsell.modules.buying.titles import Doubt, Printing, doubts_of
from gradeorsell.modules.market_sales.source import Transaction

Reason = Literal[
    "no_price",
    "future",
    "currency",
    "graded",
    "odd_at_source",
    "other_card",
    "unclear",
    "worn",
    "repeated",
]
"""Why a sale is held back. The first one that fits.

`unclear`: the title leaves open which printing it is. `repeated`: another one is the same sale.
"""
CURRENCY = "USD"
_OF_THE_PRINTING: frozenset[Doubt] = frozenset({"version", "set", "number", "name"})
_ENGLISH = "English"
_EDITIONS = {
    "first": re.compile(r"\b(?:1st|first|1\.) ?-?ed(?:ition|\b)|\b1st\b", re.IGNORECASE),
    "shadowless": re.compile(r"\bshadow ?less\b|\bno shadow\b", re.IGNORECASE),
    "unlimited": re.compile(r"\bunlimited\b", re.IGNORECASE),
}
"""Printings of one number that cost many times one another."""
_ANOTHER = re.compile(
    r"\b(?:signed|signature|auto(?:graph(?:ed)?)?|altered|alteration|stamped|staff|pre-?release|"
    r"celebrations?|classic collection|25th|30th|anniversary|misprint(?:ed)?|error|miscut|"
    r"no rarity|test print|4th print|world championships?|trophy)\b",
    re.IGNORECASE,
)
"""Copies and reprints that are not the ordinary card."""
_USED = re.compile(r"\b(?:ex|good|inked|used|marked)\b(?!-?\d)", re.IGNORECASE)
"""Words for a played copy that can also be of the name: "Charizard ex", "Good Rod"."""


@dataclass(frozen=True)
class Checked[Key: Hashable]:
    sale: Transaction
    product: Key
    """The printing that it is of, or the first one when it is held back."""
    reason: Reason | None


def fault_of(sale: Transaction, today: date) -> Reason | None:
    """What is wrong whatever card it is."""
    if sale.price <= 0:
        return "no_price"
    if sale.sold_on > today:
        return "future"
    if sale.currency != CURRENCY:
        return "currency"
    if sale.grading_company or sale.grade is not None:
        return "graded"
    return "odd_at_source" if sale.is_odd else None


def mismatch(sale: Transaction, printing: Printing) -> Reason | None:
    """What speaks against its being this very printing in ordinary condition."""
    if sale.finish:
        # From a catalog, and not from a seller.
        is_same = sale.finish.casefold() == printing.finish.casefold()
        speaks = sale.language in ("", _ENGLISH) and printing.language == "en"
        if not (is_same and speaks):
            return "other_card"
        if sale.condition == "not_understood":
            return "unclear"
        return None if sale.condition in (None, "near_mint") else "worn"
    doubts = doubts_of(sale.title, printing)
    if doubts is None:
        return "other_card"
    if other := _edition(sale.title, printing):
        return other
    if _OF_THE_PRINTING & set(doubts):
        return "unclear"
    named = {word.casefold() for word in _USED.findall(printing.name)}
    is_used = {word.casefold() for word in _USED.findall(sale.title)} - named
    return "worn" if is_used or "condition" in doubts else None


def _edition(title: str, printing: Printing) -> Reason | None:
    """These titles are read by nobody before their price counts, unlike those of offers."""
    ours = f"{printing.name} {printing.set_name} {printing.detail} {printing.finish}"
    if {word.casefold() for word in _ANOTHER.findall(title)} - {
        word.casefold() for word in _ANOTHER.findall(ours)
    }:
        return "other_card"
    said, wanted = (
        {name for name, words in _EDITIONS.items() if words.search(text)} for text in (title, ours)
    )
    # The ordinary one is unlimited.
    if said - wanted - {"unlimited"}:
        return "other_card"
    return "unclear" if wanted - said else None


def check[Key: Hashable](
    sales: Iterable[Transaction], printings: Mapping[Key, Printing], today: date
) -> list[Checked[Key]]:
    """Each sale once. `printings` are those that the source does not tell apart, at least one."""
    first = next(iter(printings))
    seen: set[tuple[object, ...]] = set()
    checked: list[Checked[Key]] = []
    for sale in sorted(sales, key=lambda one: (one.sold_on, one.external_id)):
        reason = fault_of(sale, today)
        product = first
        if reason is None:
            found = {key: mismatch(sale, printing) for key, printing in printings.items()}
            fitting = [key for key, against in found.items() if against is None]
            worn = [key for key, against in found.items() if against == "worn"]
            if len(fitting) == 1:
                product = fitting[0]
            elif fitting:
                reason = "unclear"
            elif worn:
                product, reason = worn[0], "worn"
            else:
                reason = "unclear" if "unclear" in found.values() else "other_card"
        if reason is None and sale.listing_id:
            # The same listing on the same day for the same amount, under two numbers.
            same = sale.marketplace.casefold(), sale.listing_id, sale.sold_on, sale.price
            reason = "repeated" if same in seen else None
            seen.add(same)
        checked.append(Checked(sale, product, reason))
    return checked
