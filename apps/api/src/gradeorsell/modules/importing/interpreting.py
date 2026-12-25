"""Decide what each row of a collection file means. Pure functions, no database.

Files differ in columns and habits, so everything uncertain is a setting the user
sees and can change before anything is saved.
"""

import hashlib
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import cached_property
from typing import Annotated, Literal, get_args

from pydantic import BaseModel, Field

from gradeorsell.core.money import Currency
from gradeorsell.modules.catalog.identity import STANDARD_ARTWORK, CardIdentity, Kind, normalize

FieldName = Literal[
    "collection",
    "kind",
    "game",
    "set_code",
    "set_name",
    "name",
    "number",
    "language",
    "rarity",
    "edition",
    "finish",
    "artwork",
    "detail",
    "is_promo",
    "is_reprint",
    "quantity",
    "condition",
    "grading_company",
    "grade",
    "certification_number",
    "acquired_on",
    "price",
    "expenses",
    "currency",
    "source",
    "notes",
    "watchlist",
]

# Header texts, normalized. The first is the one our own export writes.
HEADERS: dict[FieldName, tuple[str, ...]] = {
    "collection": ("collection", "portfolio name", "portfolio", "binder", "folder", "אוסף"),
    "kind": ("item type", "סוג פריט"),
    "game": ("game", "category", "tcg", "משחק"),
    "set_code": ("set code", "קוד סט"),
    "set_name": ("set", "set name", "expansion", "series", "סט", "סדרה"),
    "name": ("name", "card name", "product name", "card", "product", "title", "שם", "שם הקלף"),
    "number": ("number", "card number", "card no", "card #", "no.", "#", "מספר", "מספר קלף"),
    "language": ("language", "lang", "שפה"),
    "rarity": ("rarity", "נדירות"),
    "edition": ("edition", "printing", "מהדורה"),
    "finish": ("finish", "variance", "foil", "גימור"),
    "artwork": ("artwork", "art", "variant", "איור", "וריאנט"),
    "detail": ("detail", "details", "פרטים"),
    "is_promo": ("promo", "פרומו"),
    "is_reprint": ("reprint", "הדפסה חוזרת"),
    "quantity": ("quantity", "qty", "count", "copies", "כמות"),
    "condition": ("condition", "card condition", "מצב"),
    "grading_company": ("grading company", "grader", "חברת דירוג"),
    "grade": ("grade", "דירוג", "ציון"),
    "certification_number": (
        "certification number",
        "cert number",
        "cert",
        "cert #",
        "serial number",
        "מספר תעודה",
    ),
    "acquired_on": ("purchase date", "date purchased", "acquired", "תאריך רכישה"),
    "price": (
        "purchase price",
        "average cost paid",
        "cost",
        "price paid",
        "cost basis",
        "מחיר רכישה",
        "מחיר קנייה",
    ),
    "expenses": ("expenses", "shipping", "fees", "הוצאות", "משלוח"),
    "currency": ("currency", "מטבע"),
    "source": ("source", "purchase source", "seller", "bought from", "מקור"),
    "notes": ("notes", "note", "comments", "הערות"),
    "watchlist": ("watchlist",),
}

Language = Literal["en", "ja", "zh-Hans", "zh-Hant", "ko", "fr", "de", "it", "es", "pt", "th", "id"]

_LANGUAGES: dict[str, Language] = {
    "en": "en",
    "eng": "en",
    "english": "en",
    "ja": "ja",
    "jp": "ja",
    "jpn": "ja",
    "japanese": "ja",
    "zh-hans": "zh-Hans",
    "chinese": "zh-Hans",
    "simplified chinese": "zh-Hans",
    "cn": "zh-Hans",
    "zh-hant": "zh-Hant",
    "traditional chinese": "zh-Hant",
    "ko": "ko",
    "kr": "ko",
    "korean": "ko",
    "fr": "fr",
    "french": "fr",
    "de": "de",
    "german": "de",
    "it": "it",
    "italian": "it",
    "es": "es",
    "spanish": "es",
    "pt": "pt",
    "portuguese": "pt",
    "th": "th",
    "thai": "th",
    "id": "id",
    "indonesian": "id",
}

