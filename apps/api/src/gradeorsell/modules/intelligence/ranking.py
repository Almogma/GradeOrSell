"""Ranks all cards of the market once a day, from the prices that are here already."""

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from itertools import batched
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings
from gradeorsell.modules.intelligence.models import MarketRecord, MarketSignal
from gradeorsell.modules.intelligence.outlook import MARKETS, Market
from gradeorsell.modules.intelligence.signals import FOLLOWED, METHOD, Listing, Signal, rank
from gradeorsell.modules.marketplaces.registry import near_mint_source
from gradeorsell.modules.pricing import history
from gradeorsell.modules.pricing.models import PriceProduct

JOB = "intelligence.rank"
WEEK, MONTH, QUARTER = 7, 30, 91
CENT = Decimal("0.01")


def refresh(session: Session, settings: Settings, now: datetime) -> str:
    """Replaces the ranking as a whole. The first one of a month is also kept."""
    source = near_mint_source(settings)
    if source is None:
        return "no source is on"
    rows: list[dict[str, Any]] = []
    for market in MARKETS:
        products = _products(session, source, market)
        earlier = history.earlier_prices(session, products, [WEEK, MONTH, QUARTER], now)
        first = history.first_priced(session, products)
        listings = [
            # Without a price of the past nobody can say how old a card is.
            _listing(product, earlier.get(product.id, {}), first.get(product.id, now.date()))
            for product in products
        ]
        prices = {product.id: product for product in products}
        rows += [
            _row(signal, prices[UUID(str(signal.key))], earlier, now)
            for signal in rank(listings, now.date())
        ]
    session.execute(delete(MarketSignal))
    for some in batched(rows, 1000, strict=False):
        session.execute(insert(MarketSignal), list(some))
    _keep_first_of_month(session, rows, now)
    return f"{len(rows)} cards ranked"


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
        },
        "character": next(iter(signal.characters), ""),
        "jumped": signal.jumped,
        "price": product.amount,
        "week_ago": before.get(WEEK),
        "month_ago": before.get(MONTH),
    }


def _keep_first_of_month(session: Session, rows: Sequence[dict[str, Any]], now: datetime) -> None:
    month = now.date().replace(day=1)
    if session.scalar(
        select(MarketRecord.ranked_on).where(MarketRecord.ranked_on >= month).limit(1)
    ):
        return
    kept = [
        {
            "ranked_on": row["ranked_on"],
            "product_id": row["product_id"],
            "method": row["method"],
            "score": row["score"],
            "price": row["price"],
        }
        for row in rows
    ]
    for some in batched(kept, 1000, strict=False):
        session.execute(insert(MarketRecord), list(some))
