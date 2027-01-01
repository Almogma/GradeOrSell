"""Collects completed PSA 9 and PSA 10 sales of the printings that a user owns.

Asking the source takes seconds, so it happens between two transactions: `prepare` reads what is
needed, `ask` talks to the source, and `save` writes the answer.
"""

from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from statistics import median
from uuid import UUID

import structlog
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import ColumnElement, and_, delete, select, true
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings, get_settings
from gradeorsell.core.errors import AppError, NotFoundError, ServiceUnavailableError
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.games import BY_SLUG
from gradeorsell.modules.catalog.models import CardVariant
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.graded_sales import matching, population, set_lists
from gradeorsell.modules.graded_sales.budget import Budget, SpentError
from gradeorsell.modules.graded_sales.models import SaleChoice, SaleLink, SetList
from gradeorsell.modules.graded_sales.registry import SALES, sales_source
from gradeorsell.modules.graded_sales.source import (
    Allowance,
    Grade,
    Known,
    KnownSet,
    Listed,
    SalesSource,
    Sold,
)
from gradeorsell.modules.grading.worth import Graded
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.marketplaces.client import AskedToWaitError, SourceUnavailableError
from gradeorsell.modules.pricing import medians, sales
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.graded_values import LEAST_OF_RAW
from gradeorsell.modules.pricing.sale_values import ENOUGH_SALES, RECENT, Bucket, SaleDetails

log = structlog.get_logger("gradeorsell.graded_sales")

MOST_CANDIDATES = 8


class SalesSourceFailedError(AppError):
    status = 502
    code = "source_failed"
    message = "The source did not answer."


class SalesSourceQuotaError(AppError):
    status = 429
    code = "source_quota"
    message = "The source allows no more requests now."


class NotCollectedError(NotFoundError):
    message = "Sales of this card are not collected."


@dataclass(frozen=True)
class Question:
    """What to ask about one printing."""

    variant_id: UUID
    wanted: matching.Wanted
    entry: Listed | None
    """Known since an earlier time, so that searching is not needed."""
    is_manual: bool
    """A person chose the entry."""
    was_decided: bool
    """A person decided, also when it was that no entry fits. Asking again starts afresh."""
    raw_value: tuple[Decimal, str] | None
    listed: tuple[Listed, ...] | None = None
    """All that is registered for the set. None: it has to be searched for."""


@dataclass(frozen=True)
class Answer:
    match: matching.Match
    sold: Mapping[Grade, list[Sold]] = field(default_factory=dict)
    graded: Graded | None = None
    since: Mapping[Grade, date] = field(default_factory=dict)


def budget_of(redis: Redis, source: type[SalesSource], *, is_background: bool) -> Budget:
    whole = _budget(redis, source.key, source.limits.whole)
    if not is_background:
        return whole
    return _budget(redis, f"{source.key}-owned", source.limits.for_owned, whole)


def budget_for_buying(redis: Redis, source: type[SalesSource]) -> Budget:
    whole = budget_of(redis, source, is_background=False)
    return _budget(redis, f"{source.key}-buying", source.limits.for_buying, whole)


def _budget(redis: Redis, name: str, allowed: Allowance, within: Budget | None = None) -> Budget:
    return Budget(redis, name, per_hour=allowed.per_hour, per_day=allowed.per_day, within=within)


def is_on(settings: Settings) -> bool:
    return sales_source(settings) is not None


def source_in_use() -> type[SalesSource] | None:
    return sales_source(get_settings())


def is_in_use() -> ColumnElement[bool]:
    """Links to the source that is on. What another one called a printing does not help it.

    While none is on, all of them.
    """
    source = source_in_use()
    return SaleLink.provider == source.key if source else true()


def link_of(session: Session, workspace_id: UUID, variant_id: UUID) -> SaleLink | None:
    return session.get(SaleLink, (workspace_id, variant_id), populate_existing=True)


def _own_link(
    session: Session, workspace_id: UUID, variant_id: UUID, provider: str
) -> SaleLink | None:
    link = link_of(session, workspace_id, variant_id)
    return link if link and link.provider == provider else None


