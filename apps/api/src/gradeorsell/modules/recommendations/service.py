"""What to do with the ungraded cards of a workspace."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.money import Currency
from gradeorsell.core.shared import Shared
from gradeorsell.modules.grading import service as grading
from gradeorsell.modules.grading.scenario import Scenario
from gradeorsell.modules.grading.service import Assessment, NotGradableError
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inspection import service as inspection
from gradeorsell.modules.inspection.service import Examination
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.inventory.values import GradingCompany
from gradeorsell.modules.pricing import history
from gradeorsell.modules.pricing.graded_values import GradedValue
from gradeorsell.modules.pricing.sale_values import Summary
from gradeorsell.modules.recommendations.rules import Advice, Category, Facts, advise

SortKey = Literal["score", "gain", "return", "needed", "value", "safest"]
TREND_DAYS = (30, 90)
ZERO, HALF, ONE = Decimal(0), Decimal("0.5"), Decimal(1)


@dataclass(frozen=True)
class Opportunity:
    card_id: UUID
    variant_id: UUID
    is_shared: bool
    """Holds for every copy of the printing that has no scenario or scan of its own."""
    copies: int
    """Copies of the same printing without a scenario of their own share one advice."""
    is_own_scenario: bool
    company: GradingCompany
    currency: Currency
    raw_value: Decimal | None
    product_id: UUID | None
    """The product at the source whose estimate is the raw value. None for any other value."""
    scenario: Scenario
    """What the user assumed. The facts add what is known from the market."""
    top_level: str | None
    """The level of the price list for the top grade. None when the user's own fee counts."""
    graded: Mapping[Decimal, GradedValue]
    """What each grade of the company sells for."""
    summaries: Sequence[Summary]
    """Of all recorded sales of the printing, also where they are too few for a value."""
    facts: Facts
    advice: Advice


@dataclass(frozen=True)
class Wanted:
    cards: CardFilter
    category: Category | None = None
    min_gain: Decimal | None = None
    max_loss: Decimal | None = None
    """The most that the worst outcome may lose against selling raw."""
    min_return: Decimal | None = None
    """The expected gain for each unit that grading costs. 0.5 is 50%."""
    max_cost: Decimal | None = None
    """The most that grading one copy may cost."""
    min_value: Decimal | None = None
    max_value: Decimal | None = None
    """Of the ungraded card."""
    without: frozenset[UUID] = frozenset()
    """Copies to leave out."""


# Several parts of the first page ask about all cards at the same moment, and the pages after it
# ask again. Only the age of a price moves with the clock, and it counts whole days.
_shared: Shared[Opportunity] = Shared(lifetime=timedelta(minutes=10), most=50_000)


def of_card(session: Session, actor: Actor, card_id: UUID, currency: Currency) -> Opportunity:
    card = inventory.get(session, actor, card_id)
    if card.grading_company is not None or card.variant.definition.kind != "card":
        raise NotGradableError
    [found] = _advise(session, actor, [(card.id, card.variant_id)], currency)
    return found


def of_cards(
    session: Session, actor: Actor, card_ids: Sequence[UUID], currency: Currency
) -> dict[UUID, Opportunity]:
    """By card. What cannot be graded, or belongs to somebody else, is left out."""
    cards = [
        (card.id, card.variant_id)
        for card in inventory.get_many(session, actor, card_ids)
        if card.grading_company is None and card.variant.definition.kind == "card"
    ]
    found = _advise(session, actor, cards, currency)
    own = {item.card_id: item for item in found if not item.is_shared}
    shared = {item.variant_id: item for item in found if item.is_shared}
    return {
        card_id: own.get(card_id) or replace(shared[variant_id], card_id=card_id, copies=1)
        for card_id, variant_id in cards
    }


def search(
    session: Session, actor: Actor, wanted: Wanted, currency: Currency, *, sort: SortKey
) -> tuple[list[Opportunity], Counter[Category]]:
    """All that fit, best first, and how many there are of each category."""

    def calculate() -> list[Opportunity]:
        cards = [
            card
            for card in inventory.ungraded_cards(session, actor, wanted.cards)
            if card[0] not in wanted.without
        ]
        return _advise(session, actor, cards, currency)

    settings = get_settings()
    sources = (settings.price_providers, tuple(settings.enabled_graded_sources))
    advised = _shared.get(
        session,
        (actor.workspace_id, currency, sources, wanted.cards, wanted.without),
        utcnow(),
        calculate,
    )
    found = [item for item in advised if _fits(item, wanted)]
    counts = Counter(item.advice.category for item in found)
    if wanted.category is not None:
        found = [item for item in found if item.advice.category == wanted.category]
    return sorted(found, key=lambda item: _order(item, sort)), counts


