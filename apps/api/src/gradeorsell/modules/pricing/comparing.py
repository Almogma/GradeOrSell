"""How a source would do for the owned cards, next to the prices in use. It changes nothing."""

from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal
from statistics import median
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from gradeorsell.modules.catalog.models import CardDefinition, CardVariant
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.marketplaces.provider import PriceProvider
from gradeorsell.modules.pricing.graded_values import SOURCES_DIFFER
from gradeorsell.modules.pricing.service import find_products, priced_products

FAR = Decimal(2)
"""Times. Prices this far apart are mostly of two different cards."""

Pair = tuple[Decimal | None, Decimal | None]
"""What a printing costs now, and at the other source. In one currency."""


@dataclass(frozen=True)
class Report:
    printings: int
    """Owned ungraded ones, of the games and languages that the source covers."""
    now: int
    """How many of them have a price today."""
    then: int
    """How many would have one."""
    lost: int
    gained: int
    both: int
    close: int
    """Of both, those that differ by less than 15%."""
    far: int
    ratio: Decimal | None
    """The source's price divided by today's, in the middle of both."""


def summarize(pairs: Collection[Pair]) -> Report:
    ratios = [then / now for now, then in pairs if now and then]
    return Report(
        printings=len(pairs),
        now=sum(bool(now) for now, _ in pairs),
        then=sum(bool(then) for _, then in pairs),
        lost=sum(bool(now and not then) for now, then in pairs),
        gained=sum(bool(then and not now) for now, then in pairs),
        both=len(ratios),
        close=sum(max(ratio, 1 / ratio) <= SOURCES_DIFFER for ratio in ratios),
        far=sum(max(ratio, 1 / ratio) > FAR for ratio in ratios),
        ratio=median(ratios) if ratios else None,
    )


def pairs(
    session: Session, workspace_id: UUID, provider: PriceProvider, rates: Rates
) -> list[Pair]:
    """One for each owned printing of a workspace that the source covers."""
    owned = select(OwnedCard.variant_id).where(
        held_by(workspace_id), OwnedCard.grading_company.is_(None)
    )
    variants = [
        variant
        for variant in session.scalars(
            select(CardVariant)
            .join(CardVariant.definition)
            .join(CardDefinition.card_set)
            .where(CardVariant.id.in_(owned))
        )
        if provider.covers(variant.definition.card_set.game_slug, variant.language)
    ]
    now = priced_products(session, workspace_id, [variant.id for variant in variants])
    then = find_products(session, provider.key, variants)

    def in_dollars(variant_id: UUID, found: dict[UUID, tuple[Decimal, str]]) -> Decimal | None:
        price = found.get(variant_id)
        return rates.convert(*price, "USD") if price else None

    return [(in_dollars(variant.id, now), in_dollars(variant.id, then)) for variant in variants]


def describe(report: Report) -> str:
    if not report.printings:
        return "It covers none of the owned cards."
    lines = [
        f"{report.printings} owned printings are of games and languages that it covers.",
        f"{report.now} have a price now, {report.then} would have one: "
        f"{report.gained} more and {report.lost} fewer.",
    ]
    if report.ratio is not None:
        lines += [
            f"{report.both} have both. Its price is {report.ratio:.2f} of today's in the middle,",
            f"{report.close} differ by less than 15%, and {report.far} by more than two times.",
        ]
    return "\n".join(lines)