def prepare(session: Session, provider: str, actor: Actor, variant: CardVariant) -> Question:
    printing = variant.definition
    if printing.kind != "card":
        raise NotCollectedError
    link = _own_link(session, actor.workspace_id, variant.id, provider)
    entry = Listed(**link.entry) if link and link.entry else None
    known = None if entry else set_lists.of(session, provider, own_set(variant))
    _, product = pricing.matches(session, actor, [variant.id]).get(variant.id, (None, None))
    return Question(
        variant_id=variant.id,
        wanted=_wanted(variant),
        entry=entry,
        is_manual=bool(link and link.is_manual and link.entry),
        was_decided=bool(link and link.is_manual),
        raw_value=(
            (product.value, product.currency)
            if product and product.value and product.currency
            else None
        ),
        listed=tuple(set_lists.entries_of(known)) if known else None,
    )


def own_set(variant: CardVariant) -> set_lists.OwnSet:
    found = variant.definition.card_set
    return set_lists.OwnSet(variant.language, found.name, found.game_slug, found.id)


def _wanted(variant: CardVariant) -> matching.Wanted:
    printing = variant.definition
    # Some sources say it in the rarity only, others in the name too.
    is_treasure = variant.rarity == "TR" and "TR" not in variant.detail
    return matching.Wanted(
        name=printing.name,
        number=printing.number,
        set_name=printing.card_set.name,
        language=variant.language,
        artwork=variant.artwork,
        detail=", ".join(filter(None, [variant.detail, "TR"])) if is_treasure else variant.detail,
        finish=variant.finish,
        edition=variant.edition,
        is_reprint=variant.is_reprint,
        shares_number=BY_SLUG[printing.card_set.game_slug].shares_numbers,
    )


def decide(
    session: Session,
    actor: Actor,
    known: SetList,
    variants: Iterable[CardVariant],
    links: Mapping[UUID, SaleLink],
) -> None:
    """Say from the list of their set which entry these printings are. It costs no request.

    What a person decided stays. So does an entry that is newer than the list, or that is on it
    while nothing else fits: then only our words and the label's differ. Without an entry it is
    decided each time, because our rules may know the label by now.
    """
    listed = set_lists.entries_of(known)
    for variant in variants:
        link = links.get(variant.id)
        is_newer = bool(link and link.checked_at and link.checked_at >= known.read_at)
        if link and (
            link.is_manual or not link.checked_at or (is_newer and (link.entry or link.doubt))
        ):
            continue
        match = matching.find_in_list(_wanted(variant), listed)
        chosen = match.chosen
        status = "automatic" if chosen else "review" if match.candidates else "none"
        if link and link.entry:
            linked = link.entry["external_id"]
            fits = {entry.external_id for entry in (chosen, *match.candidates) if entry}
            if chosen and chosen.external_id == linked:
                continue
            if not fits and any(entry.external_id == linked for entry in listed):
                continue
            # They may be of another version. The source gives them again for the right entry.
            sales.remove_collected(session, actor.workspace_id, link.provider, variant.id)
        elif link and is_newer and status == link.status:
            continue
        _store(
            session,
            known.provider,
            actor,
            variant.id,
            status=status,
            doubt="",
            entry=chosen,
            candidates=match.candidates,
            # Its sales were not asked for yet.
            checked_at=None if chosen else known.read_at,
            graded=None,
        )


def link_known(
    session: Session, provider: str, actor: Actor, entries: Mapping[UUID, Listed]
) -> None:
    """Printings whose entry is sure already, by printing. It costs no request.

    What a person decided stays, and so does the question about an entry that sells for too little.
    """
    for variant_id, entry in entries.items():
        link = _own_link(session, actor.workspace_id, variant_id, provider)
        if link and (link.is_manual or link.doubt):
            continue
        if link and link.entry:
            if link.entry["external_id"] == entry.external_id:
                continue
            sales.remove_collected(session, actor.workspace_id, link.provider, variant_id)
            population.forget(session, actor.workspace_id, variant_id)
        _store(
            session,
            provider,
            actor,
            variant_id,
            status="automatic",
            doubt="",
            entry=entry,
            candidates=(),
            checked_at=None,
            graded=None,
        )
    tens = {variant_id: entry.ten_value for variant_id, entry in entries.items()}
    medians.compare_tens(session, actor.workspace_id, tens)


