"""Fetch a source's prices and keep every change. Runs in the worker."""

from collections.abc import Collection, Iterable, Iterator
from datetime import datetime, timedelta
from decimal import Decimal
from typing import cast

from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.ids import uuid7
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.identity.service import workspace_ids
from gradeorsell.modules.marketplaces.plausible import (
    MANY_TIMES,
    Comparison,
    ImplausibleAnswerError,
    Price,
    has_lost_most,
)
from gradeorsell.modules.marketplaces.provider import ListedProduct, PriceProvider
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.history import has_products
from gradeorsell.modules.pricing.matching import card_key, number_key
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot
from gradeorsell.modules.pricing.service import SYNC_JOB, match_cards
from gradeorsell.modules.system.jobs import forget_runs, run_once

# A card with a code for the online game is in every pack, and belongs to no set.
NOT_COLLECTED = {"Code Card"}
LISTED_LATELY = timedelta(days=30)
HELD_FOR = timedelta(days=3)
"""Prices that a source keeps giving for so long are taken, if the rest of its answer is right."""
FORGOTTEN = timedelta(days=30)
_HELD = "pricing:held:{}"
"""By product: since when its price is held back, and what the source said then."""
GIVE_UP = 1000
"""Prices that cannot be right, after which nobody asks a broken source for the rest."""


def ask_version(provider: PriceProvider) -> str:
    """Whether the source has something new. When it does not answer, its state shows that.

    One run for each source, replaced each time: nobody needs a list of questions asked.
    """
    key = f"{provider.key}:version"
    found = ""

    def ask(_: Session) -> str:
        nonlocal found
        found = provider.version()
        return "answered"

    with session_scope() as session:
        forget_runs(session, SYNC_JOB, key)
    run_once(SYNC_JOB, key, ask)
    return found


def sync(provider: PriceProvider, part: str, *, is_trusted: bool = False) -> str:
    """Safe to repeat and to interrupt: each batch is saved on its own.

    An answer that cannot be right is refused, and what is here stays. `is_trusted` is for a
    person who looked at the source and knows that it is right.
    """
    started, products, changes = utcnow(), 0, 0
    markets: set[tuple[str, str]] = set()
    batches = provider.products(part)
    held_back: list[str] = []
    if not is_trusted:
        batches = _plausible(provider.key, part, batches, held_back)
    for batch in batches:
        with session_scope() as session:
            changes += save(session, provider.key, batch, seen_at=utcnow())
        products += len(batch)
        markets |= {(product.game, product.language) for product in batch}
    if not is_trusted:
        _check_whole(provider.key, part, markets, started)
    found = f"{products} products, {changes} price changes"
    return f"{found}, {len(held_back)} sets held back: {held_back[0]}" if held_back else found


def _check_whole(provider: str, part: str, markets: set[tuple[str, str]], since: datetime) -> None:
    """An answer that breaks off is not wrong, so it stays. But the part is not done: it fails, is
    asked for again, and what is missing gets old and is left out."""
    with session_scope() as session:
        listed, seen = session.execute(
            select(func.count(), func.count().filter(PriceProduct.seen_at >= since)).where(
                PriceProduct.provider == provider,
                tuple_(PriceProduct.game_slug, PriceProduct.language).in_(markets),
                PriceProduct.amount.is_not(None),
                PriceProduct.seen_at >= since - LISTED_LATELY,
            )
        ).one()
    if has_lost_most(listed, seen):
        raise ImplausibleAnswerError(f"{provider}, part {part}: {seen} of {listed} came")


type Batches = list[list[ListedProduct]]


def _plausible(
    provider: str, part: str, batches: Iterable[list[ListedProduct]], held_back: list[str]
) -> Iterator[list[ListedProduct]]:
    """The same batches, each only after enough prices were compared with those before.

    What cannot be right is held back, and the rest goes on: one set may not stop a whole game. It
    is compared again with the next answer, and `held_back` gets the reason. When most of all is
    like that, the source is broken, and only a person can say otherwise.
    """
    what = f"{provider}, part {part}"
    waiting: Batches = []
    held: list[tuple[str, Batches]] = []
    compared, is_empty, good, bad = Comparison(), True, 0, 0
    for batch in batches:
        is_empty = is_empty and not batch
        with session_scope() as session:
            before = _prices_of(session, provider, [product.external_id for product in batch])
        if not any(amount for amount, _ in before.values()):
            # Nothing to compare or to lose, as when a source is new. It need not wait.
            yield batch
            continue
        compared.add(before, ((product.external_id, _price(product)) for product in batch))
        waiting.append(batch)
        if not compared.is_enough:
            continue
        if fault := compared.fault:
            bad += compared.had
            held.append((fault, waiting))
        else:
            good += compared.had
            _forget_held(provider, waiting)
            yield from waiting
        # Before the end too, or the last set would count twice, and be saved with what is left.
        waiting, compared = [], Comparison()
        if bad >= GIVE_UP and bad > good:
            break
    if is_empty and _has_products(provider):
        raise ImplausibleAnswerError(f"{what}: no products")
    # The last ones are too few to judge alone, and still a part of the whole.
    if held and bad >= good + compared.had:
        raise ImplausibleAnswerError(f"{what}: {held[0][0]}")
    yield from waiting
    for fault, some in held:
        if _was_held_for_days(provider, some):
            _forget_held(provider, some)
            yield from some
        else:
            held_back.append(fault)


