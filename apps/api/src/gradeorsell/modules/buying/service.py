"""Raw cards that bring a chosen gain when they get a PSA 10, whether or not the user has them."""

from bisect import bisect_right
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from statistics import median
from typing import Literal
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, contains_eager

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.errors import AppError
from gradeorsell.core.money import Currency
from gradeorsell.modules.buying import collect, facts
from gradeorsell.modules.buying.demand import Demand, demand_of
from gradeorsell.modules.buying.facts import Facts
from gradeorsell.modules.buying.models import MarketCard, MarketSet
from gradeorsell.modules.buying.rules import (
    Card,
    Caution,
    Gains,
    Offer,
    Price,
    Second,
    Terms,
    Upcharge,
    confirmed,
    estimate,
    estimated,
    judge,
)
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.graded_sales.service import is_on, source_in_use
from gradeorsell.modules.grading import service as grading
from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.grading.fees import PSA, charge_for
from gradeorsell.modules.grading.scenario import UsualCosts, starting_costs
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.marketplaces.registry import near_mint_source
from gradeorsell.modules.pricing import history
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.submissions import service as submissions

Sort = Literal["average", "gain", "profit", "near"]
"""`near` begins at the gain that is asked for. The other ones begin with the best card, which stays
the first one however high that gain is set."""
SCALE = tuple(Decimal(percent) / 100 for percent in range(50, 525, 25))
"""The steps of the page's scale for the gain."""
UNSURE: frozenset[Caution] = frozenset({"unsure", "raw_price"})
"""Left out of a list unless somebody asks for them too."""

# What buying one card from abroad costs, in dollars. Sources are in docs/BUYING.md.
SHIPPING, READY_SHIPPING, TAX_RATE, TAX_FROM = Decimal(5), Decimal(20), Decimal("0.18"), Decimal(75)

STANDARD = Terms(
    shipping=SHIPPING, ready_shipping=READY_SHIPPING, tax_rate=TAX_RATE, tax_from=TAX_FROM
)


class MissingRateError(AppError):
    status = 409
    code = "missing_rate"
    message = "There is no exchange rate for this currency yet."


@dataclass(frozen=True)
class Wanted:
    search: str = ""
    game: str | None = None
    with_unsure: bool = False
    """Also those whose price of a 10 cannot be relied on."""
    pays_on_average: bool = False
    """Only those that also pay on average over all grades."""
    most_paid: Decimal | None = None
    """The dearest raw card to show."""
    sort: Sort = "average"


@dataclass(frozen=True)
class Pick:
    product: PriceProduct
    card: Card
    ten: Price
    offer: Gains
    """An `Offer` once the sales and the grades of the card are known."""
    graded: int
    """Copies that the grading company has seen."""
    facts: Facts | None
    url: str
    """Of the graded copies, at the source."""
    checked_at: datetime | None
    """None: only the source's estimate is known."""
    owned: int
    """Ungraded copies that the user has already."""
    second: Second | None = None
    """What another source says of a 10. It is a part of `ten`."""


@dataclass(frozen=True)
class Picks:
    picks: list[Pick]
    unsure: int
    """That fit, and were left out because their price is not sure."""
    spread: Mapping[str, Sequence[int]]
    """By game: how many cards fit at each step of `SCALE` and not at the next one. Neither the gain
    nor the game that is asked for counts here, so both can be chosen by it."""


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
        return Picks([], 0, {})
    now = utcnow()
    today = now.date()
    costs = usual_costs(session, actor)
    query = (
        select(MarketCard)
        .join(MarketCard.product)
        .options(contains_eager(MarketCard.product))
        .where(
            or_(MarketCard.facts.is_not(None), MarketCard.ten_estimate.is_not(None)),
            *collect.looked_at(today),
        )
    )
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
    owned = owned_copies(session, actor)
    cards = session.scalars(query).all()
    seconds = collect.seconds_of(session, [card.product for card in cards], now)
    found = [
        pick
        for card in cards
        if (
            pick := _pick(
                card,
                costs,
                plan,
                today,
                owned.get(card.product_id, 0),
                seconds.get(card.product_id),
            )
        )
    ]
    able = [pick for pick in found if not wanted.pays_on_average or _average(pick.offer) > 0]

    def is_shown(pick: Pick) -> bool:
        return wanted.with_unsure or pick.offer.caution not in UNSURE

    fit = [
        pick
        for pick in able
        if pick.offer.gain >= plan.least_gain
        and (not wanted.game or pick.product.game_slug == wanted.game)
    ]
    shown = [pick for pick in fit if is_shown(pick)]
    return Picks(
        sorted(shown, key=lambda pick: _order(pick, wanted.sort)),
        len(fit) - len(shown),
        _spread(pick for pick in able if is_shown(pick)),
    )


