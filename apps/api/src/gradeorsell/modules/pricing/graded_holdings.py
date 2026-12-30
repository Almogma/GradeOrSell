"""What the graded cards of a collection sell for, by completed sales of the same grade."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, cast
from uuid import UUID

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


type Graded = tuple[UUID, str, Decimal | None]
"""A printing, the company that graded it, and the grade."""


def value(
    session: Session, actor: Actor, conditions: Sequence[ColumnElement[bool]], currency: str
) -> GradedHoldings:
    valued, amount = 0, Decimal(0)
    for _, each, copies in _valued(session, actor, conditions, currency):
        valued, amount = valued + copies, amount + each * copies
    return GradedHoldings(valued, amount)


def values(
    session: Session, actor: Actor, conditions: Sequence[ColumnElement[bool]], currency: str
) -> dict[Graded, Decimal]:
    """What one copy sells for. Those without a sure value are not in it."""
    return {kind: each for kind, each, _ in _valued(session, actor, conditions, currency)}


def _valued(
    session: Session, actor: Actor, conditions: Sequence[ColumnElement[bool]], currency: str
) -> Iterator[tuple[Graded, Decimal, int]]:
    rows: Sequence[Any] = session.execute(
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
        return
    rates = currencies.latest(session)
    summaries = sales.all_summaries(session, actor, utcnow().date())
    given = medians.of_printings(session, actor.workspace_id, {row[0]: row[3] for row in rows})
    for variant_id, company, grade, _, copies in rows:
        own = sales.in_currency(summaries.get(variant_id, []), currency, rates)
        others = (
            medians.in_currency(given.get(variant_id, []), currency, rates)
            if company == MEDIANS_ARE_OF
            else []
        )
        found = graded_values.choose(
            (item for item in own if item.bucket.grading_company == company), others, None
        ).get(cast(Decimal, grade))
        if found and found.confidence.is_sure:
            yield (variant_id, company, grade), found.value, copies
