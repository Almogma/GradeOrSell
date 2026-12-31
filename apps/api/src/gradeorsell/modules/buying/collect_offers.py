"""Reads which cards with a PSA 10 are for sale, from the source that has their sales."""

from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

import structlog
from redis import Redis
from sqlalchemy import delete, func, insert, select

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import session_scope
from gradeorsell.modules.buying.models import MarketCard, MarketOffer
from gradeorsell.modules.graded_sales.budget import Budget, SpentError
from gradeorsell.modules.graded_sales.source import ForSale, SalesSource
from gradeorsell.modules.marketplaces.client import SourceUnavailableError
from gradeorsell.modules.pricing.models import PriceProduct

log = structlog.get_logger("gradeorsell.buying")

LANGUAGES = "en", "ja"
EVERY = timedelta(hours=6)
MOST_PAGES = 5
"""Of one game in one language, the cheapest against their usual price first. In all
at most eighty requests a day."""
ASKED_FIRST = 60
"""Printings on offer whose sales are looked up before those of other cards."""


def refresh(source: SalesSource, budget: Budget, redis: Redis, games: Iterable[str]) -> None:
    """Reads what is for sale, a few times a day. What is gone since then is forgotten."""
    known = _known(source.key)
    for game in games:
        for language in LANGUAGES:
            is_read = f"gos:market-offers:{source.key}:{game}:{language}"
            if (game, language) not in known or redis.exists(is_read):
                continue
            try:
                found = _read(source, budget, game, language)
            except SpentError:
                return
            except SourceUnavailableError as error:
                # The offers of the last round stay, and grow old by themselves.
                log.warning("market_offers_failed", game=game, language=language, error=str(error))
                continue
            _store(source.key, game, language, found, utcnow())
            redis.set(is_read, "1", ex=EVERY)


def _known(provider: str) -> set[tuple[str, str]]:
    """Games and languages of which there are printings to compare an offer with."""
    with session_scope() as session:
        rows = session.execute(
            select(PriceProduct.game_slug, PriceProduct.language)
            .join(MarketCard, MarketCard.product_id == PriceProduct.id)
            .where(MarketCard.provider == provider)
            .distinct()
        )
        return {(row[0], row[1]) for row in rows}


def _read(source: SalesSource, budget: Budget, game: str, language: str) -> list[ForSale]:
    found: dict[str, ForSale] = {}
    for page in range(1, MOST_PAGES + 1):
        budget.spend(utcnow())
        try:
            offers, has_more = source.tens_for_sale(game, language, page)
        except (KeyError, TypeError, ValueError, ArithmeticError) as error:
            raise SourceUnavailableError("offers of another shape") from error
        # A list can move between two pages.
        found |= {offer.key: offer for offer in offers}
        if not has_more:
            break
    return list(found.values())


def _store(
    provider: str, game: str, language: str, offers: Sequence[ForSale], now: datetime
) -> None:
    with session_scope() as session:
        printings = select(PriceProduct.id).where(
            PriceProduct.game_slug == game, PriceProduct.language == language
        )
        session.execute(delete(MarketOffer).where(MarketOffer.product_id.in_(printings)))
        entry_id = MarketCard.entry["external_id"].astext
        known = session.execute(
            select(entry_id, MarketCard.product_id).where(
                MarketCard.provider == provider,
                MarketCard.product_id.in_(printings),
                entry_id.in_({offer.external_id for offer in offers}),
            )
        )
        products: dict[str, UUID] = {row[0]: row[1] for row in known}
        rows = [
            {
                "key": offer.key,
                "product_id": products[offer.external_id],
                "title": offer.title,
                "amount": offer.amount,
                "marketplace": offer.marketplace,
                "url": offer.url,
                "checked_at": offer.checked_at,
                "seen_at": now,
            }
            for offer in offers
            if offer.external_id in products
        ]
        if rows:
            # From before, when the source took one of them for a card in another language.
            keys = [row["key"] for row in rows]
            session.execute(delete(MarketOffer).where(MarketOffer.key.in_(keys)))
            session.execute(insert(MarketOffer), rows)


def to_look_up() -> list[UUID]:
    """Printings on offer, the cheapest against the source's estimate first."""
    with session_scope() as session:
        rows = session.execute(
            select(MarketCard.product_id, func.min(MarketOffer.amount), MarketCard.ten_estimate)
            .join(MarketOffer, MarketOffer.product_id == MarketCard.product_id)
            .group_by(MarketCard.product_id, MarketCard.ten_estimate)
        ).all()
    by_share = sorted(rows, key=lambda row: (row[1] / row[2] if row[2] else Decimal(1), row[0]))
    return [row[0] for row in by_share][:ASKED_FIRST]
