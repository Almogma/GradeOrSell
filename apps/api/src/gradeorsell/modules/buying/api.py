from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient, WholeMarket
from gradeorsell.core.money import Amount, Currency, Ratio, Result
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.modules.buying import collect, offers, service
from gradeorsell.modules.buying.rules import (
    LEAST_GAIN,
    Caution,
    Offer,
    Price,
    Terms,
)
from gradeorsell.modules.buying.titles import Doubt, version_words
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.grading.scenario import Fraction
from gradeorsell.modules.inventory.api import Language
from gradeorsell.modules.lookups.source import Kind
from gradeorsell.modules.marketplaces.pictures import larger
from gradeorsell.modules.submissions import service as submissions
from gradeorsell.modules.submissions.own_share import ENOUGH_RESULTS

router = APIRouter(tags=["buying"])

OFFERS_PER_USER = Limit("offers-user", 120, 3600)


class GradedPrice(BaseModel):
    value: Result
    """The lower one of the median of 90 days and of the newest five sales. Of a 10, what a second
    source says counts when it is lower."""
    sales: int
    """That it rests on, at the source that knows more of them."""
    is_sure: bool


class SecondPrice(BaseModel):
    """The median of completed sales of a PSA 10, taken by another source."""

    value: Result
    sales: int
    days: int
    """How far back they go."""
    source: str
    is_enough: bool
    """Whether it can confirm a price or speak against it. If not, it can only lower an estimate."""


class Average(BaseModel):
    """Over all grades and many copies, after all costs."""

    profit: Result
    rate: Ratio
    """As a part of what is paid."""
    if_nine: Result
    if_lower: Result
    chance: Ratio
    """Of a 10, as assumed: a part of the rate below."""
    ten_rate: Ratio
    """The share of tens among all copies that PSA graded."""
    needed: Ratio | None
    """The chance of a 10 at which nothing is won or lost. Null: a 10 does not pay either."""
    cushion: Ratio
    """How far the price of a 10 can fall until nothing is won."""


class BuyRow(BaseModel):
    id: UUID
    """Of the product. It is no card of a collection."""
    name: str
    version: str
    """What is special about the printing. Empty for the ordinary one."""
    number: str
    set_name: str
    game: str
    language: Language
    rarity: str
    finish: str
    version_words: list[str]
    """What sellers write for this version, any of them. Empty for the ordinary one."""
    picture_url: str
    """Of exactly this version. Empty: the price source has none."""
    large_picture_url: str
    url: str
    """Where the raw card is sold."""
    graded_url: str
    """The sales of graded copies, at the source."""
    owned: int
    caution: Caution | None
    """Why the price of a 10 may not hold until the card is back."""
    price: Result
    """The market price of a raw copy, or that of the cheapest one for sale when it is higher."""
    is_price_sound: bool
    """Whether nothing speaks against this price."""
    most: Result
    """The highest price at which a 10 still brings the gain that is wanted, without shipping and
    tax. Below zero: none does."""
    most_dollars: Result
    """The same for a search at a marketplace in dollars."""
    paid: Result
    """For a copy at the market price, with shipping, tax and grading."""
    gain: Ratio
    """What is won with a 10, as a part of what is paid."""
    average: Average | None
    """Null: only the source's estimate of a 10 is known, and the card is still to be checked."""
    ten: GradedPrice
    second: SecondPrice | None
    """What another source says of a 10. Null: it does not know enough sales, or not this game."""
    nine: GradedPrice | None
    """Null: too few sales. Then a 9 counts like a lower grade. A price that is not sure, or above
    that of a 10, counts as the raw price at most."""
    if_ten: Result
    graded: int
    """Copies that PSA has seen."""
    quarter: int | None
    """Sales of a 10 in 90 days that the source knows."""
    growth: Ratio | None
    """Of the number of tens in 30 days."""
    released_on: date | None
    checked_at: datetime | None


class SearchProgress(BaseModel):
    sets: int
    """Looked through."""
    sets_waiting: int
    checked: int
    """Cards whose sales and grades are known."""
    checked_at: datetime | None