def _spread(picks: Iterable[Pick]) -> dict[str, list[int]]:
    spread = {game: [0] * len(SCALE) for game in collect.GAMES}
    for pick in picks:
        if step := bisect_right(SCALE, pick.offer.gain):
            spread[pick.product.game_slug][step - 1] += 1
    return spread


@dataclass(frozen=True)
class Ten:
    """What a PSA 10 of a printing sells for."""

    amounts: tuple[Decimal, ...]
    """The sales of the last 90 days, the newest first. All that are kept when these are few."""
    is_sure: bool
    last_sold_on: date
    checked_at: datetime

    @property
    def middle(self) -> Decimal:
        """Of all of them. The careful price moves with every single sale."""
        return median(self.amounts)


def tens_of(session: Session, products: Collection[UUID]) -> dict[UUID, Ten]:
    """By completed sales in dollars, of those that have some."""
    source = source_in_use()
    if source is None or not products:
        return {}
    today = utcnow().date()
    found = {}
    for card in session.scalars(
        select(MarketCard).where(
            MarketCard.product_id.in_(products),
            MarketCard.provider == source.key,
            MarketCard.facts.is_not(None),
        )
    ):
        known = facts.from_store(card.facts or {})
        price = known.price_of_ten(today)
        if price and card.checked_at:
            newest = sorted(known.sold.get("10", ()), key=lambda sale: sale.day, reverse=True)
            found[card.product_id] = Ten(
                amounts=tuple(sale.amount for sale in newest[: price.sales]),
                is_sure=price.is_sure,
                last_sold_on=newest[0].day,
                checked_at=card.checked_at,
            )
    return found


def unknown_at_source(session: Session, products: Collection[UUID]) -> set[UUID]:
    """Those whose set was read, and which are surely none of its entries. Nobody looks again until
    the set is read another time."""
    source = source_in_use()
    if source is None or not products:
        return set()
    is_known = select(MarketCard.product_id).where(MarketCard.provider == source.key)
    return set(
        session.scalars(
            select(PriceProduct.id)
            .join(
                MarketSet,
                and_(
                    MarketSet.game_slug == PriceProduct.game_slug,
                    MarketSet.language == PriceProduct.language,
                    MarketSet.set_name == PriceProduct.set_name,
                ),
            )
            .where(PriceProduct.id.in_(products), PriceProduct.id.not_in(is_known))
        )
    )


def picks_of(
    session: Session, actor: Actor, cards: Iterable[MarketCard], plan: Terms
) -> dict[UUID, Pick]:
    """What is known about these printings, by product."""
    today, costs = utcnow().date(), usual_costs(session, actor)
    owned = owned_copies(session, actor)
    found = (_pick(card, costs, plan, today, owned.get(card.product_id, 0)) for card in cards)
    return {pick.product.id: pick for pick in found if pick}


@dataclass(frozen=True)
class Drop:
    pick: Pick
    before: Decimal
    """The market price so many days ago."""
    average: Decimal
    """What the card brings over all grades, as a part of everything that is paid."""


