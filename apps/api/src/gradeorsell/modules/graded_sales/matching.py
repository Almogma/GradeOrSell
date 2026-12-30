"""Decide which entry of a source is a printing of ours. Pure functions, no database.

The entries come from the labels of the grading companies, and these are careless about the
artwork: a rare parallel is often filed as if nothing were special about it. A wrong entry is a
wrong value for a card, and in the end a wrong advice. So everything has to agree, and where the
label could hide another artwork a person decides.
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from typing import Literal

from gradeorsell.modules.catalog.identity import STANDARD_ARTWORK, normalize
from gradeorsell.modules.graded_sales.source import Listed

_NAMES_ALIKE = 0.7
"""The set and the number agree already. This only catches a slip, not another spelling."""
_TELLING = 7
"""Letters that say who it is, when a label has only the begin or the end of the name."""
_SPELLINGS = {"bonclay": "bonkurei"}
"""Of the labels, and what the card says."""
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
_SET_LETTERS = re.compile(r"[a-z]{1,4}\d{1,3}[a-z]?")
# Pokémon's sets since 2023: "MEW EN-151", "PRE EN-PRISMATIC EVOLUTIONS".
_SET_LABEL = re.compile(r"^pokemon [a-z0-9]{2,4} en ")
_OUR_PREFIX = re.compile(
    # "OP05: ", "SV: ", "SM - ", "Starter Deck 1: ", "M2a: High Class Pack: ".
    r"^(?:(?:[A-Z]{1,5}[\w.\-]*\d[\w.\-]*|SV|ME|SWSH|SM|XY): (?:high class pack: )?|[A-Z]{1,4} - "
    r"|(?:starter|ultra|ultimate) deck (?:ex|\d+): )",
    re.IGNORECASE,
)
_OUR_CODE = re.compile(r"^([A-Z]{1,3}\d{1,2}[A-Z]?): ", re.IGNORECASE)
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
    "wanted alternate art": "wanted",
    "special alternate art": "sp",
    "haki special alternate art": "sp",
    "treasure rare": "treasure",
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
    r"^(?:\d+ )?(?:full art|gold star|(?:special )?(?:art|illustration) rare"
    r"|(?:secret|hyper|ultra|super|double)(?: rare)?(?: holo)?)$"
)
# Remarks on our side that no label repeats, because they tell nothing apart.
_NOT_ON_LABELS = frozenset(
    {"delta species", "secret", "prime", "sec", "sr", "team plasma"}
    # Who hides behind "Mr. 3" and the like.
    | {"bentham", "daz.bonez", "galdino", "gem", "mikita", "zala"}
)
_ERRATA = re.compile(r"(?:^|-)errata$", re.IGNORECASE)
"""A later print with a corrected text. The two have one number, and very different prices."""
Print = Literal["first", "corrected"]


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
        parts.append(short_set(wanted.set_name))
        if wanted.language == "ja":
            parts.append("Japanese")
    return " ".join(" ".join(parts).split())


def find(wanted: Wanted, listed: Sequence[Listed]) -> Match:
    possible = [
        entry
        for entry in listed
        if _language_of(entry) == wanted.language
        and is_number(wanted.number, entry.number)
        and is_name(wanted.name, entry.title)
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


def find_in_list(wanted: Wanted, listed: Sequence[Listed]) -> Match:
    """The same, among all that the grading company has registered for the set.

    Such a list names every version, so nobody has to guess what a label left out. A printing
    that is not on it was never graded. An entry without an address has no sales.
    """
    ours = _version_of(wanted)
    fitting = _of_version(ours, wanted, listed)
    if ours and len(fitting) == 1:
        return Match(fitting[0] if fitting[0].url else None)
    # Two of them: nothing on our side tells whether this copy is the corrected print.
    return Match(None, tuple(sorted((entry for entry in fitting if entry.url), key=_rarity)))


def has_two_prints(wanted: Wanted, listed: Sequence[Listed]) -> bool:
    """Whether people sell a first and a corrected print of this very printing."""
    if (ours := _version_of(wanted)) is None:
        return False
    sold = [entry for entry in _of_version(ours, wanted, listed) if entry.url]
    return len({bool(_ERRATA.search(entry.variety)) for entry in sold}) == 2


def print_of(entry: Listed, others: Sequence[Listed]) -> Print | None:
    """Which print it is, when one of the others is the same version in the other print."""
    is_corrected = bool(_ERRATA.search(entry.variety))
    other_print = any(
        _without_print(entry) == _without_print(other)
        and bool(_ERRATA.search(other.variety)) != is_corrected
        for other in others
    )
    return ("corrected" if is_corrected else "first") if other_print else None


def _without_print(entry: Listed) -> tuple[str, ...]:
    variety = _ERRATA.sub("", entry.variety).strip().casefold()
    return (
        entry.title.casefold(),
        entry.number.casefold(),
        entry.set_name.casefold(),
        "" if variety in _NOTHING_SPECIAL else variety,
    )


def _of_version(ours: "_Version | None", wanted: Wanted, listed: Sequence[Listed]) -> list[Listed]:
    """The first and the corrected print are both of it."""
    return [
        entry
        for entry in listed
        if is_number(wanted.number, entry.number)
        and is_name(wanted.name, entry.title)
        and (
            ours is None
            or _is_same_version(
                ours,
                _version_of_label(replace(entry, variety=_ERRATA.sub("", entry.variety)), wanted),
            )
        )
    ]


def _rarity(entry: Listed) -> int:
    return -entry.graded


def is_same_set(ours: str, theirs: str) -> bool:
    """Whether two names in one game and language mean one set."""
    return bool(own := _own_words(short_set(ours))) and own == _own_words(theirs)


def has_code_of(ours: str, key: str) -> bool:
    """Whether the source's key of a set has the code that is before our name.

    For Japanese sets, whose names are translated in more than one way: "M3: Nihil Zero" is
    "pokemon-japanese-m3-nullifying-zero". What was given out at the release has the code too.
    """
    code = _OUR_CODE.match(ours)
    return (
        code is not None
        and "release event" not in ours.casefold()
        and (f"-{code[1].casefold()}-" in f"{key}-")
    )


def _own_words(set_name: str) -> list[str]:
    return [
        word
        for word in set_words(set_name).split()
        if word not in _SET_NOISE and word not in _LANGUAGES and not _SET_LETTERS.fullmatch(word)
    ]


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
    if artwork in ("", "alternate") and "tr" in map(normalize, wanted.detail.split(",")):
        artwork = "treasure"
    finish = normalize(wanted.finish)
    remarks = {
        part
        for part in map(normalize, wanted.detail.split(","))
        # A number is the card's own, which some files repeat.
        if part and part not in _NOT_ON_LABELS and not part.isdigit() and not _is_told(part, wanted)
    } - {"tr"}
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
    if special == {"sp", "wanted"}:
        # The label of such a card names the poster only.
        return "wanted"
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
        elif foil := _foil_of(part):
            foils.add(foil)
        elif part == "1st edition":
            edition = "1st"
        elif _letters(part) not in _letters(entry.set_name):
            # "Classic Collection" is a remark of a set with that name, and says nothing new.
            remarks.add(_letters(part))
    # "Master Ball · Reverse Holo" is the ball. "Op Alt Art · Special" stays a pair, which
    # is like none of ours.
    foil = next((name for name in _FOILS.values() if name in foils), "")
    return _Version(" ".join(artworks), foil, edition, frozenset(remarks))


def _foil_of(remark: str) -> str:
    """ "Master Ball Reverse Holo" is the ball too."""
    ball, rest = _BALL.search(remark), _BALL.sub("", remark).strip()
    return _FOILS.get(ball[0] if ball and (not rest or rest in _FOILS) else remark, "")


def _is_told(remark: str, wanted: Wanted) -> bool:
    """Whether the number says it already."""
    return not wanted.shares_number and bool(_RARITIES.match(remark))


def _language_of(entry: Listed) -> str:
    # The set's name is right more often than the language beside it.
    for word in normalize(entry.set_name).split():
        if word in _LANGUAGES:
            return _LANGUAGES[word]
    return entry.language


def is_number(ours: str, theirs: str) -> bool:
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


def is_name(ours: str, theirs: str) -> bool:
    own, their = _letters(ours), _letters(re.sub(r"[δΔ]", "", theirs))
    for word, usual in _SPELLINGS.items():
        their = their.replace(word, usual)
    if not own or not their:
        return False
    return (
        their.startswith(own)
        # "Dracule" is Dracule Mihawk, and a long name keeps only its end.
        or (len(their) >= _TELLING and (own.startswith(their) or own.endswith(their)))
        or SequenceMatcher(None, own, their).ratio() >= _NAMES_ALIKE
    )


def _is_set(wanted: Wanted, entry: Listed) -> bool:
    theirs = " ".join(word for word in set_words(entry.set_name).split() if word not in _LANGUAGES)
    prefix, dash, last = wanted.number.partition("-")
    code = _letters(prefix) if dash and last else ""
    if code and _letters(entry.number) != _letters(wanted.number) and code not in theirs.split():
        return False
    ours = set_words(short_set(wanted.set_name)).split()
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


def short_set(name: str) -> str:
    """Without the code before it, and without a set inside the set."""
    return _GALLERY.sub("", _OUR_PREFIX.sub("", name))


def set_words(name: str) -> str:
    letters = unicodedata.normalize("NFKD", normalize(name).replace("'", ""))
    plain = re.sub(r"[^a-z0-9]+", " ", re.sub(r"[\u0300-\u036f]", "", letters))
    return " ".join(re.sub(r"\bcard\b", " ", plain).split())


def _letters(text: str) -> str:
    return "".join(character for character in normalize(text) if character.isalnum())
