"""Completed sales that a user recorded, and what they say about a value."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from statistics import mean, median
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.models import CardVariant
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.pricing import analysis
from gradeorsell.modules.pricing.models import Sale

# Fewer sales than this say too little for a value.
ENOUGH_SALES = 3
# Older sales stay in the list, but the market has moved since.
RECENT = timedelta(days=365)
_CENT = Decimal("0.01")


class SaleExistsError(AppError):
    status = 409
    code = "sale_exists"
    message = "This link was already recorded for this printing."


@dataclass(frozen=True)
class Bucket:
    """Sales that can be compared. Another grade, company or currency is another bucket."""

    grading_company: str | None
    grade: Decimal | None
    condition: str | None
    currency: str


@dataclass(frozen=True)
class SaleDetails:
    kind: str
    sold_on: date
    amount: Decimal
    bucket: Bucket
    marketplace: str = ""
    url: str = ""


@dataclass(frozen=True)
class Summary:
    bucket: Bucket
    value: Decimal | None
    """The median of the recent sales, or None when they are too few."""
    recent: int
    low: Decimal
    high: Decimal
    newest: date
    """The range and the newest date are of all sales, also the older ones."""
    average: Decimal | None = None
    """Of the same sales as the value. Shown beside it: one unusual sale moves it a lot."""
    last_quarter: int = 0
    """How many were in the last 90 days."""
    confidence: analysis.Confidence | None = None
    """In the value. None when there is none."""


def summarize(sales: Iterable[tuple[Bucket, date, Decimal]], today: date) -> list[Summary]:
    groups: dict[Bucket, list[tuple[date, Decimal]]] = {}
    for bucket, sold_on, amount in sales:
        groups.setdefault(bucket, []).append((sold_on, amount))
    summaries = []
    for bucket, found in groups.items():
        recent = [amount for sold_on, amount in found if sold_on >= today - RECENT]
        amounts = [amount for _, amount in found]
        is_enough = len(recent) >= ENOUGH_SALES
        newest = max(sold_on for sold_on, _ in found)
        summaries.append(
            Summary(
                bucket=bucket,
                value=median(recent) if is_enough else None,
                recent=len(recent),
                low=min(amounts),
                high=max(amounts),
                newest=newest,
                average=mean(recent).quantize(_CENT) if is_enough else None,
                last_quarter=sum(sold_on >= today - analysis.RECENT_SALES for sold_on, _ in found),
                confidence=(
                    analysis.sales_confidence(recent, newest, today) if is_enough else None
                ),
            )
        )
    # Raw first, then each company from the highest grade down.
    return sorted(
        summaries,
        key=lambda item: (
            item.bucket.grading_company or "",
            -(item.bucket.grade or 0),
            item.bucket.condition or "",
            item.bucket.currency,
        ),
    )


def in_currency(found: Iterable[Summary], currency: str, rates: Rates) -> list[Summary]:
    """Those that are enough for a value, in one currency, at today's rates.

    Sales in the currency itself come first. Others only stand in where there are none.
    """
    known: dict[Bucket, Summary] = {}
    for item in sorted(found, key=lambda item: item.bucket.currency != currency):
        bucket = replace(item.bucket, currency=currency)

        def converted(amount: Decimal, source: str = item.bucket.currency) -> Decimal | None:
            return rates.convert(amount, source, currency)

        low, high = converted(item.low), converted(item.high)
        value = None if item.value is None else converted(item.value)
        if value is not None and low is not None and high is not None and bucket not in known:
            average = None if item.average is None else converted(item.average)
            known[bucket] = replace(
                item, bucket=bucket, value=value, low=low, high=high, average=average
            )
    return list(known.values())


def bucket_of(sale: Sale) -> Bucket:
    return Bucket(sale.grading_company, sale.grade, sale.condition, sale.currency)


def of_printing(session: Session, actor: Actor, variant_id: UUID) -> Sequence[Sale]:
    return session.scalars(
        select(Sale)
        .where(Sale.workspace_id == actor.workspace_id, Sale.variant_id == variant_id)
        .order_by(Sale.sold_on.desc(), Sale.created_at.desc())
    ).all()


def unusual(found: Iterable[Sale]) -> set[UUID]:
    """The sales that are far away from the others that they can be compared with."""
    groups: dict[Bucket, list[tuple[UUID, Decimal]]] = {}
    for sale in found:
        groups.setdefault(bucket_of(sale), []).append((sale.id, sale.amount))
    return {sale_id for group in groups.values() for sale_id in analysis.unusual(group)}


def summaries(session: Session, actor: Actor, variant_id: UUID, today: date) -> list[Summary]:
    found = of_printing(session, actor, variant_id)
    return summarize(((bucket_of(sale), sale.sold_on, sale.amount) for sale in found), today)


def all_summaries(session: Session, actor: Actor, today: date) -> dict[UUID, list[Summary]]:
    """The same for every printing that has recorded sales."""
    printings: dict[UUID, list[tuple[Bucket, date, Decimal]]] = {}
    for sale in session.scalars(select(Sale).where(Sale.workspace_id == actor.workspace_id)):
        printings.setdefault(sale.variant_id, []).append(
            (bucket_of(sale), sale.sold_on, sale.amount)
        )
    return {variant_id: summarize(found, today) for variant_id, found in printings.items()}


def record(session: Session, actor: Actor, variant: CardVariant, details: SaleDetails) -> Sale:
    actor.require_editor()
    bucket = details.bucket
    sale = Sale(
        workspace_id=actor.workspace_id,
        variant_id=variant.id,
        kind=details.kind,
        sold_on=details.sold_on,
        amount=details.amount,
        currency=bucket.currency,
        condition=bucket.condition,
        grading_company=bucket.grading_company,
        grade=bucket.grade,
        marketplace=details.marketplace,
        url=details.url,
    )
    session.add(sale)
    try:
        session.flush()
    except IntegrityError as error:
        raise SaleExistsError from error
    _audit(session, actor, "sale.recorded", sale)
    return sale


def remove(session: Session, actor: Actor, variant_id: UUID, sale_id: UUID) -> None:
    actor.require_editor()
    sale = session.scalar(
        select(Sale).where(
            Sale.id == sale_id,
            Sale.workspace_id == actor.workspace_id,
            Sale.variant_id == variant_id,
        )
    )
    if sale is None:
        raise NotFoundError
    _audit(session, actor, "sale.removed", sale)
    session.delete(sale)


def _audit(session: Session, actor: Actor, action: str, sale: Sale) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="sale",
        subject_id=sale.id,
        details={
            "variant_id": str(sale.variant_id),
            "sold_on": str(sale.sold_on),
            "amount": str(sale.amount),
            "currency": sale.currency,
            "url": sale.url,
        },
    )