# Names in files, normalized. Plain "Naruto" is missing on purpose: it could be any of four.
GAMES = {
    "one piece": "one-piece",
    "one piece card game": "one-piece",
    "pokemon": "pokemon",
    "pokémon": "pokemon",
    "dragon ball super": "dragon-ball-super",
    "dragon ball super card game": "dragon-ball-super",
    "dragon ball super: fusion world": "dragon-ball-fusion-world",
    "dragon ball super card game fusion world": "dragon-ball-fusion-world",
    "naruto kayou": "naruto-kayou",
    "naruto (kayou)": "naruto-kayou",
    "naruto ccg": "naruto-ccg",
    "naruto ccg (bandai)": "naruto-ccg",
    "naruto mythos": "naruto-mythos",
    "naruto card game (bandai, 2027)": "naruto-card-game",
    "yu-gi-oh!": "yugioh",
    "yugioh": "yugioh",
    "yu-gi-oh": "yugioh",
    "magic": "magic",
    "magic: the gathering": "magic",
    "lorcana": "lorcana",
    "disney lorcana": "lorcana",
}

_CONDITIONS = {
    "near mint": "near_mint",
    "nm": "near_mint",
    "mint": "near_mint",
    "m": "near_mint",
    "lightly played": "lightly_played",
    "lp": "lightly_played",
    "excellent": "lightly_played",
    "ex": "lightly_played",
    "moderately played": "moderately_played",
    "mp": "moderately_played",
    "good": "moderately_played",
    "heavily played": "heavily_played",
    "hp": "heavily_played",
    "damaged": "damaged",
    "dmg": "damaged",
    "poor": "damaged",
}

COMPANIES = {name.casefold(): name for name in ("PSA", "BGS", "CGC", "SGC", "TAG", "ACE", "Other")}

_ARTWORKS = {
    normalize(name)
    for name in (
        "Alternate Art",
        "Alternate Full Art",
        "Alternate Art Secret",
        "Full Art",
        "Manga",
        "Manga Alternate Art",
        "Parallel",
        "SP",
        "Special Alternate Art",
        "Wanted Poster",
    )
}

Issue = Literal[
    "no_name",
    "no_set",
    "unknown_game",
    "unknown_language",
    "unknown_condition",
    "unknown_grade",
    "bad_quantity",
    "bad_amount",
    "bad_date",
    "unknown_currency",
    "too_long",
    "name_conflict",
    "certification_taken",
]


class ImportPlan(BaseModel):
    """How to read the file. Chosen automatically, then confirmed by the user."""

    # Column number for each known field.
    mapping: dict[FieldName, Annotated[int, Field(ge=0, lt=100)]] = {}
    default_language: Language = "en"
    currency: Currency = "USD"
    default_collection: str = Field(min_length=1, max_length=120)
    # A cost of 0 usually means that nobody typed one.
    zero_cost_is_unknown: bool = True
    # Apps fill in "Near Mint" for everything, which says nothing about a card.
    ignore_condition: bool = False
    # A list that repeats the items of the other lists, so they are not counted twice.
    overview: str | None = Field(default=None, max_length=120)
    # What the user typed over a cell, by line number. The original stays in the file.
    corrections: dict[int, dict[FieldName, Annotated[str, Field(max_length=4000)]]] = Field(
        default={}, max_length=1000
    )


@dataclass(frozen=True)
class Item:
    """One row, understood."""

    collection: str
    card: CardIdentity
    quantity: int
    condition: str | None = None
    grading_company: str | None = None
    grade: Decimal | None = None
    grade_label: str = ""
    certification_number: str = ""
    acquired_on: date | None = None
    price: Decimal | None = None
    expenses: Decimal | None = None
    currency: str | None = None
    source: str = ""
    notes: str = ""

    @cached_property
    def key(self) -> str:
        card = self.card
        return copy_key(
            card.game,
            card.set_key,
            card.definition_key,
            card.variant_key,
            self.grading_company,
            self.grade,
            self.grade_label,
            self.certification_number,
        )


