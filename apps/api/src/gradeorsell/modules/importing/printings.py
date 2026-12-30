"""Find the printing that a row of a file is about, among those of the collection. No database."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from gradeorsell.modules.catalog.identity import normalize, same_name
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.importing.interpreting import LANGUAGES
from gradeorsell.modules.pricing.matching import details_of

CardField = Literal[
    "card", "game", "set_code", "set_name", "number", "name", "language", "artwork", "detail"
]
CardIssue = Literal["unknown_card", "unclear_card"]

# Header texts, normalized. The first is the one our own templates have. Each kind of file adds
# fields of its own to these, and a dictionary with exactly these keys could not be part of theirs.
CARD_HEADERS: dict[Any, tuple[str, ...]] = {
    "card": ("card id",),
    "game": ("game",),
    "set_code": ("set code", "קוד סט"),
    "set_name": ("set", "set name", "סט"),
    "number": ("number", "card number", "מספר", "מספר קלף"),
    "name": ("name", "card name", "שם", "שם הקלף"),
    "language": ("language", "שפה"),
    "artwork": ("artwork", "variant", "איור"),
    "detail": ("detail", "details", "פרטים"),
}


@dataclass(frozen=True)
class OwnedPrinting:
    """A printing in the user's collection, which a row can be about."""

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


def columns_of[Field: str](
    columns: Sequence[str], known: Mapping[Field, tuple[str, ...]]
) -> dict[Field, int]:
    """Where each field is, by the first of its header texts that is there."""
    headers = [normalize(column) for column in columns]
    return {
        name: headers.index(text)
        for name, texts in known.items()
        if (text := next((item for item in texts if item in headers), None)) is not None
    }


def _letters(text: str) -> str:
    return "".join(character for character in normalize(text) if character.isalnum())


class Printings:
    def __init__(self, owned: Iterable[OwnedPrinting]) -> None:
        self._by_id: dict[str, OwnedPrinting] = {}
        self._by_number: dict[str, list[OwnedPrinting]] = {}
        for item in owned:
            self._by_id[str(item.id)] = item
            self._by_number.setdefault(_letters(item.number or item.name), []).append(item)

    def find(self, texts: Mapping[Any, str]) -> OwnedPrinting | CardIssue:
        get = texts.get
        name = get("name", "")
        if card_id := get("card"):
            found = self._by_id.get(card_id.lower())
            # The name is checked, because a sorted column can leave the ids behind.
            return found if found and (not name or same_name(found.name, name)) else "unknown_card"
        number = get("number", "")
        parts = split_name(name, number)
        details = details_of(parts.artwork, parts.detail, get("artwork", ""), get("detail", ""))
        language = "ja" if parts.is_japanese else LANGUAGES.get(normalize(get("language", "")))
        sets = {_letters(get("set_code", "")), _letters(get("set_name", ""))} - {""}
        same_number = [
            item
            for item in self._by_number.get(_letters(number or parts.name), [])
            if same_name(item.name, parts.name)
            and (not sets or sets & {_letters(item.set_code), _letters(item.set_name)})
            and (language is None or language == item.language)
        ]
        exact = [item for item in same_number if details_of(item.artwork, item.detail) == details]
        # What the row leaves out must not matter, or it could be about another printing.
        if len(exact) == 1 and sets and (language or exact[0].language == "en"):
            return exact[0]
        return "unclear_card" if same_number else "unknown_card"
