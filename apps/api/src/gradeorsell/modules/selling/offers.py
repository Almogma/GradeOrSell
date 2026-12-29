"""Prepare the offer of one raw card, from what is recorded about it."""

from dataclasses import dataclass
from decimal import Decimal
from typing import cast
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.core.errors import AppError
from gradeorsell.modules.catalog.identity import STANDARD_ARTWORK, CardIdentity, Kind
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inspection import service as inspection
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.inventory.values import Condition
from gradeorsell.modules.marketplaces.registry import PROVIDERS
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.recommendations import service as recommendations
from gradeorsell.modules.recommendations.rules import market_reasons
from gradeorsell.modules.selling.listing import (
    CURRENCY,
    Price,
    description_of,
    price_of,
    title_of,
)
from gradeorsell.modules.submissions import service as submissions


class NotListableError(AppError):
    status = 409
    code = "not_listable"
    message = "Only an ungraded card that you still have can be offered."


@dataclass(frozen=True)
class Listing:
    title: str
    description: str
    condition: Condition | None
    price: Price
    net: Decimal | None
    """What a sale at the estimate leaves after the user's usual fees."""
    is_low_for_ebay: bool
    """The source of the estimate is often below what eBay's buyers paid."""
    waits_for_grade: bool


def prepare(session: Session, actor: Actor, card_id: UUID) -> Listing:
    copy = inventory.get(session, actor, card_id)
    card = _identity(copy)
    if copy.sold_on is not None or copy.grading_company is not None or card.kind != "card":
        raise NotListableError
    condition = cast(Condition | None, copy.condition)
    advised = recommendations.of_card(session, actor, card_id, CURRENCY)
    examination = inspection.last_examinations(session, actor, [card_id]).get(card_id)
    # A saved scenario keeps the currency that it was written in.
    rates = currencies.latest(session)

    def in_dollars(amount: Decimal | None) -> Decimal | None:
        return None if amount is None else rates.convert(amount, advised.currency, CURRENCY)

    return Listing(
        title=title_of(card, condition),
        description=description_of(card, condition, examination.flaws if examination else {}),
        condition=condition,
        price=price_of(
            in_dollars(advised.raw_value),
            market_reasons(advised.facts),
            condition=condition,
            has_major_defect=examination is not None and examination.has_major_defect,
        ),
        # A value that the user typed in, or that comes from sales, has no such source.
        is_low_for_ebay=advised.product_id is not None and _is_low(session, actor, copy),
        net=in_dollars(advised.advice.raw_net),
        waits_for_grade=card_id in submissions.in_progress(session, actor),
    )


def _is_low(session: Session, actor: Actor, copy: OwnedCard) -> bool:
    match = pricing.matches(session, actor, [copy.variant_id]).get(copy.variant_id)
    product = match[1] if match else None
    return product is not None and PROVIDERS[product.provider]().is_low_for_ebay


def _identity(copy: OwnedCard) -> CardIdentity:
    variant = copy.variant
    definition = variant.definition
    return CardIdentity(
        game=definition.card_set.game_slug,
        kind=cast(Kind, definition.kind),
        set_code=definition.card_set.code,
        set_name=definition.card_set.name,
        number=definition.number,
        name=definition.name,
        language=variant.language,
        rarity=variant.rarity,
        edition=variant.edition,
        finish=variant.finish,
        artwork=variant.artwork or STANDARD_ARTWORK,
        detail=variant.detail,
        is_promo=variant.is_promo,
        is_reprint=variant.is_reprint,
    )
