"""What makes two cards the same card. Pure functions, no database.

A price belongs to one exact printing, so mistakes here become wrong prices. When in
doubt these rules keep two cards apart: a duplicate entry is a nuisance, but a manga
rare that shares an entry with the standard art is a wrong valuation.
"""

import unicodedata
from dataclasses import dataclass
from typing import Literal

STANDARD_ARTWORK = "Standard"

Kind = Literal["card", "sealed"]
"""A single card, or a sealed product such as a booster box."""


def normalize(text: str) -> str:
    """Ignore case, width, accents' encoding and spacing, but not the characters themselves."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _key(*parts: str) -> str:
    # The separator cannot survive in a part, so ("a|b", "c") and ("a", "b|c") differ.
    return "|".join(normalize(part).replace("\\", "\\\\").replace("|", "\\|") for part in parts)


@dataclass(frozen=True)
class CardIdentity:
    """A printing as someone describes it. An empty text means "not specified"."""

    game: str
    kind: Kind
    set_code: str
    set_name: str
    number: str
    name: str
    language: str
    rarity: str = ""
    edition: str = ""
    finish: str = ""
    artwork: str = STANDARD_ARTWORK
    detail: str = ""
    is_promo: bool = False
    is_reprint: bool = False

    @property
    def set_key(self) -> str:
        """The printed code identifies a set. The name does only where there is no code."""
        return _key("code", self.set_code) if self.set_code else _key("name", self.set_name)

    @property
    def definition_key(self) -> str:
        """The printed number identifies a card in its set, else its name does."""
        if self.kind == "sealed":
            return _key("sealed", self.name)
        if self.number:
            return _key("number", self.number.replace(" ", "").removeprefix("#"))
        return _key("name", self.name)

    @property
    def variant_key(self) -> str:
        return _key(
            self.language,
            self.rarity,
            self.edition,
            self.finish,
            self.artwork,
            self.detail,
            "promo" if self.is_promo else "",
            "reprint" if self.is_reprint else "",
        )


def same_name(first: str, second: str) -> bool:
    """Compare letters and digits only: "Monkey.D.Luffy" is also printed "Monkey D. Luffy".

    Only for names that share a set and number, where being tolerant is safe.
    """
    return _letters(first) == _letters(second)


def _letters(text: str) -> str:
    return "".join(character for character in normalize(text) if character.isalnum())