def unlink(session: Session, provider: str, actor: Actor, entries: Mapping[UUID, Listed]) -> None:
    """Undo `link_known` where the entry was not sure after all. What a person decided stays."""
    for variant_id, entry in entries.items():
        link = _own_link(session, actor.workspace_id, variant_id, provider)
        if (
            link
            and not link.is_manual
            and link.entry
            and link.entry["external_id"] == entry.external_id
        ):
            sales.remove_collected(session, actor.workspace_id, provider, variant_id)
            population.forget(session, actor.workspace_id, variant_id)
            session.delete(link)


def mark_prints(
    session: Session, actor: Actor, known: SetList, variants: Iterable[CardVariant]
) -> None:
    """Medians of another source do not say that they hold two prints. The list of the set does."""
    listed = set_lists.entries_of(known)
    by_answer: dict[bool, set[UUID]] = {False: set(), True: set()}
    for variant in variants:
        by_answer[matching.has_two_prints(_wanted(variant), listed)].add(variant.id)
    for are_mixed, variant_ids in by_answer.items():
        medians.mark_prints(session, actor.workspace_id, variant_ids, are_mixed=are_mixed)


def compare_tens(
    session: Session, actor: Actor, known: SetList, variants: Iterable[CardVariant]
) -> None:
    """The list says what a PSA 10 is worth, long before the sales of each card are read."""
    listed = set_lists.entries_of(known)
    tens: dict[UUID, Decimal | None] = {}
    for variant in variants:
        entry = matching.find_in_list(_wanted(variant), listed).chosen
        tens[variant.id] = entry.ten_value if entry else None
    medians.compare_tens(session, actor.workspace_id, tens)


def ask(source: SalesSource, budget: Budget, question: Question) -> Answer:
    """None to three requests."""
    with _translated(budget):
        match = matching.Match(question.entry)
        if match.chosen is None:
            match = (
                matching.find_in_list(question.wanted, question.listed)
                if question.listed is not None
                else _search(source, budget, question.wanted)
            )
        if match.chosen is None:
            return Answer(match)
        budget.spend(utcnow())
        known = source.about(match.chosen)
        return Answer(match, known.sold, known.graded, known.since)


def ask_about(source: SalesSource, budget: Budget, entry: Listed) -> Known:
    """What is known about an entry, in one request."""
    with _translated(budget):
        budget.spend(utcnow())
        return source.about(entry)


def read_list(source: SalesSource, budget: Budget, own: set_lists.NamedSet) -> set_lists.Found:
    """Two requests and more. None is made when there are too few left for all of them."""
    with _translated(budget):
        return set_lists.read(source, budget, own)


def read_directory(source: SalesSource, budget: Budget, game: str, language: str) -> list[KnownSet]:
    """The names of all sets of a game, in a few requests."""
    with _translated(budget):
        return set_lists.directory(source, budget, game, language)


def read_known_list(
    source: SalesSource, budget: Budget, known: KnownSet, language: str
) -> set_lists.Found:
    """The same as `read_list`, for a set whose key is known."""
    with _translated(budget):
        return set_lists.read_known(source, budget, known, language)


@contextmanager
def _translated(budget: Budget) -> Iterator[None]:
    try:
        yield
    except AskedToWaitError as error:
        budget.wait(error.seconds)
        raise SpentError from error
    except (AttributeError, KeyError, TypeError, ValueError, ArithmeticError) as error:
        # An answer of another shape than the source describes.
        raise SourceUnavailableError(type(error).__name__) from error


