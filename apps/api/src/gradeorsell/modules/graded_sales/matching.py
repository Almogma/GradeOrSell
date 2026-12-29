"""Decide which entry of a source is a printing of ours. Pure functions, no database.

The entries come from the labels of the grading companies, and these are careless about the
artwork: a rare parallel is often filed as if nothing were special about it. A wrong entry is a
wrong value for a card, and in the end a wrong advice. So everything has to agree, and where the
label could hide another artwork a person decides.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from difflib import SequenceMatcher

from gradeorsell.modules.catalog.identity import STANDARD_ARTWORK, normalize
from gradeorsell.modules.graded_sales.source import Listed

_NAMES_ALIKE = 0.7
"""The set and the number agree already. This only catches a slip, not another spelling."""
_STRAY = 0.1
"""A second entry with the same words and at most this share of the sales is a typing slip."""

_LANGUAGES = {
    "japanese": "ja",
    "korean": "ko",
    "chinese": "zh",
    "french": "fr",
    "german": "de",
    "italian": "it",
    "spanish": "es",
    "portuguese": "pt",
    "russian": "ru",
    "indonesian": "id",
    "thai": "th",
}
# What stands before the name of a set and does not tell it from another set.
_SET_NOISE = frozenset(
    {
        "and",
        "ball",
        "black",
        "booster",
        "card",
        "deck",
        "diamond",
        "dragon",
        "ex",
        "extra",
        "game",
        "moon",
        "one",
        "pearl",
        "piece",
        "pokemon",
        "scarlet",
        "series",
        "shield",
        "starter",
        "sun",
        "super",
        "sword",
        "tcg",
        "ultimate",
        "ultra",
        "violet",
        "white",
        "xy",
    }
)
_SET_CODE = re.compile(r"[a-z]{1,4}\d{1,3}[a-z]?|\d{1,2}|(?:19|20)\d\d")
# Pokémon's sets since 2023: "MEW EN-151", "PRE EN-PRISMATIC EVOLUTIONS".
_SET_LABEL = re.compile(r"^pokemon [a-z0-9]{2,4} en ")
_OUR_PREFIX = re.compile(
    # "OP05: ", "SM - ", "Starter Deck 1: ".
    r"^(?:[A-Z]{1,5}[\w.\-]*\d[\w.\-]*: |[A-Z]{1,4} - "
    r"|(?:starter|ultra|ultimate) deck (?:ex|\d+): )",
    re.IGNORECASE,
)
# Sets inside a set, which the labels file under the set around them.
_GALLERY = re.compile(
    r":? (?:Galarian Gallery|Trainer Gallery|Shiny Vault|Radiant Collection)$", re.IGNORECASE
)
_PROMOS = re.compile(r"^(.+?) (?:black star )?promos?(?: cards?)?$")
_PROMO_CODES = {
    "black white": "bw",
    "scarlet violet": "sv",
    "sun moon": "sm",
    "sword shield": "swsh",
    "xy": "xy",
}

_NOTHING_SPECIAL = frozenset({"", "base", "base / no variant"})
_ARTWORKS = {
    "op alt art": "alternate",
    "alt art": "alternate",
    "alternate art": "alternate",
    "op manga art": "manga",
    "manga art": "manga",
    "manga alternate art": "manga",
    "op wanted sp": "wanted",
    "sp ver": "sp",
    "special": "sp",
}
_OUR_ARTWORKS = {
    "alternate art": "alternate",
    "parallel": "alternate",
    "manga": "manga",
    "manga alternate art": "manga",
    "wanted poster": "wanted",
    "sp": "sp",
}
# The closest one first, because a label names several.
_FOILS = {
    "master ball": "master ball",
    "poke ball": "poke ball",
    "reverse holo": "reverse",
    "holo": "holo",
}
_BALL = re.compile(r"\b(master|poke) ball\b")
# Where every artwork has a number of its own, these only say what the number says already.
_RARITIES = re.compile(
    r"^(?:\d+ )?"
    r"(?:full art|(?:special )?(?:art|illustration) rare|(?:secret|hyper) rare(?: holo)?)$"
)
# Remarks on our side that no label repeats, because they tell nothing apart.
_NOT_ON_LABELS = frozenset({"delta species", "secret", "prime", "sec", "sr", "team plasma"})


@dataclass(frozen=True)
class Wanted:
    """A printing of ours."""

    name: str
    number: str
    set_name: str
    language: str
    artwork: str
    detail: str
    finish: str
    edition: str
    is_reprint: bool
    shares_number: bool
    """Whether cards with another artwork can have the same number in the same set."""


@dataclass(frozen=True)
class Match:
    chosen: Listed | None
    candidates: tuple[Listed, ...] = ()
    """What a person can choose from, the most likely first."""


def words_of(wanted: Wanted, *, with_set: bool = True) -> str:
    """What to search for."""
    name = re.sub(r"[.\"]", " ", wanted.name)
    parts = [name, wanted.number.split("/")[0]]
    if with_set:
        parts.append(_short_set(wanted.set_name))
        if wanted.language == "ja":
            parts.append("Japanese")
    return " ".join(" ".join(parts).split())


def find(wanted: Wanted, listed: Sequence[Listed]) -> Match:
    possible = [
        entry
        for entry in listed
        if _language_of(entry) == wanted.language
        and _is_number(wanted.number, entry.number)
        and _is_name(wanted.name, entry.title)
    ]
    in_set = [entry for entry in possible if _is_set(wanted, entry)]
    ours = _version_of(wanted)
    labels = [_version_of_label(entry, wanted) for entry in in_set]
    fitting = [
        entry
        for entry, label in zip(in_set, labels, strict=True)
        if ours and _is_same_version(ours, label)
    ]
    chosen = _the_one(fitting)
    if ours == _PLAIN and wanted.shares_number and not any(label.artwork for label in labels):
        # "Nothing special" means that only where the labels also name another artwork.
        chosen = None
    candidates = sorted(
        (entry for entry in possible if entry != chosen),
        key=lambda entry: (entry not in fitting, entry not in in_set, -entry.sales),
    )
    return Match(chosen, tuple(candidates))


@dataclass(frozen=True)
class _Version:
    """What tells two cards with one number in one set apart."""

    artwork: str = ""
    foil: str = ""
    edition: str = ""
    remarks: frozenset[str] = frozenset()


_PLAIN = _Version()


def _is_same_version(ours: _Version, label: _Version) -> bool:
    if ours.foil == "holo" and not label.foil:
        # A label names the foil only where the number exists in several.
        label = replace(label, foil="holo")
    return ours == label


def _the_one(fitting: Sequence[Listed]) -> Listed | None:
    if not fitting:
        return None
    first, *others = sorted(fitting, key=lambda entry: -entry.sales)
    return first if sum(entry.sales for entry in others) <= first.sales * _STRAY else None


def _version_of(wanted: Wanted) -> _Version | None:
    """None when no label can be compared with it."""
    artwork = _artwork_of(wanted) if wanted.shares_number else ""
    if wanted.is_reprint or artwork is None:
        return None
    finish = normalize(wanted.finish)
    remarks = {
        part
        for part in map(normalize, wanted.detail.split(","))
        # A number is the card's own, which some files repeat.
        if part and part not in _NOT_ON_LABELS and not part.isdigit() and not _is_told(part, wanted)
    }
    ball = _BALL.search(" ".join([finish, *remarks]))
    if ball:
        foil = f"{ball[1]} ball"
    elif "reverse" in finish:
        foil = "reverse"
    else:
        foil = "holo" if "holo" in finish and not wanted.shares_number else ""
    return _Version(
        artwork=artwork,
        foil=foil,
        edition="1st" if "1st edition" in (normalize(wanted.edition), finish) else "",
        remarks=frozenset(_letters(part) for part in remarks if not _BALL.search(part)),
    )


def _artwork_of(wanted: Wanted) -> str | None:
    names = {normalize(part) for part in wanted.artwork.split(",")}
    kinds = {_OUR_ARTWORKS.get(name) for name in names - {"", normalize(STANDARD_ARTWORK)}}
    # "Parallel, Manga, Alternate Art" is the manga one.
    special = kinds - {"alternate"} or kinds
    return "" if not kinds else next(iter(special)) if len(special) == 1 else None


def _version_of_label(entry: Listed, wanted: Wanted) -> _Version:
    artworks: list[str] = []
    foils: set[str] = set()
    remarks: set[str] = set()
    edition = ""
    for part in (normalize(part) for part in entry.variety.split("·")):
        if part in _NOTHING_SPECIAL or _is_told(part, wanted):
            continue
        if wanted.shares_number and part in _ARTWORKS:
            artworks.append(_ARTWORKS[part])
        elif part in _FOILS:
            foils.add(_FOILS[part])
        elif part == "1st edition":
            edition = "1st"
        elif _letters(part) not in _letters(entry.set_name):
            # "Classic Collection" is a remark of a set with that name, and says nothing new.
            remarks.add(_letters(part))
    # "Master Ball · Reverse Holo" is the ball. "Op Alt Art · Special" stays a pair, which
    # is like none of ours.
    foil = next((name for name in _FOILS.values() if name in foils), "")
    return _Version(" ".join(artworks), foil, edition, frozenset(remarks))


def _is_told(remark: str, wanted: Wanted) -> bool:
    """Whether the number says it already."""
    return not wanted.shares_number and bool(_RARITIES.match(remark))


def _language_of(entry: Listed) -> str:
    # The set's name is right more often than the language beside it.
    for word in normalize(entry.set_name).split():
        if word in _LANGUAGES:
            return _LANGUAGES[word]
    return entry.language


def _is_number(ours: str, theirs: str) -> bool:
    own, their = _letters(ours.split("/")[0]), _letters(theirs.split("/")[0])
    if not own or not their:
        return False
    if own == their:
        return True
    if not their.isdigit():
        return False
    # "OP06-035" is often only "035". Then the set has to have the code: see `_is_set`.
    last = ours.split("/")[0].rsplit("-", 1)[-1]
    return last.isdigit() and int(last) == int(their)


def _is_name(ours: str, theirs: str) -> bool:
    own, their = _letters(ours), _letters(re.sub(r"[δΔ]", "", theirs))
    return bool(own) and (
        their.startswith(own) or SequenceMatcher(None, own, their).ratio() >= _NAMES_ALIKE
    )


def _is_set(wanted: Wanted, entry: Listed) -> bool:
    theirs = " ".join(word for word in _set_words(entry.set_name).split() if word not in _LANGUAGES)
    prefix, dash, last = wanted.number.partition("-")
    code = _letters(prefix) if dash and last else ""
    if code and _letters(entry.number) != _letters(wanted.number) and code not in theirs.split():
        return False
    ours = _set_words(_short_set(wanted.set_name)).split()
    if not wanted.shares_number and (promos := _PROMOS.match(" ".join(ours))):
        code = _PROMO_CODES.get(promos[1].replace(" and ", " "), "")
        return bool(code) and re.search(rf"\b{code} black star promos?$", theirs) is not None
    words = theirs.split()
    end = words[-len(ours) :]
    if not ours or len(end) < len(ours) or not all(map(_is_word, ours, end)):
        return False
    before = _SET_LABEL.sub("", " ".join([*words[: -len(ours)], ""])).split()
    return all(word in _SET_NOISE or _SET_CODE.fullmatch(word) for word in before)


def _is_word(ours: str, theirs: str) -> bool:
    """Labels are short of space: "Terastal Fest" is the Terastal Festival."""
    return ours == theirs or (len(theirs) >= 4 and theirs.isalpha() and ours.startswith(theirs))


def _short_set(name: str) -> str:
    return _GALLERY.sub("", _OUR_PREFIX.sub("", name))


def _set_words(name: str) -> str:
    plain = re.sub(r"[^a-z0-9]+", " ", normalize(name).replace("'", ""))
    return " ".join(re.sub(r"\bcard\b", " ", plain).split())


def _letters(text: str) -> str:
    return "".join(character for character in normalize(text) if character.isalnum())
