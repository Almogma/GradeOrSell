"""Checks a workspace for changes that its owner should know about."""

from collections.abc import Collection, Mapping, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal, cast
from uuid import UUID

from sqlalchemy import ColumnElement, Row, and_, func, not_, or_, select, text, update
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import bind_workspace, one_of, session_scope
from gradeorsell.core.money import Currency
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.identity.service import Actor, owner_of
from gradeorsell.modules.intelligence import monitoring
from gradeorsell.modules.intelligence.ranking import JOB as RANKING_JOB
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.notifications.models import Alert, AlertPreferences, PriceTarget
from gradeorsell.modules.notifications.rules import (
    BUY_FRESH,
    BUY_QUIET,
    PERIOD,
    UPDATES,
    gain_move,
    is_news,
    is_reached,
    price_move,
)
from gradeorsell.modules.notifications.values import (
    AdviceChange,
    AlertSettings,
    Details,
    Direction,
    GainMove,
    GradedMove,
    Group,
    HealthProblem,
    Kind,
    LateBackup,
    PriceMove,
    SilentSource,
    TargetReached,
    WatchReached,
    WorthThePrice,
)
from gradeorsell.modules.pricing import history
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.recommendations import past
from gradeorsell.modules.recommendations import service as recommendations
from gradeorsell.modules.system import service as system
from gradeorsell.modules.watchlist import service as watchlist

_BACKUPS: Mapping[Literal["here", "elsewhere"], str] = {
    "here": system.BACKUP_JOB,
    "elsewhere": system.OFFSITE_JOB,
}
_TOLD_ELSEWHERE = frozenset[monitoring.Worker]({"prices", "ranking"})
"""A silent source and a late ranking have alerts of their own."""
RANKING_LATE = timedelta(days=1)
"""It runs whenever prices came, so a day with nothing but errors is no accident."""
_ONE_AT_A_TIME = text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))")


def check(workspace_id: UUID, settings: Settings, *, now: datetime | None = None) -> int:
    """Return how many alerts were added.

    All of it is one transaction that compares with what earlier checks left. So a check
    that dies leaves nothing behind, and one that runs twice adds nothing the second time.
    """
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        session.execute(_ONE_AT_A_TIME, {"key": f"alerts:{workspace_id}"})
        # After the wait, so that a later check never adds an earlier alert.
        now = now or utcnow()
        actor = owner_of(session, workspace_id)
        wanted = settings_of(session, actor)
        found = [
            *_target_alerts(session, actor, now),
            *_watch_alerts(session, actor, now),
            *_price_alerts(session, actor, wanted, now),
            *_advice_alerts(session, actor, wanted, now),
            *_buy_alerts(session, actor, settings, wanted, now),
            *_source_alerts(session, actor, wanted, now),
            *_server_alerts(session, actor, wanted, now),
            *_health_alerts(session, actor, settings, wanted, now),
        ]
        session.add_all(found)
    return len(found)


def _alert(
    actor: Actor,
    kind: Kind,
    details: Details,
    now: datetime,
    *,
    card_id: UUID | None = None,
    variant_id: UUID | None = None,
) -> Alert:
    return Alert(
        workspace_id=actor.workspace_id,
        kind=kind,
        owned_card_id=card_id,
        variant_id=variant_id,
        details=details.model_dump(mode="json"),
        created_at=now,
    )


def _ungraded_with_price(
    session: Session, actor: Actor, *only: ColumnElement[bool]
) -> Sequence[Row[UUID, UUID, PriceProduct]]:
    """Each printing with its first copy and the product that gives its price."""
    return session.execute(
        select(OwnedCard.variant_id, OwnedCard.id, PriceProduct)
        .join(PriceMatch, pricing.is_match_of_copy())
        .join(PriceMatch.product)
        .where(
            held_by(actor.workspace_id),
            OwnedCard.grading_company.is_(None),
            PriceProduct.amount > 0,
            *only,
        )
        .ext(distinct_on(OwnedCard.variant_id))
        .order_by(OwnedCard.variant_id, OwnedCard.created_at, OwnedCard.id)
    ).all()