def _search(source: SalesSource, budget: Budget, wanted: matching.Wanted) -> matching.Match:
    if not wanted.number:
        return matching.Match(None)
    match = matching.Match(None)
    # The set's name can be another one at the source. Then the number has to do.
    for with_set in (True, False):
        budget.spend(utcnow())
        match = matching.find(wanted, source.search(matching.words_of(wanted, with_set=with_set)))
        if match.chosen or match.candidates:
            break
    return match


def save(
    session: Session, provider: str, actor: Actor, question: Question, answer: Answer, now: datetime
) -> int:
    """Return how many sales were new."""
    before = _own_link(session, actor.workspace_id, question.variant_id, provider)
    if bool(before and before.is_manual) != question.was_decided:
        # A person decided while we asked.
        return 0
    match, doubt = answer.match, ""
    if match.chosen and not question.is_manual and _is_too_cheap(session, question, answer, now):
        others = match.candidates or [
            Listed(**item) for item in (before.candidates if before else [])
        ]
        match = matching.Match(None, (match.chosen, *others))
        doubt = "price"
    status = "automatic" if match.chosen else "review" if match.candidates else "none"
    _store(
        session,
        provider,
        actor,
        question.variant_id,
        status="confirmed" if match.chosen and question.is_manual else status,
        doubt=doubt,
        entry=match.chosen,
        # Kept from the search, so that a person can still change the choice.
        candidates=match.candidates if question.entry is None or doubt else None,
        is_manual=question.is_manual,
        checked_at=now,
        graded=(asdict(answer.graded) if answer.graded else {}) if match.chosen else None,
    )
    if before and match.chosen != (Listed(**before.entry) if before.entry else None):
        population.forget(session, actor.workspace_id, question.variant_id)
    if match.chosen is None:
        sales.remove_collected(session, actor.workspace_id, provider, question.variant_id)
        return 0
    if answer.graded:
        population.keep(session, actor.workspace_id, question.variant_id, answer.graded, now.date())
    if before and before.entry and before.checked_at is None:
        # Asked afresh, so what an earlier answer said does not count any more.
        sales.remove_collected(session, actor.workspace_id, provider, question.variant_id)
    for grade, day in answer.since.items():
        # The source takes sales back: unpaid, an altered copy, or a price that cannot be right.
        sales.withdraw_collected(
            session,
            actor.workspace_id,
            question.variant_id,
            provider,
            Decimal(grade),
            after=day,
            known={sale.url for sale in answer.sold.get(grade, [])},
        )
        for other in SALES.keys() - {provider}:
            # The same sales, as another source told them before this one took over.
            sales.withdraw_collected(
                session,
                actor.workspace_id,
                question.variant_id,
                other,
                Decimal(grade),
                after=day - timedelta(days=1),
                known=(),
            )
    return sales.add_collected(
        session,
        actor.workspace_id,
        question.variant_id,
        provider,
        [
            SaleDetails(
                kind="completed_sale",
                sold_on=sale.sold_on,
                amount=sale.amount,
                bucket=Bucket("PSA", Decimal(grade), None, sale.currency),
                marketplace=sale.marketplace[:80],
                url=sale.url,
            )
            for grade, found in answer.sold.items()
            for sale in found
        ],
    )


def refresh(session: Session, redis: Redis, actor: Actor, variant: CardVariant) -> None:
    """Ask now, for somebody who waits."""
    actor.require_editor()
    kind = source_in_use()
    if kind is None:
        raise NotCollectedError
    wanted = prepare(session, kind.key, actor, variant)
    try:
        with kind() as source:
            budget = budget_of(redis, kind, is_background=False)
            answer = ask(source, budget, wanted)
    except SpentError as error:
        raise SalesSourceQuotaError from error
    except SourceUnavailableError as error:
        log.warning("graded_sales_failed", error=str(error))
        raise SalesSourceFailedError from error
    except RedisError as error:
        raise ServiceUnavailableError from error
    save(session, kind.key, actor, wanted, answer, utcnow())


