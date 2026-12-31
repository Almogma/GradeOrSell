"""Which card a product is: whom it shows, what kind of printing it is, and how old it really is.

Pure functions. A price list names products for sale, not cards, so what it does not say is worked
out here or left open. What is left open keeps a card out of a list of advice. The rules, and names
judged by hand, are in docs/research/v2/02_CANONICAL_CARD_IDENTITY.md.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from datetime import date
from functools import lru_cache
from typing import Literal

from gradeorsell.modules.intelligence.species import SPECIES
from gradeorsell.modules.intelligence.trainers import OTHER_NAMES, PEOPLE

_BRACKETS = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
_NUMBER = re.compile(r"\s-.*\d.*$")
_FORMS = re.compile(
    r"(?<![\w-])(?:ex|EX|GX|V|VMAX|VSTAR|V-UNION|[Ll][Vv]\.\s?X|BREAK|LEGEND|Radiant|Shining|Dark|"
    r"Light|Mega|M|Primal|Alolan|Galarian|Hisuian|Paldean|Star|Tag Team)(?![\w-])"
)
"""What stands beside the name of a Pokémon and does not make it another one."""
_PAIR = re.compile(r"\s*&\s*")
_ON_DON = re.compile(r"\s*(?:&|,|\bvs\.?(?=\s)|\band\b|\s-|-$)\s*")
"""In the brackets of a DON!! card. Elsewhere commas and "and" belong to the titles of events."""
_WITHOUT_A_CHARACTER = re.compile(r"(?i)\benergy$|^don!! card|^code card\b")
_DON = re.compile(r"(?i)^don!! card")
_THINGS = re.compile(r"(?i)event|stage|item|tool|stadium|energy|machine")
"""Types of cards that show a thing, a place or a deed. A supporter shows a person."""

_TRAINER = re.compile(r"(?i)trainer|supporter")
"""Pokémon's cards without a Pokémon. Old ones do not say whether they show a person or a thing."""
_OWNER = re.compile(r"['\u2019](?:s\b)?.*$")

_ONE_PIECE = {
    "Monkey.D.Luffy": "Luffy|GEAR5 Luffy|Gear 4 Luffy|Young Luffy|Elbaph Luffy|Luffy-Tarou",
    "Roronoa Zoro": "Zoro|Zoro-Juurou",
    "Nami": "O-Nami",
    "Usopp": "Sogeking|Uso-Hachi",
    "Sanji": "Vinsmoke Sanji|San-Gorou|Mr.Prince|Soba Mask",
    "Tony Tony.Chopper": "Chopper|Chopa-Emon|Netflix Tony Tony.Chopper",
    "Nico Robin": "Robin|O-Robi|Ms. All Sunday",
    "Franky": "Fra-Nosuke|General Franky",
    "Brook": "Hone-Kichi",
    "Jinbe": "",
    "Portgas.D.Ace": "Ace",
    "Sabo": "",
    "Trafalgar Law": "Law",
    'Eustass"Captain"Kid': "Kid|Eustass Kid",
    "Nefeltari Vivi": "Vivi|Ms. Wednesday",
    "Marshall.D.Teach": "Teach|Blackbeard",
    "Edward.Newgate": "Newgate|Whitebeard",
    "Charlotte Linlin": "Linlin|Big Mom",
    "Charlotte Katakuri": "Katakuri",
    "Charlotte Pudding": "Pudding",
    "Donquixote Rosinante": "Rosinante",
    "Donquixote Doflamingo": "Doflamingo",
    "Dracule Mihawk": "Mihawk",
    "Crocodile": "Mr.0",
    "Emporio.Ivankov": "Ivankov",
    "Vinsmoke Reiju": "Reiju",
    "Jewelry Bonney": "Bonney",
    "Monkey.D.Dragon": "Dragon",
    "Kouzuki Oden": "Oden",
    "Kouzuki Hiyori": "Komurasaki",
    "Kikunojo": "Okiku",
    "Kyros": "One-Legged Toy Soldier",
    "Killer": "Hitokiri Kamazo",
    "Denjiro": "Kyoshirou",
    "Viola": "Violet",
    "Iceburg": "Iceberg",
    "Rocks.D.Xebec": "",
    "Gol.D.Roger": "",
    "Boa Hancock": "",
    "Buggy": "",
    "Caesar Clown": "",
    "Carrot": "",
    "Enel": "",
    "Foxy": "",
    "Gecko Moria": "",
    "Hannyabal": "",
    "Hody Jones": "",
    "Kaido": "",
    "Kalgara": "",
    "King": "",
    "Koby": "",
    "Lim": "",
    "Mr. 1": "",
    "Miss Buckingham Stussy": "Buckin",
    "Magellan": "",
    "Marco": "",
    "Perona": "",
    "Queen": "",
    "Rebecca": "",
    "Rob Lucci": "",
    "Saint Gunko": "",
    "Sakazuki": "",
    "Shanks": "",
    "Shirahoshi": "",
    "Smoker": "",
    "Sugar": "",
    "Uta": "",
    "Vegapunk": "",
    "Yamato": "",
}
"""Characters with other names, by hand. Those without one are here because DON!! cards show them:
only a name that is in this list makes a DON!! card the card of a character."""


