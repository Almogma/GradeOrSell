"""Looks through whole sets for printings that could be worth buying, a few requests an hour.

A set's list already says what a PSA 10 of each printing is worth, about sixty in one request.
Only those that would bring enough with a 10 are asked about one by one.
"""

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from itertools import chain, zip_longest
from typing import Any
from uuid import UUID

import structlog
from redis import Redis
from sqlalchemy import ColumnElement, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, contains_eager, joinedload

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.modules.buying import collect_offers, facts
from gradeorsell.modules.buying.models import MarketCard, MarketSet
from gradeorsell.modules.buying.rules import Second, estimated, promise
from gradeorsell.modules.catalog.games import BY_SLUG
from gradeorsell.modules.catalog.naming import is_artwork
from gradeorsell.modules.graded_sales import matching, promos, service
from gradeorsell.modules.graded_sales.budget import Budget, SpentError
from gradeorsell.modules.graded_sales.set_lists import Found, NamedSet
from gradeorsell.modules.graded_sales.source import (
    Grade,
    Known,
    KnownSet,
    Listed,
    SalesSource,
    Sold,
)
from gradeorsell.modules.grading.fees import PSA
from gradeorsell.modules.grading.scenario import RETURN_SHIPPING, SELLING_RATE, SENDING
from gradeorsell.modules.identity.service import Actor, owner_of, workspace_ids
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.market_sales import service as market_sales
from gradeorsell.modules.market_sales.checking import Checked
from gradeorsell.modules.market_sales.source import Transaction
from gradeorsell.modules.marketplaces.client import SourceUnavailableError
from gradeorsell.modules.marketplaces.registry import near_mint_source
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct

log = structlog.get_logger("gradeorsell.buying")

JOB = "buying.collect"
GAMES = "one-piece", "pokemon"
PROMO_SETS = tuple(name for game in GAMES if (name := BY_SLUG[game].promo_set))
"""No sets, but cards of a hundred occasions. The grading company has a list for each."""
YEARS = 6
"""Sets that came out in this time are looked through."""
LEAST_PRICE = Decimal(3)
"""Of a raw copy, in dollars. Below it, the fee decides everything."""
LEAST_PROMISE = Decimal("0.4")
"""A bit less than the smallest gain that the page offers, because it is an estimate."""
FEWEST = 5
"""Printings at such prices that make reading a set worth it."""
READ_AGAIN = timedelta(days=14)
ASK_AGAIN = timedelta(days=7)
WATCHED_AGAIN = timedelta(hours=20)
MOST_WATCHED = 100
"""Asked about every day, of all watched ones together. The others take their turn."""
SETTLED = timedelta(days=60)
"""After its release, a set has the first copies back from the grading company. Collections of odds
and ends, whose day the price source does not know, get the day of today and wait forever."""
MOST_FAILURES = 3
GRADING = PSA.levels[0].fee + SENDING + RETURN_SHIPPING
"""The least that grading costs. It only decides what is asked about, and no result."""


def collect(redis: Redis, wanted: Sequence[UUID] = (), watched: Sequence[UUID] = ()) -> str:
    kind = service.source_in_use()
    if kind is None:
        return "no source is on"
    with kind() as source:
        budget = service.budget_for_buying(redis, kind)
        # A few requests. What is on offer now is what somebody could buy today.
        collect_offers.refresh(source, budget, redis, GAMES)
        return run(source, budget, [*collect_offers.to_look_up(), *wanted], watched)


