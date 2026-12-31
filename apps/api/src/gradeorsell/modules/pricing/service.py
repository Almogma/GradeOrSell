"""Which estimate belongs to which card, and what a person decided about it."""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    and_,
    delete,
    exists,
    func,
    or_,
    select,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import one_of
from gradeorsell.core.errors import AppError
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.games import BY_SLUG
from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant, Game
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.marketplaces.registry import PROVIDERS
from gradeorsell.modules.pricing.matching import (
    Match,
    Printing,
    details_of,
    find_match,
    most_alike,
    number_key,
    product_printing,
    says_the_same,
    sealed_words,
)
from gradeorsell.modules.pricing.models import PriceChoice, PriceMatch, PriceProduct, PriceSnapshot
from gradeorsell.modules.system.jobs import forget_runs

SYNC_JOB, HISTORY_JOB = "pricing.sync", "pricing.history"
# Sources publish every day. After this long, something is wrong.
SILENT_AFTER = timedelta(days=3)
MOST_ALIKE = 5
"""Sealed products with a similar name, to choose from."""
_SET_CODE = re.compile(r"^([A-Za-z]{1,3}\d{1,2}[a-z]?): ")


class NoPriceSourceError(AppError):
    status = 409
    code = "no_price_source"
    message = "No price source is turned on."


class WrongProductError(AppError):
    status = 422
    code = "wrong_product"
    message = "This product is for another game or language."


def current_sources() -> list[str]:
    """The sources whose estimates are shown. Turning one off hides them at once."""
    return get_settings().enabled_price_providers


def source_of(variant: CardVariant) -> str | None:
    """Where to look for this printing: the first source that covers its game and language.

    A printing that none of them covers goes to the first one, which then lists no match.
    """
    game = variant.definition.card_set.game_slug
    sources = current_sources()
    covering = (key for key in sources if PROVIDERS[key]().covers(game, variant.language))
    return next(covering, sources[0] if sources else None)


def printing_of(variant: CardVariant) -> Printing:
    definition = variant.definition
    return Printing(
        kind=definition.kind,
        language=variant.language,
        set_code=definition.card_set.code,
        set_name=definition.card_set.name,
        number=definition.number,
        name=definition.name,
        details=details_of(variant.artwork, variant.detail),
        # Sources sell a first edition as a finish of its own: "1st Edition Holofoil".
        finish=f"{variant.edition} {variant.finish}".strip(),
        is_reprint=variant.is_reprint,
        shares_number=BY_SLUG[definition.card_set.game_slug].shares_numbers,
        is_treasure=variant.rarity == "TR",
    )


def listed_printing(product: PriceProduct) -> Printing:
    return product_printing(
        kind=product.kind,
        language=product.language,
        set_code=product.set_code,
        set_name=product.set_name,
        number=product.number,
        name=product.name,
        finish=product.finish,
    )


def look_alikes(
    session: Session, variants: Sequence[CardVariant], *of_products: ColumnElement[bool]
) -> dict[UUID, list[PriceProduct]]:
    """For each variant the products with its number, or with its name where it has none.

    The key of a "DON!! Card (Koby)" has the remark in it, so only the begin has to agree.
    """
    keys = {
        variant.id: (
            variant.definition.card_set.game_slug,
            number_key(variant.definition.kind, variant.definition.number, variant.definition.name),
        )
        for variant in variants
    }
    names = {
        keys[variant.id][1]
        for variant in variants
        if variant.definition.kind == "card" and not variant.definition.number
    }
    products: dict[tuple[str, str], list[PriceProduct]] = {}
    for product in session.scalars(
        select(PriceProduct)
        .where(
            *of_products,
            PriceProduct.game_slug.in_({game for game, _ in keys.values()}),
            or_(
                PriceProduct.number_key.in_({key for _, key in keys.values()}),
                *(
                    and_(
                        PriceProduct.kind == "card",
                        PriceProduct.number == "",
                        PriceProduct.number_key.startswith(name, autoescape=True),
                    )
                    for name in names
                ),
            ),
        )
        .order_by(PriceProduct.external_id)
    ):
        products.setdefault((product.game_slug, product.number_key), []).append(product)
        if product.kind == "card" and not product.number:
            for name in names - {product.number_key}:
                if product.number_key.startswith(name):
                    products.setdefault((product.game_slug, name), []).append(product)
    return {variant_id: products.get(key, []) for variant_id, key in keys.items()}


