"""Add, find, change and remove physical copies."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Select,
    and_,
    case,
    delete,
    exists,
    func,
    literal,
    or_,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, contains_eager, joinedload

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import one_of
from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.identity import CardIdentity
from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant
from gradeorsell.modules.catalog.service import forget_unused, resolve_variant
from gradeorsell.modules.collections import service as collections
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import CardAcquisition, OwnedCard, ever_held_by, held_by
from gradeorsell.modules.plans import service as plans
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.analysis import STALE
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct, PriceSnapshot, Sale
from gradeorsell.modules.submissions.models import SubmissionItem

SortKey = Literal["added", "name", "set", "price", "acquired", "value", "movement"]
State = Literal["raw", "graded", "sealed"]
PriceState = Literal["priced", "review", "missing", "stale"]
CostState = Literal["known", "missing"]
MOVEMENT_DAYS = 30


class CertificationTakenError(AppError):
    status = 409
    code = "certification_taken"
    message = "You already have a card with this certification number."


class AlreadySoldError(AppError):
    status = 409
    code = "already_sold"
    message = "A card was already sold."


class NoConditionError(AppError):
    status = 422
    code = "no_condition"
    message = "Graded cards and sealed products have no condition."


class CurrencyMissingError(AppError):
    status = 422
    code = "currency_missing"
    message = "An amount needs a currency."


@dataclass(frozen=True)
class CopyDetails:
    """What is true of this copy and not of every copy of the card."""

    collection_id: UUID
    condition: str | None
    grading_company: str | None
    grade: Decimal | None
    grade_label: str
    certification_number: str
    notes: str
    acquired_on: date | None
    price: Decimal | None
    expenses: Decimal | None
    currency: str | None
    source: str


@dataclass(frozen=True)
class CardFilter:
    search: str = ""
    collection_id: UUID | None = None
    game: str | None = None
    language: str | None = None
    set_name: str | None = None
    rarity: str | None = None
    artwork: str | None = None
    state: State | None = None
    price: PriceState | None = None
    cost: CostState | None = None


def _with_everything(query: Select[OwnedCard]) -> Select[OwnedCard]:
    """Load what a card shows in one query, joined so that it can also be filtered."""
    return (
        query.join(OwnedCard.variant)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .join(OwnedCard.collection)
        .join(OwnedCard.acquisition)
        .options(
            contains_eager(OwnedCard.variant)
            .contains_eager(CardVariant.definition)
            .contains_eager(CardDefinition.card_set)
            .joinedload(CardSet.game),
            contains_eager(OwnedCard.collection),
            contains_eager(OwnedCard.acquisition),
        )
    )


def has_stale_price() -> ColumnElement[bool]:
    """The source gave a price, and has not confirmed it for a while. Joins the product."""
    return and_(
        OwnedCard.grading_company.is_(None),
        PriceProduct.amount.is_not(None),
        PriceProduct.seen_at < utcnow() - STALE,
    )


def conditions_of(actor: Actor, wanted: CardFilter) -> list[Any]:
    """For a query that joins what the filter needs: the card, its set and its price."""
    conditions: list[Any] = [held_by(actor.workspace_id)]
    if wanted.collection_id is not None:
        conditions.append(OwnedCard.collection_id == wanted.collection_id)
    if wanted.game is not None:
        conditions.append(CardSet.game_slug == wanted.game)
    if wanted.language is not None:
        conditions.append(CardVariant.language == wanted.language)
    if wanted.set_name is not None:
        conditions.append(or_(CardSet.name == wanted.set_name, CardSet.code == wanted.set_name))
    if wanted.rarity is not None:
        conditions.append(CardVariant.rarity == wanted.rarity)
    if wanted.artwork is not None:
        conditions.append(CardVariant.artwork == wanted.artwork)
    match wanted.state:
        case "sealed":
            conditions.append(CardDefinition.kind == "sealed")
        case "graded":
            conditions.append(OwnedCard.grading_company.is_not(None))
        case "raw":
            conditions += [CardDefinition.kind == "card", OwnedCard.grading_company.is_(None)]
    # An estimate is for an ungraded copy, so a graded one never has any of these.
    is_raw = OwnedCard.grading_company.is_(None)
    match wanted.price:
        case "priced":
            conditions += [is_raw, PriceProduct.amount.is_not(None)]
        case "review":
            conditions += [is_raw, PriceMatch.status == "review"]
        case "stale":
            conditions.append(has_stale_price())
        case "missing":
            conditions += [
                is_raw,
                PriceProduct.amount.is_(None),
                PriceMatch.status.is_distinct_from("review"),
            ]
    if wanted.cost is not None:
        has_cost = OwnedCard.acquisition.has(CardAcquisition.price.is_not(None))
        conditions.append(has_cost if wanted.cost == "known" else ~has_cost)
    # Every word must appear somewhere: "luffy op05" finds Luffy in OP05.
    conditions.extend(
        or_(
            *(
                column.icontains(word, autoescape=True)
                for column in (
                    CardDefinition.name,
                    CardDefinition.number,
                    CardSet.code,
                    CardSet.name,
                    CardVariant.rarity,
                    CardVariant.artwork,
                    CardVariant.detail,
                    OwnedCard.certification_number,
                )
            )
        )
        for word in wanted.search.split()
    )
    return conditions


_SORT_COLUMNS: dict[str, Sequence[Any]] = {
    "added": (OwnedCard.created_at,),
    "name": (func.lower(CardDefinition.name),),
    "set": (func.lower(CardSet.code), func.lower(CardSet.name), CardDefinition.number),
    # Amounts in different currencies cannot be ordered, so each currency is a group.
    "price": (CardAcquisition.currency, CardAcquisition.price),
    "acquired": (CardAcquisition.acquired_on,),
}


def _movement() -> ColumnElement[Any]:
    """The price now as a multiple of the one that was valid then. No price then: nothing."""
    before = (
        select(PriceSnapshot.amount)
        .where(
            PriceSnapshot.product_id == PriceProduct.id,
            PriceSnapshot.observed_at <= utcnow() - timedelta(days=MOVEMENT_DAYS),
        )
        .order_by(PriceSnapshot.observed_at.desc())
        .limit(1)
        .correlate(PriceProduct)
        .scalar_subquery()
    )
    return func.nullif(PriceProduct.amount, 0) / func.nullif(before, 0)


def _sort_columns(session: Session, sort: SortKey) -> Sequence[Any]:
    if sort in _SORT_COLUMNS:
        return _SORT_COLUMNS[sort]
    is_raw = OwnedCard.grading_company.is_(None)
    if sort == "movement":
        return [case((is_raw, _movement()))]
    rates = currencies.latest(session)
    if rates.day is None:
        # Without rates, each currency is a group.
        return [case((is_raw, column)) for column in (PriceProduct.currency, PriceProduct.amount)]
    in_euros = case(
        {currencies.EURO: PriceProduct.amount}
        | {code: PriceProduct.amount / rate for code, rate in rates.per_euro.items()},
        value=PriceProduct.currency,
    )
    return [case((is_raw, in_euros))]


def search(
    session: Session,
    actor: Actor,
    wanted: CardFilter,
    *,
    sort: SortKey,
    descending: bool,
    limit: int,
    offset: int,
    only: Sequence[UUID] | None = None,
    first: Sequence[UUID] | None = None,
) -> tuple[Sequence[OwnedCard], int]:
    """`only` leaves out every other card. `first` puts these before all others, in this order.

    Both are for what is calculated and not stored, so that a query cannot filter by it.
    """
    conditions = conditions_of(actor, wanted)
    if only is not None:
        conditions.append(one_of(OwnedCard.id, only))
    query = (
        _with_everything(select(OwnedCard))
        .outerjoin(PriceMatch, pricing.is_match_of_copy())
        .outerjoin(PriceMatch.product)
        .where(*conditions)
    )
    total = session.scalars(
        select(func.count()).select_from(query.with_only_columns(OwnedCard.id).subquery())
    ).one()
    order = [
        (column.desc() if descending else column.asc()).nulls_last()
        for column in _sort_columns(session, sort)
    ]
    if first is not None:
        places = (
            func.unnest(literal(list(first), ARRAY(OwnedCard.id.type)))
            .table_valued("id", with_ordinality="place", name="places")
            .render_derived()
        )
        query = query.outerjoin(places, places.c.id == OwnedCard.id)
        order.insert(0, places.c.place.asc().nulls_last())
    # The ID makes the order complete, so no card is repeated or skipped between pages.
    cards = session.scalars(query.order_by(*order, OwnedCard.id).limit(limit).offset(offset)).all()
    return cards, total


@dataclass(frozen=True)
class Value:
    value: str
    copies: int


@dataclass(frozen=True)
class Values:
    """What the cards of a game have, to choose from."""

    sets: list[Value]
    rarities: list[Value]
    artworks: list[Value]


def values_of(session: Session, actor: Actor, game: str) -> Values:
    def counted(column: Any) -> list[Value]:
        copies = func.count()
        rows = session.execute(
            select(column, copies)
            .select_from(OwnedCard)
            .join(OwnedCard.variant)
            .join(CardVariant.definition)
            .join(CardDefinition.card_set)
            .where(held_by(actor.workspace_id), CardSet.game_slug == game, column != "")
            .group_by(column)
            .order_by(column)
        )
        return [Value(value, count) for value, count in rows]

    return Values(
        sets=counted(case((CardSet.name == "", CardSet.code), else_=CardSet.name)),
        rarities=counted(CardVariant.rarity),
        artworks=counted(CardVariant.artwork),
    )


def count(session: Session, actor: Actor, wanted: CardFilter, *, only: Sequence[UUID]) -> int:
    """How many of these fit."""
    return session.scalars(
        _with_everything(select(OwnedCard))
        .outerjoin(PriceMatch, pricing.is_match_of_copy())
        .outerjoin(PriceMatch.product)
        .where(*conditions_of(actor, wanted), one_of(OwnedCard.id, only))
        .with_only_columns(func.count())
    ).one()


def ids_of(
    session: Session,
    actor: Actor,
    wanted: CardFilter,
    limit: int,
    *,
    only: Sequence[UUID] | None = None,
) -> Sequence[UUID]:
    """From the newest. `only` as in `search`."""
    conditions = conditions_of(actor, wanted)
    if only is not None:
        conditions.append(one_of(OwnedCard.id, only))
    return session.scalars(
        _with_everything(select(OwnedCard))
        .outerjoin(PriceMatch, pricing.is_match_of_copy())
        .outerjoin(PriceMatch.product)
        .where(*conditions)
        .with_only_columns(OwnedCard.id)
        .order_by(OwnedCard.created_at.desc(), OwnedCard.id)
        .limit(limit)
    ).all()


def list_all(session: Session, actor: Actor) -> Sequence[OwnedCard]:
    return session.scalars(
        _with_everything(select(OwnedCard))
        .where(held_by(actor.workspace_id))
        .order_by(OwnedCard.created_at, OwnedCard.id)
    ).all()


def get(session: Session, actor: Actor, card_id: UUID) -> OwnedCard:
    card = session.scalar(
        _with_everything(select(OwnedCard)).where(
            OwnedCard.id == card_id, ever_held_by(actor.workspace_id)
        )
    )
    if card is None:
        raise NotFoundError
    return card


def ungraded_cards(session: Session, actor: Actor, wanted: CardFilter) -> list[tuple[UUID, UUID]]:
    """The copies that could be graded, each with its printing, from the newest."""
    rows = session.execute(
        select(OwnedCard.id, OwnedCard.variant_id)
        .join(OwnedCard.variant)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .where(*conditions_of(actor, replace(wanted, state="raw")))
        .order_by(OwnedCard.created_at.desc(), OwnedCard.id)
    )
    return [(row[0], row[1]) for row in rows]


def get_many(session: Session, actor: Actor, card_ids: Sequence[UUID]) -> list[OwnedCard]:
    """In the given order, also those that were sold since."""
    found = {
        card.id: card
        for card in session.scalars(
            _with_everything(select(OwnedCard)).where(
                one_of(OwnedCard.id, card_ids), ever_held_by(actor.workspace_id)
            )
        )
    }
    return [found[card_id] for card_id in card_ids if card_id in found]


def add(
    session: Session, actor: Actor, card: CardIdentity, details: CopyDetails, *, quantity: int
) -> list[UUID]:
    """Add identical copies. Each is its own row from the start."""
    start_change(session, actor)
    require_room(session, actor, quantity)
    collections.get(session, actor, details.collection_id)
    variant = resolve_variant(session, actor, card)
    copies = [
        OwnedCard(id=uuid7(), workspace_id=actor.workspace_id, variant_id=variant.id)
        for _ in range(quantity)
    ]
    for copy in copies:
        copy.acquisition = CardAcquisition(workspace_id=actor.workspace_id)
        _apply(copy, details)
    session.add_all(copies)
    _save(session)
    for copy in copies:
        _audit(session, actor, "card.added", copy.id, {"variant_id": str(variant.id)})
    pricing.match_cards(session, actor.workspace_id, only_new=True)
    return [copy.id for copy in copies]


def change(
    session: Session, actor: Actor, card_id: UUID, card: CardIdentity, details: CopyDetails
) -> OwnedCard:
    start_change(session, actor)
    copy = get(session, actor, card_id)
    collections.get(session, actor, details.collection_id)
    before = _snapshot(copy)
    variant = resolve_variant(session, actor, card, correcting=copy.variant)
    copy.variant_id = variant.id
    _apply(copy, details)
    copy.updated_at = utcnow()
    _save(session)
    forget_unused_catalog(session, actor)
    pricing.match_cards(session, actor.workspace_id, only_new=True)
    _audit_change(session, actor, copy, before)
    session.expire(copy)
    return get(session, actor, card_id)


def _owned(session: Session, actor: Actor, card_ids: set[UUID]) -> None:
    """All or nothing: a bulk action never silently skips a card."""
    found = session.scalars(
        select(func.count()).where(one_of(OwnedCard.id, card_ids), ever_held_by(actor.workspace_id))
    ).one()
    if found != len(card_ids):
        raise NotFoundError


@dataclass(frozen=True)
class Holder:
    """What a grading company put on its label."""

    company: str
    grade: Decimal | None
    label: str
    certification_number: str


def holder_of(copy: OwnedCard) -> Holder | None:
    if copy.grading_company is None:
        return None
    return Holder(copy.grading_company, copy.grade, copy.grade_label, copy.certification_number)


def set_holder(
    session: Session, actor: Actor, copy: OwnedCard, holder: Holder | None, condition: str | None
) -> None:
    """The card came back from grading. Without a holder it is a raw card in this condition."""
    before = _snapshot(copy)
    copy.condition = None if holder else condition
    copy.grading_company = holder.company if holder else None
    copy.grade = holder.grade if holder else None
    copy.grade_label = holder.label if holder else ""
    copy.certification_number = holder.certification_number if holder else ""
    copy.updated_at = utcnow()
    _save(session)
    _audit_change(session, actor, copy, before)


def move(session: Session, actor: Actor, card_ids: set[UUID], collection_id: UUID) -> None:
    start_change(session, actor)
    collections.get(session, actor, collection_id)
    _owned(session, actor, card_ids)
    session.execute(
        update(OwnedCard)
        .where(OwnedCard.id.in_(card_ids))
        .values(collection_id=collection_id, updated_at=utcnow())
    )
    for card_id in card_ids:
        _audit(session, actor, "card.moved", card_id, {"collection_id": str(collection_id)})


def change_many(
    session: Session, actor: Actor, card_ids: set[UUID], change: Mapping[str, Any]
) -> None:
    """Give all these copies the same values. What is not in the change stays as it is."""
    change_each(session, actor, dict.fromkeys(card_ids, change))


def change_each(session: Session, actor: Actor, changes: Mapping[UUID, Mapping[str, Any]]) -> None:
    """Give each of these copies its own values. All or nothing."""
    start_change(session, actor)
    card_ids = set(changes)
    _owned(session, actor, card_ids)
    copies = session.scalars(
        _with_everything(select(OwnedCard)).where(one_of(OwnedCard.id, card_ids))
    ).all()
    if any(
        "condition" in changes[copy.id]
        and (copy.grading_company is not None or copy.variant.definition.kind == "sealed")
        for copy in copies
    ):
        raise NoConditionError
    for copy in copies:
        before = _snapshot(copy)
        for name, value in changes[copy.id].items():
            setattr(copy if name in ("condition", "notes") else copy.acquisition, name, value)
        paid = copy.acquisition
        if paid.currency is None and (paid.price is not None or paid.expenses is not None):
            raise CurrencyMissingError
        copy.updated_at = utcnow()
        _audit_change(session, actor, copy, before)
    _save(session)


def remove(session: Session, actor: Actor, card_ids: set[UUID]) -> None:
    start_change(session, actor)
    _owned(session, actor, card_ids)
    cards = session.scalars(
        select(OwnedCard)
        .options(joinedload(OwnedCard.acquisition))
        .where(OwnedCard.id.in_(card_ids))
    ).all()
    for card in cards:
        _audit(session, actor, "card.removed", card.id, _snapshot(card))
    session.execute(delete(OwnedCard).where(OwnedCard.id.in_(card_ids)))
    forget_unused_catalog(session, actor)


def let_go(session: Session, actor: Actor, card_ids: set[UUID], day: date) -> None:
    """The copies were sold. All or nothing."""
    start_change(session, actor)
    _owned(session, actor, card_ids)
    gone = session.scalars(
        update(OwnedCard)
        .where(OwnedCard.id.in_(card_ids), held_by(actor.workspace_id))
        .values(sold_on=day, updated_at=utcnow())
        .returning(OwnedCard.id)
    ).all()
    if len(gone) != len(card_ids):
        raise AlreadySoldError


def take_back(session: Session, actor: Actor, card_id: UUID) -> None:
    """It was not sold after all."""
    start_change(session, actor)
    copy = get(session, actor, card_id)
    require_room(session, actor, 1)
    copy.sold_on, copy.updated_at = None, utcnow()
    _save(session)
    pricing.match_cards(session, actor.workspace_id, only_new=True)


def count_copies(session: Session, actor: Actor) -> int:
    mine = held_by(actor.workspace_id)
    return session.scalar(select(func.count()).select_from(OwnedCard).where(mine)) or 0


def require_room(session: Session, actor: Actor, adding: int) -> None:
    limit = plans.plan_of(session, actor.workspace_id).most_copies
    if limit is not None and adding:
        plans.require_room(limit, count_copies(session, actor) + adding)


def start_change(session: Session, actor: Actor) -> None:
    """Changes to a workspace's cards run one after another.

    So an import that counts what is already there never counts wrong, and a catalog
    entry is never deleted while someone starts to use it.
    """
    actor.require_editor()
    session.execute(
        select(func.pg_advisory_xact_lock(func.hashtextextended(str(actor.workspace_id), 0)))
    )


def forget_unused_catalog(session: Session, actor: Actor) -> None:
    # A recorded sale or grading result keeps its printing, also when the last copy is gone.
    is_used = or_(
        exists().where(OwnedCard.variant_id == CardVariant.id),
        exists().where(Sale.variant_id == CardVariant.id),
        exists().where(SubmissionItem.variant_id == CardVariant.id),
    )
    forget_unused(session, actor, is_used)


def _apply(copy: OwnedCard, details: CopyDetails) -> None:
    copy.collection_id = details.collection_id
    copy.condition = details.condition
    copy.grading_company = details.grading_company
    copy.grade = details.grade
    copy.grade_label = details.grade_label
    copy.certification_number = details.certification_number
    copy.notes = details.notes
    copy.acquisition.acquired_on = details.acquired_on
    copy.acquisition.price = details.price
    copy.acquisition.expenses = details.expenses
    copy.acquisition.currency = details.currency
    copy.acquisition.source = details.source


def _snapshot(copy: OwnedCard) -> dict[str, str | None]:
    """Enough to reconstruct the copy from the audit log."""
    values = {
        column: getattr(copy, column)
        for column in (
            "variant_id",
            "collection_id",
            "condition",
            "grading_company",
            "grade",
            "grade_label",
            "certification_number",
            "notes",
        )
    } | {
        column: getattr(copy.acquisition, column)
        for column in ("acquired_on", "price", "expenses", "currency", "source")
    }
    return {key: None if value is None else str(value) for key, value in values.items()}


def _audit_change(
    session: Session, actor: Actor, copy: OwnedCard, before: dict[str, str | None]
) -> None:
    after = _snapshot(copy)
    changed = {key: [before[key], after[key]] for key in after if before[key] != after[key]}
    if changed:
        _audit(session, actor, "card.changed", copy.id, changed)


def _save(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError as error:
        if "uq_owned_cards_certification" in str(error.orig):
            raise CertificationTakenError from error
        raise


def _audit(
    session: Session, actor: Actor, action: str, card_id: UUID, details: dict[str, Any]
) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="card",
        subject_id=card_id,
        details=details,
    )