def dropped(
    session: Session,
    actor: Actor,
    settings: Settings,
    least_gain: Decimal,
    days: int,
    now: datetime,
) -> list[Drop]:
    """Cards that bring the gain today, and cost too much for it so many days ago.

    Only those whose price of a 10 rests on enough sales, with nothing against it. A card that is
    here because the search has just found it, or because a 10 rose, did not become cheaper.
    All amounts are in dollars.
    """
    found = search(
        session, actor, settings, Wanted(), usual_terms(session, actor, least_gain)
    ).picks
    sure = [(pick, pick.offer) for pick in found if isinstance(pick.offer, Offer)]
    sure = [(pick, offer) for pick, offer in sure if offer.caution is None]
    earlier = history.earlier_prices(session, [pick.product for pick, _ in sure], [days], now)
    return [
        Drop(pick, before, offer.rate)
        for pick, offer in sure
        if (before := earlier.get(pick.product.id, {}).get(days)) and before > offer.most
    ]


@dataclass(frozen=True)
class Counted:
    """A printing whose graded sales somebody counted."""

    product: PriceProduct
    demand: Demand


def counted(session: Session) -> list[Counted]:
    """Also those of older sets, which `search` leaves out."""
    source = source_in_use()
    if source is None:
        return []
    today = utcnow().date()
    found = []
    for card in session.scalars(
        select(MarketCard)
        .join(MarketCard.product)
        .options(contains_eager(MarketCard.product))
        .where(MarketCard.facts.is_not(None), MarketCard.provider == source.key)
    ):
        known = facts.from_store(card.facts or {})
        demand = demand_of(known.quarter, known.months, today, source.complete_since)
        if demand:
            found.append(Counted(card.product, demand))
    return found


def usual_terms(session: Session, actor: Actor, least_gain: Decimal) -> Terms:
    return replace(
        STANDARD,
        share_of_rate=submissions.share_of_rate(session, actor).share,
        least_gain=least_gain,
    )


def is_available(settings: Settings) -> bool:
    return is_on(settings) and near_mint_source(settings) is not None


def progress(session: Session) -> Progress:
    sets = session.scalar(
        select(func.count()).select_from(MarketSet).where(MarketSet.external_key.is_not(None))
    )
    checked, newest = session.execute(
        select(func.count(MarketCard.checked_at), func.max(MarketCard.checked_at))
    ).one()
    now = utcnow()
    waiting = len(collect.sets_to_read(now)) + len(collect.promo_sets_to_read(now))
    return Progress(sets or 0, waiting, checked, newest)


@dataclass(frozen=True)
class UsualDollars:
    """The user's usual costs, in dollars."""

    fee: Decimal | None
    """None: what the price list says for the value of the card."""
    has_bulk: bool
    others: Costs
    """Everything but the fee."""

    def at(self, price: Decimal) -> tuple[Costs, Upcharge]:
        """All of them for a raw card of this price, and what a higher value adds."""
        level = charge_for(price, has_bulk=self.has_bulk).amount

        def upcharge(value: Decimal) -> Decimal:
            extra = charge_for(value, has_bulk=self.has_bulk).amount - level
            return max(Decimal(0), extra) if self.fee is None else Decimal(0)

        fee = level if self.fee is None else self.fee
        return replace(self.others, grading=self.others.grading + fee), upcharge


def standard_costs() -> UsualDollars:
    """Those of somebody who has not entered any, for work that belongs to no user."""
    usual = starting_costs(PSA.currency, lambda dollars: dollars)
    return UsualDollars(
        fee=None,
        has_bulk=usual.has_bulk,
        others=Costs(
            grading=usual.sending + usual.shipping,
            selling_rate=usual.selling_rate,
            selling_fixed=usual.selling_fixed,
        ),
    )


def usual_costs(session: Session, actor: Actor) -> UsualDollars:
    return _costs(grading.usual_costs(session, actor, PSA.currency), currencies.latest(session))