@dataclass
class Reading:
    item: Item | None = None
    issues: list[Issue] = field(default_factory=list)
    is_watched: bool = False


def find_header(lines: Mapping[int, Sequence[str]]) -> int:
    """The line with the most headers we know, because a title can stand above the table."""
    first = list(lines)[:10]
    return max(first, key=lambda number: len(guess_mapping(lines[number])))


def guess_mapping(columns: Sequence[str]) -> dict[FieldName, int]:
    found: dict[FieldName, int] = {}
    headers = [normalize(column) for column in columns]
    for name, known in HEADERS.items():
        for text in known:
            if text in headers and headers.index(text) not in found.values():
                found[name] = headers.index(text)
                break
    return found


def guess_plan(
    columns: Sequence[str], rows: Sequence[Sequence[str]], currency: Currency, collection: str
) -> ImportPlan:
    mapping = guess_mapping(columns)
    plan = ImportPlan(mapping=mapping, currency=currency, default_collection=collection)
    if is_own_export(mapping):
        plan.zero_cost_is_unknown = False
        return plan
    if "condition" in mapping:
        conditions = {normalize(row[mapping["condition"]]) for row in rows}
        plan.ignore_condition = len(rows) >= 20 and len(conditions) == 1
    plan.overview = find_overview([read_row(row, plan) for row in rows])
    return plan


def is_own_export(mapping: Mapping[FieldName, int]) -> bool:
    """Our own files keep these apart, so there is nothing to guess from the name."""
    return "detail" in mapping and "kind" in mapping


def find_overview(readings: Sequence[Reading]) -> str | None:
    """The list that contains everything in all the other lists, if there is one."""
    lists: dict[str, Counter[str]] = {}
    for reading in readings:
        if reading.item is not None:
            contents = lists.setdefault(reading.item.collection, Counter())
            contents[reading.item.key] += reading.item.quantity
    for name, contents in lists.items():
        others = [other for key, other in lists.items() if key != name]
        if others and all(other <= contents for other in others):
            return name
    return None


def copy_key(
    game: str,
    set_key: str,
    definition_key: str,
    variant_key: str,
    grading_company: str | None,
    grade: Decimal | None,
    grade_label: str,
    certification_number: str,
) -> str:
    """Copies with the same key are interchangeable when counting what is already there.

    The condition is left out, so assessing a card does not turn it into another card.
    """
    parts = (
        game,
        set_key,
        definition_key,
        variant_key,
        grading_company or "",
        "" if grade is None else f"{grade:.1f}",
        normalize(grade_label),
        certification_number,
    )
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


_BRACKETS = re.compile(r"\s*(?:\(([^()]*)\)|\[([^\[\]]*)\])")


@dataclass
class _Name:
    name: str
    language: Language | None = None
    artwork: str = ""
    detail: str = ""
    is_reprint: bool = False


def split_name(text: str, number: str) -> _Name:
    """Take "Nami (016) (Alternate Art) (JP)" apart.

    Nothing is dropped except a repeated card number. What is not understood stays
    as detail, which is part of the card's identity, so two printings are never merged.
    """
    if text.startswith('"') and '""' in text:
        # Quoted twice by the exporting app.
        text = text.replace('""', '"').replace('" (', " (").removeprefix('"')
    printed = {normalize(number), normalize(number.rsplit("-", 1)[-1])} - {""}
    result = _Name(name="")
    details: list[str] = []
    artworks: list[str] = []
    for match in _BRACKETS.finditer(text):
        part = (match[1] if match[1] is not None else match[2]).strip()
        key = normalize(part)
        if not key or key in printed:
            continue
        if key in ("jp", "japanese"):
            result.language = "ja"
        elif key in _ARTWORKS:
            artworks.append(part)
        elif key == "reprint":
            result.is_reprint = True
        else:
            details.append(part)
    name = " ".join(_BRACKETS.sub(" ", text).split())
    before, dash, last = name.rpartition(" - ")
    if dash and normalize(last) in printed:
        name = before
    result.name = name
    result.artwork = ", ".join(artworks)
    result.detail = ", ".join(details)
    return result


