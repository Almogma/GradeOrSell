"""Put submissions together, follow them and record what came back."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Literal, cast
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import one_of
from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.core.ids import uuid7
from gradeorsell.core.money import Currency
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant, Game
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.graded_sales.models import SaleLink
from gradeorsell.modules.grading import service as grading
from gradeorsell.modules.grading.fees import PSA
from gradeorsell.modules.grading.scenario import Scenario
from gradeorsell.modules.grading.service import NotGradableError
from gradeorsell.modules.grading.worth import Graded
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard, ever_held_by
from gradeorsell.modules.inventory.service import CardFilter, Holder
from gradeorsell.modules.pricing import sales
from gradeorsell.modules.pricing.sale_values import Bucket
from gradeorsell.modules.recommendations import service as recommendations
from gradeorsell.modules.recommendations.service import Opportunity, Wanted
from gradeorsell.modules.submissions.models import Submission, SubmissionItem
from gradeorsell.modules.submissions.own_share import OwnShare, own_share
from gradeorsell.modules.submissions.returns import (
    Candidate,
    Return,
    Returned,
    gain_if,
    plan,
    return_of,
    usable,
)

Status = Literal["under_review", "ready", "shipped", "received", "grading", "completed", "returned"]
Outcome = Literal["pending", "graded", "not_graded"]
# The cards are still at home, so what is expected follows the current prices.
PLANNING: frozenset[Status] = frozenset({"under_review", "ready"})
MAX_CARDS = 500


class AlreadySubmittedError(AppError):
    status = 409
    code = "already_submitted"
    message = "A card is already in a submission that has not come back."


class HasResultsError(AppError):
    status = 409
    code = "submission_has_results"
    message = "Take back the recorded grades first."


class CardChangedError(AppError):
    status = 409
    code = "card_changed"
    message = "A card was changed after its grade was recorded here."


class ImportedError(AppError):
    status = 409
    code = "submission_imported"
    message = "These results come from a file. Remove them and import the corrected file."


class TooManyCardsError(AppError):
    status = 422
    code = "too_many_cards"
    message = f"A submission can hold {MAX_CARDS} cards."


@dataclass(frozen=True)
class Details:
    name: str
    company: str
    currency: Currency
    status: Status
    service_level: str
    tracking_out: str
    tracking_back: str
    submitted_on: date | None
    expected_on: date | None
    completed_on: date | None
    actual_cost: Decimal | None
    notes: str


@dataclass(frozen=True)
class Result:
    item_id: UUID
    outcome: Outcome
    grade: Decimal | None
    grade_label: str
    certification_number: str


def list_all(session: Session, actor: Actor) -> Sequence[Submission]:
    return session.scalars(
        select(Submission)
        .options(selectinload(Submission.items))
        .where(Submission.workspace_id == actor.workspace_id)
        .order_by(Submission.created_at.desc())
    ).all()


def get(session: Session, actor: Actor, submission_id: UUID) -> Submission:
    found = session.scalar(
        select(Submission)
        .options(selectinload(Submission.items))
        .where(Submission.id == submission_id, Submission.workspace_id == actor.workspace_id)
    )
    if found is None:
        raise NotFoundError
    return found


def create(session: Session, actor: Actor, details: Details) -> Submission:
    actor.require_editor()
    submission = Submission(workspace_id=actor.workspace_id, items=[], **vars(details))
    session.add(submission)
    session.flush()
    _audit(session, actor, "submission.created", submission, {"name": details.name})
    return submission


def change(session: Session, actor: Actor, submission_id: UUID, details: Details) -> Submission:
    inventory.start_change(session, actor)
    submission = get(session, actor, submission_id)
    if submission.is_imported and details.status in PLANNING:
        raise ImportedError
    has_results = any(item.outcome != "pending" for item in submission.items)
    is_same_kind = (submission.company, submission.currency) == (details.company, details.currency)
    if has_results and (not is_same_kind or details.status in PLANNING):
        raise HasResultsError
    before = submission.status
    for name, value in vars(details).items():
        setattr(submission, name, value)
    _keep_assumptions(session, actor, submission)
    session.flush()
    if before != submission.status:
        _audit(
            session, actor, "submission.status", submission, {"status": [before, details.status]}
        )
    return submission


def remove(session: Session, actor: Actor, submission_id: UUID) -> None:
    inventory.start_change(session, actor)
    submission = get(session, actor, submission_id)
    # Grades from a file changed no card, so nothing has to be taken back first.
    if not submission.is_imported and any(item.outcome != "pending" for item in submission.items):
        raise HasResultsError
    _audit(session, actor, "submission.removed", submission, {"name": submission.name})
    session.delete(submission)
    session.flush()
    inventory.forget_unused_catalog(session, actor)


def in_progress(session: Session, actor: Actor) -> frozenset[UUID]:
    """Cards that wait for a result in any submission."""
    found = session.scalars(
        select(SubmissionItem.owned_card_id).where(
            SubmissionItem.workspace_id == actor.workspace_id,
            SubmissionItem.outcome == "pending",
            SubmissionItem.owned_card_id.is_not(None),
        )
    )
    return frozenset(card_id for card_id in found if card_id is not None)


def add_cards(
    session: Session, actor: Actor, submission_id: UUID, card_ids: Collection[UUID]
) -> Submission:
    inventory.start_change(session, actor)
    submission = get(session, actor, submission_id)
    if submission.is_imported:
        raise ImportedError
    if len(submission.items) + len(card_ids) > MAX_CARDS:
        raise TooManyCardsError
    cards = inventory.get_many(session, actor, sorted(card_ids))
    if len(cards) != len(card_ids) or any(card.sold_on for card in cards):
        raise NotFoundError
    if in_progress(session, actor) & set(card_ids) or {
        item.owned_card_id for item in submission.items
    } & set(card_ids):
        raise AlreadySubmittedError
    for card in cards:
        if card.grading_company is not None or card.variant.definition.kind != "card":
            raise NotGradableError
        submission.items.append(
            SubmissionItem(
                workspace_id=actor.workspace_id,
                owned_card_id=card.id,
                variant_id=card.variant_id,
                condition_before=card.condition,
                outcome="pending",
                grade_label="",
                certification_number="",
            )
        )
    session.flush()
    _keep_assumptions(session, actor, submission)
    _audit(
        session,
        actor,
        "submission.cards_added",
        submission,
        {"cards": [str(card.id) for card in cards]},
    )
    return submission


def remove_item(session: Session, actor: Actor, submission_id: UUID, item_id: UUID) -> Submission:
    inventory.start_change(session, actor)
    submission = get(session, actor, submission_id)
    item = _item(submission, item_id)
    if item.outcome != "pending":
        raise HasResultsError
    submission.items.remove(item)
    _audit(session, actor, "submission.card_removed", submission, {"card": str(item.owned_card_id)})
    session.flush()
    inventory.forget_unused_catalog(session, actor)
    return submission


def record_results(
    session: Session, actor: Actor, submission_id: UUID, results: Sequence[Result]
) -> Submission:
    """Write each grade to the submission and to the card itself. All or nothing."""
    inventory.start_change(session, actor)
    submission = get(session, actor, submission_id)
    if submission.is_imported:
        raise ImportedError
    if submission.status in PLANNING:
        submission.status = "completed"
        _keep_assumptions(session, actor, submission)
    items = [(_item(submission, result.item_id), result) for result in results]
    cards = {
        card.id: card
        for card in inventory.get_many(
            session, actor, [item.owned_card_id for item, _ in items if item.owned_card_id]
        )
    }
    for item, result in items:
        before = _holder(submission, item)
        item.outcome = result.outcome
        item.grade = result.grade
        item.grade_label = result.grade_label
        item.certification_number = result.certification_number
        after = _holder(submission, item)
        card = cards.get(item.owned_card_id) if item.owned_card_id else None
        if card is None or before == after:
            continue
        # Someone may have edited the card since. That is not overwritten.
        if inventory.holder_of(card) not in (before, after):
            raise CardChangedError
        inventory.set_holder(session, actor, card, after, item.condition_before)
    session.flush()
    _audit(session, actor, "submission.results", submission, {"cards": len(items)})
    return submission


def _holder(submission: Submission, item: SubmissionItem) -> Holder | None:
    if item.outcome != "graded":
        return None
    return Holder(submission.company, item.grade, item.grade_label, item.certification_number)


def _item(submission: Submission, item_id: UUID) -> SubmissionItem:
    for item in submission.items:
        if item.id == item_id:
            return item
    raise NotFoundError


def _keep_assumptions(session: Session, actor: Actor, submission: Submission) -> None:
    """Freeze what was expected when the cards leave, so that it can be compared later."""
    if submission.is_imported:
        return
    if submission.status in PLANNING:
        for item in submission.items:
            item.assumptions = None
        return
    current = _current_assumptions(session, actor, submission)
    for item in submission.items:
        if item.assumptions is None and item.id in current:
            item.assumptions = current[item.id].model_dump(mode="json")


def _current_assumptions(
    session: Session, actor: Actor, submission: Submission
) -> dict[UUID, Scenario]:
    if submission.is_imported:
        # What was expected back then is not known, and the prices of today would be made up.
        return {}
    waiting = {
        item.owned_card_id: item
        for item in submission.items
        if item.assumptions is None and item.owned_card_id is not None
    }
    cards = [
        (row[0], row[1])
        for row in session.execute(
            select(OwnedCard.id, OwnedCard.variant_id).where(
                OwnedCard.id.in_(waiting), ever_held_by(actor.workspace_id)
            )
        )
    ]
    if not cards:
        return {}
    found = grading.assess_many(session, actor, cards, cast(Currency, submission.currency))
    return {waiting[card_id].id: grading.filled(item) for card_id, item in found.items()}


def returns(
    session: Session, actor: Actor, submissions: Sequence[Submission]
) -> dict[UUID, Return]:
    """For each item of these submissions."""
    items = [item for submission in submissions for item in submission.items]
    if not items:
        return {}
    summaries = sales.all_summaries(session, actor, utcnow().date())
    rates = currencies.latest(session)
    found = {}
    for submission in submissions:
        current = _current_assumptions(session, actor, submission)
        share = _cost_share(submission)
        for item in submission.items:
            bucket = Bucket(submission.company, item.grade, None, submission.currency)
            found[item.id] = return_of(
                _assumed(submission, item, current),
                item.outcome,
                item.grade,
                cost_share=share,
                value_now=next(
                    (
                        summary.value
                        for summary in sales.in_currency(
                            summaries.get(item.variant_id, ()), submission.currency, rates
                        )
                        if summary.bucket == bucket
                    ),
                    None,
                ),
            )
    return found


def _cost_share(submission: Submission) -> Decimal | None:
    if submission.actual_cost is None or not submission.items:
        return None
    return submission.actual_cost / len(submission.items)


@dataclass(frozen=True)
class Spent:
    """What grading one card once cost. Null means that it was not entered."""

    amount: Decimal | None
    currency: str
    day: date | None


def spent_on(session: Session, actor: Actor, card_ids: Collection[UUID]) -> dict[UUID, list[Spent]]:
    """For each of these cards that came back from grading, every time it did."""
    found = session.scalars(
        select(Submission)
        .options(selectinload(Submission.items))
        .where(
            Submission.workspace_id == actor.workspace_id,
            # Nobody is asked for the costs of the past, so their absence says nothing.
            or_(~Submission.is_imported, Submission.actual_cost.is_not(None)),
            Submission.items.any(
                and_(
                    one_of(SubmissionItem.owned_card_id, card_ids),
                    SubmissionItem.outcome != "pending",
                )
            ),
        )
    )
    spent: dict[UUID, list[Spent]] = {}
    for submission in found:
        once = Spent(_cost_share(submission), submission.currency, submission.submitted_on)
        for item in submission.items:
            card_id = item.owned_card_id
            if card_id is not None and card_id in card_ids and item.outcome != "pending":
                spent.setdefault(card_id, []).append(once)
    return spent


def _assumed(
    submission: Submission, item: SubmissionItem, current: Mapping[UUID, Scenario]
) -> Scenario | None:
    scenario = (
        Scenario.model_validate(item.assumptions)
        if item.assumptions is not None
        else current.get(item.id)
    )
    return usable(scenario, submission.company, submission.currency)


def gains_if(
    session: Session, actor: Actor, submission_id: UUID, shares: Mapping[Decimal, Decimal]
) -> tuple[Submission, dict[UUID, Decimal | None]]:
    """For each item, the gain against selling raw if the grades came back in these shares."""
    submission = get(session, actor, submission_id)
    current = _current_assumptions(session, actor, submission)
    return submission, {
        item.id: gain_if(
            _assumed(submission, item, current), shares, cost_share=_cost_share(submission)
        )
        for item in submission.items
    }


def candidates(
    session: Session, actor: Actor, submission_id: UUID, search: str, budget: Decimal | None
) -> list[Opportunity]:
    """Cards that can still be added, the most promising first.

    With a budget, only those worth grading that fit into what is left of it.
    """
    submission = get(session, actor, submission_id)
    found, _ = recommendations.search(
        session,
        actor,
        Wanted(CardFilter(search=search), without=in_progress(session, actor)),
        cast(Currency, submission.currency),
        sort="score",
    )
    if budget is None:
        return found
    spent = sum(
        (item.cost or Decimal(0) for item in returns(session, actor, [submission]).values()),
        Decimal(0),
    )
    return _within(
        [
            item
            for item in found
            if (item.company, item.currency) == (submission.company, submission.currency)
        ],
        budget - spent,
    )


def plan_budget(
    session: Session, actor: Actor, budget: Decimal, currency: Currency
) -> list[Opportunity]:
    """Cards worth grading that fit a budget, before there is a submission for them."""
    found, _ = recommendations.search(
        session,
        actor,
        Wanted(CardFilter(), without=in_progress(session, actor)),
        currency,
        sort="score",
    )
    return _within([item for item in found if item.currency == currency], budget)


def _within(found: Iterable[Opportunity], budget: Decimal) -> list[Opportunity]:
    fitting = {
        item.card_id: item for item in found if item.advice.category in ("strong_grade", "grade")
    }
    chosen = plan(
        (
            Candidate(
                card_id,
                item.advice.grading_cost or Decimal(0),
                item.advice.expectation.versus_raw - item.advice.expectation.expected_shortfall,
            )
            for card_id, item in fitting.items()
            if item.advice.expectation is not None
        ),
        budget,
    )
    return [fitting[item.card_id] for item in chosen]


@dataclass(frozen=True)
class Record:
    """Own results, with one company. How many came back as a 10."""

    company: str
    game: str
    set_name: str
    rarity: str
    graded: int
    tens: int


def own_results(session: Session, actor: Actor) -> list[Record]:
    ten = func.count().filter(SubmissionItem.grade == 10)
    rows = session.execute(
        select(
            Submission.company,
            Game.name,
            CardSet.name,
            CardVariant.rarity,
            func.count(),
            ten,
        )
        .select_from(SubmissionItem)
        .join(Submission, Submission.id == SubmissionItem.submission_id)
        .join(CardVariant, CardVariant.id == SubmissionItem.variant_id)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .join(CardSet.game)
        .where(
            SubmissionItem.workspace_id == actor.workspace_id, SubmissionItem.outcome == "graded"
        )
        .group_by(Submission.company, Game.name, CardSet.name, CardVariant.rarity)
    )
    return [Record(*row) for row in rows]


@dataclass(frozen=True)
class PastResult:
    variant_id: UUID
    card_id: UUID | None
    """The graded copy, when it is in the collection."""
    grade: Decimal | None
    grade_label: str
    certification_number: str


@dataclass(frozen=True)
class Recorded:
    certification_numbers: frozenset[str]
    card_ids: frozenset[UUID]


def recorded_results(session: Session, actor: Actor, company: str) -> Recorded:
    """What came back from this company, so that no result is counted twice."""
    rows = session.execute(
        select(SubmissionItem.certification_number, SubmissionItem.owned_card_id)
        .join(Submission, Submission.id == SubmissionItem.submission_id)
        .where(
            SubmissionItem.workspace_id == actor.workspace_id,
            SubmissionItem.outcome == "graded",
            Submission.company == company,
        )
    ).all()
    return Recorded(
        frozenset(number for number, _ in rows if number),
        frozenset(card_id for _, card_id in rows if card_id),
    )


def record_past(
    session: Session, actor: Actor, name: str, results: Sequence[PastResult]
) -> Submission:
    """Grades from PSA that came back before they were followed here. No card is changed."""
    actor.require_editor()
    # The cards are shown in the order of their ids, which is to be that of the file.
    ids = sorted(uuid7() for _ in results)
    submission = Submission(
        workspace_id=actor.workspace_id,
        name=name,
        company=PSA.company,
        currency=PSA.currency,
        status="returned",
        is_imported=True,
        items=[
            SubmissionItem(
                id=item_id,
                workspace_id=actor.workspace_id,
                owned_card_id=result.card_id,
                variant_id=result.variant_id,
                outcome="graded",
                grade=result.grade,
                grade_label=result.grade_label,
                certification_number=result.certification_number,
            )
            for item_id, result in zip(ids, results, strict=True)
        ],
    )
    session.add(submission)
    session.flush()
    _audit(session, actor, "submission.imported", submission, {"cards": len(results)})
    return submission


def printing_names(session: Session, submission: Submission) -> dict[UUID, tuple[str, str]]:
    """Name and number of each printing in it, also of cards that are not in the collection."""
    rows = session.execute(
        select(CardVariant.id, CardDefinition.name, CardDefinition.number)
        .join(CardVariant.definition)
        .where(CardVariant.id.in_({item.variant_id for item in submission.items}))
    )
    return {variant_id: (name, number) for variant_id, name, number in rows}


def share_of_rate(session: Session, actor: Actor) -> OwnShare:
    """How much of PSA's rate of tens to give a copy: by the user's results, or as assumed."""
    return own_share(returned_by_psa(session, actor))


def returned_by_psa(session: Session, actor: Actor) -> list[Returned]:
    """Every card that came back from PSA with a number, also those that are sold by now."""
    rows = session.execute(
        select(SubmissionItem.grade, SaleLink.graded)
        .join(Submission, Submission.id == SubmissionItem.submission_id)
        .outerjoin(
            SaleLink,
            and_(
                SaleLink.workspace_id == SubmissionItem.workspace_id,
                SaleLink.variant_id == SubmissionItem.variant_id,
            ),
        )
        .where(
            SubmissionItem.workspace_id == actor.workspace_id,
            SubmissionItem.outcome == "graded",
            SubmissionItem.grade.is_not(None),
            Submission.company == PSA.company,
        )
    )
    return [Returned(grade == 10, _rate_of_tens(graded)) for grade, graded in rows]


def _rate_of_tens(stored: Mapping[str, Any] | None) -> Decimal | None:
    graded = Graded(**stored) if stored else None
    return graded.shares[0] if graded and graded.is_enough else None


def _audit(
    session: Session, actor: Actor, action: str, submission: Submission, details: dict[str, object]
) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="submission",
        subject_id=submission.id,
        details=details,
    )
