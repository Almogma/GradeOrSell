"""Ranks all cards of the market once a day, from the prices that are here already."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from itertools import batched
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings
from gradeorsell.modules.intelligence import evidence
from gradeorsell.modules.intelligence.gates import HIGH_PLACE
from gradeorsell.modules.intelligence.heat import DAY, MONTH, QUARTER, WEEK, Moved, heats
from gradeorsell.modules.intelligence.identity import oddity_of, shown_on
from gradeorsell.modules.intelligence.integrity import FRESH, fault_of, price_fault
from gradeorsell.modules.intelligence.markets import MARKETS, Market
from gradeorsell.modules.intelligence.models import (
    MarketHeat,
    MarketRanking,
    MarketRecord,
    MarketSignal,
)
from gradeorsell.modules.intelligence.registry import MODELS
from gradeorsell.modules.intelligence.signals import (
    FOLLOWED,
    METHOD,
    OFFER_WEEKS,
    RANKED,
    Listing,
    Signal,
    left_out,
    rank,
)
from gradeorsell.modules.intelligence.valuation import Evidence
from gradeorsell.modules.intelligence.watching import COMPARED_WITHIN, FEWEST_HIGH, is_unusual
from gradeorsell.modules.marketplaces.registry import near_mint_source
from gradeorsell.modules.pricing import history
from gradeorsell.modules.pricing.models import PriceProduct

JOB = "intelligence.rank"
CENT = Decimal("0.01")
PART, KEPT_PART = Decimal("0.000001"), Decimal("0.0001")
LEAST_CONFIRMED = Decimal(20)
"""In dollars. Below it, costs eat what could be won."""


def refresh(session: Session, settings: Settings, now: datetime) -> str:
    """Replaces the ranking as a whole. The first one of a month is also kept."""
    source = near_mint_source(settings)
    # Several parts of a source can end at once, and each starts a ranking.
    session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:job, 0))"), {"job": JOB})
    # An earlier ranking may not outlive the source of its prices.
    session.execute(delete(MarketSignal))
    session.execute(delete(MarketHeat))
    if source is None:
        return "no source is on"
    ranked = 0
    for market in MARKETS:
        products = _products(session, source, market)
        rows = _rank(session, market, products, now)
        for some in batched(rows, 1000, strict=False):
            session.execute(insert(MarketSignal), list(some))
        _keep_first_of_month(session, market, rows, now)
        ranked += len(rows)
    session.execute(
        update(MarketRanking)
        .where(MarketRanking.ranked_on < now.date() - COMPARED_WITHIN)
        .values(high=None)
    )
    return f"{ranked} cards ranked"


def to_confirm(session: Session, settings: Settings) -> list[UUID]:
    """Cards whose price needs what others paid beside it: the ranked ones, and then the dear."""
    source = near_mint_source(settings)
    if source is None:
        return []
    ranked = session.scalars(
        select(MarketSignal.product_id).order_by(MarketSignal.score.desc(), MarketSignal.product_id)
    )
    others = (
        product
        for market in MARKETS
        for product in _products(session, source, market)
        if product.amount and product.amount >= LEAST_CONFIRMED
    )
    dear = sorted(others, key=lambda item: (-(item.amount or 0), item.id))
    return list(dict.fromkeys([*ranked, *(item.id for item in dear)]))


def newest_prices(session: Session, settings: Settings) -> str:
    """Changes when there are other prices to rank."""
    source = near_mint_source(settings)
    seen = session.scalar(
        select(func.max(PriceProduct.seen_at)).where(PriceProduct.provider == source)
    )
    return f"{seen:%Y-%m-%dT%H:%M}" if seen else "none"


@dataclass(frozen=True)
class Look:
    """What is known about some products now."""

    listings: list[Listing]
    earlier: Mapping[UUID, Mapping[int, Decimal]]
    """Prices so many days ago."""
    evidence: Mapping[UUID, Evidence]


def look_at(session: Session, products: Sequence[PriceProduct], now: datetime) -> Look:
    today = now.date()
    earlier = history.earlier_prices(session, products, [DAY, WEEK, MONTH, QUARTER], now)
    first = history.first_priced(session, products)
    moved = history.moved_on(session, products)
    lows = history.weekly_offers(session, products, today, OFFER_WEEKS)
    known = evidence.gather(session, products, moved, today)
    listings = [
        # Without a price of the past nobody can say how old a card is.
        replace(
            _listing(product, earlier.get(product.id, {}), first.get(product.id, today)),
            moved_on=moved.get(product.id),
            weekly_lows=lows.get(product.id, ()),
            second=evidence.second(known[product.id], today),
        )
        for product in products
    ]
    return Look(listings, earlier, known)


def _rank(
    session: Session, market: Market, products: Sequence[PriceProduct], now: datetime
) -> list[dict[str, Any]]:
    today = now.date()
    fresh = [item for item in products if today - item.seen_at.date() <= FRESH]
    history.keep_offers(session, fresh, today)
    look = look_at(session, products, now)
    listings, earlier = look.listings, look.earlier
    by_id = {product.id: product for product in products}
    rows = [
        _row(signal, by_id[UUID(str(signal.key))], earlier, now) for signal in rank(listings, today)
    ]
    _keep_heat(session, listings, earlier, today)
    for listing in listings:
        # Lists and alerts elsewhere rest on the same price.
        by_id[UUID(str(listing.key))].fault = fault_of(listing, today)
    reasons = Counter(reason for listing in listings if (reason := left_out(listing, today)))
    high = sorted(str(row["product_id"]) for row in rows if row["score"] >= HIGH_PLACE)
    found = {
        "ranked_on": today,
        "game_slug": market[0],
        "language": market[1],
        "method": METHOD,
        "priced_on": max((item.seen_at.date() for item in products), default=None),
        "considered": len(listings),
        "ranked": len(rows),
        "left_out": dict(reasons.most_common()),
        "high": high,
        **_against_earlier(session, market, today, set(high), len(rows)),
        "created_at": now,
    }
    session.execute(
        insert(MarketRanking)
        .values(found)
        .on_conflict_do_update(index_elements=["ranked_on", "game_slug", "language"], set_=found)
    )
    return rows


def _against_earlier(
    session: Session, market: Market, today: date, high: set[str], count: int
) -> dict[str, Any]:
    """The newest ranking of an earlier day, not of this one: prices that come twice on a day would
    make a sudden change look usual the second time."""
    before = session.scalar(
        select(MarketRanking)
        .where(
            MarketRanking.game_slug == market[0],
            MarketRanking.language == market[1],
            MarketRanking.method == METHOD,
            MarketRanking.ranked_on < today,
            MarketRanking.ranked_on >= today - COMPARED_WITHIN,
        )
        .order_by(MarketRanking.ranked_on.desc())
        .limit(1)
    )
    if before is None or before.high is None or len(before.high) < FEWEST_HIGH:
        return {"kept": None, "compared_on": None, "is_unusual": False}
    kept = Decimal(len(high & set(before.high))) / len(before.high)
    return {
        "kept": kept.quantize(KEPT_PART),
        "compared_on": before.ranked_on,
        "is_unusual": is_unusual(kept, count, before.ranked),
    }


def unusual_markets(session: Session) -> set[Market]:
    """Whose newest ranking changed more than any did in the past."""
    newest: dict[Market, bool] = {}
    for game, language, is_odd in session.execute(
        select(MarketRanking.game_slug, MarketRanking.language, MarketRanking.is_unusual).order_by(
            MarketRanking.ranked_on
        )
    ):
        newest[game, language] = is_odd
    return {market for market, is_odd in newest.items() if is_odd}


def _keep_heat(
    session: Session,
    listings: Sequence[Listing],
    earlier: Mapping[UUID, Mapping[int, Decimal]],
    today: date,
) -> None:
    """Of all cards whose price is of today, also of those that nobody can rank."""
    moved = []
    for card in listings:
        if (
            card.price < RANKED
            or price_fault(card, today)
            or oddity_of(card.name, card.set_name, card.rarity)
        ):
            continue
        before = earlier.get(UUID(str(card.key)), {})
        day, week, month, quarter = (
            card.price / then - 1 if (then := before.get(days)) else None
            for days in (DAY, WEEK, MONTH, QUARTER)
        )
        characters = shown_on(card.name, card.card_type)
        moved.append(Moved(card.key, characters, day, week, month, quarter))
    rows = [
        {
            "product_id": card.key,
            "measured_on": today,
            "version": MODELS["heat"].version,
            "characters": list(card.characters),
            "place": None if heat.place is None else Decimal(heat.place).quantize(CENT),
            "state": heat.state,
            **{
                name: None if change is None else change.quantize(PART)
                for name, change in (
                    ("day", card.day),
                    ("week", card.week),
                    ("month", card.month),
                    ("quarter", card.quarter),
                )
            },
        }
        for card, heat in zip(moved, heats(moved), strict=True)
    ]
    for some in batched(rows, 1000, strict=False):
        session.execute(insert(MarketHeat), list(some))


def _products(session: Session, source: str, market: Market) -> Sequence[PriceProduct]:
    game, language = market
    return session.scalars(
        select(PriceProduct).where(
            PriceProduct.provider == source,
            PriceProduct.game_slug == game,
            PriceProduct.language == language,
            PriceProduct.kind == "card",
            PriceProduct.amount >= FOLLOWED,
            PriceProduct.released_on.is_not(None),
        )
    ).all()


def _listing(product: PriceProduct, earlier: Mapping[int, Decimal], first: date) -> Listing:
    return Listing(
        key=product.id,
        name=product.name,
        set_name=product.set_name,
        rarity=product.rarity,
        finish=product.finish,
        price=product.amount or Decimal(0),
        low=product.low,
        released_on=product.released_on,
        month_ago=earlier.get(MONTH),
        quarter_ago=earlier.get(QUARTER),
        card_type=" ".join(product.traits.get("type", [])),
        first_priced_on=first,
        priced_on=product.seen_at.date(),
        currency=product.currency or "",
    )


def _row(
    signal: Signal,
    product: PriceProduct,
    earlier: Mapping[UUID, Mapping[int, Decimal]],
    now: datetime,
) -> dict[str, Any]:
    before = earlier.get(product.id, {})
    return {
        "product_id": product.id,
        "ranked_on": now.date(),
        "method": METHOD,
        "score": Decimal(signal.score).quantize(CENT),
        "facts": {
            "parts": {part: round(value, 1) for part, value in signal.parts.items()},
            "unknown": list(signal.unknown),
            "others": signal.others,
            "characters": list(signal.characters),
            "character_change": signal.character_change,
            "comparable": None
            if signal.comparable is None
            else str(signal.comparable.quantize(CENT)),
            "peers": signal.peers,
            "fell": signal.fell,
        },
        "character": next(iter(signal.characters), ""),
        "jumped": signal.jumped,
        "price": product.amount,
        "week_ago": before.get(WEEK),
        "month_ago": before.get(MONTH),
    }


def _keep_first_of_month(
    session: Session, market: Market, rows: Sequence[dict[str, Any]], now: datetime
) -> None:
    """Of each market on its own, because the prices of one can be late."""
    kept = (
        select(MarketRecord.ranked_on)
        .join(PriceProduct, PriceProduct.id == MarketRecord.product_id)
        .where(
            MarketRecord.ranked_on >= now.date().replace(day=1),
            PriceProduct.game_slug == market[0],
            PriceProduct.language == market[1],
        )
    )
    if session.scalar(kept.limit(1)):
        return
    fields = "ranked_on", "product_id", "method", "score", "price"
    for some in batched(({name: row[name] for name in fields} for row in rows), 1000, strict=False):
        session.execute(insert(MarketRecord), list(some))