def run(
    source: SalesSource,
    budget: Budget,
    wanted: Sequence[UUID] = (),
    watched: Sequence[UUID] = (),
) -> str:
    """Every answer is saved on its own, so it can stop anywhere.

    Sets come first: one request shows about sixty printings with an estimate. `wanted` are
    products that other pages want to know the sales of, the most important first. `watched` are
    those that somebody waits for a price of. The first are asked about every day, before all
    others.
    """
    sets = cards = failures = 0
    _forget_reading_of_others(source.key)
    try:
        for named in chain(sets_to_read(utcnow()), sets_of([*watched, *wanted], utcnow())):
            if failures >= MOST_FAILURES:
                break
            try:
                found = service.read_list(source, budget, named)
                store_set(source.key, named, found, utcnow())
                # One that the source does not have cost a single request.
                sets += found.key is not None
            except SourceUnavailableError as error:
                log.warning("market_set_failed", card_set=named.name, error=str(error))
                failures += 1
            except SpentError:
                # Too few are left for a whole list, and often enough for some printings.
                break
        if failures < MOST_FAILURES:
            packs, failed = _read_promos(source, budget)
            sets += packs
            failures += failed
        forget_contradicted(source.key)
        link_owned_promos(source.key)
        now = utcnow()
        asked = chain(
            cards_of(watched[:MOST_WATCHED], now, WATCHED_AGAIN),
            _in_turn(cards_to_ask(now), cards_of([*watched, *wanted], now)),
        )
        for product_id, entry in dict(asked).items():
            if failures >= MOST_FAILURES:
                break
            try:
                known = service.ask_about(source, budget, entry)
                failures = 0
            except SourceUnavailableError as error:
                log.warning("market_card_failed", error=str(error))
                failures += 1
                continue
            _save(source.key, product_id, known, utcnow())
            cards += 1
    except SpentError:
        # The next hour goes on.
        pass
    if failures >= MOST_FAILURES or (failures and not sets and not cards):
        raise SourceUnavailableError("the source does not answer")
    return f"{sets} sets, {cards} cards"


def _in_turn(*lists: Iterable[tuple[UUID, Listed]]) -> Iterable[tuple[UUID, Listed]]:
    """One of each at a time, so that no list waits for the end of another. Each card once."""
    return dict(filter(None, chain.from_iterable(zip_longest(*lists)))).items()


def _forget_reading_of_others(provider: str) -> None:
    """When another source takes over, it reads every set again. Until then the list stays."""
    with session_scope() as session:
        providers = set(session.scalars(select(MarketCard.provider).distinct()))
        if providers and provider not in providers:
            session.execute(delete(MarketSet))


def sets_to_read(now: datetime) -> list[NamedSet]:
    """One of each game in turn, the newest sets first: these are traded the most."""
    by_kind: dict[tuple[str, str], list[NamedSet]] = {}
    is_a_set = PriceProduct.set_name.not_in(PROMO_SETS)
    for found in _due(now, *looked_at(now.date()), is_a_set, fewest=FEWEST):
        by_kind.setdefault((found.game, found.language), []).append(found)
    in_turn = chain.from_iterable(zip_longest(*(by_kind[kind] for kind in sorted(by_kind))))
    return [found for found in in_turn if found]


def sets_of(products: Collection[UUID], now: datetime) -> list[NamedSet]:
    """The sets of these products that were not read lately. They can be older than the others."""
    if not products:
        return []
    return _due(
        now, PriceProduct.id.in_(products), PriceProduct.set_name.not_in(PROMO_SETS), fewest=1
    )


def _due(now: datetime, *kind: ColumnElement[bool], fewest: int) -> list[NamedSet]:
    known, source = MarketSet, service.source_in_use()
    with session_scope() as session:
        rows = session.execute(
            select(PriceProduct.game_slug, PriceProduct.language, PriceProduct.set_name)
            .outerjoin(
                known,
                (known.game_slug == PriceProduct.game_slug)
                & (known.language == PriceProduct.language)
                & (known.set_name == PriceProduct.set_name),
            )
            .where(
                *kind,
                or_(known.read_at.is_(None), known.read_at < now - READ_AGAIN),
            )
            .group_by(
                PriceProduct.game_slug,
                PriceProduct.language,
                PriceProduct.set_name,
                known.read_at,
            )
            .having(func.count() >= fewest)
            # What was never read comes before what is read again.
            .order_by(
                known.read_at.asc().nulls_first(),
                func.max(PriceProduct.released_on).desc(),
                PriceProduct.set_name,
            )
        ).all()
    return [
        NamedSet(language, name, game)
        for game, language, name in rows
        if source and source.has_lists_of(game, language)
    ]


