"""Looks one card up at an outside source, within what the source allows.

Answers are kept in Redis for an hour where the source allows it, so that opening a card twice
costs one request. They are never written to the database.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

import structlog
from pydantic import TypeAdapter
from redis import Redis
from redis.exceptions import RedisError

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.errors import AppError, NotFoundError, ServiceUnavailableError
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.lookups import ebay, pricecharting, psa
from gradeorsell.modules.lookups.source import (
    Found,
    LookupSource,
    Offered,
    Wanted,
    WantedGrade,
)
from gradeorsell.modules.marketplaces.client import SourceUnavailableError

log = structlog.get_logger("gradeorsell.lookups")

SOURCES = (ebay.LISTINGS, ebay.SALES, pricecharting.SOURCE)
_KEEP_SECONDS = 3600
_TWO_DAYS = 2 * 24 * 3600
_FOUND = TypeAdapter(list[Found])
_OFFERS = TypeAdapter(list[Offered])
_CERTIFICATE = TypeAdapter(psa.Certificate | None)


class SourceFailedError(AppError):
    status = 502
    code = "source_failed"
    message = "The source did not answer, or refused the key."


class SourceQuotaError(AppError):
    status = 429
    code = "source_quota"
    message = "The source allows no more requests today."


@dataclass(frozen=True)
class Connection:
    """For administrators."""

    key: str
    name: str
    is_on: bool
    settings_needed: tuple[str, ...]
    used_today: int
    calls_per_day: int | None


def available(settings: Settings) -> list[LookupSource]:
    return [
        source
        for source in SOURCES
        if source.is_on(settings) and (source.may_show_to_others or not settings.is_for_strangers)
    ]


def has_certificates(settings: Settings) -> bool:
    return bool(settings.psa_token.get_secret_value())


def look_up(
    redis: Redis, settings: Settings, source_key: str, card: OwnedCard, grade: WantedGrade
) -> list[Found]:
    source = next((item for item in available(settings) if item.key == source_key), None)
    if source is None:
        raise NotFoundError
    printing = card.variant.definition
    wanted = Wanted(
        name=printing.name,
        number=printing.number,
        set_name=printing.card_set.name,
        language=card.variant.language,
        is_sealed=printing.kind == "sealed",
        grade=grade,
    )
    lookup = source.create(settings, None)
    return _remembered(
        redis,
        source.key,
        json.dumps(vars(wanted), sort_keys=True),
        _FOUND,
        lambda: lookup.find(wanted),
        calls=lookup.calls,
        per_day=source.calls_per_day,
        may_keep=source.may_keep,
    )


def offers(
    redis: Redis, settings: Settings, words: str, *, least: Decimal, most: Decimal, country: str
) -> list[Offered]:
    """Single cards for sale at eBay now, at these prices in dollars. Nothing of it is kept."""
    source = ebay.LISTINGS
    if source not in available(settings):
        raise NotFoundError
    lookup = ebay.EbayListings(settings)
    return _remembered(
        redis,
        source.key,
        words,
        _OFFERS,
        lambda: lookup.offers(words, least, most, country),
        calls=lookup.calls,
        per_day=source.calls_per_day,
        may_keep=source.may_keep,
    )


def certificate(redis: Redis, settings: Settings, card: OwnedCard) -> psa.Certificate:
    number = card.certification_number or ""
    if not has_certificates(settings) or card.grading_company != "PSA" or not number.isdigit():
        raise NotFoundError
    found = _remembered(
        redis,
        psa.KEY,
        number,
        _CERTIFICATE,
        lambda: psa.certificate(settings, number),
        calls=1,
        per_day=psa.CALLS_PER_DAY,
    )
    if found is None:
        raise CertificateUnknownError
    return found


class CertificateUnknownError(AppError):
    status = 404
    code = "certificate_unknown"
    message = "The grading company knows no such certificate."


def connections(redis: Redis, settings: Settings) -> list[Connection]:
    on = {source.key for source in available(settings)}
    return [
        *(
            Connection(
                key=source.key,
                name=source.name,
                is_on=source.key in on,
                settings_needed=source.settings_needed,
                used_today=used_today(redis, source.key),
                calls_per_day=source.calls_per_day,
            )
            for source in SOURCES
        ),
        Connection(
            key=psa.KEY,
            name=psa.NAME,
            is_on=has_certificates(settings),
            settings_needed=psa.SETTINGS_NEEDED,
            used_today=used_today(redis, psa.KEY),
            calls_per_day=psa.CALLS_PER_DAY,
        ),
    ]


def used_today(redis: Redis, source: str) -> int:
    try:
        return int(str(redis.get(_quota_key(source)) or 0))
    except RedisError:
        return 0


def _quota_key(source: str) -> str:
    return f"gos:quota:{source}:{utcnow():%Y-%m-%d}"


def _remembered[T](
    redis: Redis,
    source: str,
    question: str,
    shape: TypeAdapter[T],
    ask: Callable[[], T],
    *,
    calls: int,
    per_day: int | None,
    may_keep: bool = True,
) -> T:
    digest = hashlib.sha256(question.encode()).hexdigest()
    key = f"gos:lookup:{source}:{digest}"
    try:
        if may_keep and (kept := redis.get(key)) is not None:
            return shape.validate_json(str(kept))
        if per_day is not None and used_today(redis, source) + calls > per_day:
            raise SourceQuotaError
        # Counted before, because a request that fails is one too.
        redis.incrby(_quota_key(source), calls)
        redis.expire(_quota_key(source), _TWO_DAYS)
        found = ask()
        if may_keep:
            redis.set(key, shape.dump_json(found).decode(), ex=_KEEP_SECONDS)
    except RedisError as error:
        raise ServiceUnavailableError from error
    except (SourceUnavailableError, KeyError, TypeError, ValueError) as error:
        # The last ones: an answer of another shape than the source describes.
        log.warning("lookup_failed", source=source, error=type(error).__name__)
        raise SourceFailedError from error
    return found
