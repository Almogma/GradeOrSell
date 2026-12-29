"""The words and the price of an offer for one raw card, to be copied into eBay by hand.

Pure functions. They state what is recorded about the copy and nothing else. What is not known is
left out, so that no buyer is told something that nobody checked. The reasons are in ADR 0050.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from gradeorsell.core.money import Currency
from gradeorsell.modules.catalog.games import BY_SLUG
from gradeorsell.modules.catalog.identity import STANDARD_ARTWORK, CardIdentity, normalize
from gradeorsell.modules.inventory.values import Condition
from gradeorsell.modules.recommendations.rules import Reason
from gradeorsell.modules.selling.worth import doubts_in

CURRENCY: Currency = "USD"
"""Of ebay.com."""
LEAST = Decimal(1)
"""In dollars. Below it nobody lists a single card, so an estimate of cents is no price there."""
LONGEST_TITLE = 80
"""developer.ebay.com, user guide of the Trading API, "Listing title"."""
SHORTEST_NAME = 25

LANGUAGES = {
    "en": "English",
    "ja": "Japanese",
    "zh-Hans": "Chinese (Simplified)",
    "zh-Hant": "Chinese (Traditional)",
    "ko": "Korean",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "es": "Spanish",
    "pt": "Portuguese",
    "th": "Thai",
    "id": "Indonesian",
}
CONDITIONS: Mapping[Condition, str] = {
    "near_mint": "Near Mint",
    "lightly_played": "Lightly Played",
    "moderately_played": "Moderately Played",
    "heavily_played": "Heavily Played",
    "damaged": "Damaged",
}
EBAY_CONDITIONS: Mapping[Condition, str] = {
    "near_mint": "Near mint or better",
    "lightly_played": "Lightly played (Excellent)",
    "moderately_played": "Moderately played (Very good)",
    "heavily_played": "Heavily played (Poor)",
    # eBay has nothing below it. The description says "Damaged".
    "damaged": "Heavily played (Poor)",
}
"""What to choose in eBay's form for an ungraded card of a card game."""

Flaw = Literal["minor", "major"]
Limit = Literal["no_value", "too_cheap", "worn_copy", "major_defect"]
"""Why the estimate is no price for this copy, besides what the price itself did."""


@dataclass(frozen=True)
class Price:
    estimate: Decimal | None
    """What the application takes the raw card to be worth."""
    limits: tuple[Limit, ...]
    doubts: tuple[Reason, ...]

    @property
    def suggested(self) -> Decimal | None:
        """The estimate itself, or nothing as long as anything speaks against it."""
        return None if self.limits or self.doubts else self.estimate


def price_of(
    estimate: Decimal | None,
    market: Sequence[Reason],
    *,
    condition: Condition | None,
    has_major_defect: bool,
) -> Price:
    """`market` is what the estimate did. The estimates are for near mint copies."""
    known: dict[Limit, bool] = {
        "no_value": not estimate,
        "too_cheap": estimate is not None and 0 < estimate < LEAST,
        "worn_copy": condition not in (None, "near_mint"),
        "major_defect": has_major_defect,
    }
    return Price(
        estimate or None,
        tuple(limit for limit, applies in known.items() if applies),
        doubts_in(market),
    )


def title_of(card: CardIdentity, condition: Condition | None) -> str:
    """The parts that tell printings apart come first when there is no room for all."""
    language = "" if card.language == "en" else LANGUAGES[card.language].split(" (")[0]
    # Sellers and buyers write "Monkey D Luffy".
    name = re.sub(r"(?<=\w)\.(?=\w)", " ", card.name)
    profile = BY_SLUG.get(card.game)
    game = profile.name if profile else ""
    # OP05-119 already names the set, and 41/101 does not.
    is_set_in_number = profile is not None and profile.set_in_number is not None
    # As they stand in the title. The number says which are left out last.
    parts = [
        (0, name),
        (1, card.number),
        (3, _special(card.artwork)),
        (4, card.detail),
        (5, card.edition),
        (6, _special(card.finish)),
        (7, "Reprint" if card.is_reprint else ""),
        (8, "Promo" if card.is_promo else ""),
        (10 if is_set_in_number else 11, card.rarity),
        (11 if is_set_in_number else 10, card.set_name or card.set_code),
        (2, language),
        (9, " ".join(re.sub(r"[()]", " ", game).split())),
        (12, "NM" if condition == "near_mint" else ""),
    ]
    room = LONGEST_TITLE
    for part in (card.number, language, _special(card.artwork)):
        # A long name gives way to these, as long as enough of it is left to recognize.
        if part and room - len(part) - 1 >= SHORTEST_NAME:
            room -= len(part) + 1
    chosen: dict[int, str] = {}
    for rank, part in sorted(parts):
        if rank == 0:
            part = _cut(part, room)
        if not part or _is_said(part, chosen.values()):
            continue
        if len(" ".join([*chosen.values(), part])) <= LONGEST_TITLE:
            chosen[rank] = part
    return " ".join(chosen[rank] for rank, _ in parts if rank in chosen)


def description_of(
    card: CardIdentity, condition: Condition | None, flaws: Mapping[str, Flaw]
) -> str:
    """One fact on each line. `flaws` are those that the owner saw, by where they are."""
    game = BY_SLUG.get(card.game)
    known = game.rarities if game else ()
    rarity = next((item.name for item in known if item.code == card.rarity), "")
    facts = [
        ("Game", game.name if game else ""),
        ("Card", card.name),
        ("Number", card.number),
        ("Set", _with(card.set_name, card.set_code)),
        ("Language", LANGUAGES[card.language]),
        ("Rarity", _with(card.rarity, rarity)),
        ("Version", _special(card.artwork)),
        ("Details", card.detail),
        ("Edition", card.edition),
        ("Finish", card.finish),
        ("Promo", "Yes" if card.is_promo else ""),
        ("Reprint", "Yes" if card.is_reprint else ""),
        ("Condition", CONDITIONS[condition] if condition else ""),
        *((where.capitalize(), f"{flaw} flaw") for where, flaw in flaws.items()),
    ]
    lines = [f"{name}: {value}" for name, value in facts if value]
    return "\n".join([*lines, "", "Ungraded card. This listing is for one card."])


def _special(value: str) -> str:
    return "" if value in (STANDARD_ARTWORK, "Normal") else value


def _with(first: str, second: str) -> str:
    return f"{first} ({second})" if first and second else first or second


def _is_said(part: str, others: Iterable[str]) -> bool:
    """Whole words only: the rarity R is not said by "Romance Dawn"."""
    return f" {normalize(part)} " in f" {normalize(' '.join(others))} "


def _cut(text: str, most: int) -> str:
    """At a word, if there is one to cut at."""
    if len(text) <= most:
        return text
    return text[: most + 1].rpartition(" ")[0] or text[:most]