_GRADE = re.compile(r"(?:([A-Za-z]+)\s+)?(\d{1,2}(?:\.\d)?)(?:\s+(.*))?")
_PSA_LABELS = {
    "gemmt",
    "gemmint",
    "mint",
    "nmmt",
    "nm",
    "exmt",
    "ex",
    "vgex",
    "vg",
    "good",
    "fair",
    "pr",
}
_UNGRADED = {"", "ungraded", "raw", "none", "no", "לא מדורג"}


def _parse_grade(company: str, grade: str) -> tuple[str, Decimal | None, str] | None:
    """Return company, grade and label. None means that it could not be understood."""
    match = _GRADE.fullmatch(grade.strip())
    if match is None:
        known = COMPANIES.get(company.casefold())
        return (known, None, grade.strip()) if known and grade.strip() else None
    known = COMPANIES.get((match[1] or company).casefold())
    value = Decimal(match[2])
    if known is None or not 1 <= value <= 10 or value * 2 != int(value * 2):
        return None
    # PSA's usual words only repeat the number, unlike a qualifier such as "OC". Other
    # companies' words matter: a CGC 10 is Pristine or Gem Mint, at different prices.
    label = (match[3] or "").strip()
    repeats = known == "PSA" and re.sub(r"[^a-z]", "", label.casefold()) in _PSA_LABELS
    return known, value, "" if repeats else label


def _parse_amount(text: str) -> Decimal | None:
    """Digits with an optional currency sign and thousands separators."""
    cleaned = re.sub(r"[\s$€£₪¥]", "", text)
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", cleaned):
        cleaned = cleaned.replace(",", "")
    elif re.fullmatch(r"\d+,\d{1,2}", cleaned):
        cleaned = cleaned.replace(",", ".")
    if not re.fullmatch(r"\d{1,11}(\.\d+)?", cleaned):
        return None
    try:
        return round(Decimal(cleaned), 4)
    except InvalidOperation:
        return None


def _parse_date(text: str) -> date | None:
    """Only formats that cannot be misread. 03/04/2025 is April or March, so it is refused."""
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        pass
    match = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", text)
    if match is None:
        return None
    first, second, year = int(match[1]), int(match[2]), int(match[3])
    try:
        if first > 12 or first == second:
            return datetime(year, second, first).date()  # noqa: DTZ001
        if second > 12:
            return datetime(year, first, second).date()  # noqa: DTZ001
    except ValueError:
        pass
    return None


_TRUE = {"true", "yes", "1", "x", "כן"}


def cell_texts(row: Sequence[str], plan: ImportPlan, line: int) -> dict[FieldName, str]:
    """The text for each field that has a column, or that the user typed."""
    texts = {
        name: row[index].strip() if index < len(row) else "" for name, index in plan.mapping.items()
    }
    corrections = plan.corrections.get(line, {})
    return texts | {name: text.strip() for name, text in corrections.items()}


