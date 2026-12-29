"""The raw cards that are worth buying to have them graded, with the most to pay for each."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, contains_eager

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.errors import AppError
from gradeorsell.core.money import Currency
from gradeorsell.modules.buying import collect, facts
from gradeorsell.modules.buying.facts import Facts
from gradeorsell.modules.buying.models import MarketCard, MarketSet
from gradeorsell.modules.buying.rules import (
    ENOUGH_NINES,
    ENOUGH_TENS,
    Card,
    Offer,
    Price,
    Terms,
    Verdict,
    careful_price,
    judge,
)
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.graded_sales.service import is_on
from gradeorsell.modules.grading import service as grading
from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.grading.fees import PSA, charge_for
from gradeorsell.modules.grading.scenario import UsualCosts
from gradeorsell.modules.grading.worth import Graded
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct

Sort = Literal["return", "profit", "chance"]

# What buying one card from abroad costs, in dollars. Sources are in docs/BUYING.md.
SHIPPING, TAX_RATE, TAX_FROM = Decimal(5), Decimal("0.18"), Decimal(75)


class MissingRateError(AppError):
    status = 409
    code = "missing_rate"
    message = "There is no exchange rate for this currency yet."


@dataclass(frozen=True)
class Wanted:
    search: str = ""
    game: str | None = None
    verdict: Verdict | None = None
    """None: buy and bid."""
    most_paid: Decimal | None = None
    """The dearest raw card to show."""
    sort: Sort = "return"


@dataclass(frozen=True)
class Pick:
    product: PriceProduct
    card: Card
    ten: Price
    graded: Graded
    offer: Offer
    facts: Facts
    url: str
    """Of the graded copies, at the source."""
    checked_at: datetime
    owned: int
    """Ungraded copies that the user has already."""


@dataclass(frozen=True)
class Picks:
    picks: list[Pick]
    counts: Counter[Verdict]
    """Of all that fit, before the choice of a verdict."""


@dataclass(frozen=True)
class Progress:
    sets: int
    sets_waiting: int
    checked: int
    checked_at: datetime | None


def search(
    session: Session, actor: Actor, settings: Settings, wanted: Wanted, plan: Terms
) -> Picks:
    """All amounts of `wanted`, `plan` and the answer are in dollars."""
    if not is_available(settings):
        return Picks([], Counter())
    today = utcnow().date()
    rates = currencies.latest(session)
    costs = _costs(grading.usual_costs(session, actor, PSA.currency), rates)
    query = (
        select(MarketCard)
        .join(MarketCard.product)
        .options(contains_eager(MarketCard.product))
        .where(
            MarketCard.facts.is_not(None),
            PriceProduct.provider == collect.SOURCE,
            PriceProduct.amount.is_not(None),
            PriceProduct.currency == PSA.currency,
        )
    )
    if wanted.game:
        query = query.where(PriceProduct.game_slug == wanted.game)
    if wanted.most_paid is not None:
        query = query.where(PriceProduct.amount <= wanted.most_paid)
    for word in wanted.search.split():
        query = query.where(
            or_(
                PriceProduct.name.icontains(word, autoescape=True),
                PriceProduct.number.icontains(word, autoescape=True),
                PriceProduct.set_name.icontains(word, autoescape=True),
            )
        )
    owned = _owned(session, actor)
    found = [
        pick
        for card in session.scalars(query)
        if (pick := _pick(card, costs, plan, today, owned.get(card.product_id, 0)))
    ]
    shown = ("buy", "bid") if wanted.verdict is None else (wanted.verdict,)
    return Picks(
        sorted(
            (pick for pick in found if pick.offer.verdict in shown),
            key=lambda pick: _order(pick, wanted.sort),
        ),
        Counter(pick.offer.verdict for pick in found),
    )


def is_available(settings: Settings) -> bool:
    return is_on(settings) and collect.SOURCE in pricing.current_sources()


def progress(session: Session) -> Progress:
    sets = session.scalar(
        select(func.count()).select_from(MarketSet).where(MarketSet.external_key.is_not(None))
    )
    checked, newest = session.execute(
        select(func.count(MarketCard.checked_at), func.max(MarketCard.checked_at))
    ).one()
    return Progress(sets or 0, len(collect.sets_to_read(utcnow())), checked, newest)


@dataclass(frozen=True)
class _Costs:
    """The user's usual costs, in dollars."""

    fee: Decimal | None
    """None: what the price list says for the value of the card."""
    has_bulk: bool
    others: Costs
    """Everything but the fee."""

    def of(self, fee: Decimal) -> Costs:
        return replace(self.others, grading=self.others.grading + fee)