def _find(
    session: Session, provider: str, variants: Sequence[CardVariant]
) -> dict[UUID, tuple[Match, list[PriceProduct]]]:
    found = look_alikes(session, variants, PriceProduct.provider == provider)
    result = {}
    for variant in variants:
        possible = found[variant.id]
        match = find_match(printing_of(variant), [listed_printing(item) for item in possible])
        result[variant.id] = (match, possible)
    unknown = [variant for variant in variants if result[variant.id][0] == Match(None)]
    sealed = [variant for variant in unknown if variant.definition.kind == "sealed"]
    short = [variant for variant in unknown if variant.definition.number.isdigit()]
    coded = [variant for variant in unknown if _SET_CODE.match(variant.definition.card_set.name)]
    return (
        result
        | _find_alike(session, provider, sealed)
        | _find_by_short_number(session, provider, short)
        | _find_by_set_code(coded, found)
    )


def _find_by_set_code(
    variants: Sequence[CardVariant], found: dict[UUID, list[PriceProduct]]
) -> dict[UUID, tuple[Match, list[PriceProduct]]]:
    """A set such as "M6a" exists in one language only, so a card of it that is filed under
    another language is still that card."""
    result = {}
    for variant in variants:
        code = _SET_CODE.match(variant.definition.card_set.name)
        possible = [
            item
            for item in found[variant.id]
            if code
            and item.kind == "card"
            and item.set_code.casefold() == code[1].casefold()
            # One code can mean two sets in two languages. Then their names differ.
            and set(sealed_words(variant.definition.card_set.name))
            <= set(sealed_words(item.set_name))
        ]
        languages = {item.language for item in possible}
        if len(languages) != 1:
            continue
        card = replace(
            printing_of(variant), language=languages.pop(), set_code=possible[0].set_code
        )
        match = find_match(card, [listed_printing(item) for item in possible])
        if match.product is not None:
            result[variant.id] = (match, possible)
    return result


def _find_by_short_number(
    session: Session, provider: str, variants: Sequence[CardVariant]
) -> dict[UUID, tuple[Match, list[PriceProduct]]]:
    """Some files say 53 where the card says 53/181."""
    result = {}
    for variant in variants:
        possible = list(
            session.scalars(
                select(PriceProduct)
                .where(
                    PriceProduct.provider == provider,
                    PriceProduct.game_slug == variant.definition.card_set.game_slug,
                    PriceProduct.number_key.startswith(
                        f"{variant.definition.number}/", autoescape=True
                    ),
                )
                .order_by(PriceProduct.external_id)
            )
        )
        match = find_match(printing_of(variant), [listed_printing(item) for item in possible])
        # A card of another set with this number and name is another card.
        result[variant.id] = (match if match.product is not None else Match(None), possible)
    return result


def _find_alike(
    session: Session, provider: str, variants: Sequence[CardVariant]
) -> dict[UUID, tuple[Match, list[PriceProduct]]]:
    """For sealed products that the source calls something else: the same words in another
    order, or similar names for a person to choose from."""
    groups: dict[tuple[str, str], list[CardVariant]] = {}
    for variant in variants:
        key = variant.definition.card_set.game_slug, variant.language
        groups.setdefault(key, []).append(variant)
    result = {}
    for (game, language), group in groups.items():
        listed = session.execute(
            select(PriceProduct.id, PriceProduct.name)
            .where(
                PriceProduct.provider == provider,
                PriceProduct.game_slug == game,
                PriceProduct.language == language,
                PriceProduct.kind == "sealed",
            )
            .order_by(PriceProduct.external_id)
        ).all()
        names = [row[1] for row in listed]
        for variant in group:
            alike = most_alike(variant.definition.name, names, MOST_ALIKE)
            possible = [session.get_one(PriceProduct, listed[index][0]) for index in alike]
            chosen = find_match(
                printing_of(variant), [listed_printing(item) for item in possible]
            ).product
            same = [
                index
                for index, item in enumerate(possible)
                if says_the_same(variant.definition.name, item.name, item.set_name)
            ]
            if chosen is None and len(same) == 1:
                chosen = same[0]
            others = tuple(index for index in range(len(possible)) if index != chosen)
            result[variant.id] = (Match(chosen, others), possible)
    return result