def _target_alerts(session: Session, actor: Actor, now: datetime) -> list[Alert]:
    """The user asked for each of these, so no setting turns them off."""
    waiting = {
        target.variant_id: target
        for target in session.scalars(
            select(PriceTarget).where(
                PriceTarget.workspace_id == actor.workspace_id, PriceTarget.reached_at.is_(None)
            )
        )
    }
    if not waiting:
        return []
    rates = currencies.latest(session)
    alerts = []
    for variant_id, card_id, product in _ungraded_with_price(
        session, actor, one_of(OwnedCard.variant_id, waiting)
    ):
        target = waiting[variant_id]
        direction = cast(Direction, target.direction)
        # The price that counts changes over to the sales when the two lie apart. That is no fall
        # of the market price, which this alert is about.
        price = product.amount if direction == "below" else product.value
        amount = price and rates.convert(price, product.currency or "", target.currency)
        if not amount or not is_reached(direction, target.amount, amount):
            continue
        target.reached_at = now
        details = TargetReached(
            direction=direction,
            target=target.amount,
            amount=amount,
            currency=cast(Currency, target.currency),
        )
        alerts.append(_alert(actor, "target", details, now, card_id=card_id, variant_id=variant_id))
    return alerts


def _watch_alerts(session: Session, actor: Actor, now: datetime) -> list[Alert]:
    """The user asked for each of these too. A price that is not sure keeps waiting."""
    alerts = []
    for found in watchlist.reached(session, actor):
        item = found.watch
        if found.now is None:
            continue
        item.reached_at = now
        name = split_name(item.product.name, item.product.number)
        details = WatchReached(
            product_id=item.product_id,
            name=name.name,
            number=item.product.number,
            version=", ".join(filter(None, (name.artwork, name.detail))),
            set_name=item.product.set_name,
            language=item.product.language,
            grade=cast(watchlist.Grade, item.grade),
            direction=cast(Direction, item.direction),
            target=item.amount,
            amount=found.now.amount.quantize(Decimal("0.0001")),
            currency=cast(Currency, item.currency),
            sales=found.now.sales,
            last_sold_on=found.now.last_sold_on,
        )
        alerts.append(_alert(actor, "watch", details, now))
    return alerts


def _price_alerts(
    session: Session, actor: Actor, wanted: AlertSettings, now: datetime
) -> list[Alert]:
    if not wanted.prices:
        return []
    owned = _ungraded_with_price(session, actor)
    weekly = history.recent_changes(session, [row[2] for row in owned], [PERIOD.days], now)
    told = _last_told_prices(session, actor, now)
    alerts = []
    for variant_id, card_id, product in owned:
        amount = product.amount
        if amount is None:
            continue
        # What the user was told last is the price to compare with, not the one before it.
        last = told.get(variant_id)
        change = weekly.get(product.id, {}).get(PERIOD.days)
        if last is not None and last.currency == product.currency:
            before = last.amount
        elif change is not None:
            before = amount / (1 + change)
        else:
            continue
        fraction = price_move(before, amount, wanted)
        if fraction is None:
            continue
        details = PriceMove(
            before=before.quantize(Decimal("0.0001")),
            amount=amount,
            currency=product.currency,
            fraction=fraction,
        )
        alerts.append(_alert(actor, "price", details, now, card_id=card_id, variant_id=variant_id))
    return alerts


def _last_told_prices(session: Session, actor: Actor, now: datetime) -> dict[UUID, PriceMove]:
    return {
        variant_id: PriceMove.model_validate(details)
        for variant_id, details in session.execute(
            select(Alert.variant_id, Alert.details)
            .where(
                Alert.workspace_id == actor.workspace_id,
                Alert.kind == "price",
                Alert.created_at > now - PERIOD,
            )
            .ext(distinct_on(Alert.variant_id))
            .order_by(Alert.variant_id, Alert.id.desc())
        )
        if variant_id is not None
    }


def _advice_alerts(
    session: Session, actor: Actor, wanted: AlertSettings, now: datetime
) -> list[Alert]:
    currency = cast(Currency, actor.user.preferences.currency)
    found, _ = recommendations.search(
        session, actor, recommendations.Wanted(cards=CardFilter()), currency, sort="score"
    )
    # Past advice is kept also when alerts about it are off.
    compared = past.record(session, actor, found, now)
    told = _last_told_numbers(session, actor)
    news: list[tuple[recommendations.Opportunity, Kind, Details]] = []
    for item in compared:
        if item.is_new_category:
            category = item.now.advice.category
            if wanted.advice and is_news(item.before.advice.category, category):
                change = AdviceChange(before=item.before.advice.category, now=category)
                news.append((item.now, "advice", change))
            # The new advice already says that the numbers are different.
            continue
        if wanted.graded and (move := _graded_move(item, told, wanted)):
            news.append((item.now, "graded", move))
        if wanted.gains and (gain := _gain_move(item, told, wanted)):
            news.append((item.now, "gain", gain))
    return [
        _alert(actor, kind, details, now, card_id=card.card_id, variant_id=card.variant_id)
        for card, kind, details in news
    ]


