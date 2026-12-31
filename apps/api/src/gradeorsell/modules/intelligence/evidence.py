"""Gathers what is known about the value of raw cards, each kind of number in its own place."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.modules.intelligence.integrity import CURRENCY, price_fault
from gradeorsell.modules.intelligence.valuation import (
    COUNTED,
    Evidence,
    Middle,
    Paid,
    Value,
    denied_by,
    paid_for,
)
from gradeorsell.modules.market_sales import service as market_sales
from gradeorsell.modules.market_sales.models import MarketSale
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.graded_values import SoldRaw
from gradeorsell.modules.pricing.models import PriceProduct


@dataclass(frozen=True)
class _Dated:
    product: PriceProduct
    moved_on: date | None

    @property
    def currency(self) -> str:
        return self.product.currency or ""

    @property
    def priced_on(self) -> date:
        return self.product.seen_at.date()


def gather(
    session: Session,
    products: Sequence[PriceProduct],
    moved: Mapping[UUID, date],
    today: date,
) -> dict[UUID, Evidence]:
    """Of products with a price. `moved` is the day since when each price stands."""
    ids = [product.id for product in products]
    # Twice as far back as they count, so that "too old" can be told from "none".
    since = today - 2 * COUNTED
    sales = market_sales.raw_sales(session, ids, since)
    held_back = market_sales.held_back(session, ids, today - COUNTED)
    middles = medians.of_ungraded(session, products)
    return {
        product.id: Evidence(
            price=product.amount or Decimal(0),
            priced_on=product.seen_at.date(),
            moved_on=moved.get(product.id),
            asked=product.low,
            sales=[_paid(sale) for sale in sales.get(product.id, ())],
            middle=_middle(middles.get(product.id)),
            fault=price_fault(_Dated(product, moved.get(product.id)), today),
            held_back=held_back.get(product.id, {}),
        )
        for product in products
    }


def second(evidence: Evidence, today: date) -> Decimal | None:
    """What others paid, to hold the market price against. None: nobody knows enough sales, and
    the few that somebody knows do not speak against it."""
    found = paid_for(evidence, today)
    return found.amount if isinstance(found, Value) else denied_by(evidence, today)


def _paid(sale: MarketSale) -> Paid:
    return Paid(
        day=sale.sold_on,
        amount=sale.price,
        marketplace=sale.marketplace,
        is_near_mint=sale.condition == "near_mint",
    )


def _middle(found: SoldRaw | None) -> Middle | None:
    """Not when it is of the first and of the corrected print together."""
    if not found or not found.seen_on or found.mixes_prints or found.currency != CURRENCY:
        return None
    return Middle(found.value, found.sales, found.days, found.seen_on)
