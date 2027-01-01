"""Celery application. Start with `celery -A gradeorsell.worker.app worker` or `beat`."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import structlog
from celery import Celery
from celery.schedules import crontab
from celery.signals import (
    heartbeat_sent,
    setup_logging,
    task_postrun,
    task_prerun,
    worker_process_init,
    worker_ready,
)
from sqlalchemy.orm import Session

from gradeorsell import models  # noqa: F401
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.queue import QUEUE
from gradeorsell.core.redis import get_redis
from gradeorsell.core.storage import get_storage
from gradeorsell.core.telemetry import configure_logging, configure_telemetry
from gradeorsell.modules.assistant import service as assistant
from gradeorsell.modules.buying import collect as buying
from gradeorsell.modules.currencies import sync as currencies
from gradeorsell.modules.daily_summary import service as daily_summary
from gradeorsell.modules.graded_sales import collect as graded_sales
from gradeorsell.modules.graded_sales import collect_medians
from gradeorsell.modules.graded_sales.registry import median_source
from gradeorsell.modules.graded_sales.service import is_on as collects_graded_sales
from gradeorsell.modules.identity import notices, password_links
from gradeorsell.modules.identity.service import purge_expired_sessions, workspace_ids
from gradeorsell.modules.inspection.service import remove_unclaimed_files
from gradeorsell.modules.intelligence import ranking, shadow_trading
from gradeorsell.modules.intelligence import service as intelligence
from gradeorsell.modules.intelligence.signals import METHOD
from gradeorsell.modules.market_sales import collect as market_sales
from gradeorsell.modules.market_sales.registry import transaction_source
from gradeorsell.modules.marketplaces.registry import PROVIDERS, enabled_providers, near_mint_source
from gradeorsell.modules.messaging import service as messaging
from gradeorsell.modules.messaging.channels import ChannelError
from gradeorsell.modules.notifications.service import check
from gradeorsell.modules.price_updates import rules as price_rounds
from gradeorsell.modules.price_updates import service as price_updates
from gradeorsell.modules.pricing.history import fill, has_products
from gradeorsell.modules.pricing.service import SYNC_JOB
from gradeorsell.modules.pricing.sync import ask_version, match_all_workspaces, sync
from gradeorsell.modules.system import service as system
from gradeorsell.modules.system.jobs import forget_runs, run_once
from gradeorsell.modules.watchlist import service as watchlist

PAST_DAYS_PER_RUN = 5
BEAT_EVERY = timedelta(minutes=1)
_beaten: dict[str, datetime] = {}

# Somebody is waiting for these, so a mail server gets a few chances within minutes.
_SEND_AGAIN: dict[str, Any] = {
    "autoretry_for": (ChannelError,),
    "retry_backoff": 10,
    "retry_backoff_max": 120,
    "max_retries": 4,
}

app = Celery("gradeorsell", broker=get_settings().redis_url.get_secret_value())
app.conf.update(
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=20 * 60,
    task_soft_time_limit=18 * 60,
    # Redis redelivers unacknowledged tasks after this time. It must exceed the time limit.
    broker_transport_options={"visibility_timeout": 60 * 60},
    broker_connection_retry_on_startup=True,
    task_default_queue=QUEUE,
    timezone="UTC",
    beat_schedule={
        "heartbeat": {
            "task": "system.heartbeat",
            "schedule": 60.0,
            "options": {"expires": 55},
        },
        # Looks each hour whether a round is due. How often it is, is chosen in the application.
        "update-prices": {
            "task": price_updates.JOB,
            "schedule": crontab(minute=str(price_rounds.MINUTE)),
            "options": {"expires": 1800},
        },
        # Cards to buy have a limit of their own, and do not wait for a round.
        "look-for-cards-to-buy": {
            "task": buying.JOB,
            "schedule": crontab(minute="37"),
            "options": {"expires": 1800},
        },
        # Its source allows a few requests a day, and one round uses them up.
        "collect-raw-sales": {
            "task": market_sales.JOB,
            "schedule": crontab(minute="33", hour="*/6"),
            "options": {"expires": 1800},
        },
        # A few past days at a time, until all are here. Then this does nothing.
        "fill-price-history": {
            "task": "pricing.history",
            "schedule": crontab(minute="52"),
        },
        # It asks no source, and does nothing while the prices are the same. New ones start it too:
        # this is for a run that died.
        "rank-the-market": {
            "task": ranking.JOB,
            "schedule": crontab(minute="47"),
        },
        # Published once on each working day, in the afternoon in Frankfurt.
        "sync-exchange-rates": {
            "task": "currencies.sync",
            "schedule": crontab(minute="22", hour="*/3"),
        },
        # After the prices. A change that a run missed is found by the next one.
        "check-alerts": {
            "task": "notifications.check",
            "schedule": crontab(minute="7"),
        },
        "purge-expired-sessions": {
            "task": "identity.purge_expired_sessions",
            "schedule": crontab(minute="17"),
        },
        "remove-unclaimed-photos": {
            "task": "inspection.remove_unclaimed_photos",
            "schedule": crontab(hour="3", minute="40"),
        },
    },
)


@setup_logging.connect
def _logging(**_: Any) -> None:
    # The scheduler writes to the same files.
    configure_logging(get_settings(), "worker")


@task_prerun.connect
def _name_task(task_id: str, task: Any, **_: Any) -> None:
    """In each line that is written while the task runs."""
    structlog.contextvars.bind_contextvars(task=task.name, task_id=task_id)


@task_postrun.connect
def _forget_task(**_: Any) -> None:
    structlog.contextvars.unbind_contextvars("task", "task_id")


@worker_process_init.connect
def _telemetry(**_: Any) -> None:
    configure_telemetry(get_settings(), "gradeorsell-worker")


@worker_ready.connect
def _first_heartbeat(**_: Any) -> None:
    system.beat(get_redis())
    sync_exchange_rates.delay()
    # A computer that was off has missed its rounds. This makes up for them.
    update_prices.delay()
    # An update of the app can know more names than the version before it.
    match_everything.delay()
    rank_the_market.delay()


@heartbeat_sent.connect
def _alive(**_: Any) -> None:
    """From the main process, so that a worker whose hands are full is not reported missing."""
    now = utcnow()
    if "at" not in _beaten or now - _beaten["at"] >= BEAT_EVERY:
        _beaten["at"] = now
        system.beat(get_redis())


@app.task(name="system.heartbeat")
def heartbeat() -> None:
    system.beat(get_redis())


@app.task(
    name="identity.purge_expired_sessions",
    autoretry_for=(Exception,),
    retry_backoff=30,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def purge_sessions(hour: str | None = None) -> None:
    key = hour or utcnow().strftime("%Y-%m-%dT%H")
    run_once(
        "identity.purge_expired_sessions",
        key,
        lambda session: f"removed {purge_expired_sessions(session, get_settings())}",
    )


@app.task(name=price_updates.JOB)
def update_prices(when: str = "") -> None:
    """Ask every source for what is new. Each has its own limits, and says when it is done."""
    now, is_wanted_now = utcnow(), when == price_updates.NOW
    with session_scope() as session:
        if not is_wanted_now and not price_updates.is_round_due(session, now):
            return

    def ask(_: Session) -> str:
        for task in (
            sync_prices,
            collect_graded_medians,
            collect_graded_sales,
        ):
            task.delay()
        return "asked all sources"

    key = "%Y-%m-%dT%H:%M" if is_wanted_now else "%Y-%m-%dT%H"
    run_once(price_updates.JOB, now.strftime(key), ask)


@app.task(name="pricing.sync")
def sync_prices() -> None:
    """Each source on its own, so that one that does not answer does not stop the others."""
    for provider in enabled_providers(get_settings()):
        sync_price_source.delay(provider.key)


@app.task(name="pricing.sync_source")
def sync_price_source(provider_key: str) -> None:
    """Start the parts that have not succeeded for its newest data."""
    provider = PROVIDERS[provider_key]()
    version = ask_version(provider)
    for part in provider.parts():
        sync_price_part.delay(provider_key, part, version)


@app.task(name="pricing.sync_part")
def sync_price_part(provider_key: str, part: str, version: str) -> None:
    # No retry here: the hourly run starts a failed part again.
    provider = PROVIDERS[provider_key]()
    ran = run_once(SYNC_JOB, f"{provider_key}:{part}:{version}", lambda _: sync(provider, part))
    if ran:
        match_everything.delay()
        rank_the_market.delay()


@app.task(name="pricing.match")
def match_everything() -> None:
    match_all_workspaces()


@app.task(name="pricing.history")
def fill_price_history() -> None:
    for provider in enabled_providers(get_settings()):
        fill_history_of_source.delay(provider.key)


@app.task(name="pricing.history_of_source")
def fill_history_of_source(provider_key: str) -> None:
    with session_scope() as session:
        is_ready = has_products(session, provider_key)
    if is_ready:
        fill(PROVIDERS[provider_key](), limit=PAST_DAYS_PER_RUN)


@app.task(name="currencies.sync")
def sync_exchange_rates(hour: str | None = None) -> None:
    if not get_settings().exchange_rates:
        return

    def work(session: Session) -> str:
        with currencies.default_client() as client:
            return f"{currencies.sync(session, client)} new rates"

    run_once(currencies.SYNC_JOB, hour or utcnow().strftime("%Y-%m-%dT%H"), work)


@app.task(name=graded_sales.JOB)
def collect_graded_sales(hour: str | None = None) -> None:
    if collects_graded_sales(get_settings()):
        run_once(
            graded_sales.JOB,
            hour or utcnow().strftime("%Y-%m-%dT%H"),
            lambda _: graded_sales.collect(get_redis()),
        )


@app.task(name=buying.JOB)
def look_for_cards_to_buy(hour: str | None = None) -> None:
    if collects_graded_sales(get_settings()):
        run_once(
            buying.JOB,
            hour or utcnow().strftime("%Y-%m-%dT%H"),
            lambda _: buying.collect(get_redis(), _to_look_up(), watchlist.to_look_up()),
        )


def _to_look_up() -> list[UUID]:
    # In a transaction of its own, because the collecting takes minutes.
    with session_scope() as session:
        return intelligence.to_look_up(session)


@app.task(name=ranking.JOB)
def rank_the_market() -> None:
    """Once for each day and each time that prices came. Before the first ones it is not done."""
    now = utcnow()
    with session_scope() as session:
        newest = ranking.newest_prices(session, get_settings())
        if near_mint_source(get_settings()) is None:
            # Its ranking goes, so the same prices have to be ranked again when it is back.
            forget_runs(session, ranking.JOB, "")
    run_once(
        ranking.JOB,
        f"{METHOD}:{now:%Y-%m-%d}:{newest}",
        lambda session: ranking.refresh(session, get_settings(), now),
    )
    keep_shadow_portfolios.delay()


@app.task(name=shadow_trading.JOB)
def keep_shadow_portfolios() -> None:
    """After each ranking. Cards that nobody buys, and what became of the earlier ones."""
    now = utcnow()
    with session_scope() as session:
        newest = ranking.newest_prices(session, get_settings())
    run_once(
        shadow_trading.JOB,
        f"{now:%Y-%m-%d}:{newest}",
        lambda session: shadow_trading.run(session, get_settings(), now),
    )


@app.task(name=collect_medians.JOB)
def collect_graded_medians(hour: str | None = None) -> None:
    if median_source(get_settings()):
        run_once(
            collect_medians.JOB,
            hour or utcnow().strftime("%Y-%m-%dT%H"),
            lambda _: collect_medians.collect(get_redis(), [*buying.to_confirm(), *_to_confirm()]),
        )


@app.task(name=market_sales.JOB)
def collect_raw_sales(hour: str | None = None) -> None:
    if transaction_source(get_settings()):
        run_once(
            market_sales.JOB,
            hour or utcnow().strftime("%Y-%m-%dT%H"),
            lambda _: market_sales.collect(get_redis(), _to_confirm()),
        )


def _to_confirm() -> list[UUID]:
    with session_scope() as session:
        return ranking.to_confirm(session, get_settings())


@app.task(name=assistant.ANSWER_TASK)
def answer_question(workspace_id: str, question_id: str) -> None:
    assistant.answer(UUID(workspace_id), UUID(question_id))


@app.task(name="notifications.check")
def check_alerts() -> None:
    with session_scope() as session:
        workspaces = workspace_ids(session)
    for workspace_id in workspaces:
        check_workspace_alerts.delay(str(workspace_id))


@app.task(name="notifications.check_workspace")
def check_workspace_alerts(workspace_id: str) -> None:
    check(UUID(workspace_id), get_settings())
    # Also when nothing is new: an earlier message may have failed.
    messaging.send_alerts(UUID(workspace_id), get_settings())
    # Its own task, so that an error in one of them does not stop the other.
    send_daily_summary.delay(workspace_id)


@app.task(name="daily_summary.send")
def send_daily_summary(workspace_id: str) -> None:
    daily_summary.prepare(UUID(workspace_id), get_settings())
    messaging.send_summary(UUID(workspace_id), get_settings())


@app.task(name=messaging.CONFIRM_EMAIL_TASK, **_SEND_AGAIN)
def send_email_confirmation(workspace_id: str, user_id: str) -> None:
    messaging.send_email_link(get_settings(), get_redis(), UUID(workspace_id), UUID(user_id))


@app.task(name=password_links.SEND_TASK, **_SEND_AGAIN)
def send_password_link(email: str) -> None:
    password_links.send(get_settings(), get_redis(), email)


@app.task(name=notices.SEND_TASK, **_SEND_AGAIN)
def send_notice(user_id: str, change: notices.Change) -> None:
    notices.send(get_settings(), UUID(user_id), change)


@app.task(
    name="inspection.remove_unclaimed_photos",
    autoretry_for=(Exception,),
    retry_backoff=60,
    retry_backoff_max=1800,
    retry_jitter=True,
    max_retries=5,
)
def remove_unclaimed_photos(day: str | None = None) -> None:
    run_once(
        "inspection.remove_unclaimed_photos",
        day or utcnow().strftime("%Y-%m-%d"),
        lambda _: f"removed {remove_unclaimed_files(get_storage(), utcnow())}",
    )