type _Told = dict[tuple[str, UUID | None], Alert]


def _last_told_numbers(session: Session, actor: Actor) -> _Told:
    return {
        (alert.kind, alert.owned_card_id): alert
        for alert in session.scalars(
            select(Alert)
            .where(Alert.workspace_id == actor.workspace_id, Alert.kind.in_(("graded", "gain")))
            .ext(distinct_on(Alert.kind, Alert.owned_card_id))
            .order_by(Alert.kind, Alert.owned_card_id, Alert.id.desc())
        )
    }


def _before[Move: (GradedMove, GainMove)](
    model: type[Move], item: past.Compared, told: Alert | None, kept: Decimal | None
) -> Decimal | None:
    """What the user was told last, or what was kept with the advice if that is newer."""
    if told is not None and told.created_at > item.before.created_at:
        last = model.model_validate(told.details)
        if last.currency == item.now.currency:
            return last.amount
    return kept


def _graded_move(item: past.Compared, told: _Told, wanted: AlertSettings) -> GradedMove | None:
    last = told.get(("graded", item.now.card_id))
    before = _before(GradedMove, item, last, item.before.advice.top_value)
    amount = item.now.advice.top_value
    if before is None or amount is None:
        return None
    fraction = price_move(before, amount, wanted)
    if fraction is None:
        return None
    return GradedMove(before=before, amount=amount, currency=item.now.currency, fraction=fraction)


def _gain_move(item: past.Compared, told: _Told, wanted: AlertSettings) -> GainMove | None:
    earlier, now = item.before.advice.expectation, item.now.advice.expectation
    last = told.get(("gain", item.now.card_id))
    before = _before(GainMove, item, last, earlier.versus_raw if earlier else None)
    if before is None or now is None or not gain_move(before, now.versus_raw, wanted):
        return None
    return GainMove(before=before, amount=now.versus_raw, currency=item.now.currency)


def _buy_alerts(
    session: Session, actor: Actor, settings: Settings, wanted: AlertSettings, now: datetime
) -> list[Alert]:
    """Cards that are in the shops, and not in the collection."""
    if not wanted.buying or not buying.is_available(settings):
        return []
    currency = cast(Currency, actor.user.preferences.currency)
    try:
        per_dollar = buying.dollar_rate(session, currency)
        drops = buying.dropped(session, actor, settings, wanted.min_buy_gain, PERIOD.days, now)
    except buying.MissingRateError:
        # A new server has no exchange rates in its first minutes. The other alerts go on.
        return []
    told = _last_told_buys(session, actor, now)
    return [
        _alert(actor, "buy", _worth_the_price(drop, per_dollar, currency, wanted), now)
        for drop in drops
        # Who asks for more since then has not been told about this.
        if told.get(drop.pick.product.id, Decimal(-1)) < wanted.min_buy_gain
    ]


def _last_told_buys(session: Session, actor: Actor, now: datetime) -> dict[UUID, Decimal]:
    """The highest gain that was wanted when each card was told."""
    told: dict[UUID, Decimal] = {}
    for details in session.scalars(
        select(Alert.details).where(
            Alert.workspace_id == actor.workspace_id,
            Alert.kind == "buy",
            Alert.created_at > now - BUY_QUIET,
        )
    ):
        item = WorthThePrice.model_validate(details)
        told[item.product_id] = max(item.wanted, told.get(item.product_id, item.wanted))
    return told


