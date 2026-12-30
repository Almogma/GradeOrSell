"""Cards with a PSA 10 that are for sale now, and which of them are cheap.

The source of graded sales also lists open offers. It reads the printing off the seller's title and
is wrong at times, so each title is read again here. The offers are asking prices: they are
compared with sales, and never counted as such.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.modules.buying import service
from gradeorsell.modules.buying.models import MarketCard, MarketOffer
from gradeorsell.modules.buying.offers import described_all
from gradeorsell.modules.buying.ready import FRESH, Bargain, Known, Offered, bargain_of
from gradeorsell.modules.buying.rules import Terms
from gradeorsell.modules.buying.titles import doubts_of
from gradeorsell.modules.graded_sales.service import source_in_use
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.pricing.models import PriceProduct

SHOWN = 20


@dataclass(frozen=True)
class Ready:
    offer: MarketOffer
    pick: service.Pick
    bargain: Bargain


@dataclass(frozen=True)
class ReadyFound:
    offers: list[Ready]
    seen: int
    """Offers of known printings, at any price."""
    waiting: int
    """Of these, how many wait until the sales of their printing are looked up."""
    seen_at: datetime | None
    """When the offers were read."""


def search(
    session: Session,
    actor: Actor,
    settings: Settings,
    plan: Terms,
    *,
    most_paid: Decimal,
    game: str | None = None,
    language: str | None = None,
) -> ReadyFound:
    """One offer of each printing, those that save the most first."""
    source = source_in_use()
    if source is None or not service.is_available(settings):
        return ReadyFound([], 0, 0, None)
    now = utcnow()
    query = (
        select(MarketOffer, MarketCard)
        .join(MarketCard, MarketCard.product_id == MarketOffer.product_id)
        .join(MarketCard.product)
        .options(contains_eager(MarketCard.product))
        .where(MarketCard.provider == source.key, MarketOffer.checked_at > now - FRESH)
        .order_by(MarketOffer.amount, MarketOffer.key)
    )
    if game:
        query = query.where(PriceProduct.game_slug == game)
    if language:
        query = query.where(PriceProduct.language == language)
    rows = [(offer, card) for offer, card in session.execute(query)]
    printings = described_all(session, {card.product for _, card in rows})
    picks = service.picks_of(session, actor, {card for _, card in rows}, plan)
    best: dict[UUID, Ready] = {}
    for offer, card in rows:
        pick = picks.get(card.product_id)
        if pick is None or pick.facts is None or card.product_id in best:
            continue
        doubts = doubts_of(offer.title, printings[card.product_id], is_ten=True)
        known = Known(
            ten=pick.ten,
            sold=pick.facts.sold.get("10", ()),
            raw=pick.card.price,
            growth=pick.card.growth,
            released_on=pick.card.released_on,
            resale=pick.offer.resale,
        )
        bargain = bargain_of(Offered(offer.amount, doubts), known, plan.for_ready, now.date())
        if bargain and bargain.paid <= most_paid:
            best[card.product_id] = Ready(offer, pick, bargain)
    return ReadyFound(
        offers=sorted(best.values(), key=lambda one: -one.bargain.saving)[:SHOWN],
        seen=len(rows),
        waiting=sum(card.facts is None for _, card in rows),
        seen_at=max((offer.seen_at for offer, _ in rows), default=None),
    )