def _plain(name: str) -> str:
    """Letters and digits only and no accents, for names that are written in several ways."""
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKD", name).casefold())


_KNOWN = {
    _plain(name): full
    for full, others in _ONE_PIECE.items()
    for name in (full, *others.split("|"))
    if name
}


def _spelled(name: str) -> str:
    return re.escape(name).replace("'", "['\u2019]?").replace("é", "[eé]").replace("\\ ", r"\s")


# Two Japanese lists write the sign of the Nidoran without a space.
_WRITTEN = {
    **{name: name for name in SPECIES},
    "NidoranF": "Nidoran",
    "NidoranM": "Nidoran",
    # As the source misspells them.
    "Exeggcutor": "Exeggutor",
    "Drowsee": "Drowzee",
}
_PROPER = {_plain(written): name for written, name in _WRITTEN.items()}
# The longest first, or "Mewtwo" would be found as "Mew".
_SPECIES = re.compile(
    r"(?i)(?<!\w)("
    + "|".join(_spelled(name) for name in sorted(_WRITTEN, key=len, reverse=True))
    + r")(?!\w)"
)


_PERSONS = {_plain(name): name for name in PEOPLE} | {
    _plain(other): name for other, name in OTHER_NAMES.items()
}


def _persons(name: str) -> tuple[str, ...]:
    """Whom the brackets name, as in "Boss's Orders [Giovanni]", else whoever is before the "'s"."""
    title = " ".join(_FORMS.sub("", _NUMBER.sub("", _BRACKETS.sub("", name))).split())
    inside = [part[1:-1] for part in _BRACKETS.findall(name)]
    named = [*inside, *_PAIR.split(title), *_PAIR.split(_OWNER.sub("", title))]
    return _once(_PERSONS.get(_plain(one), "") for one in named)


def _once(names: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(name for name in names if name))


@lru_cache(maxsize=1 << 17)
def shown_on(name: str, card_type: str = "") -> tuple[str, ...]:
    """Whom the card shows, as far as its name says it. Empty when it shows nobody known.

    A pair counts for each of the two. The owner of a Pokémon and its form do not matter.
    """
    if _DON.match(name):
        inside = (one for part in _BRACKETS.findall(name) for one in _ON_DON.split(part[1:-1]))
        return _once(_KNOWN.get(_plain(one), "") for one in inside)
    if _THINGS.search(card_type):
        return ()
    title = " ".join(_NUMBER.sub("", _BRACKETS.sub("", name)).split())
    species = _once(_PROPER[_plain(found)] for found in _SPECIES.findall(title))
    if species:
        return species
    if _TRAINER.search(card_type):
        return _persons(name)
    if _WITHOUT_A_CHARACTER.search(title):
        return ()
    whole = " ".join(_FORMS.sub("", title).split()).strip(" -&")
    return _once(_KNOWN.get(_plain(one), one) for one in _PAIR.split(whole))


def characters_of(name: str, card_type: str = "") -> tuple[str, ...]:
    """The same, to compare by."""
    return tuple(one.casefold() for one in shown_on(name, card_type))


def version_of(name: str) -> str:
    """What the last brackets say, such as an alternate art. Empty for a plain card."""
    found = [part.strip("()[] ") for part in _BRACKETS.findall(name)]
    words = [part for part in found if not part.isdigit()]
    if _DON.match(name):
        words = [
            part for part in words if not all(_plain(x) in _KNOWN for x in _ON_DON.split(part))
        ]
    return words[-1].casefold() if words else ""


Oddity = Literal["deck_copy", "oversized", "code_card", "bundle", "misprint", "unnamed_rarity"]
"""Why a product is not the card that a collector means by its name."""

_ODD_SETS: tuple[tuple[str, Oddity], ...] = (
    # Copies of the winners' decks with a signature and another back. Not allowed in play.
    (r"^World Championship Decks$|^WCS\d\d:|^Unnumbered World Championships$", "deck_copy"),
    (r"^Jumbo Cards$", "oversized"),
)
_ODD_VERSIONS: tuple[tuple[str, Oddity], ...] = (
    (r"\bjumbo\b|\boversized?\b", "oversized"),
    (r"\bset of \d", "bundle"),
    (r"\bmisprint\b|\berror\b", "misprint"),
)
_ODD_RARITIES: Mapping[str, Oddity] = {"Code Card": "code_card", "Unconfirmed": "unnamed_rarity"}


def oddity_of(name: str, set_name: str, rarity: str) -> Oddity | None:
    """None for a normal card. Such others are neither ranked nor compared with."""
    if rarity in _ODD_RARITIES:
        return _ODD_RARITIES[rarity]
    versions = " ".join(_BRACKETS.findall(name))
    for patterns, said in ((_ODD_SETS, set_name), (_ODD_VERSIONS, versions)):
        for pattern, oddity in patterns:
            if re.search(pattern, said, re.IGNORECASE):
                return oddity
    return None


def out_since(released_on: date | None, first_priced_on: date | None) -> date | None:
    """The day from which the card is really out. None: not known.

    A source gives one date to a whole list, and promos of many years are in one list. A card had
    no price before it existed, so the first price corrects a date that is too early. An old card
    that was first priced late passes as young, which only leaves it out for a while.
    """
    if released_on is None:
        return None
    return max(released_on, first_priced_on or released_on)
