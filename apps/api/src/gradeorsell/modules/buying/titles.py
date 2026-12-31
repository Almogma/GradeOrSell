"""Is an offer of a seller the very printing that is wanted? Pure functions.

Only its title is known. A wrong card costs money, so what contradicts the printing is left out,
and what the title does not say is a doubt that is shown with the offer.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from gradeorsell.modules.graded_sales.promos import occasion_of

Doubt = Literal["version", "set", "language", "number", "name", "condition", "cheap"]
"""What to look at before paying: what the title leaves open, or that the price is too good."""

ABOUT_THE_COPY: frozenset[Doubt] = frozenset({"condition", "cheap"})
"""The other doubts mean that it can be another card."""

TOO_CHEAP = Decimal("0.6")
"""Of the market price. Such an offer is often another card, a damaged one or a fake."""

_GRADED = re.compile(
    r"\b(?:psa|bgs|beckett|cgc|sgc|graded|slab(?:bed)?)(?![a-z])|\b(?:tag|ace|ars) ?(?:10|[1-9])\b"
)
_TEN = re.compile(r"\bpsa ?(?:(?:gem|mint|mt|grade[d]?) ?)*10(?!\d)")
_OTHER_GRADE = re.compile(
    r"\b(?:bgs|beckett|cgc|sgc)(?![a-z])|\b(?:tag|ace|ars) ?(?:10|[1-9])\b|"
    r"\bpsa ?(?:(?:mint|mt|nm|grade[d]?) ?)*[1-9](?!\d)"
)
_NOT_THE_CARD = re.compile(
    r"\b(?:proxy|proxies|custom|replica|reprint|fake|orica|fan ?art|fan ?made|novelty|metal|"
    r"digital|code card|sleeves?|playmat|poster card|sticker|keychain|acrylic|toploader|"
    r"empty|jumbo|oversized|binder|9[ -]?pocket|extended art)\b"
)
_NO_SLAB = re.compile(
    r"\b(?:candidates?|contender|potential(?:ly)?|possible|ready|worthy|quality|raw|ungraded|"
    r"(?:not|no|non|never|like|looks|should|could|hopefully|maybe) (?:an? )?psa|"
    r"(?:case|label|slab|box|insert) only|(?:case|label) for|mystery|repack|facsimile|"
    r"cracked|replacement|read desc(?:ription)?|oc|pre-?order|slab guard|break spot|spot break|"
    r"(?<!alt )(?<!alternate )art print|tribute|magnet|ai art)\b"
)
"""Around the words "PSA 10" of something that has none, or not a full one: "OC" is off center."""
_SEVERAL = re.compile(
    r"\b(?:lots?|bundle|playset|choose|you pick|u pick|pick (?:your|a|from)|complete set|"
    r"singles|x ?[2-9]|[2-9] ?x|\d+ cards|set \d{1,3} (?=\d{1,3}/))\b"
)
_WORN = re.compile(
    r"\b(?:damaged?|dmg|lp|mp|pl|(?:light|moderate|heavy|heavily)(?:ly)? play(?:ed)?|played|poor|"
    r"creased?|bent|(?:ex(?:cellent)?|good|fair) condition|excellent|vg|"
    r"scratch(?:ed|es)?|whitening|dents?|dented|flaws?)\b|(?<!\d)(?<!\d )\bhp\b(?! ?\d)"
)
_LANGUAGES = {
    "en": r"english|eng",
    "ja": r"japan(?:ese)?|jpn?|jap",
    "ko": r"korean?|kor|krn?",
    "zh": r"chinese|china|chn|cn",
    "fr": r"french|francais|carte|fr",
    "de": r"german|deutsch|ger",
    "it": r"italian[oa]?|ita",
    "es": r"spanish|espanol|esp",
    "pt": r"portuguese|portugues",
    "th": r"thai",
    "id": r"indonesian?",
}
_SPEAKS = {code: re.compile(rf"\b(?:{words})\b") for code, words in _LANGUAGES.items()}
_ENGLISH_PLACES = frozenset({"", "US", "CA", "GB", "AU", "NZ", "IE", "IL"})
"""Sellers elsewhere often forget to say that a card is in their own language."""

_VERSIONS = {
    "manga": r"manga|comic parallel|super (?:alt(?:ernate)?|parallel)",
    "wanted": r"wanted",
    "sp": r"sp|special (?:alt(?:ernate)? )?(?:art|parallel|card|rare)",
    "treasure": r"tr|treasure(?: rare)?",
    "alternate": r"alt|aa|alt(?:ernate|ernative)?[ -]?arts?|parallel",
}
_SAYS = {version: re.compile(rf"\b(?:{words})\b") for version, words in _VERSIONS.items()}
_OTHER_PRINT = re.compile(
    r"\b(?:promos?|winner|champion(?:ship)?|judge|stamped|stamp|pre ?release|regionals?|"
    r"serial(?:ized)?|autographe?d?|signed|errata|box topper|jolly roger|tournament|"
    r"store events?|event packs?|anniversary|illustration box|treasure cup)\b"
)
_RANKS = re.compile(r"\b(?:finalist|champion|participa(?:nt|tion)|top ?\d+)\b")
_ANY_PROMO = frozenset({"stamp", "stamped"})
"""Said of all kinds of promotional cards."""
_VOLUME = re.compile(r"vol\d+")
_FOILS = {
    "master": re.compile(r"\bmaster ?ball\b"),
    "poke": re.compile(r"\b(?:poke|monster) ?ball\b"),
    "reverse": re.compile(r"\b(?:reverse|rev|rh)\b"),
}
_WRITTEN = {
    "manga": ("manga", "super", "comic"),
    "wanted": ("wanted",),
    "sp": ("SP", "special"),
    "treasure": ("TR", "treasure"),
    "alternate": ("alternate", "alt", "parallel", "AA"),
    "master": ("master", "masterball"),
    "poke": ("poke", "pokeball", "monster"),
    "reverse": ("reverse", "rev"),
}
"""What sellers write for a version. One of these words is in nearly every title of it."""
_SAYS_LITTLE = frozenset({"foil", "holo", "pattern", "poster", "art", "card", "rare", "version"})
_CODE = re.compile(r"\b(op|eb|prb|st)[ -]?(\d{2})\b")
_CODED = re.compile(r"\b(op|eb|prb|st)[ -]?(\d{2})[ -]?(\d{3})\b")
_COUNTED = re.compile(r"\b([a-z]{0,3}\d{1,3}) ?/ ?([a-z]{0,3}\d{2,3})\b")
_SET_NOISE = frozenset({"the", "of", "and", "booster", "extra", "premium", "one", "piece", "card"})


@dataclass(frozen=True)
class Printing:
    """What is wanted, in the words of the price source."""

    name: str
    number: str
    set_name: str
    language: str
    artwork: str
    detail: str
    finish: str
    shares_number: bool
    """Whether another artwork can have the same number: see `catalog/games.py`."""
    has_twin: bool = False
    """Whether another set has a card with this number and artwork."""
    is_promo: bool = False
    """Given out somewhere. The detail says where, and so tells it from the others."""

    @property
    def version(self) -> str:
        """The rarest of the words that describe the artwork."""
        said = _plain(f"{self.artwork} {self.detail}")
        return next((version for version, words in _SAYS.items() if words.search(said)), "")


def version_words(printing: Printing) -> tuple[str, ...]:
    """What sellers write to tell this version from the others. Empty for the ordinary one."""
    return _WRITTEN.get(_foil(_foils(_plain(f"{printing.finish} {printing.detail}")))) or (
        _WRITTEN.get(printing.version, ()) if printing.shares_number else ()
    )


def words_of(printing: Printing) -> str:
    """A search that finds more than what fits. Every word has to be in a title, so few are used."""
    names = re.findall(r"[a-z0-9]+", _plain(printing.name))
    if printing.shares_number:
        # The number names the character already, and people spell some of them differently.
        return " ".join([printing.number, *(["Japanese"] if printing.language == "ja" else [])])
    return " ".join([*(sorted(names, key=len)[-1:]), printing.number])


def doubts_of(
    title: str,
    printing: Printing,
    *,
    country: str = "",
    share_of_market: Decimal | None = None,
    is_ten: bool = False,
) -> tuple[Doubt, ...] | None:
    """None: it is something else. Empty: nothing speaks against it.

    `is_ten`: a PSA 10 is wanted, and no raw copy. `share_of_market` is of its own price then.
    Titles of these repeat the label, which has the set and "#037" instead of "OP12-037".
    """
    said = _plain(title)
    if is_ten:
        if _NO_SLAB.search(said):
            return None
        # Its 10 is no number of a card.
        said = " ".join(_TEN.sub(" ", said).split())
    if any(found.search(said) for found in (_OTHER_GRADE if is_ten else _GRADED, _SEVERAL)):
        return None
    # "Binder Set" can be where a promotional card is from.
    if set(_NOT_THE_CARD.findall(said)) - set(_NOT_THE_CARD.findall(_plain(printing.detail))):
        return None
    doubts: list[Doubt | None] = []
    for check in (_number_on_slab if is_ten else _number, _version, _language):
        found = check(said, printing)
        if found is False:
            return None
        doubts.append(found or None)
    if printing.language == "en" and country not in _ENGLISH_PLACES:
        doubts.append(None if _SPEAKS["en"].search(said) else "language")
    if (found := _set(said, printing)) is False:
        return None
    doubts += [
        found or None,
        None if _is_named(said, printing.name) else "name",
        "condition" if _WORN.search(said) else None,
        "cheap" if share_of_market is not None and share_of_market < TOO_CHEAP else None,
    ]
    return tuple(dict.fromkeys(doubt for doubt in doubts if doubt))


# Each says False for another card, a doubt for what is left open, and None when it agrees.
type _Verdict = Doubt | Literal[False] | None


def _number(said: str, printing: Printing) -> _Verdict:
    own = _plain(printing.number).replace(" ", "")
    if coded := _CODED.fullmatch(own):
        found = {match.groups() for match in _CODED.finditer(said)}
        return None if found == {coded.groups()} else False
    first, slash, _ = own.partition("/")
    counted = {f"{_bare(a)}/{_bare(b)}" for a, b in _COUNTED.findall(said)}
    if slash:
        if counted:
            return None if counted == {"/".join(map(_bare, own.split("/")))} else False
        return "number" if _has_number(said, first) else False
    return None if _has_number(said, first) else False


def _number_on_slab(said: str, printing: Printing) -> _Verdict:
    own = _plain(printing.number).replace(" ", "")
    if _CODED.search(said) or _COUNTED.search(said):
        return _number(said, printing)
    coded = _CODED.fullmatch(own)
    number = _bare(coded[3] if coded else own.partition("/")[0])
    is_there = re.search(rf"(?<![a-z0-9])0*{re.escape(number)}(?![a-z0-9])", said)
    return None if is_there else "number"


def says_ten(title: str) -> bool:
    return _TEN.search(_plain(title)) is not None


def _bare(number: str) -> str:
    """ "091" is often written "91"."""
    return re.sub(r"^([a-z]*)0+(?=\d)", r"\1", number)


def _has_number(said: str, number: str) -> bool:
    return any(_bare(word) == _bare(number) for word in re.findall(r"[a-z]*[ -]?\d+", said)) or (
        re.search(rf"(?<![a-z0-9]){re.escape(number)}(?![a-z0-9])", said) is not None
    )


def _version(said: str, printing: Printing) -> _Verdict:
    ours = _plain(f"{printing.finish} {printing.detail}")
    foil, their_foil = _foil(_foils(ours)), _foil(_foils(said))
    if their_foil and their_foil != foil:
        return False
    if foil and not their_foil:
        return "version"
    if not printing.shares_number:
        return None
    if printing.is_promo:
        return _occasion(said, printing)
    if _OTHER_PRINT.search(said) and not _OTHER_PRINT.search(ours):
        return False
    named = {version for version, words in _SAYS.items() if words.search(said)}
    own = printing.version
    # Every special artwork is an alternate one too.
    if named - {own, "alternate"} or (named and not own):
        return False
    is_told = own in named or not own
    return None if is_told and _tells(said, printing.detail, own) else "version"


def _tells(said: str, detail: str, version: str) -> bool:
    """Whether the title has each word of what else is special about the printing."""
    words = set(re.findall(r"[a-z0-9]{2,}", _plain(detail))) - _SAYS_LITTLE
    known = _SAYS[version] if version else None
    return all(word in said.split() or (known and known.fullmatch(word)) for word in words)


def _foils(text: str) -> set[str]:
    return {foil for foil, words in _FOILS.items() if words.search(text)}


def _foil(found: set[str]) -> str:
    """ "Master Ball Reverse Holo" is the ball."""
    return next((name for name in _FOILS if name in found), "")


def _occasion(said: str, printing: Printing) -> _Verdict:
    """The same card was given out many times, and one of them costs a hundred times another."""
    ours, theirs = occasion_of(printing.detail), occasion_of(said)
    told = occasion_of(*_OTHER_PRINT.findall(said), *_RANKS.findall(said)) - _ANY_PROMO
    if (told & theirs) - ours:
        return False
    volumes = {word for word in theirs if _VOLUME.fullmatch(word)}
    if volumes - ours:
        return False
    return None if ours and ours <= theirs else "version"


def _language(said: str, printing: Printing) -> _Verdict:
    spoken = {code for code, words in _SPEAKS.items() if words.search(said)}
    if spoken - {printing.language}:
        return False
    return None if spoken or printing.language == "en" else "language"


def _set(said: str, printing: Printing) -> _Verdict:
    if not printing.shares_number:
        return None
    of_number = _CODE.match(_plain(printing.number))
    code = _CODE.match(_plain(printing.set_name))
    mine = {match.groups() for match in (of_number, code) if match}
    named = {match.groups() for match in _CODE.finditer(said)}
    if named - mine:
        return False
    if not printing.has_twin:
        return None
    # The code of the number alone says nothing: a reprint keeps the first number.
    is_reprint = code and not (of_number and of_number.groups() == code.groups())
    if code and is_reprint and code.groups() in named:
        return None
    words = {
        word
        for word in re.findall(r"[a-z]{3,}", _plain(printing.set_name.partition(": ")[2]))
        if word not in _SET_NOISE
    }
    return None if words and all(word in said.split() for word in words) else "set"


def _is_named(said: str, name: str) -> bool:
    words = [word for word in re.findall(r"[a-z0-9]+", _plain(name)) if len(word) > 2]
    return not words or _any_in(words, said)


def _any_in(words: Iterable[str], said: str) -> bool:
    letters = said.replace(" ", "")
    return any(word in letters for word in words)


def _plain(text: str) -> str:
    """Without capitals and accents, and with single spaces for most signs."""
    letters = unicodedata.normalize("NFKD", text.casefold())
    letters = "".join(letter for letter in letters if not unicodedata.combining(letter))
    # Titles are cut to fit: "PRB-01Japanese".
    letters = re.sub(r"(?<=\d)(?=[a-z]{4})", " ", letters)
    return " ".join(re.sub(r"[^\w/-]+|_", " ", letters.replace("'", "")).split())