class OwnResults(BaseModel):
    """What the user's own grades from PSA say about the chance of a 10."""

    is_used: bool
    """Whether the share of `plan` rests on them. Not when another one was asked for."""
    results: int
    """Whose printing has a known rate of tens. Only these count."""
    needed: int
    """So many of them, until they count at all."""
    without_rate: int
    tens: int
    expected: Result
    """Tens that the same cards get at PSA's rates."""
    share: Ratio
    """By the results, or as assumed while there are too few."""


class Assumptions(BaseModel):
    """What counted, in the user's currency."""

    share_of_rate: Ratio
    least_gain: Ratio
    shipping: Result
    tax_rate: Ratio
    tax_from: Result


class WorthBuying(BaseModel):
    is_on: bool
    has_offers: bool
    """Whether eBay can be asked what is for sale."""
    items: list[BuyRow]
    total: int
    unsure: int
    """That fit too, and were left out because their price of a 10 is not sure."""
    games: list[str]
    """That are looked through."""
    scale: list[Ratio]
    """Steps of the least gain to choose from."""
    spread: dict[str, list[int]]
    """By game: cards that fit at each step of `scale` and not at the next one, whatever gain and
    game were asked for."""
    years: int
    """Of releases that are looked through."""
    currency: Currency
    plan: Assumptions
    own: OwnResults
    progress: SearchProgress


class SaleOffer(BaseModel):
    """An asking price or a running auction. Never a sale."""

    kind: Kind
    title: str
    """In the words of the seller."""
    url: str
    picture_url: str
    amount: Amount
    """Without shipping."""
    currency: str
    country: str
    at: datetime | None
    """When an auction ends."""
    is_exact: bool
    """The title says that it is this very printing."""
    doubts: list[Doubt]
    """What the title leaves open. Empty: it says that it is this very card."""


class BuyQuery(BaseModel):
    q: Annotated[str, Field(max_length=100)] = ""
    game: str | None = None
    with_unsure: bool = False
    pays_on_average: bool = False
    max_price: Amount | None = None
    """Of the raw card. All amounts are in the user's currency."""
    share_of_rate: Fraction | None = None
    """Null: by the user's own results, once there are enough of them."""
    least_gain: Annotated[Decimal, Field(ge=0, le=100)] = LEAST_GAIN
    """With a PSA 10: 0.5 is 50% on everything that is paid."""
    shipping: Amount | None = None
    tax_rate: Fraction = service.TAX_RATE
    tax_from: Amount | None = None
    sort: service.Sort = "average"
    limit: Annotated[int, Field(ge=1, le=100)] = 25
    offset: Annotated[int, Field(ge=0)] = 0


@router.get("/worth-buying", dependencies=[WholeMarket])
def list_worth_buying(
    query: Annotated[BuyQuery, Query()], actor: CurrentActor, db: Db, settings: Config
) -> WorthBuying:
    """Raw cards to buy and have graded, whether or not they are in the collection."""
    currency = cast(Currency, actor.user.preferences.currency)
    per_dollar = service.dollar_rate(db, currency)

    def dollars(amount: Decimal | None, usual: Decimal) -> Decimal:
        return usual if amount is None else amount / per_dollar

    own = submissions.share_of_rate(db, actor)
    plan = Terms(
        share_of_rate=own.share if query.share_of_rate is None else query.share_of_rate,
        least_gain=query.least_gain,
        shipping=dollars(query.shipping, service.SHIPPING),
        tax_rate=query.tax_rate,
        tax_from=dollars(query.tax_from, service.TAX_FROM),
    )
    wanted = service.Wanted(
        search=query.q,
        game=query.game,
        with_unsure=query.with_unsure,
        pays_on_average=query.pays_on_average,
        most_paid=None if query.max_price is None else query.max_price / per_dollar,
        sort=query.sort,
    )
    found = service.search(db, actor, settings, wanted, plan)
    progress = service.progress(db)
    return WorthBuying(
        is_on=service.is_available(settings),
        has_offers=settings.has_ebay,
        items=[
            _row(pick, per_dollar)
            for pick in found.picks[query.offset : query.offset + query.limit]
        ],
        total=len(found.picks),
        unsure=found.unsure,
        games=list(collect.GAMES),
        scale=list(service.SCALE),
        spread={game: list(counts) for game, counts in found.spread.items()},
        years=collect.YEARS,
        currency=currency,
        plan=Assumptions(
            share_of_rate=plan.share_of_rate,
            least_gain=plan.least_gain,
            shipping=plan.shipping * per_dollar,
            tax_rate=plan.tax_rate,
            tax_from=plan.tax_from * per_dollar,
        ),
        own=OwnResults(
            is_used=own.is_own and query.share_of_rate is None,
            results=own.results,
            needed=ENOUGH_RESULTS,
            without_rate=own.without_rate,
            tens=own.tens,
            expected=own.expected,
            share=own.share,
        ),
        progress=SearchProgress(
            sets=progress.sets,
            sets_waiting=progress.sets_waiting,
            checked=progress.checked,
            checked_at=progress.checked_at,
        ),
    )