def _fits(item: Opportunity, wanted: Wanted) -> bool:
    """A number that is not known fits no limit."""
    advice = item.advice
    expected = advice.expectation
    return (
        _is_within(expected.versus_raw if expected else None, least=wanted.min_gain)
        and _is_within(expected.return_on_grading if expected else None, least=wanted.min_return)
        and _is_within(advice.downside and -advice.downside, most=wanted.max_loss)
        and _is_within(advice.grading_cost, most=wanted.max_cost)
        and _is_within(item.raw_value, least=wanted.min_value, most=wanted.max_value)
    )


def _is_within(
    value: Decimal | None, *, least: Decimal | None = None, most: Decimal | None = None
) -> bool:
    if value is None:
        return least is None and most is None
    return (least is None or value >= least) and (most is None or value <= most)


def _order(item: Opportunity, sort: SortKey) -> tuple[bool, Decimal, int, Decimal]:
    advice = item.advice
    expected = advice.expectation
    # How many times its raw value a card must reach. The lowest is the first to look into.
    needed = (
        advice.needed_top_value / item.raw_value
        if advice.needed_top_value is not None and item.raw_value
        else Decimal("Infinity")
    )
    value: Decimal | None
    match sort:
        case "score":
            value = None if advice.score is None else Decimal(advice.score)
        case "gain":
            value = expected.versus_raw if expected else None
        case "return":
            value = expected.return_on_grading if expected else None
        case "value":
            value = item.raw_value
        case "safest":
            value = advice.downside
        case "needed":
            value = None
    # The quality of the data caps many scores at the same number.
    profitability = advice.scores.profitability or 0
    return value is None, ZERO if value is None else -value, -profitability, needed


def _advise(
    session: Session, actor: Actor, cards: Sequence[tuple[UUID, UUID]], currency: Currency
) -> list[Opportunity]:
    now = utcnow()
    assessments = grading.assess_many(session, actor, cards, currency)
    products = {
        found.estimate.id: found.estimate for found in assessments.values() if found.estimate
    }
    changes = history.recent_changes(session, list(products.values()), TREND_DAYS, now)
    examinations = inspection.last_examinations(session, actor, [card_id for card_id, _ in cards])
    # What was found on one copy says nothing about the others.
    own = {card_id for card_id, found in assessments.items() if found.is_saved} | set(examinations)
    copies = Counter(variant_id for card_id, variant_id in cards if card_id not in own)

    found = []
    done: set[UUID] = set()
    for card_id, variant_id in cards:
        assessment = assessments[card_id]
        if card_id not in own:
            if variant_id in done:
                continue
            done.add(variant_id)
        trend = changes.get(assessment.estimate.id, {}) if assessment.estimate else {}
        facts = facts_of(assessment, trend, now, examinations.get(card_id))
        found.append(
            Opportunity(
                card_id=card_id,
                variant_id=variant_id,
                is_shared=card_id not in own,
                copies=1 if card_id in own else copies[variant_id],
                is_own_scenario=assessment.is_saved,
                company=assessment.scenario.company,
                currency=assessment.scenario.currency,
                raw_value=assessment.raw_value,
                product_id=(
                    assessment.estimate.id
                    if assessment.estimate and assessment.raw_source == "estimate"
                    else None
                ),
                scenario=assessment.scenario,
                top_level=assessment.top_fee.level if assessment.top_fee else None,
                graded=assessment.graded,
                summaries=assessment.summaries,
                facts=facts,
                advice=advise(facts),
            )
        )
    return found


def facts_of(
    assessment: Assessment,
    changes: dict[int, Decimal],
    now: datetime,
    examination: Examination | None = None,
) -> Facts:
    scenario, estimate = assessment.scenario, assessment.estimate
    is_estimate = assessment.raw_source == "estimate" and estimate is not None
    graded = [item for item in assessment.outcomes if item.grade is not None]
    top = max(graded, key=lambda item: item.grade or ZERO)
    typed = {item.grade for item in scenario.outcomes if item.value is not None}
    doubted = {grade for grade, item in assessment.graded.items() if not item.confidence.is_sure}
    support = [
        ZERO if item.value is None else HALF if item.grade in typed | doubted else ONE
        for item in graded
    ]
    return Facts(
        raw_value=assessment.raw_value,
        is_raw_value_checked=assessment.raw_source in ("estimate", "sales"),
        price_age_days=(now - estimate.seen_at).days if is_estimate and estimate else None,
        changes=changes,
        sold_raw=assessment.sold_raw,
        costs=assessment.costs,
        top_value=top.value,
        is_top_value_sure=top.grade in typed or top.grade not in doubted,
        top_upcharge=assessment.top_upcharge,
        graded_support=sum(support, ZERO) / len(support),
        evaluation=assessment.result,
        condition_checked=(
            Decimal(examination.checked) / inspection.THINGS_TO_CHECK if examination else None
        ),
        has_major_defect=examination is not None and examination.has_major_defect,
    )
