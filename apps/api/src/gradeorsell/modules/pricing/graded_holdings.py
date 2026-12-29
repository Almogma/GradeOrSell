"""What the graded cards of a collection sell for, by completed sales of the same grade."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import cast

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.modules.catalog.models import CardDefinition, CardVariant
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.pricing import graded_values, medians, sales
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.pricing.service import is_match_of_copy

MEDIANS_ARE_OF = "PSA"
"""The company whose grades the sources of medians report."""


@dataclass(frozen=True)
class GradedHoldings:
    """Never part of the other totals: these are sales, and those are estimates."""

    valued: int
    """Copies with a value that nothing speaks against."""
    amount: Decimal


def value(
    session: Session, actor: Actor, conditions: Sequence[ColumnElement[bool]], currency: str
) -> GradedHoldings:
    rows = session.execute(
        select(
            OwnedCard.variant_id,
            OwnedCard.grading_company,
            OwnedCard.grade,
            PriceProduct,
            func.count(),
        )
        .join(OwnedCard.variant)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .join(OwnedCard.acquisition)
        .outerjoin(PriceMatch, is_match_of_copy())
        .outerjoin(PriceMatch.product)
        .where(*conditions, OwnedCard.grading_company.is_not(None))
        .group_by(OwnedCard.variant_id, OwnedCard.grading_company, OwnedCard.grade, PriceProduct.id)
    ).all()
    if not rows:
        return GradedHoldings(0, Decimal(0))
    rates = currencies.latest(session)
    summaries = sales.all_summaries(session, actor, utcnow().date())
    given = medians.of_products(session, [row[3] for row in rows])
    valued, amount = 0, Decimal(0)
    for variant_id, company, grade, product, copies in rows:
        own = sales.in_currency(summaries.get(variant_id, []), currency, rates)
        others = (
            medians.in_currency(given.get(product.id, []), currency, rates)
            if product and company == MEDIANS_ARE_OF
            else []
        )
        found = graded_values.choose(
            (item for item in own if item.bucket.grading_company == company), others, None
        ).get(cast(Decimal, grade))
        if found and found.confidence.is_sure:
            valued, amount = valued + copies, amount + found.value * copies
    return GradedHoldings(valued, amount)
