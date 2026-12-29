"""How much of a set someone has, and what is missing.

A price source lists every card of the sets it covers, so its list is the checklist. For a
set that no source lists, only what is there can be counted, and nothing is said about the
rest.
"""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import String, func, select
from sqlalchemy.orm import Session

from gradeorsell.core.errors import NotFoundError
from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.matching import card_key, set_keys
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct

_DIGITS = re.compile(r"(\d+)")

type SetId = tuple[str, str]
"""Language and name. The same set in another language has other cards."""


@dataclass(frozen=True)
class ListedSet:
    id: SetId
    code: str
    released_on: date | None
    cards: int


@dataclass
class OwnedSet:
    name: str
    code: str
    language: str
    released_on: date | None = None
    cards: int | None = None
    """How many cards the set has. None when no source lists it."""
    have: int = 0
    """How many different ones of them are here."""
    copies: int = 0


@dataclass(frozen=True)
class _Owned:
    """All copies of one printing."""

    code: str
    set_name: str
    language: str
    key: str
    copies: int
    card_id: UUID
    product_id: UUID | None
    listed_set: str | None
    listed_key: str | None


def _owned(session: Session, actor: Actor, game: str) -> list[_Owned]:
    rows = session.execute(
        select(
            CardSet.code,
            CardSet.name,
            CardVariant.language,
            CardDefinition.number,
            CardDefinition.name,
            func.count(),
            # The oldest, because the ids are in order of time.
            func.min(OwnedCard.id.cast(String)),
            PriceProduct.id,
            PriceProduct.set_name,
            PriceProduct.card_key,
        )
        .select_from(OwnedCard)
        .join(OwnedCard.variant)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .outerjoin(PriceMatch, pricing.is_match_of_copy())
        .outerjoin(PriceMatch.product)
        .where(
            held_by(actor.workspace_id),
            CardSet.game_slug == game,
            CardDefinition.kind == "card",
        )
        .group_by(CardSet.id, CardVariant.id, CardDefinition.id, PriceProduct.id)
    )
    return [
        _Owned(
            code=code,
            set_name=set_name,
            language=language,
            key=card_key(number, name) or f"- {name}",
            copies=copies,
            card_id=UUID(card_id),
            product_id=product_id,
            listed_set=listed_set,
            listed_key=listed_key,
        )
        for (
            code,
            set_name,
            language,
            number,
            name,
            copies,
            card_id,
            product_id,
            listed_set,
            listed_key,
        ) in rows
    ]


def _listed_sets(session: Session, game: str) -> dict[SetId, ListedSet]:
    rows = session.execute(
        select(
            PriceProduct.language,
            PriceProduct.set_name,
            func.max(PriceProduct.set_code),
            func.max(PriceProduct.released_on),
            func.count(PriceProduct.card_key.distinct()),
        )
        .where(
            PriceProduct.game_slug == game,
            PriceProduct.provider.in_(pricing.current_sources()),
            PriceProduct.card_key != "",
        )
        .group_by(PriceProduct.language, PriceProduct.set_name)
    )
    return {
        (language, name): ListedSet((language, name), code, released_on, cards)
        for language, name, code, released_on, cards in rows
    }


class _Finder:
    """Finds the listed set that someone wrote in other words."""

    def __init__(self, listed: dict[SetId, ListedSet]) -> None:
        self._listed = listed
        self._by_key: dict[tuple[str, str], SetId] = {}
        for item in listed.values():
            language, name = item.id
            for key in set_keys(item.code, name):
                self._by_key.setdefault((language, key), item.id)

    def find(self, copy: _Owned) -> SetId | None:
        if copy.listed_set and copy.listed_key:
            return copy.language, copy.listed_set
        if (exact := (copy.language, copy.set_name)) in self._listed:
            return exact
        # The code first, because names are written in more ways.
        for key in sorted(set_keys(copy.code, copy.set_name)):
            if found := self._by_key.get((copy.language, key)):
                return found
        return None


