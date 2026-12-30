"""What is for sale at eBay now of one card of the list. Asked when a user opens it, never kept."""

from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from redis import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.errors import NotFoundError
from gradeorsell.modules.buying import facts
from gradeorsell.modules.buying.collect import PROMO_SETS
from gradeorsell.modules.buying.models import MarketCard
from gradeorsell.modules.buying.rules import ENOUGH_TENS, careful_price
from gradeorsell.modules.buying.titles import (
    ABOUT_THE_COPY,
    Doubt,
    Printing,
    doubts_of,
    says_ten,
    version_words,
    words_of,
)
from gradeorsell.modules.catalog.games import BY_SLUG
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.lookups import service as lookups
from gradeorsell.modules.lookups.ebay import MOST_OFFERS
from gradeorsell.modules.lookups.source import Offered
from gradeorsell.modules.pricing.models import PriceProduct

DELIVERED_TO = "IL"
"""The same country as the tax in `service.py`."""
LEAST, MOST = Decimal("0.25"), Decimal(10)
"""Of the market price. What costs less is another card or a fake."""
SHOWN = 20
"""Of the very printing, and as many that could be another one."""


@dataclass(frozen=True)
class CardOffer:
    offered: Offered
    doubts: tuple[Doubt, ...]

    @property
    def is_exact(self) -> bool:
        """The title says that it is this very printing."""
        return ABOUT_THE_COPY.issuperset(self.doubts)


def of_card(
    session: Session, redis: Redis, settings: Settings, product_id: UUID, *, is_ten: bool = False
) -> list[CardOffer]:
    """The very printing first, of it those that nothing speaks against, then the cheapest.

    `is_ten`: copies that have a PSA 10 already, and no raw ones.
    """
    card = session.scalar(
        select(MarketCard)
        .join(MarketCard.product)
        .options(contains_eager(MarketCard.product))
        .where(MarketCard.product_id == product_id)
    )
    price = _usual_price(card, is_ten=is_ten) if card else None
    if card is None or not price:
        raise NotFoundError
    product = card.product
    printing = described_all(session, [product])[product.id]
    offers = [
        CardOffer(offered, doubts)
        for offered in _asked(redis, settings, printing, price, " PSA 10" if is_ten else "")
        if (says_ten(offered.found.title) if is_ten else not offered.is_graded)
        and (
            doubts := doubts_of(
                offered.found.title,
                printing,
                country=offered.country,
                share_of_market=_share(offered, price),
                is_ten=is_ten,
            )
        )
        is not None
    ]
    offers.sort(
        key=lambda offer: (not offer.is_exact, bool(offer.doubts), offer.offered.found.amount)
    )
    exact = [offer for offer in offers if offer.is_exact]
    return exact[:SHOWN] + offers[len(exact) :][:SHOWN]


def _asked(
    redis: Redis, settings: Settings, printing: Printing, price: Decimal, grade: str
) -> Iterable[Offered]:
    """Each offer once.

    The answer ends after the cheapest ones. When cheaper versions of the card fill it, the wanted
    one is asked for by the words that sellers have for it.
    """

    def ask(words: str) -> list[Offered]:
        return lookups.offers(
            redis,
            settings,
            words,
            least=price * LEAST,
            most=price * MOST,
            country=DELIVERED_TO,
        )

    words = words_of(printing) + grade
    found = ask(words)
    if len(found) >= MOST_OFFERS:
        for version in version_words(printing):
            found += ask(f"{words} {version}")
    # The rest of an address says by which words it was found.
    return {offered.found.url.partition("?")[0]: offered for offered in found}.values()


def _usual_price(card: MarketCard, *, is_ten: bool) -> Decimal | None:
    """Of a 10 by its sales, or by the source's estimate while these are not looked up."""
    if not is_ten:
        return card.product.amount
    sold = facts.from_store(card.facts).sold.get("10", ()) if card.facts else ()
    found = careful_price(sold, utcnow().date(), enough=ENOUGH_TENS)
    return found.value if found else card.ten_estimate


def _share(offered: Offered, price: Decimal) -> Decimal | None:
    """A bid says nothing yet about the price in the end."""
    found = offered.found
    return found.amount / price if found.kind == "asking" and found.currency == "USD" else None


def described_all(session: Session, products: Collection[PriceProduct]) -> dict[UUID, Printing]:
    """In the words that a title is compared with."""
    others: dict[tuple[str, str, str], list[PriceProduct]] = defaultdict(list)
    for other in session.scalars(
        select(PriceProduct).where(
            PriceProduct.number.in_({product.number for product in products})
        )
    ):
        others[other.game_slug, other.language, other.number].append(other)

    def has_twin(product: PriceProduct) -> bool:
        version = described(product).version
        return any(
            other.provider == product.provider
            and other.set_name != product.set_name
            and described(other).version == version
            for other in others[product.game_slug, product.language, product.number]
        )

    return {product.id: described(product, has_twin=has_twin(product)) for product in products}


def described(product: PriceProduct, *, has_twin: bool = False) -> Printing:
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
