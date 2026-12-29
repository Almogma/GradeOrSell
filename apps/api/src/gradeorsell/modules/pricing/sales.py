"""Completed sales, recorded by a user or collected from a source."""

from collections.abc import Collection, Iterable, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.models import CardVariant
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.pricing import analysis
from gradeorsell.modules.pricing.models import DismissedSale, Sale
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
    # Columns instead of objects, because there can be tens of thousands.
    for variant_id, company, grade, condition, currency, sold_on, amount in session.execute(
        select(
            Sale.variant_id,
            Sale.grading_company,
            Sale.grade,
            Sale.condition,
            Sale.currency,
            Sale.sold_on,
            Sale.amount,
        ).where(Sale.workspace_id == actor.workspace_id)
    ):
        bucket = Bucket(company, grade, condition, currency)
        printings.setdefault(variant_id, []).append((bucket, sold_on, amount))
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
    if sale.provider:
        session.add(
            DismissedSale(workspace_id=actor.workspace_id, variant_id=variant_id, url=sale.url)
        )
    session.delete(sale)


def add_collected(
    session: Session,
    workspace_id: UUID,
    variant_id: UUID,
    provider: str,
    found: Iterable[SaleDetails],
) -> int:
    """Add what a source reports, and return how many were new.

    A sale that a person removed or recorded already is left out.
    """
    dismissed = set(
        session.scalars(
            select(DismissedSale.url).where(
                DismissedSale.workspace_id == workspace_id, DismissedSale.variant_id == variant_id
            )
        )
    )
    recorded = {
        (bucket_of(sale), sale.sold_on, sale.amount)
        for sale in session.scalars(
            select(Sale).where(
                Sale.workspace_id == workspace_id,
                Sale.variant_id == variant_id,
                Sale.provider == "",
            )
        )
    }
    rows = [
        {
            "id": uuid7(),
            "workspace_id": workspace_id,
            "variant_id": variant_id,
            "provider": provider,
            "kind": sale.kind,
            "sold_on": sale.sold_on,
            "amount": sale.amount,
            "currency": sale.bucket.currency,
            "condition": sale.bucket.condition,
            "grading_company": sale.bucket.grading_company,
            "grade": sale.bucket.grade,
            "marketplace": sale.marketplace,
            "url": sale.url,
        }
        for sale in found
        if sale.url not in dismissed and (sale.bucket, sale.sold_on, sale.amount) not in recorded
    ]
    if not rows:
        return 0
    return len(
        session.execute(insert(Sale).on_conflict_do_nothing().returning(Sale.id), rows).all()
    )


def remove_collected(
    session: Session, workspace_id: UUID, provider: str, variant_id: UUID | None = None
) -> int:
    """Of one printing that turned out to be another one at the source, or of all."""
    return len(
        session.execute(
            delete(Sale)
            .where(
                Sale.workspace_id == workspace_id,
                Sale.provider == provider,
                *([] if variant_id is None else [Sale.variant_id == variant_id]),
            )
            .returning(Sale.id)
        ).all()
    )


def withdraw_collected(
    session: Session,
    workspace_id: UUID,
    variant_id: UUID,
    provider: str,
    grade: Decimal,
    *,
    after: date,
    known: Collection[str],
) -> None:
    """Remove collected sales that the source no longer reports.

    An answer only names the newest sales. It says nothing about those before its oldest one, and
    on that day itself some can be missing.
    """
    session.execute(
        delete(Sale).where(
            Sale.workspace_id == workspace_id,
            Sale.variant_id == variant_id,
            Sale.provider == provider,
            Sale.grade == grade,
            Sale.sold_on > after,
            Sale.url.not_in(known),
        )
    )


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
