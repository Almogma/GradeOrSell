"""What is for sale at eBay now of one card of the list. Asked when a user opens it, never kept."""

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from redis import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings
from gradeorsell.core.errors import NotFoundError
from gradeorsell.modules.buying.collect import PROMO_SETS
from gradeorsell.modules.buying.models import MarketCard
from gradeorsell.modules.buying.titles import Doubt, Printing, doubts_of, words_of
from gradeorsell.modules.catalog.games import BY_SLUG
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.lookups import service as lookups
from gradeorsell.modules.lookups.source import Offered
from gradeorsell.modules.pricing.models import PriceProduct

DELIVERED_TO = "IL"
"""The same country as the tax in `service.py`."""
LEAST, MOST = Decimal("0.25"), Decimal(10)
"""Of the market price. What costs less is another card or a fake."""
SHOWN = 20


@dataclass(frozen=True)
class CardOffer:
    offered: Offered
    doubts: tuple[Doubt, ...]


def of_card(
    session: Session, redis: Redis, settings: Settings, product_id: UUID
) -> list[CardOffer]:
    """Those that nothing speaks against first, then the cheapest."""
    product = session.scalar(
        select(PriceProduct).join(MarketCard).where(PriceProduct.id == product_id)
    )
    if product is None or not product.amount:
        raise NotFoundError
    price = product.amount
    printing = _printing(session, product)
    offers = [
        CardOffer(offered, doubts)
        for offered in lookups.offers(
            redis,
            settings,
            words_of(printing),
            least=price * LEAST,
            most=price * MOST,
            country=DELIVERED_TO,
        )
        if not offered.is_graded
        and (
            doubts := doubts_of(
                offered.found.title,
                printing,
                country=offered.country,
                share_of_market=_share(offered, price),
            )
        )
        is not None
    ]
    offers.sort(key=lambda offer: (bool(offer.doubts), offer.offered.found.amount))
    return offers[:SHOWN]


def _share(offered: Offered, price: Decimal) -> Decimal | None:
    """A bid says nothing yet about the price in the end."""
    found = offered.found
    return found.amount / price if found.kind == "asking" and found.currency == "USD" else None


def _printing(session: Session, product: PriceProduct) -> Printing:
    printing = _described(product)
    others = session.scalars(
        select(PriceProduct).where(
            PriceProduct.provider == product.provider,
            PriceProduct.game_slug == product.game_slug,
            PriceProduct.language == product.language,
            PriceProduct.number == product.number,
            PriceProduct.set_name != product.set_name,
        )
    )
    return _described(
        product, has_twin=any(_described(other).version == printing.version for other in others)
    )


def _described(product: PriceProduct, *, has_twin: bool = False) -> Printing:
    name = split_name(product.name, product.number)
    return Printing(
        name=name.name,
        number=product.number,
        set_name=product.set_name,
        language=product.language,
        artwork=name.artwork,
        detail=name.detail,
        finish=product.finish,
        shares_number=BY_SLUG[product.game_slug].shares_numbers,
        has_twin=has_twin,
        is_promo=product.set_name in PROMO_SETS,
    )