def sets(session: Session, actor: Actor, game: str) -> list[OwnedSet]:
    """The sets of a game that someone has a card of. The newest first."""
    listed = _listed_sets(session, game)
    finder = _Finder(listed)
    owned = [(copy, finder.find(copy)) for copy in _owned(session, actor, game)]
    known = _known_cards(session, game, {copy.key for copy, found in owned if found})
    result: dict[tuple[str, ...], OwnedSet] = {}
    seen: dict[tuple[str, ...], set[str]] = defaultdict(set)
    for copy, found in owned:
        if found and (item := listed.get(found)):
            entry = result.setdefault(
                found,
                OwnedSet(found[1], item.code, found[0], item.released_on, item.cards),
            )
            key = copy.listed_key or copy.key
            # A card that the list does not have is here, but it completes nothing.
            if copy.listed_key or (*found, key) in known:
                seen[found].add(key)
        else:
            name = copy.set_name or copy.code
            own = (copy.language, copy.code, name)
            entry = result.setdefault(own, OwnedSet(name, copy.code, copy.language))
            seen[own].add(copy.key)
        entry.copies += copy.copies
    for owned_set, entry in result.items():
        entry.have = len(seen[owned_set])
    return sorted(
        result.values(), key=lambda item: (item.released_on or date.min, item.name), reverse=True
    )


def _known_cards(session: Session, game: str, keys: set[str]) -> set[tuple[str, str, str]]:
    rows = session.execute(
        select(PriceProduct.language, PriceProduct.set_name, PriceProduct.card_key)
        .where(PriceProduct.game_slug == game, PriceProduct.card_key.in_(keys))
        .distinct()
    )
    return {(language, name, key) for language, name, key in rows}


@dataclass(frozen=True)
class Printing:
    name: str
    """What is special about it. Empty for the ordinary one."""
    finish: str
    amount: Decimal | None
    currency: str | None
    url: str
    picture_url: str
    copies: int


@dataclass
class Card:
    number: str
    name: str
    rarity: str
    traits: dict[str, list[str]]
    copies: int = 0
    card_id: UUID | None = None
    """One of the copies."""
    printings: list[Printing] = field(default_factory=list)


@dataclass(frozen=True)
class Checklist:
    set: ListedSet
    cards: list[Card]


def checklist(
    session: Session, actor: Actor, *, game: str, language: str, set_name: str
) -> Checklist:
    """Every card of a set with its printings, and which of them are here."""
    listed = _listed_sets(session, game)
    wanted = listed.get((language, set_name))
    if wanted is None:
        raise NotFoundError
    finder = _Finder(listed)
    of_card: dict[str, list[_Owned]] = defaultdict(list)
    of_product: dict[UUID, int] = defaultdict(int)
    for copy in _owned(session, actor, game):
        if finder.find(copy) == wanted.id:
            of_card[copy.listed_key or copy.key].append(copy)
            if copy.product_id:
                of_product[copy.product_id] += copy.copies
    products = session.scalars(
        select(PriceProduct).where(
            PriceProduct.game_slug == game,
            PriceProduct.language == language,
            PriceProduct.set_name == set_name,
            PriceProduct.provider.in_(pricing.current_sources()),
            PriceProduct.card_key != "",
        )
    ).all()
    cards: dict[str, Card] = {}
    for product in sorted(products, key=_order):
        name = split_name(product.name, product.number)
        card = cards.get(product.card_key)
        if card is None:
            copies = of_card.get(product.card_key, [])
            card = cards[product.card_key] = Card(
                number=product.number,
                name=name.name,
                rarity=product.rarity,
                traits=product.traits,
                copies=sum(copy.copies for copy in copies),
                card_id=min((copy.card_id for copy in copies), default=None),
            )
        card.printings.append(
            Printing(
                name=", ".join(filter(None, (name.artwork, name.detail))),
                finish=product.finish,
                amount=product.amount,
                currency=product.currency,
                url=product.url,
                picture_url=product.picture_url,
                copies=of_product.get(product.id, 0),
            )
        )
    return Checklist(wanted, list(cards.values()))


def _order(product: PriceProduct) -> tuple[Any, ...]:
    """By number as a person would, and the ordinary printing of a card first."""
    parts = _DIGITS.split(product.number)
    number = [(int(part), "") if part.isdigit() else (-1, part) for part in parts if part]
    return number, product.card_key, len(product.name), product.name, product.finish != "Normal"