def read_row(row: Sequence[str], plan: ImportPlan, line: int = 0) -> Reading:
    result = Reading()
    texts = cell_texts(row, plan, line)

    def raw(name: FieldName) -> str:
        return texts.get(name, "")

    def cell(name: FieldName) -> str:
        text = raw(name)
        return "" if text.casefold() in ("none", "null", "n/a") else text

    issues = result.issues
    result.is_watched = normalize(cell("watchlist")) in _TRUE

    kind: Kind = "card"
    if "kind" in plan.mapping:
        kind = "sealed" if normalize(cell("kind")) == "sealed" else "card"
    elif "number" in plan.mapping and "rarity" in plan.mapping:
        # Boxes and packs have neither. A card without a number still has a rarity.
        kind = "sealed" if not raw("number") and not raw("rarity") else "card"

    number = cell("number")
    is_own = is_own_export(plan.mapping)
    parts = _Name(cell("name")) if is_own else split_name(cell("name"), number)
    if kind == "sealed" and not is_own:
        # "[Set of 4]" is part of a product's name, not a printing.
        parts.name = " ".join(re.sub(r"\s*[(\[](JP|Japanese)[)\]]", "", cell("name")).split())
        parts.artwork = parts.detail = ""
    if not parts.name:
        issues.append("no_name")
    set_name, set_code = cell("set_name"), cell("set_code")
    if not (set_name or set_code):
        issues.append("no_set")

    game = GAMES.get(normalize(cell("game")))
    if game is None:
        issues.append("unknown_game")

    language = parts.language or plan.default_language
    if cell("language"):
        named = _LANGUAGES.get(normalize(cell("language")))
        if named is None:
            issues.append("unknown_language")
        else:
            language = named

    company, grade, label = None, None, ""
    if normalize(cell("grade")) not in _UNGRADED or cell("grading_company"):
        parsed = _parse_grade(cell("grading_company"), cell("grade"))
        if parsed is None or kind == "sealed":
            issues.append("unknown_grade")
        else:
            company, grade, label = parsed

    condition = None
    if cell("condition") and not plan.ignore_condition and kind == "card" and company is None:
        text = normalize(cell("condition")).replace("_", " ")
        condition = _CONDITIONS.get(text)
        if condition is None:
            issues.append("unknown_condition")

    quantity = 1
    if cell("quantity"):
        if re.fullmatch(r"\d{1,3}", cell("quantity")) and 1 <= int(cell("quantity")) <= 500:
            quantity = int(cell("quantity"))
        else:
            issues.append("bad_quantity")

    amounts: dict[FieldName, Decimal | None] = {}
    names: tuple[FieldName, ...] = ("price", "expenses")
    for name in names:
        text = cell(name)
        amount = _parse_amount(text) if text else None
        if text and amount is None:
            issues.append("bad_amount")
        amounts[name] = None if amount == 0 and plan.zero_cost_is_unknown else amount

    currency: str | None = None
    if any(amount is not None for amount in amounts.values()):
        currency = cell("currency").upper() or plan.currency
        if currency not in get_args(Currency):
            issues.append("unknown_currency")

    acquired_on = None
    if cell("acquired_on"):
        acquired_on = _parse_date(cell("acquired_on"))
        if acquired_on is None:
            issues.append("bad_date")

    collection = cell("collection") or plan.default_collection
    card = CardIdentity(
        game=game or "",
        kind=kind,
        set_code=set_code,
        set_name=set_name,
        number=number,
        name=parts.name,
        language=language,
        rarity=cell("rarity"),
        edition=cell("edition"),
        finish="" if kind == "sealed" else cell("finish"),
        artwork=cell("artwork") or parts.artwork or STANDARD_ARTWORK,
        detail=", ".join(filter(None, (cell("detail"), parts.detail))),
        is_promo=normalize(cell("is_promo")) in _TRUE
        or ("is_promo" not in plan.mapping and "promo" in normalize(set_name)),
        is_reprint=normalize(cell("is_reprint")) in _TRUE or parts.is_reprint,
    )
    limits = (
        (collection, 120),
        (card.set_code, 40),
        (card.set_name, 160),
        (card.number, 40),
        (card.name, 200),
        (card.rarity, 60),
        (card.edition, 60),
        (card.finish, 60),
        (card.artwork, 60),
        (card.detail, 120),
        (label, 40),
        (cell("certification_number"), 40),
        (cell("source"), 160),
        (cell("notes"), 4000),
    )
    if any(len(text) > limit for text, limit in limits):
        issues.append("too_long")
    if quantity > 1 and cell("certification_number"):
        issues.append("bad_quantity")

    if not issues:
        result.item = Item(
            collection=collection,
            card=card,
            quantity=quantity,
            condition=condition,
            grading_company=company,
            grade=grade,
            grade_label=label,
            certification_number=cell("certification_number") if company else "",
            acquired_on=acquired_on,
            price=amounts["price"],
            expenses=amounts["expenses"],
            currency=currency,
            source=cell("source"),
            notes=cell("notes"),
        )
    return result