def _price_source() -> str:
    """Empty when none is on that has such prices. No product has that."""
    return near_mint_source(get_settings()) or ""


def looked_at(today: date) -> tuple[ColumnElement[bool], ...]:
    """The raw printings that this is about, whether or not they were found at the source."""
    return (
        PriceProduct.provider == _price_source(),
        PriceProduct.kind == "card",
        PriceProduct.number != "",
        PriceProduct.game_slug.in_(GAMES),
        PriceProduct.released_on.between(
            today - timedelta(days=round(365.25 * YEARS)), today - SETTLED
        ),
        PriceProduct.amount >= LEAST_PRICE,
        PriceProduct.currency == PSA.currency,
    )


def store_set(provider: str, wanted: NamedSet, found: Found, now: datetime) -> None:
    """Keep the printings that are surely one entry. The others are never guessed."""
    with session_scope() as session:
        products = session.scalars(select(PriceProduct).where(*_of_set(wanted))).all()
        entries = matches(products, found.entries)
        gone = [product.id for product in products if product.id not in entries]
        if found.key and not found.entries:
            # The set is there and its list is empty. What was found before is better than that.
            log.warning("market_set_empty", card_set=wanted.name)
            _mark_read(session, wanted, found.key, now)
            return
        session.execute(delete(MarketCard).where(MarketCard.product_id.in_(gone)))
        _store_cards(session, provider, entries)
        _mark_read(session, wanted, found.key, now)


def _mark_read(session: Session, wanted: NamedSet, external_key: str | None, now: datetime) -> None:
    values = {"external_key": external_key, "read_at": now}
    key = {"game_slug": wanted.game, "language": wanted.language, "set_name": wanted.name}
    session.execute(
        insert(MarketSet)
        .values(**key, **values)
        .on_conflict_do_update(index_elements=list(key), set_=values)
    )


def _read_promos(source: SalesSource, budget: Budget) -> tuple[int, int]:
    """The packs in which promotional cards were given out. Return how many were read, and failed.

    Each pack is saved on its own, so the next hour goes on where the budget ended.
    """
    read = failed = 0
    try:
        for wanted in promo_sets_to_read(utcnow()):
            directory = service.read_directory(source, budget, wanted.game, wanted.language)
            is_complete = True
            for pack in _packs_to_read(wanted, directory, utcnow()):
                try:
                    found = service.read_known_list(source, budget, pack, wanted.language)
                except SourceUnavailableError as error:
                    log.warning("market_pack_failed", pack=pack.name, error=str(error))
                    failed += 1
                    is_complete = False
                    if failed >= MOST_FAILURES:
                        return read, failed
                    continue
                store_pack(source.key, wanted, pack, found, utcnow())
                read += 1
            if is_complete:
                with session_scope() as session:
                    _mark_read(session, wanted, None, utcnow())
    except SourceUnavailableError as error:
        log.warning("market_directory_failed", error=str(error))
        failed += 1
    except SpentError:
        # What is left may do for some printings.
        pass
    return read, failed


def promo_sets_to_read(now: datetime) -> list[NamedSet]:
    """Those whose packs were not all read in the last weeks."""
    return sorted(
        _due(now, *looked_at(now.date()), PriceProduct.set_name.in_(PROMO_SETS), fewest=1),
        key=lambda found: (found.game, found.language),
    )


