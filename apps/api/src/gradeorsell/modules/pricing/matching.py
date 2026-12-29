"""Decide which product of a price source is a card of ours. Pure functions, no database.

A wrong match is a wrong value, so only a product that agrees on every attribute is
accepted without a person. Language is a veto: another language is never even a candidate.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Literal

from gradeorsell.modules.catalog.identity import STANDARD_ARTWORK, normalize, same_name
from gradeorsell.modules.catalog.naming import SPECIAL_VERSION, is_artwork, split_name

type Words = tuple[str, ...]

_SET_PREFIX = re.compile(r"^(?:[\w.\- &]{1,14}: ?|[A-Z][A-Z0-9&]{0,4} - )")

# What shops and collection apps write differently for one and the same thing.
_SET_SPELLINGS = (
    # "Mega Evolution Promos", "ME: Mega Evolution Promo", "Sword & Shield Promo Cards".
    (re.compile(r"\b(?:promos|promotions?|promotional)\b"), "promo"),
    (re.compile(r"\bcards\b"), ""),
    # "Premium Booster -The Best-".
    (re.compile(r"\s-[^-]+-(?=\s|$)"), ""),
    # "Starter Deck 21 EX Gear 5" has its number in the code already.
    (re.compile(r"\bstarter deck \d+\b"), "starter deck"),
)
_SAYS_NOTHING = frozenset({"delta species", "sec", "secret", "sr"})
"""Remarks that repeat the rarity or the name of the set, and tell no two cards apart."""
_BUNDLE = re.compile(r"\(sealed promotional bundle\)")
_SEALED_NOISE = frozenset({"bottom"})
"""The first Romance Dawn box is "Blue Bottom" or just "Blue"."""
LEAST_ALIKE = 0.5
"""Share of the words that two names of sealed products have in common, to offer one."""

_PATTERN = re.compile(r"^((?:master|poke) ball) reverse holo(?:foil)?$")


@dataclass(frozen=True)
class Printing:
    """What our cards and a source's products are compared on."""

    kind: str
    language: str
    set_code: str
    set_name: str
    number: str
    name: str
    details: frozenset[str]
    """Artwork, stamps and other remarks, in no particular order."""
    finish: str
    is_reprint: bool = False
    shares_number: bool = True
    """Whether cards with another artwork can have the same number in the same set."""


@dataclass(frozen=True)
class Match:
    product: int | None
    """Index of the accepted product."""
    candidates: tuple[int, ...] = ()
    """What a person can choose instead, the most similar first."""


def number_key(kind: str, number: str, name: str) -> str:
    """Cards are looked up by number. What has no number is looked up by name."""
    if kind == "card" and number:
        return normalize(number).replace(" ", "")
    return _letters(name)


def card_key(number: str, name: str) -> str:
    """Which card of a set it is, whatever its printing. Empty without a number.

    The name counts too: the decks of a trainer kit number their cards from 1 each.
    """
    return f"{number_key('card', number, name)} {_letters(name)}" if number else ""


def set_keys(code: str, name: str) -> set[str]:
    """Two sets are the same if they share one of these. See `_same_set`."""
    names = {name, _SET_PREFIX.sub("", name)} if name else set()
    keys = {f"name {_set_key(each)}" for each in names}
    return keys | {f"code {_letters(code)}"} if code else keys


def details_of(*texts: str) -> frozenset[str]:
    parts = {normalize(part) for text in texts for part in text.split(",")}
    return frozenset(parts - {"", normalize(STANDARD_ARTWORK)})


def product_printing(
    *,
    kind: str,
    language: str,
    set_code: str,
    set_name: str,
    number: str,
    name: str,
    finish: str,
) -> Printing:
    """Understand a source's product name the same way as a name in an imported file."""
    if kind == "sealed":
        return Printing(kind, language, set_code, set_name, "", name, frozenset(), "")
    parts = split_name(_without_number(name, number), number)
    return Printing(
        kind=kind,
        language=language,
        set_code=set_code,
        set_name=set_name,
        number=number,
        name=parts.name,
        details=details_of(parts.artwork, parts.detail),
        finish=finish,
        is_reprint=parts.is_reprint,
    )


def find_match(card: Printing, products: Sequence[Printing]) -> Match:
    """Choose among products that share the number, or the name where there is none."""
    card = _spell_out_pattern(card)
    possible = [
        index
        for index, product in enumerate(products)
        if product.language == card.language
        and product.kind == card.kind
        and _is_named(card, product)
    ]
    possible.sort(key=lambda index: -_similarity(card, products[index]))
    exact = [index for index in possible if _is_same(card, products[index])]
    if not exact:
        # Another spelling only counts where nothing is spelled the same.
        exact = [index for index in possible if _is_spelled_differently(card, products[index])]
    # Several equal products: usually we do not know the finish, and prices differ by it.
    accepted = exact[0] if len(exact) == 1 else None
    return Match(accepted, tuple(index for index in possible if index != accepted))


def most_alike(name: str, others: Sequence[str], most: int) -> list[int]:
    """Sealed products with a similar name. They are only offered, never accepted."""
    own = set(sealed_words(name))
    shares = {}
    for index, other in enumerate(others):
        words = set(sealed_words(other))
        shares[index] = len(own & words) / len(own | words) if own | words else 0
    found = [index for index, share in shares.items() if share >= LEAST_ALIKE]
    return sorted(found, key=lambda index: (-shares[index], others[index]))[:most]