def _costs(usual: UsualCosts, rates: Rates) -> UsualDollars:
    def dollars(amount: Decimal) -> Decimal:
        converted = rates.convert(amount, usual.currency, PSA.currency)
        if converted is None:
            raise MissingRateError
        return converted

    # Of another company only the costs around the grading count here: the prices are PSA's.
    is_own = usual.fees == "own" and usual.company == PSA.company
    return UsualDollars(
        fee=dollars(usual.grading_fee) if is_own and usual.grading_fee is not None else None,
        has_bulk=usual.has_bulk,
        others=Costs(
            grading=dollars(usual.sending + usual.shipping + usual.other_costs),
            selling_rate=usual.selling_rate,
            selling_fixed=dollars(usual.selling_fixed),
        ),
    )


def picks_for(
    cards: Iterable[MarketCard], costs: UsualDollars, plan: Terms, today: date
) -> dict[UUID, Pick]:
    """The same for somebody with these costs, who owns none of them."""
    found = (_pick(card, costs, plan, today, 0) for card in cards)
    return {pick.product.id: pick for pick in found if pick}


def dollar_rate(session: Session, currency: Currency) -> Decimal:
    """What one dollar is in the user's currency."""
    rate = currencies.latest(session).convert(Decimal(1), PSA.currency, currency)
    if rate is None:
        raise MissingRateError
    return rate


def dollar_rates(
    session: Session, currency: Currency, days: Collection[date]
) -> Mapping[date, Decimal]:
    """The same on each of these days. Leaves out days without a rate."""
    if currency == PSA.currency:
        return dict.fromkeys(days, Decimal(1))
    return {
        day: rate
        for day, rates in currencies.on_days(session, days).items()
        if (rate := rates.convert(Decimal(1), PSA.currency, currency)) is not None
    }


def owned_copies(session: Session, actor: Actor) -> Mapping[UUID, int]:
    """Ungraded copies that the user has, by product."""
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


def _average(offer: Gains) -> Decimal:
    """Without grades there is none, and such a card comes after all others."""
    return offer.rate if isinstance(offer, Offer) else Decimal("-Infinity")


def _order(pick: Pick, sort: Sort) -> tuple[Decimal, Decimal, UUID]:
    offer = pick.offer
    value = {
        "average": _average(offer),
        "gain": offer.gain,
        "profit": offer.if_ten,
        "near": -offer.gain,
    }[sort]
    return -value, -offer.gain, pick.product.id


def _pick(
    found: MarketCard,
    costs: UsualDollars,
    plan: Terms,
    today: date,
    owned: int,
    second: Second | None = None,
) -> Pick | None:
    product = found.product
    if product.amount is None:
        return None
    # Nobody can pay the market price while the cheapest copy for sale costs more.
    price = max(product.amount, product.low or product.amount)
    known = facts.from_store(found.facts) if found.facts else None
    card = Card(
        price=price,
        ten=confirmed(known.price_of_ten(today), second) if known else None,
        nine=known.price_of_nine(today) if known else None,
        graded=known.graded if known else None,
        growth=known.growth if known else None,
        released_on=collect.released_on(product, found.entry),
        is_price_sound=product.is_sound,
    )
    all_costs, upcharge = costs.at(price)
    offer: Gains | None = None
    ten = card.ten
    if known:
        offer = judge(card, all_costs, upcharge, plan, today)
    elif found.ten_estimate is not None:
        ten = estimated(found.ten_estimate, second)
        offer = estimate(price, ten.value, all_costs, upcharge, plan)
    if offer is None or ten is None:
        return None
    return Pick(
        product=product,
        card=card,
        ten=ten,
        graded=card.graded.total if card.graded else found.entry.get("graded", 0),
        offer=offer,
        facts=known,
        url=found.entry["url"],
        checked_at=found.checked_at,
        owned=owned,
        second=second,
    )