def _packs_to_read(
    wanted: NamedSet, directory: Iterable[KnownSet], now: datetime
) -> list[KnownSet]:
    """The packs that can have a card worth looking at, what was never read first."""
    with session_scope() as session:
        products = session.scalars(
            select(PriceProduct).where(*looked_at(now.date()), *_of_set(wanted))
        ).all()
        read_at = {
            row.external_key: row.read_at
            for row in session.scalars(
                select(MarketSet).where(
                    MarketSet.game_slug == wanted.game, MarketSet.language == wanted.language
                )
            )
        }
        packs = promos.packs_for([_promo(product) for product in products], directory)
    due = [
        pack for pack in packs if pack.key not in read_at or read_at[pack.key] < now - READ_AGAIN
    ]
    return sorted(due, key=lambda pack: (pack.key in read_at, -pack.year, pack.name))


def store_pack(
    provider: str, wanted: NamedSet, pack: KnownSet, found: Found, now: datetime
) -> None:
    """Like `store_set`, for some of the cards of a set."""
    with session_scope() as session:
        products = session.scalars(select(PriceProduct).where(*_of_set(wanted))).all()
        entries = promos.match([_promo(product) for product in products], pack, found.entries)
        # An entry that is no longer sure. Those of other packs are not on this list.
        gone = [
            card.product_id
            for card in session.scalars(
                select(MarketCard).where(
                    MarketCard.product_id.in_([product.id for product in products])
                )
            )
            if card.entry["set_name"] == pack.name and card.product_id not in entries
        ]
        session.execute(delete(MarketCard).where(MarketCard.product_id.in_(gone)))
        _store_cards(session, provider, entries)
        name = f"{wanted.name}: {pack.name}"
        _mark_read(session, NamedSet(wanted.language, name, wanted.game), pack.key, now)


def forget_contradicted(provider: str) -> None:
    """Entries that were taken before `promos.is_contradicted` was asked. It costs no request."""
    with session_scope() as session:
        cards = session.scalars(
            select(MarketCard)
            .join(MarketCard.product)
            .where(MarketCard.provider == provider, PriceProduct.set_name.in_(PROMO_SETS))
            .options(joinedload(MarketCard.product))
        ).all()
        wrong = {
            card.product_id
            for card in cards
            if promos.is_contradicted(_promo(card.product).occasion, Listed(**card.entry))
        }
    if not wrong:
        return
    _for_owned_promos(provider, service.unlink, MarketCard.product_id.in_(wrong))
    with session_scope() as session:
        session.execute(delete(MarketCard).where(MarketCard.product_id.in_(wrong)))


def link_owned_promos(provider: str) -> None:
    """An owned promotional card is what its product is. So nobody has to search for it again."""
    _for_owned_promos(provider, service.link_known)


def _for_owned_promos(
    provider: str,
    use: Callable[[Session, str, Actor, Mapping[UUID, Listed]], None],
    *only: ColumnElement[bool],
) -> None:
    with session_scope() as session:
        workspaces = workspace_ids(session)
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            rows = session.execute(
                select(PriceMatch.variant_id, MarketCard.entry)
                .join(PriceProduct, PriceProduct.id == PriceMatch.product_id)
                .join(MarketCard, MarketCard.product_id == PriceProduct.id)
                .where(
                    PriceMatch.workspace_id == workspace_id,
                    pricing.is_current(),
                    MarketCard.provider == provider,
                    PriceMatch.variant_id.in_(
                        select(OwnedCard.variant_id).where(held_by(workspace_id))
                    ),
                    PriceProduct.set_name.in_(PROMO_SETS),
                    *only,
                )
            )
            entries = {variant_id: Listed(**entry) for variant_id, entry in rows}
            use(session, provider, owner_of(session, workspace_id), entries)


def _of_set(wanted: NamedSet) -> tuple[ColumnElement[bool], ...]:
    return (
        PriceProduct.provider == _price_source(),
        PriceProduct.kind == "card",
        PriceProduct.game_slug == wanted.game,
        PriceProduct.language == wanted.language,
        PriceProduct.set_name == wanted.name,
    )


