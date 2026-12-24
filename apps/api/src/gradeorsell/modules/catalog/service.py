"""Find or create catalog entries."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, delete, exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import InstrumentedAttribute, Session

from gradeorsell.core.errors import AppError
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.identity import CardIdentity, same_name
from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant, Game
from gradeorsell.modules.identity.service import Actor


class UnknownGameError(AppError):
    status = 422
    code = "unknown_game"
    message = "This game is not supported."


class CardNameConflictError(AppError):
    status = 409
    code = "card_name_conflict"

    def __init__(self, existing: str) -> None:
        super().__init__(f"This number in this set is already '{existing}'.")
        self.context = {"existing": existing}


def list_games(session: Session) -> Sequence[Game]:
    return session.scalars(select(Game).order_by(Game.position)).all()


def list_sets(session: Session, game: str) -> Sequence[CardSet]:
    return session.scalars(
        select(CardSet).where(CardSet.game_slug == game).order_by(CardSet.code, CardSet.name)
    ).all()


@dataclass(frozen=True)
class _Entry:
    """A row that must exist: what it belongs to, what identifies it, and the rest."""

    parent: UUID | str
    key: str
    values: dict[str, Any]


def _find_or_create[T: (CardSet, CardDefinition, CardVariant)](
    session: Session, actor: Actor, model: type[T], wanted: Iterable[_Entry]
) -> dict[tuple[UUID | str, str], T]:
    """Return the rows by parent and key. For repeated entries, the first one's values count."""
    parent: InstrumentedAttribute[Any] = {
        CardSet: CardSet.game_slug,
        CardDefinition: CardDefinition.set_id,
        CardVariant: CardVariant.definition_id,
    }[model]
    entries: dict[tuple[UUID | str, str], _Entry] = {}
    for entry in wanted:
        entries.setdefault((entry.parent, entry.key), entry)
    # Row-level security limits this to shared entries and our own. Shared ones win.
    query = (
        select(model)
        .where(
            parent.in_({entry.parent for entry in entries.values()}),
            model.identity_key.in_({entry.key for entry in entries.values()}),
        )
        .order_by(model.workspace_id.nulls_last())
    )

    def load() -> dict[tuple[UUID | str, str], T]:
        return {(getattr(row, parent.key), row.identity_key): row for row in session.scalars(query)}

    found = load()
    missing = [entry for key, entry in entries.items() if key not in found]
    if missing:
        # Another request may create one at the same moment, so a conflict is not an error.
        session.execute(
            insert(model).on_conflict_do_nothing(),
            [
                {
                    "id": uuid7(),
                    "workspace_id": actor.workspace_id,
                    parent.key: entry.parent,
                    "identity_key": entry.key,
                    **entry.values,
                }
                for entry in missing
            ],
        )
        found = load()
    return found


def _set_entry(card: CardIdentity) -> _Entry:
    return _Entry(card.game, card.set_key, {"code": card.set_code, "name": card.set_name})


def _definition_entry(card: CardIdentity, card_set: CardSet) -> _Entry:
    values = {"kind": card.kind, "number": card.number, "name": card.name}
    return _Entry(card_set.id, card.definition_key, values)


def _variant_entry(card: CardIdentity, definition: CardDefinition) -> _Entry:
    names = [
        "language",
        "rarity",
        "edition",
        "finish",
        "artwork",
        "detail",
        "is_promo",
        "is_reprint",
    ]
    return _Entry(definition.id, card.variant_key, {name: getattr(card, name) for name in names})


def find_names(session: Session, cards: Iterable[CardIdentity]) -> dict[tuple[str, str, str], str]:
    """The catalog's names for cards, by game, set key and definition key."""
    rows = session.execute(
        select(
            CardSet.game_slug,
            CardSet.identity_key,
            CardDefinition.identity_key,
            CardDefinition.name,
        )
        .join(CardDefinition.card_set)
        .where(CardSet.identity_key.in_({card.set_key for card in cards}))
        .order_by(CardDefinition.workspace_id.nulls_last())
    )
    return {(game, set_key, key): name for game, set_key, key, name in rows}


def resolve_variants(
    session: Session, actor: Actor, cards: Iterable[CardIdentity]
) -> dict[CardIdentity, UUID]:
    """Like `resolve_variant` for many cards in a few queries. Names must be checked before."""
    wanted = list(dict.fromkeys(cards))
    if not wanted:
        return {}
    sets = _find_or_create(session, actor, CardSet, map(_set_entry, wanted))
    in_set = {card: sets[card.game, card.set_key] for card in wanted}
    definitions = _find_or_create(
        session, actor, CardDefinition, (_definition_entry(card, in_set[card]) for card in wanted)
    )
    defined = {card: definitions[in_set[card].id, card.definition_key] for card in wanted}
    variants = _find_or_create(
        session, actor, CardVariant, (_variant_entry(card, defined[card]) for card in wanted)
    )
    return {card: variants[defined[card].id, card.variant_key].id for card in wanted}


def forget_unused(session: Session, actor: Actor, is_used: ColumnElement[bool]) -> None:
    """Delete the workspace's own entries that nothing refers to any more.

    Otherwise a mistyped name would stay behind and conflict with the right one.
    `is_used` says whether a card variant is in use, which only its users know.
    """
    own = actor.workspace_id
    session.execute(delete(CardVariant).where(CardVariant.workspace_id == own, ~is_used))
    has_variant = exists().where(CardVariant.definition_id == CardDefinition.id)
    session.execute(delete(CardDefinition).where(CardDefinition.workspace_id == own, ~has_variant))
    has_definition = exists().where(CardDefinition.set_id == CardSet.id)
    session.execute(delete(CardSet).where(CardSet.workspace_id == own, ~has_definition))


def resolve_variant(
    session: Session, actor: Actor, card: CardIdentity, *, correcting: CardVariant | None = None
) -> CardVariant:
    """Return the catalog entry for a described card, creating what is missing.

    When `correcting` an entry, a changed name for the same number is a correction
    of our own entry. Otherwise it means one of the two is wrong, and that is refused.
    """
    if session.get(Game, card.game) is None:
        raise UnknownGameError
    set_entry = _set_entry(card)
    card_set = _find_or_create(session, actor, CardSet, [set_entry])[
        set_entry.parent, set_entry.key
    ]
    entry = _definition_entry(card, card_set)
    definition = _find_or_create(session, actor, CardDefinition, [entry])[entry.parent, entry.key]
    is_same_card = correcting is not None and correcting.definition_id == definition.id
    if is_same_card:
        _correct_names(session, actor, card, card_set, definition)
    elif not same_name(definition.name, card.name):
        raise CardNameConflictError(definition.name)
    entry = _variant_entry(card, definition)
    return _find_or_create(session, actor, CardVariant, [entry])[entry.parent, entry.key]


def _correct_names(
    session: Session,
    actor: Actor,
    card: CardIdentity,
    card_set: CardSet,
    definition: CardDefinition,
) -> None:
    if definition.name != card.name:
        if definition.workspace_id is None:
            raise CardNameConflictError(definition.name)
        _rename(session, actor, definition, "card_definition", card.name)
    if card.set_name and card_set.name != card.set_name and card_set.workspace_id is not None:
        _rename(session, actor, card_set, "card_set", card.set_name)


def _rename(
    session: Session, actor: Actor, entry: CardSet | CardDefinition, kind: str, name: str
) -> None:
    audit.record(
        session,
        f"{kind}.renamed",
        actor_user_id=actor.user.id,
        subject_type=kind,
        subject_id=entry.id,
        details={"from": entry.name, "to": name},
    )
    entry.name = name
