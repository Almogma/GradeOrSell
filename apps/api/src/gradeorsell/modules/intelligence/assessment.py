"""Everything that is known about some cards, put through the gates. In dollars, for no user."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from gradeorsell.core.db import one_of
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.buying.models import MarketCard
from gradeorsell.modules.buying.rules import Caution, Terms
from gradeorsell.modules.buying.service import Pick, UsualDollars
from gradeorsell.modules.graded_sales.service import source_in_use
from gradeorsell.modules.intelligence.gates import (
    Known,
    Status,
    Unknown,
    Verdict,
    Warning_,
    confidence_of,
    for_grading,
    judge,
    status_of,
)
from gradeorsell.modules.intelligence.grading_range import (
    GradingRange,
    Question,
    grading_range,
)
from gradeorsell.modules.intelligence.identity import characters_of, oddity_of
from gradeorsell.modules.intelligence.integrity import AGREES, fault_of
from gradeorsell.modules.intelligence.markets import Market
from gradeorsell.modules.intelligence.models import MarketHeat, MarketSignal
from gradeorsell.modules.intelligence.ranking import look_at, unusual_markets
from gradeorsell.modules.intelligence.registry import is_validated
from gradeorsell.modules.intelligence.signals import Listing
from gradeorsell.modules.intelligence.trading import Route
from gradeorsell.modules.intelligence.undervalued import Deal, deal
from gradeorsell.modules.intelligence.valuation import (
    FEWEST,
    Confidence,
    Evidence,
    Valuation,
    range_of,
    valuation,
)
from gradeorsell.modules.pricing.analysis import RECENT_SALES
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.submissions.own_share import OwnShare


@dataclass(frozen=True)
class Buyer:
    """What a purchase costs somebody, and how their cards were graded."""

    terms: Terms
    usual: UsualDollars
    own: OwnShare

    @property
    def route(self) -> Route:
        return Route.of(self.terms, self.usual.others)


@dataclass(frozen=True)
class Assessed:
    product: PriceProduct
    characters: tuple[str, ...]
    evidence: Evidence
    valuation: Valuation
    known: Known
    verdict: Verdict
    deal: Deal | None
    grading: GradingRange | None
    pick: Pick | None
    heat: MarketHeat | None
    signal: MarketSignal | None
    today: date

    @property
    def confidence(self) -> Confidence:
        return confidence_of(self.known)

    @property
    def for_resale(self) -> Status:
        return status_of(self.verdict, is_validated=is_validated("undervalued"))

    @property
    def grading_verdict(self) -> Verdict:
        return for_grading(self.verdict, self.caution)

    @property
    def caution(self) -> Caution | Unknown | None:
        """What speaks against the price of a 10. What nobody knows does too."""
        if self.pick is None or self.grading is None:
            return "ten_unknown"
        card, facts = self.pick.card, self.pick.facts
        is_known = (
            card.growth is not None
            and card.released_on is not None
            and facts is not None
            and facts.has_past(self.today)
        )
        return self.pick.offer.caution or (None if is_known else "ten_unknown")

    @property
    def for_grading(self) -> Status:
        return status_of(self.grading_verdict, is_validated=is_validated("grading"))


def market_of(product: PriceProduct) -> Market:
    return product.game_slug, product.language


def assess(
    session: Session, products: Sequence[PriceProduct], buyer: Buyer, now: datetime
) -> dict[UUID, Assessed]:
    """Of products with a price."""
    today, route = now.date(), buyer.route
    ids = [product.id for product in products]
    look = look_at(session, products, now)
    signals = _by_product(session, MarketSignal, ids)
    heats = _by_product(session, MarketHeat, ids)
    picks = _picks(session, ids, buyer, today)
    unusual = unusual_markets(session)
    demands = {item.product.id: item.demand.quarter for item in buying.counted(session)}
    found = {}
    for product, card in zip(products, look.listings, strict=True):
        evidence = look.evidence[product.id]
        fault = fault_of(card, today)
        value = valuation(replace(evidence, fault=fault), today)
        offer = deal(value.value, product.low, route)
        pick = picks.get(product.id)
        range_ = range_for(pick, buyer, today) if pick else None
        heat, signal = heats.get(product.id), signals.get(product.id)
        graded, raw = demands.get(product.id), value.value.sales if value.value else None
        known = Known(
            oddity=oddity_of(product.name, product.set_name, product.rarity),
            has_number=bool(product.number),
            fault=fault,
            valuation=value,
            sold=None if graded is None and raw is None else (graded or 0) + (raw or 0),
            warnings=warnings_of(product, card, value, offer, pick)
            | ({"unusual_ranking"} if market_of(product) in unusual else frozenset()),
            heat=None if heat is None or heat.place is None else float(heat.place),
            grading=range_,
            factors=float(signal.score) if signal else None,
            second_source=card.second is not None,
        )
        found[product.id] = Assessed(
            product=product,
            characters=characters_of(card.name, card.card_type),
            evidence=evidence,
            valuation=value,
            known=known,
            verdict=judge(known, today),
            deal=offer,
            grading=range_,
            pick=pick,
            heat=heat,
            signal=signal,
            today=today,
        )
    return found


def _by_product[Row: MarketHeat | MarketSignal](
    session: Session, kind: type[Row], ids: Sequence[UUID]
) -> dict[UUID, Row]:
    return {
        row.product_id: row
        for row in session.scalars(select(kind).where(one_of(kind.product_id, ids)))
    }


def _picks(session: Session, ids: Sequence[UUID], buyer: Buyer, today: date) -> dict[UUID, Pick]:
    source = source_in_use()
    if source is None:
        return {}
    cards = session.scalars(
        select(MarketCard)
        .join(MarketCard.product)
        .options(contains_eager(MarketCard.product))
        .where(
            one_of(MarketCard.product_id, ids),
            MarketCard.provider == source.key,
            MarketCard.facts.is_not(None),
        )
    )
    return buying.picks_for(cards, buyer.usual, buyer.terms, today)


def range_for(pick: Pick, buyer: Buyer, today: date) -> GradingRange | None:
    costs, upcharge = buyer.usual.at(pick.card.price)
    route = Route.of(buyer.terms, costs)
    sold = pick.facts.sold.get("10", ()) if pick.facts else ()
    amounts = sorted(sale.amount for sale in sold if today - sale.day <= RECENT_SALES)
    middle = pick.ten.value
    # Too few to see how far they lie apart: what counts as agreeing elsewhere.
    ten_range = (
        range_of(amounts)
        if len(amounts) >= FEWEST
        else (middle * (1 - AGREES), middle * (1 + AGREES))
    )
    return grading_range(
        Question(
            card=pick.card,
            ten_range=ten_range,
            costs=route.costs,
            fee=costs.grading - buyer.usual.others.grading,
            upcharge=upcharge,
            terms=buyer.terms,
            own=buyer.own,
        )
    )


def warnings_of(
    product: PriceProduct, card: Listing, value: Valuation, offer: Deal | None, pick: Pick | None
) -> frozenset[Warning_]:
    checks: tuple[tuple[bool, Warning_], ...] = (
        (card.jumped, "jumped"),
        (card.fell, "fell"),
        (value.refusal == "one_day", "one_day"),
        (value.refusal == "contradicted", "contradicted"),
        (offer is not None and offer.is_too_cheap, "cheap_offer"),
        (value.value is not None and value.value.sales < 2 * FEWEST, "few_sales"),
        (pick is not None and pick.offer.caution == "flood", "tens_flood"),
        (product.sold_mixes_prints, "mixed_prints"),
    )
    return frozenset(name for is_so, name in checks if is_so)