def match_cards(session: Session, workspace_id: UUID, *, only_new: bool) -> int:
    """Match a workspace's cards that no person has decided on. Return how many were tried.

    `only_new` is quick and follows an import or an added card. Without it, products that
    the source has added since can match too.
    """
    if not current_sources():
        return 0
    has_match = exists().where(
        PriceMatch.workspace_id == workspace_id,
        PriceMatch.variant_id == CardVariant.id,
        is_current(),
        *([] if only_new else [PriceMatch.is_manual]),
    )
    owned = exists().where(held_by(workspace_id), OwnedCard.variant_id == CardVariant.id)
    variants = session.scalars(
        select(CardVariant)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .where(owned, ~has_match)
    ).all()
    if not variants:
        return 0
    by_source: dict[str, list[CardVariant]] = {}
    for variant in variants:
        by_source.setdefault(source_of(variant) or "", []).append(variant)
    now, chosen = utcnow(), _choices(session, workspace_id, variants)
    rows = []
    for provider, group in by_source.items():
        for variant_id, (match, possible) in _find(session, provider, group).items():
            is_chosen = (variant_id, provider) in chosen
            if is_chosen:
                # From an earlier time in which this source was in use.
                product_id = chosen[variant_id, provider]
                status = _chosen_status(product_id)
            else:
                product_id = None if match.product is None else possible[match.product].id
                status = _status(match)
            rows.append(
                {
                    "workspace_id": workspace_id,
                    "variant_id": variant_id,
                    "provider": provider,
                    "status": status,
                    "product_id": product_id,
                    "is_manual": is_chosen,
                    "updated_at": now,
                }
            )
    statement = insert(PriceMatch)
    session.execute(
        statement.on_conflict_do_update(
            index_elements=["workspace_id", "variant_id"],
            set_={
                name: statement.excluded[name]
                for name in ("provider", "status", "product_id", "is_manual", "updated_at")
            },
            # What a person chose in a source that is off now no longer helps.
            where=or_(~PriceMatch.is_manual, ~is_current()),
        ),
        rows,
    )
    return len(rows)


def _choices(
    session: Session, workspace_id: UUID, variants: Sequence[CardVariant]
) -> dict[tuple[UUID, str], UUID | None]:
    rows = session.scalars(
        select(PriceChoice).where(
            PriceChoice.workspace_id == workspace_id,
            one_of(PriceChoice.variant_id, [variant.id for variant in variants]),
        )
    )
    return {(row.variant_id, row.provider): row.product_id for row in rows}


def _chosen_status(product_id: UUID | None) -> str:
    return "none" if product_id is None else "confirmed"


def find_products(
    session: Session, provider: str, variants: Sequence[CardVariant]
) -> dict[UUID, tuple[Decimal, str]]:
    """The price of each printing at a source, also one that is not in use. Sure matches only."""
    found = {
        variant_id: possible[match.product]
        for variant_id, (match, possible) in _find(session, provider, variants).items()
        if match.product is not None
    }
    return _prices(found)


def priced_products(
    session: Session, workspace_id: UUID, variant_ids: Sequence[UUID]
) -> dict[UUID, tuple[Decimal, str]]:
    """The price of each printing at the source in use."""
    rows = session.execute(
        select(PriceMatch.variant_id, PriceProduct)
        .join(PriceMatch.product)
        .where(
            PriceMatch.workspace_id == workspace_id,
            one_of(PriceMatch.variant_id, variant_ids),
            is_current(),
        )
    )
    return _prices({row[0]: row[1] for row in rows})


def _prices(found: dict[UUID, PriceProduct]) -> dict[UUID, tuple[Decimal, str]]:
    return {
        variant_id: (item.amount, item.currency)
        for variant_id, item in found.items()
        if item.amount and item.currency
    }


def _status(match: Match) -> str:
    if match.product is not None:
        return "automatic"
    return "review" if match.candidates else "none"


def last_seen(session: Session, provider: str) -> datetime | None:
    """When a sync of this source last brought anything."""
    return session.scalar(
        select(func.max(PriceProduct.seen_at)).where(PriceProduct.provider == provider)
    )


def silent_markets(
    session: Session, provider: str, now: datetime
) -> dict[tuple[str, str], datetime]:
    """The games and languages whose prices stopped, although others of the source may go on."""
    newest = func.max(PriceProduct.seen_at)
    rows = session.execute(
        select(PriceProduct.game_slug, PriceProduct.language, newest)
        .where(PriceProduct.provider == provider)
        .group_by(PriceProduct.game_slug, PriceProduct.language)
        .having(newest < now - SILENT_AFTER)
    )
    return {(game, language): seen for game, language, seen in rows}


def count_products(session: Session, provider: str) -> int:
    return session.scalars(
        select(func.count()).select_from(PriceProduct).where(PriceProduct.provider == provider)
    ).one()


@dataclass(frozen=True)
class Coverage:
    game: str
    language: str
    copies: int
    priced: int
    review: int