def _worth_the_price(
    drop: buying.Drop, per_dollar: Decimal, currency: Currency, wanted: AlertSettings
) -> WorthThePrice:
    product, offer = drop.pick.product, drop.pick.offer
    name = split_name(product.name, product.number)

    def money(dollars: Decimal) -> Decimal:
        return (dollars * per_dollar).quantize(Decimal("0.01"))

    return WorthThePrice(
        product_id=product.id,
        name=name.name,
        number=product.number,
        version=", ".join(filter(None, (name.artwork, name.detail))),
        set_name=product.set_name,
        language=product.language,
        before=money(drop.before),
        amount=money(drop.pick.card.price),
        most=money(offer.most),
        currency=currency,
        gain=offer.gain.quantize(Decimal("0.0001")),
        average=drop.average.quantize(Decimal("0.0001")),
        wanted=wanted.min_buy_gain,
    )


def _source_alerts(
    session: Session, actor: Actor, wanted: AlertSettings, now: datetime
) -> list[Alert]:
    """One for each time that the price source stops, not one for each check."""
    if not wanted.sources:
        return []
    return [
        alert
        for provider in pricing.current_sources()
        for silence in _silences(session, provider, now)
        if (alert := _told_once(session, actor, "source", silence, now))
    ]


def _silences(session: Session, provider: str, now: datetime) -> list[SilentSource]:
    """The source as a whole, or the markets of it that stopped while others go on."""
    last_seen = pricing.last_seen(session, provider)
    if last_seen is None:
        return []
    if now - last_seen > pricing.SILENT_AFTER:
        return [SilentSource(provider=provider, last_seen=last_seen)]
    return [
        SilentSource(provider=provider, last_seen=seen, game=game, language=language)
        for (game, language), seen in pricing.silent_markets(session, provider, now).items()
    ]


def _server_alerts(
    session: Session, actor: Actor, wanted: AlertSettings, now: datetime
) -> list[Alert]:
    if not wanted.server or not actor.is_admin:
        return []
    late = [
        LateBackup(copy_kind=copy_kind, last=last)
        for copy_kind, job in _BACKUPS.items()
        # A server without this kind of backup never tries one.
        if system.was_tried(session, job)
        and not system.backup_is_recent(last := system.last_success(session, job), now)
    ]
    if system.last_run_failed(session, RANKING_JOB):
        last = system.last_success(session, RANKING_JOB)
        if last is None or now - last > RANKING_LATE:
            late.append(LateBackup(copy_kind="ranking", last=last))
    return [alert for item in late if (alert := _told_once(session, actor, "server", item, now))]


def _health_alerts(
    session: Session, actor: Actor, settings: Settings, wanted: AlertSettings, now: datetime
) -> list[Alert]:
    """One for each time that something breaks. What stays broken without a known beginning is told
    once a week."""
    if not wanted.server or not actor.is_admin:
        return []
    today = now.date()
    monday = today - timedelta(days=today.weekday())
    queue = monitoring.waiting(get_redis())
    problems = [
        *(
            HealthProblem(
                problem="unusual_ranking",
                subject=f"{ranking.game_slug} {ranking.language}",
                since=ranking.ranked_on,
            )
            for ranking in monitoring.latest_unusual(session)
        ),
        *(
            HealthProblem(
                problem="job",
                subject=job.worker,
                since=job.last_success.date() if job.last_success else None,
            )
            for job in monitoring.jobs(session, settings, now)
            if job.state in ("failing", "late") and job.worker not in _TOLD_ELSEWHERE
        ),
        *(
            HealthProblem(problem="discrepancy", subject=check, since=monday)
            for check, count in monitoring.checks(session, now).items()
            if count
        ),
    ]
    if queue is not None and queue > monitoring.LONG_QUEUE:
        problems.append(HealthProblem(problem="queue", subject="", since=monday))
    if system.last_run_failed(session, system.UPDATE_JOB):
        failed = system.last_run(session, system.UPDATE_JOB)
        problems.append(
            HealthProblem(problem="update", subject="", since=failed.date() if failed else None)
        )
    return [
        alert for item in problems if (alert := _told_once(session, actor, "health", item, now))
    ]


def _told_once(
    session: Session, actor: Actor, kind: Kind, details: Details, now: datetime
) -> Alert | None:
    """None when an alert with the same details was added before."""
    was_told = session.scalar(
        select(Alert.id)
        .where(
            Alert.workspace_id == actor.workspace_id,
            Alert.kind == kind,
            Alert.details == details.model_dump(mode="json"),
        )
        .limit(1)
    )
    return None if was_told else _alert(actor, kind, details, now)


def settings_of(session: Session, actor: Actor) -> AlertSettings:
    saved = session.get(AlertPreferences, actor.workspace_id)
    return AlertSettings.model_validate(saved.inputs) if saved else AlertSettings()