def _promo(product: PriceProduct) -> promos.Promo[UUID]:
    printing = pricing.listed_printing(product)
    return promos.Promo(
        product.id, printing.name, printing.number, promos.occasion_of(*sorted(printing.details))
    )


def released_on(product: PriceProduct, entry: Mapping[str, Any]) -> date | None:
    """The price source has one day for all promotional cards, which is that of the first."""
    if product.set_name not in PROMO_SETS:
        return product.released_on
    day = entry.get("released_on")
    return date.fromisoformat(day) if day else None


def matches(products: Iterable[PriceProduct], listed: Sequence[Listed]) -> dict[UUID, Listed]:
    found: dict[UUID, Listed] = {}
    taken: dict[str, list[UUID]] = {}
    for product in products:
        if entry := matching.find_in_list(_wanted(product), listed).chosen:
            found[product.id] = entry
            taken.setdefault(entry.external_id, []).append(product.id)
    # Two of our printings on one entry: at least one of them is wrong.
    for several in taken.values():
        if len(several) > 1:
            for product_id in several:
                del found[product_id]
    return found


def _wanted(product: PriceProduct) -> matching.Wanted:
    printing = pricing.listed_printing(product)
    is_treasure = product.rarity == "TR" and "tr" not in printing.details
    edition = "1st Edition" if "1st edition" in product.finish.casefold() else ""
    return matching.Wanted(
        name=printing.name,
        number=printing.number,
        set_name=printing.set_name,
        language=printing.language,
        artwork=", ".join(sorted(filter(is_artwork, printing.details))),
        detail=", ".join(
            [
                *sorted(d for d in printing.details if not is_artwork(d)),
                *(["TR"] if is_treasure else []),
            ]
        ),
        finish=product.finish.removeprefix("1st Edition ").strip(),
        edition=edition,
        is_reprint=printing.is_reprint,
        shares_number=BY_SLUG[product.game_slug].shares_numbers,
    )


def _store_cards(session: Session, provider: str, entries: dict[UUID, Listed]) -> None:
    if not entries:
        return
    before = {
        card.product_id: (card.provider, card.entry["external_id"])
        for card in session.scalars(select(MarketCard).where(MarketCard.product_id.in_(entries)))
    }
    # The answers were about another card.
    changed = [
        product_id
        for product_id, entry in entries.items()
        if before.get(product_id, (provider, entry.external_id)) != (provider, entry.external_id)
    ]
    session.execute(delete(MarketCard).where(MarketCard.product_id.in_(changed)))
    new = insert(MarketCard)
    session.execute(
        new.on_conflict_do_update(
            index_elements=["product_id"],
            set_={name: new.excluded[name] for name in ("entry", "ten_estimate")},
        ),
        [
            {
                "product_id": product_id,
                "provider": provider,
                "entry": facts.entry_to_store(entry),
                "ten_estimate": _amount(entry.ten_estimate),
            }
            for product_id, entry in entries.items()
        ],
    )


def _amount(text: str) -> Decimal | None:
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def cards_to_ask(now: datetime) -> list[tuple[UUID, Listed]]:
    """The most promising ones first, then again those whose answers are a week old. The games take
    turns: by the promise alone, one of them would wait for the whole other one."""
    # An answer from before these were kept. Nothing holds its price, so it is never sure.
    has_no_months = ~MarketCard.facts.has_key("months")
    with session_scope() as session:
        cards = _in_question(
            session,
            now,
            or_(
                MarketCard.checked_at.is_(None),
                MarketCard.checked_at < now - ASK_AGAIN,
                has_no_months,
            ),
        )
        seconds = seconds_of(session, [card.product for card in cards], now)
        able = []
        for card in cards:
            expected = _promise(card, seconds.get(card.product_id))
            if expected >= LEAST_PROMISE:
                able.append((card, expected))
        able.sort(key=lambda item: (-item[1], item[0].product_id))
        queues: dict[tuple[bool, str], list[tuple[UUID, Listed]]] = {}
        for card, _ in able:
            is_again = card.facts is not None and "months" in card.facts
            queues.setdefault((is_again, card.product.game_slug), []).append(
                (card.product_id, Listed(**card.entry))
            )
    return [
        item
        for is_again in (False, True)
        for item in _in_turn(*(queues.get((is_again, game), []) for game in GAMES))
    ]