def coverage(session: Session, actor: Actor) -> list[Coverage]:
    """How many ungraded copies have a price, the largest group first."""
    if not current_sources():
        return []
    copies = func.count()
    rows = session.execute(
        select(
            Game.name,
            CardVariant.language,
            copies,
            func.count(PriceProduct.amount),
            copies.filter(PriceMatch.status == "review"),
        )
        .select_from(OwnedCard)
        .join(OwnedCard.variant)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .join(Game, Game.slug == CardSet.game_slug)
        .outerjoin(PriceMatch, is_match_of_copy())
        .outerjoin(PriceMatch.product)
        .where(held_by(actor.workspace_id), OwnedCard.grading_company.is_(None))
        .group_by(Game.name, CardVariant.language)
        .order_by(copies.desc(), Game.name, CardVariant.language)
    )
    return [Coverage(*row) for row in rows]


def is_current() -> ColumnElement[bool]:
    # `in_` does not work where many rows are written at once.
    return one_of(PriceMatch.provider, current_sources())


def is_match_of_copy() -> ColumnElement[bool]:
    """Join condition from a physical copy to its match."""
    return and_(
        PriceMatch.workspace_id == OwnedCard.workspace_id,
        PriceMatch.variant_id == OwnedCard.variant_id,
        is_current(),
    )


def matches(
    session: Session, actor: Actor, variant_ids: Sequence[UUID]
) -> dict[UUID, tuple[PriceMatch, PriceProduct | None]]:
    rows = session.execute(
        select(PriceMatch, PriceProduct)
        .outerjoin(PriceMatch.product)
        .where(
            PriceMatch.workspace_id == actor.workspace_id,
            one_of(PriceMatch.variant_id, variant_ids),
            is_current(),
        )
    )
    return {row[0].variant_id: (row[0], row[1]) for row in rows}


@dataclass(frozen=True)
class PriceDetails:
    provider: str | None
    match: PriceMatch | None
    product: PriceProduct | None
    history: Sequence[PriceSnapshot]
    candidates: list[PriceProduct]


def details(session: Session, actor: Actor, variant: CardVariant) -> PriceDetails:
    match, product = matches(session, actor, [variant.id]).get(variant.id, (None, None))
    provider = match.provider if match else source_of(variant)
    if provider is None:
        return PriceDetails(None, None, None, [], [])
    history = (
        session.scalars(
            select(PriceSnapshot)
            .where(PriceSnapshot.product_id == product.id)
            .order_by(PriceSnapshot.observed_at)
        ).all()
        if product
        else []
    )
    found, possible = _find(session, provider, [variant])[variant.id]
    order = ([] if found.product is None else [found.product]) + list(found.candidates)
    return PriceDetails(provider, match, product, history, [possible[index] for index in order])


def choose(session: Session, actor: Actor, variant: CardVariant, product_id: UUID | None) -> None:
    """A person says which product this is, or that none of them is."""
    actor.require_editor()
    provider = source_of(variant)
    if provider is None:
        raise NoPriceSourceError
    if product_id is not None:
        product = session.get(PriceProduct, product_id)
        if (
            product is None
            or product.provider != provider
            or product.game_slug != variant.definition.card_set.game_slug
            or product.language != variant.language
            or product.kind != variant.definition.kind
        ):
            raise WrongProductError
    values = {
        "provider": provider,
        "status": _chosen_status(product_id),
        "product_id": product_id,
        "is_manual": True,
        "updated_at": utcnow(),
    }
    session.execute(
        insert(PriceMatch)
        .values(workspace_id=actor.workspace_id, variant_id=variant.id, **values)
        .on_conflict_do_update(index_elements=["workspace_id", "variant_id"], set_=values)
    )
    session.execute(
        insert(PriceChoice)
        .values(
            workspace_id=actor.workspace_id,
            variant_id=variant.id,
            provider=provider,
            product_id=product_id,
        )
        .on_conflict_do_update(
            index_elements=["workspace_id", "variant_id", "provider"],
            set_={"product_id": product_id},
        )
    )
    audit.record(
        session,
        "price.matched",
        actor_user_id=actor.user.id,
        subject_type="card_variant",
        subject_id=variant.id,
        details={"provider": provider, "product_id": product_id and str(product_id)},
    )


def purge(session: Session, provider: str) -> int:
    """Remove everything that came from one source, for when its licence ends."""
    removed = session.execute(
        delete(PriceProduct).where(PriceProduct.provider == provider).returning(PriceProduct.id)
    ).all()
    for job in (SYNC_JOB, HISTORY_JOB):
        forget_runs(session, job, f"{provider}:")
    audit.record(
        session, "provider.purged", details={"provider": provider, "products": len(removed)}
    )
    return len(removed)