def save_settings(session: Session, actor: Actor, wanted: AlertSettings) -> None:
    actor.require_editor()
    inputs = wanted.model_dump(mode="json")
    values = {"inputs": inputs, "updated_at": utcnow()}
    session.execute(
        insert(AlertPreferences)
        .values(workspace_id=actor.workspace_id, **values)
        .on_conflict_do_update(index_elements=["workspace_id"], set_=values)
    )
    audit.record(session, "alerts.settings_changed", actor_user_id=actor.user.id, details=inputs)


def target_of(session: Session, actor: Actor, card_id: UUID) -> PriceTarget | None:
    card = inventory.get(session, actor, card_id)
    return session.get(PriceTarget, (actor.workspace_id, card.variant_id))


def set_target(
    session: Session, actor: Actor, card_id: UUID, direction: Direction, amount: Decimal
) -> PriceTarget:
    """Replaces the one that is there, and waits again if it was reached."""
    actor.require_editor()
    card = inventory.get(session, actor, card_id)
    return session.merge(
        PriceTarget(
            workspace_id=actor.workspace_id,
            variant_id=card.variant_id,
            direction=direction,
            amount=amount,
            currency=actor.user.preferences.currency,
            created_at=utcnow(),
            reached_at=None,
        )
    )


def remove_target(session: Session, actor: Actor, card_id: UUID) -> None:
    actor.require_editor()
    if target := target_of(session, actor, card_id):
        session.delete(target)


def _is_in(group: Group, now: datetime) -> ColumnElement[bool]:
    needs_action = and_(
        Alert.kind.not_in(UPDATES),
        or_(Alert.kind != "buy", Alert.created_at > now - BUY_FRESH),
    )
    return needs_action if group == "action" else not_(needs_action)


def search(
    session: Session,
    actor: Actor,
    *,
    group: Group | None,
    kind: Kind | None,
    only_unread: bool,
    limit: int,
    offset: int,
) -> tuple[Sequence[Alert], int]:
    conditions = [Alert.workspace_id == actor.workspace_id]
    if group is not None:
        conditions.append(_is_in(group, utcnow()))
    if kind is not None:
        conditions.append(Alert.kind == kind)
    if only_unread:
        conditions.append(Alert.read_at.is_(None))
    total = session.scalar(select(func.count()).select_from(Alert).where(*conditions)) or 0
    alerts = session.scalars(
        select(Alert)
        .where(*conditions)
        .order_by(Alert.created_at.desc(), Alert.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return alerts, total


def unread_since(session: Session, workspace_id: UUID, moment: datetime) -> Sequence[Alert]:
    """What needs an action, from the oldest. The daily summary counts the updates."""
    return session.scalars(
        select(Alert)
        .where(
            Alert.workspace_id == workspace_id,
            Alert.read_at.is_(None),
            Alert.created_at > moment,
            _is_in("action", utcnow()),
        )
        .order_by(Alert.created_at, Alert.id)
    ).all()


def updates_since(
    session: Session, actor: Actor, since: datetime, now: datetime
) -> list[tuple[Kind, int]]:
    """How many there were of each kind, without the kinds that had none."""
    found = {
        row[0]: row[1]
        for row in session.execute(
            select(Alert.kind, func.count())
            .where(
                Alert.workspace_id == actor.workspace_id,
                Alert.kind.in_(UPDATES),
                Alert.created_at > since,
                Alert.created_at <= now,
            )
            .group_by(Alert.kind)
        )
    }
    return [(kind, found[kind]) for kind in UPDATES if kind in found]


def count_unread(session: Session, actor: Actor, group: Group) -> int:
    return search(session, actor, group=group, kind=None, only_unread=True, limit=0, offset=0)[1]


def mark_read(
    session: Session, actor: Actor, alert_ids: Collection[UUID] | None, group: Group | None
) -> None:
    """The given alerts, or all of them. With a group, only those that are in it."""
    actor.require_editor()
    statement = update(Alert).where(
        Alert.workspace_id == actor.workspace_id, Alert.read_at.is_(None)
    )
    if alert_ids is not None:
        statement = statement.where(Alert.id.in_(alert_ids))
    if group is not None:
        statement = statement.where(_is_in(group, utcnow()))
    session.execute(statement.values(read_at=utcnow()))