def choose(session: Session, actor: Actor, variant: CardVariant, external_id: str | None) -> None:
    """A person says which entry this printing is, or that none of them is."""
    actor.require_editor()
    link = link_of(session, actor.workspace_id, variant.id)
    if link is None:
        raise NotFoundError
    known = [Listed(**item) for item in ([link.entry] if link.entry else []) + link.candidates]
    chosen = next((entry for entry in known if entry.external_id == external_id), None)
    if external_id is not None and chosen is None:
        raise NotFoundError
    if link.entry is None or link.entry["external_id"] != external_id:
        sales.remove_collected(session, actor.workspace_id, link.provider, variant.id)
        population.forget(session, actor.workspace_id, variant.id)
    _store(
        session,
        link.provider,
        actor,
        variant.id,
        status="confirmed" if chosen else "none",
        doubt="",
        entry=chosen,
        candidates=[entry for entry in known if entry != chosen],
        is_manual=True,
        # The next check comes at once, except when there is nothing to ask.
        checked_at=None if chosen else link.checked_at,
        graded=None,
    )
    kept = {"entry": asdict(chosen) if chosen else None}
    session.execute(
        insert(SaleChoice)
        .values(
            workspace_id=actor.workspace_id,
            variant_id=variant.id,
            provider=link.provider,
            **kept,
        )
        .on_conflict_do_update(index_elements=["workspace_id", "variant_id", "provider"], set_=kept)
    )
    medians.set_print_known(session, actor.workspace_id, variant.id, is_known=chosen is not None)
    audit.record(
        session,
        "sales.matched",
        actor_user_id=actor.user.id,
        subject_type="card_variant",
        subject_id=variant.id,
        details={"provider": link.provider, "external_id": external_id},
    )


def restore_choices(session: Session, provider: str, actor: Actor) -> None:
    """What a person chose at this source counts again, after another one was in use."""
    rows = session.execute(
        select(SaleChoice)
        .join(
            SaleLink,
            and_(
                SaleLink.workspace_id == SaleChoice.workspace_id,
                SaleLink.variant_id == SaleChoice.variant_id,
            ),
        )
        .where(
            SaleChoice.workspace_id == actor.workspace_id,
            SaleChoice.provider == provider,
            SaleLink.provider != provider,
        )
    )
    for choice in rows.scalars().all():
        _store(
            session,
            provider,
            actor,
            choice.variant_id,
            status="confirmed" if choice.entry else "none",
            doubt="",
            entry=Listed(**choice.entry) if choice.entry else None,
            candidates=(),
            is_manual=True,
            checked_at=None,
            graded=None,
        )


def purge(session: Session, workspace_id: UUID) -> int:
    """Remove everything that was collected for one workspace."""
    session.execute(delete(SaleLink).where(SaleLink.workspace_id == workspace_id))
    session.execute(delete(SaleChoice).where(SaleChoice.workspace_id == workspace_id))
    return sum(sales.remove_collected(session, workspace_id, key) for key in SALES)


def _is_too_cheap(session: Session, question: Question, answer: Answer, now: datetime) -> bool:
    recent = [sale for sale in answer.sold.get("10", []) if sale.sold_on >= now.date() - RECENT]
    if question.raw_value is None or len(recent) < ENOUGH_SALES:
        return False
    amount, currency = question.raw_value
    raw = currencies.latest(session).convert(amount, currency, recent[0].currency)
    return raw is not None and median(sale.amount for sale in recent) < raw * LEAST_OF_RAW


def _store(
    session: Session,
    provider: str,
    actor: Actor,
    variant_id: UUID,
    *,
    entry: Listed | None,
    candidates: "list[Listed] | tuple[Listed, ...] | None",
    **values: object,
) -> None:
    """`candidates=None` leaves the known ones."""
    values |= {"provider": provider, "entry": entry and asdict(entry)}
    if candidates is not None:
        values["candidates"] = [asdict(item) for item in candidates[:MOST_CANDIDATES]]
    session.execute(
        insert(SaleLink)
        .values(workspace_id=actor.workspace_id, variant_id=variant_id, **values)
        .on_conflict_do_update(index_elements=["workspace_id", "variant_id"], set_=values)
    )