def to_confirm() -> list[UUID]:
    """Cards whose price of a 10 another source should be asked about, the most promising first.

    Also those that it lowered before, because its answers change too.
    """
    with session_scope() as session:
        able = [(_promise(card, None), card.product_id) for card in _in_question(session, utcnow())]
    able = [item for item in able if item[0] >= LEAST_PROMISE]
    return [product_id for _, product_id in sorted(able, key=lambda item: (-item[0], item[1]))]


def seconds_of(
    session: Session, products: Iterable[PriceProduct], now: datetime
) -> dict[UUID, Second]:
    """What another source says that a 10 of these sells for, in dollars."""
    return {
        product_id: Second(found.value, found.sales, found.days, found.source)
        for product_id, found in medians.tens_of(session, products, now).items()
    }


def _in_question(
    session: Session, now: datetime, *only: ColumnElement[bool]
) -> Sequence[MarketCard]:
    """With an estimate and a price."""
    source = service.source_in_use()
    return session.scalars(
        select(MarketCard)
        .join(MarketCard.product)
        .options(contains_eager(MarketCard.product))
        .where(
            *looked_at(now.date()),
            MarketCard.ten_estimate.is_not(None),
            PriceProduct.amount.is_not(None),
            MarketCard.provider == (source.key if source else ""),
            *only,
        )
    ).all()


def _promise(card: MarketCard, second: Second | None) -> Decimal:
    price, ten = card.product.amount, card.ten_estimate
    if price is None or ten is None:
        return Decimal("-Infinity")
    return promise(price, estimated(ten, second).value, GRADING, SELLING_RATE)


def cards_of(
    products: Sequence[UUID], now: datetime, again: timedelta | None = None
) -> list[tuple[UUID, Listed]]:
    """Of these, in their order, those whose sales nobody asked about lately."""
    if not products:
        return []
    source = service.source_in_use()
    with session_scope() as session:
        cards = {
            card.product_id: Listed(**card.entry)
            for card in session.scalars(
                select(MarketCard).where(
                    MarketCard.product_id.in_(products),
                    MarketCard.provider == (source.key if source else ""),
                    or_(
                        MarketCard.checked_at.is_(None),
                        MarketCard.checked_at < now - (again or ASK_AGAIN),
                    ),
                )
            )
        }
    # Without an address nobody has sold it.
    return [(key, cards[key]) for key in products if key in cards and cards[key].url]


def _save(provider: str, product_id: UUID, known: Known, now: datetime) -> None:
    with session_scope() as session:
        if card := session.get(MarketCard, product_id):
            card.facts, card.checked_at = facts.to_store(known), now
            market_sales.keep(
                session,
                provider,
                [
                    Checked(_transaction(sale, grade), product_id, None)
                    for grade, sales in known.sold.items()
                    for sale in sales
                ],
                now,
            )


def _transaction(sale: Sold, grade: Grade) -> Transaction:
    """With the marketplace, the day and the address, which `facts` does not keep."""
    return Transaction(
        external_id=sale.url,
        marketplace=sale.marketplace,
        sold_on=sale.sold_on,
        price=sale.amount,
        currency=sale.currency,
        title="",
        url=sale.url,
        grading_company=PSA.company,
        grade=Decimal(grade),
    )


def purge() -> None:
    """For when the source may no longer be used."""
    with session_scope() as session:
        session.execute(delete(MarketCard))
        session.execute(delete(MarketSet))