def _was_held_for_days(provider: str, batches: Batches) -> bool:
    """A mistake of the source is gone by then. What it still says days after it was first held back
    is the new price. The ranking leaves the cards out for a month anyway, because they jumped or
    fell.

    The day on which a card was last seen says nothing here: after an outage that is days ago for
    all of them, also when the first answer is wrong.
    """
    key, now = _HELD.format(provider), utcnow()
    prices = {product.external_id: _price(product)[0] for batch in batches for product in batch}
    kept = cast(list[str | None], get_redis().hmget(key, list(prices)))
    since = {}
    for (external_id, amount), entry in zip(prices.items(), kept, strict=True):
        day, _, said = (entry or "").partition(" ")
        is_same = bool(said) and _is_like(amount, Decimal(said))
        since[external_id] = (day, said) if is_same else (now.isoformat(), str(amount or 0))
    get_redis().hset(key, mapping={name: " ".join(entry) for name, entry in since.items()})
    get_redis().expire(key, FORGOTTEN)
    waited = sum(now - datetime.fromisoformat(day) >= HELD_FOR for day, _ in since.values())
    return waited * 2 > len(prices)


def _is_like(amount: Decimal | None, said: Decimal) -> bool:
    """Zero stands for no price."""
    if not amount or not said:
        return not amount and not said
    return said <= amount * MANY_TIMES and amount <= said * MANY_TIMES


def _forget_held(provider: str, batches: Batches) -> None:
    """Their prices are right, so another mistake waits from its own first day."""
    names = [product.external_id for batch in batches for product in batch]
    if names:
        get_redis().hdel(_HELD.format(provider), *names)


def _has_products(provider: str) -> bool:
    with session_scope() as session:
        return has_products(session, provider)


def _prices_of(session: Session, provider: str, external_ids: Collection[str]) -> dict[str, Price]:
    return {
        row.external_id: (row.amount, row.currency)
        for row in session.execute(
            select(PriceProduct.external_id, PriceProduct.amount, PriceProduct.currency).where(
                PriceProduct.provider == provider, PriceProduct.external_id.in_(external_ids)
            )
        )
    }


def save(
    session: Session, provider: str, batch: Iterable[ListedProduct], *, seen_at: datetime
) -> int:
    """Return how many prices are new or different."""
    listed = {product.external_id: product for product in batch}
    if not listed:
        return 0
    before = _prices_of(session, provider, listed)
    statement = insert(PriceProduct)
    fixed = {"id", "provider", "external_id", "sold", "sold_mixes_prints"}
    ids = {
        row.external_id: row.id
        for row in session.execute(
            statement.on_conflict_do_update(
                index_elements=["provider", "external_id"],
                set_={
                    column.name: statement.excluded[column.name]
                    for column in PriceProduct.__table__.columns
                    if column.name not in fixed
                },
            ).returning(PriceProduct.id, PriceProduct.external_id),
            [
                {"id": uuid7(), "provider": provider, "seen_at": seen_at, **_values(product)}
                for product in listed.values()
            ],
        )
    }
    changed = [
        {
            "product_id": ids[external_id],
            "observed_at": seen_at,
            "amount": product.quote.amount if product.quote else None,
            "currency": product.quote.currency if product.quote else None,
        }
        for external_id, product in listed.items()
        if _price(product) != before.get(external_id, (None, None))
    ]
    if changed:
        session.execute(insert(PriceSnapshot).on_conflict_do_nothing(), changed)
    return len(changed)


def _price(product: ListedProduct) -> Price:
    return (product.quote.amount, product.quote.currency) if product.quote else (None, None)


def _values(product: ListedProduct) -> dict[str, object]:
    return {
        "external_id": product.external_id,
        "game_slug": product.game,
        "kind": product.kind,
        "language": product.language,
        "set_code": product.set_code,
        "set_name": product.set_name,
        "name": product.name,
        "number": product.number,
        "number_key": number_key(product.kind, product.number, product.name),
        "rarity": product.rarity,
        "finish": product.finish,
        "url": product.url,
        "card_key": ""
        if product.kind != "card" or product.rarity in NOT_COLLECTED
        else card_key(product.number, split_name(product.name, product.number).name),
        "traits": dict(product.traits),
        "released_on": product.released_on,
        "picture_url": product.picture_url,
        "amount": product.quote.amount if product.quote else None,
        "low": product.quote.low if product.quote else None,
        "currency": product.quote.currency if product.quote else None,
    }


def match_all_workspaces() -> int:
    """New products and prices can match cards that had no match before."""
    with session_scope() as session:
        session.execute(select(func.refresh_price_statistics()))
        workspaces = workspace_ids(session)
        medians.count_sales(session, utcnow())
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            match_cards(session, workspace_id, only_new=False)
    return len(workspaces)
