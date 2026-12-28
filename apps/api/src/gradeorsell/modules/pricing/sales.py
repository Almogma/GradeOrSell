"""Completed sales that a user recorded."""

from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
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
from gradeorsell.modules.pricing.sale_values import Bucket, SaleDetails, Summary, summarize


class SaleExistsError(AppError):
    status = 409
    code = "sale_exists"
    message = "This link was already recorded for this printing."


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