def sealed_words(name: str) -> Words:
    """The words of a sealed product's name, in no order of their own.

    "Charizard Ultra Premium Collection" is also an "Ultra-Premium Collection: Charizard".
    """
    words = re.findall(r"[^\W_]+", _BUNDLE.sub(" ", normalize(name)))
    return tuple(sorted(word for word in words if word not in _SEALED_NOISE))


type Likeness = Literal["same", "translation", "similar"]
"""How a picture fits: this printing, the same one in another language, or another version."""


def find_picture(card: Printing, products: Sequence[Printing]) -> tuple[int, Likeness] | None:
    """Choose the product whose picture shows this card, and say how well it does.

    A picture is no price. It is the same for every finish, and the same card in another
    language has the same artwork. What is only similar is shown as that.
    """
    card = _spell_out_pattern(card)
    best: tuple[tuple[int, int], int, Likeness] | None = None
    for index, product in enumerate(products):
        if product.kind != card.kind or not same_name(product.name, card.name):
            continue
        is_exact = _is_same(replace(card, finish=""), product)
        speaks_same = product.language == card.language
        likeness: Likeness = "similar" if not is_exact else "same" if speaks_same else "translation"
        # Without a number the name can be that of many cards, such as "DON!! Card".
        if likeness == "similar" and not card.number:
            continue
        rank = ("similar", "translation", "same").index(likeness)
        order = (rank, 2 * _similarity(card, product) + speaks_same)
        if best is None or order > best[0]:
            best = order, index, likeness
    return best and (best[1], best[2])


def _is_named(card: Printing, product: Printing) -> bool:
    return same_name(product.name, card.name) or (
        card.kind == "sealed" and sealed_words(product.name) == sealed_words(card.name)
    )


def _without_number(name: str, number: str) -> str:
    """ "Horsea - 031/101 (Delta Species)" repeats the number 31/101 with a zero."""
    found = re.search(r" - (\S+)(?= \(|$)", name)
    if found and number and _number_parts(found[1]) == _number_parts(number):
        return name[: found.start()] + name[found.end() :]
    return name


def _number_parts(number: str) -> list[str]:
    return [part.lstrip("0") or "0" for part in normalize(number).split("/")]


def _is_spelled_differently(card: Printing, product: Printing) -> bool:
    """The same card, where only the words for its set or its version differ.

    The language, the name and the number agree already.
    """
    return (
        card.kind != "sealed"
        and (_same_set(card, product) or _spelled_set(card) == _spelled_set(product))
        and _telling(card, card) == _telling(card, product)
        and _is_same(
            replace(card, set_code="", set_name="-", details=frozenset()),
            replace(product, set_code="", set_name="-", details=frozenset()),
        )
    )


def _spelled_set(printing: Printing) -> str:
    name = _SET_PREFIX.sub("", printing.set_name).casefold()
    for spelling, common in _SET_SPELLINGS:
        name = spelling.sub(common, name)
    return _set_key(name)


def _telling(card: Printing, printing: Printing) -> frozenset[str]:
    """The remarks that tell one version from another."""
    numbers = _number_parts(card.number)
    return frozenset(
        detail
        for detail in printing.details
        if detail not in _SAYS_NOTHING
        and not (detail.isdigit() and _number_parts(detail)[0] == numbers[0])
        # Where every artwork has a number of its own, the number says it.
        and (card.shares_number or not is_artwork(detail))
    )


def _is_same(card: Printing, product: Printing) -> bool:
    if card.kind == "sealed":
        # The name of a box or a case says all there is to know about it.
        return True
    return (
        _same_set(card, product)
        and _same_details(card.details, product.details)
        and card.is_reprint == product.is_reprint
        and (
            # Some sources do not say the finish.
            not card.finish
            or not product.finish
            or normalize(card.finish) == normalize(product.finish)
        )
    )


def _same_details(ours: frozenset[str], theirs: frozenset[str]) -> bool:
    if theirs == details_of(SPECIAL_VERSION):
        return len(ours) == 1 and all(is_artwork(detail) for detail in ours)
    return ours == theirs


def _spell_out_pattern(card: Printing) -> Printing:
    """Some collectors write a foil pattern as the finish. Sources write it in the name."""
    if pattern := _PATTERN.match(normalize(card.finish)):
        details = card.details | {f"{pattern[1]} pattern"}
        return replace(card, details=details, finish="Holofoil")
    return card


def _same_set(card: Printing, product: Printing) -> bool:
    if card.set_code and _letters(card.set_code) == _letters(product.set_code):
        return True
    if not card.set_name:
        return False
    # Sources write "OP05: Awakening of the New Era" or "SM - Ultra Prism". Collectors often
    # leave the code out.
    names = {product.set_name, _SET_PREFIX.sub("", product.set_name)}
    return _set_key(card.set_name) in {_set_key(name) for name in names}


def _set_key(name: str) -> str:
    # The same set is "Pokemon 151" and "Pokemon Card 151".
    return _letters(re.sub(r"\bcard\b", "", normalize(name)))


def _similarity(card: Printing, product: Printing) -> int:
    return (
        4 * _same_set(card, product)
        + 2 * len(card.details & product.details)
        - len(card.details ^ product.details)
        + (normalize(card.finish) == normalize(product.finish))
    )


def _letters(text: str) -> str:
    return "".join(character for character in normalize(text) if character.isalnum())