def _costs(usual: UsualCosts, rates: Rates) -> _Costs:
    def dollars(amount: Decimal) -> Decimal:
        converted = rates.convert(amount, usual.currency, PSA.currency)
        if converted is None:
            raise MissingRateError
        return converted

    # Of another company only the costs around the grading count here: the prices are PSA's.
    is_own = usual.fees == "own" and usual.company == PSA.company
    return _Costs(
        fee=dollars(usual.grading_fee) if is_own and usual.grading_fee is not None else None,
        has_bulk=usual.has_bulk,
        others=Costs(
            grading=dollars(usual.sending + usual.shipping + usual.other_costs),
            selling_rate=usual.selling_rate,
            selling_fixed=dollars(usual.selling_fixed),
        ),
    )


def dollar_rate(session: Session, currency: Currency) -> Decimal:
    """What one dollar is in the user's currency."""
    rate = currencies.latest(session).convert(Decimal(1), PSA.currency, currency)
    if rate is None:
        raise MissingRateError
    return rate


def _owned(session: Session, actor: Actor) -> Mapping[UUID, int]:
    rows = session.execute(
        select(PriceMatch.product_id, func.count())
        .select_from(OwnedCard)
        .join(PriceMatch, pricing.is_match_of_copy())
        .where(
            held_by(actor.workspace_id),
            OwnedCard.grading_company.is_(None),
            PriceMatch.product_id.is_not(None),
        )
        .group_by(PriceMatch.product_id)
    )
    return {product_id: count for product_id, count in rows if product_id}


def _order(pick: Pick, sort: Sort) -> tuple[bool, Decimal, UUID]:
    """What pays at the market price first."""
    offer = pick.offer
    value = {
        "return": offer.rate,
        "profit": offer.profit,
        # How much better the odds are than what it takes.
        "chance": offer.odds.ten - (Decimal(1) if offer.needed is None else offer.needed),
    }[sort]
    return offer.verdict != "buy", -value, pick.product.id


def _pick(found: MarketCard, costs: _Costs, plan: Terms, today: date, owned: int) -> Pick | None:
    product = found.product
    if found.facts is None or product.amount is None or found.checked_at is None:
        return None
    known = facts.from_store(found.facts)
    card = Card(
        price=product.amount,
        ten=careful_price(known.sold.get("10", ()), today, enough=ENOUGH_TENS),
        nine=careful_price(known.sold.get("9", ()), today, enough=ENOUGH_NINES),
        graded=known.graded,
        growth=known.growth,
        released_on=product.released_on,
    )
    has_bulk, fee = costs.has_bulk, costs.fee
    level = charge_for(product.amount, has_bulk=has_bulk).amount

    def upcharge(value: Decimal) -> Decimal:
        extra = charge_for(value, has_bulk=has_bulk).amount - level
        return max(Decimal(0), extra) if fee is None else Decimal(0)

    offer = judge(card, costs.of(level if fee is None else fee), upcharge, plan, today)
    if offer is None or card.ten is None or card.graded is None:
        return None
    return Pick(
        product=product,
        card=card,
        ten=card.ten,
        graded=card.graded,
        offer=offer,
        facts=known,
        url=found.entry["url"],
        checked_at=found.checked_at,
        owned=owned,
    )
