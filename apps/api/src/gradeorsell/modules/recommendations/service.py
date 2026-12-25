"""What to do with the ungraded cards of a workspace."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.money import Currency
from gradeorsell.modules.grading import service as grading
from gradeorsell.modules.grading.scenario import new_scenario
from gradeorsell.modules.grading.service import Assessment, NotGradableError
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.pricing import history, sales
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.recommendations.rules import Advice, Category, Facts, advise

SortKey = Literal["score", "gain", "return", "needed", "value"]
TREND_DAYS = (30, 90)
ZERO, HALF, ONE = Decimal(0), Decimal("0.5"), Decimal(1)


@dataclass(frozen=True)
class Opportunity:
    card_id: UUID
    copies: int
    """Copies of the same printing without a scenario of their own share one advice."""
    is_own_scenario: bool
    currency: Currency
    raw_value: Decimal | None
    advice: Advice


@dataclass(frozen=True)
class Wanted:
    cards: CardFilter
    category: Category | None = None
    min_gain: Decimal | None = None
    max_loss: Decimal | None = None
    """The most that the worst outcome may lose against selling raw."""


def of_card(session: Session, actor: Actor, card_id: UUID, currency: Currency) -> Opportunity:
    card = inventory.get(session, actor, card_id)
    if card.grading_company is not None or card.variant.definition.kind != "card":
        raise NotGradableError
    [found] = _advise(session, actor, [(card.id, card.variant_id)], currency)
    return found


def search(
    session: Session, actor: Actor, wanted: Wanted, currency: Currency, *, sort: SortKey
) -> tuple[list[Opportunity], Counter[Category]]:
    """All that fit, best first, and how many there are of each category."""
    cards = inventory.ungraded_cards(session, actor, wanted.cards)
    found = [item for item in _advise(session, actor, cards, currency) if _fits(item, wanted)]
    counts = Counter(item.advice.category for item in found)
    if wanted.category is not None:
        found = [item for item in found if item.advice.category == wanted.category]
    return sorted(found, key=lambda item: _order(item, sort)), counts


def _fits(item: Opportunity, wanted: Wanted) -> bool:
    expected, downside = item.advice.expectation, item.advice.downside
    if wanted.min_gain is not None and (expected is None or expected.versus_raw < wanted.min_gain):
        return False
    return wanted.max_loss is None or (downside is not None and -downside <= wanted.max_loss)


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
        case "needed":
            value = None
    # The quality of the data caps many scores at the same number.
    profitability = advice.scores.profitability or 0
    return value is None, ZERO if value is None else -value, -profitability, needed


def _advise(
    session: Session, actor: Actor, cards: Sequence[tuple[UUID, UUID]], currency: Currency
) -> list[Opportunity]:
    now = utcnow()
    variant_ids = {variant_id for _, variant_id in cards}
    scenarios = grading.saved_scenarios(session, actor, {card_id for card_id, _ in cards})
    usual = new_scenario(grading.usual_costs(session, actor, currency))
    products = {
        variant_id: product
        for variant_id, (_, product) in pricing.matches(session, actor, list(variant_ids)).items()
        if product is not None
    }
    summaries = sales.all_summaries(session, actor, now.date())
    changes = history.recent_changes(session, list(products.values()), TREND_DAYS, now)
    copies = Counter(variant_id for card_id, variant_id in cards if card_id not in scenarios)

    found = []
    done: set[UUID] = set()
    for card_id, variant_id in cards:
        scenario = scenarios.get(card_id)
        if scenario is None:
            if variant_id in done:
                continue
            done.add(variant_id)
        product = products.get(variant_id)
        assessment = grading.assess(scenario or usual, product, summaries.get(variant_id, ()))
        trend = changes.get(product.id, {}) if product else {}
        found.append(
            Opportunity(
                card_id=card_id,
                copies=copies[variant_id] if scenario is None else 1,
                is_own_scenario=scenario is not None,
                currency=assessment.scenario.currency,
                raw_value=assessment.raw_value,
                advice=advise(facts_of(assessment, trend, now)),
            )
        )
    return found


def facts_of(assessment: Assessment, changes: dict[int, Decimal], now: datetime) -> Facts:
    scenario, estimate = assessment.scenario, assessment.estimate
    is_estimate = assessment.raw_source == "estimate" and estimate is not None
    graded = [item for item in assessment.outcomes if item.grade is not None]
    top = max(graded, key=lambda item: item.grade or ZERO)
    typed = {item.grade for item in scenario.outcomes if item.value is not None}
    support = [
        ZERO if item.value is None else HALF if item.grade in typed else ONE for item in graded
    ]
    return Facts(
        raw_value=assessment.raw_value,
        is_raw_value_checked=assessment.raw_source in ("estimate", "sales"),
        price_age_days=(now - estimate.seen_at).days if is_estimate and estimate else None,
        changes=changes,
        costs=scenario.costs(),
        top_value=top.value,
        top_upcharge=top.upcharge,
        graded_support=sum(support, ZERO) / len(support),
        evaluation=assessment.result,
    )