@router.get("/worth-buying/{product_id}/offers")
def list_offers(
    product_id: UUID,
    actor: CurrentActor,
    db: Db,
    redis: RedisClient,
    settings: Config,
    grade: Literal["raw", "10"] = "raw",
) -> list[SaleOffer]:
    """Copies of this card at eBay now, raw or with a PSA 10. Nothing of it is kept or counted."""
    enforce(redis, OFFERS_PER_USER, str(actor.user.id))
    return [
        SaleOffer(
            kind=offer.offered.found.kind,
            title=offer.offered.found.title,
            url=offer.offered.found.url,
            picture_url=offer.offered.picture_url,
            amount=offer.offered.found.amount,
            currency=offer.offered.found.currency,
            country=offer.offered.country,
            at=offer.offered.found.at,
            is_exact=offer.is_exact,
            doubts=list(offer.doubts),
        )
        for offer in offers.of_card(db, redis, settings, product_id, is_ten=grade == "10")
    ]


def _average(offer: Offer, per_dollar: Decimal) -> Average:
    return Average(
        profit=offer.profit * per_dollar,
        rate=offer.rate,
        if_nine=offer.if_nine * per_dollar,
        if_lower=offer.if_lower * per_dollar,
        chance=offer.odds.ten,
        ten_rate=offer.ten_rate,
        needed=offer.needed,
        cushion=offer.cushion,
    )


def _row(pick: service.Pick, per_dollar: Decimal) -> BuyRow:
    product, offer, card = pick.product, pick.offer, pick.card
    name = split_name(product.name, product.number)

    def price(found: Price) -> GradedPrice:
        return GradedPrice(value=found.value * per_dollar, sales=found.sales, is_sure=found.is_sure)

    return BuyRow(
        id=product.id,
        name=name.name,
        version=", ".join(filter(None, (name.artwork, name.detail))),
        number=product.number,
        set_name=product.set_name,
        game=product.game_slug,
        language=cast(Language, product.language),
        rarity=product.rarity,
        finish=product.finish,
        version_words=list(version_words(offers.described(product))),
        picture_url=product.picture_url,
        large_picture_url=larger(product.picture_url),
        url=product.url,
        graded_url=pick.url,
        owned=pick.owned,
        caution=offer.caution,
        price=card.price * per_dollar,
        is_price_sound=card.is_price_sound,
        most=offer.most * per_dollar,
        most_dollars=offer.most,
        paid=offer.paid * per_dollar,
        gain=offer.gain,
        average=_average(offer, per_dollar) if isinstance(offer, Offer) else None,
        ten=price(pick.ten),
        second=SecondPrice(
            value=pick.second.value * per_dollar,
            sales=pick.second.sales,
            days=pick.second.days,
            source=pick.second.source,
            is_enough=pick.second.is_enough,
        )
        if pick.second
        else None,
        nine=price(card.nine) if card.nine else None,
        if_ten=offer.if_ten * per_dollar,
        graded=pick.graded,
        quarter=pick.facts.quarter.get("10") if pick.facts else None,
        growth=card.growth,
        released_on=card.released_on,
        checked_at=pick.checked_at,
    )
