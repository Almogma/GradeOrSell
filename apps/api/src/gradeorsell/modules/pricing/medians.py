"""Medians of graded sales that a source took, by the product at TCGplayer."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.config import get_settings
from gradeorsell.core.db import one_of
from gradeorsell.core.money import storable
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.pricing.graded_values import GradedValue
from gradeorsell.modules.pricing.models import GradedMedian, PriceMatch, PriceProduct
from gradeorsell.modules.pricing.service import is_current

_LISTED_BY = "tcgcsv"
"""This source keeps TCGplayer's ids, with the finish behind them."""


def product_id_of(product: PriceProduct) -> str | None:
    return product.external_id.partition(":")[0] if product.provider == _LISTED_BY else None


def owned_products(session: Session, workspace_id: UUID, game: str, language: str) -> set[str]:
    """TCGplayer's ids of the owned cards that are matched."""
    owned = select(OwnedCard.variant_id).where(held_by(workspace_id))
    rows = session.scalars(
        select(PriceProduct)
        .join(PriceMatch, PriceMatch.product_id == PriceProduct.id)
        .where(
            PriceMatch.workspace_id == workspace_id,
            PriceMatch.variant_id.in_(owned),
            PriceProduct.game_slug == game,
            PriceProduct.language == language,
            PriceProduct.kind == "card",
            is_current(),
        )
    )
    return {found for item in rows if (found := product_id_of(item))}


def seen(session: Session, provider: str) -> dict[str, datetime]:
    rows = session.execute(
        select(GradedMedian.product_id, GradedMedian.seen_at).where(
            GradedMedian.provider == provider
        )
    )
    return {row.product_id: row.seen_at for row in rows}


def store(
    session: Session,
    provider: str,
    found: Mapping[str, Sequence[GradedValue]],
    currency: str,
    now: datetime,
) -> None:
    """Also those without a value, so that they are not asked for again at once."""
    if not found:
        return
    rows = [
        {
            "provider": provider,
            "product_id": product_id,
            "grades": {
                str(item.grade): {
                    "value": str(item.value),
                    "sales": item.sales,
                    "days": item.days,
                }
                for item in values
            },
            "currency": currency,
            "seen_at": now,
        }
        for product_id, values in found.items()
    ]
    new = insert(GradedMedian)
    session.execute(
        new.on_conflict_do_update(
            index_elements=["provider", "product_id"],
            set_={name: new.excluded[name] for name in ("grades", "currency", "seen_at")},
        ),
        rows,
    )


def mark_prints(
    session: Session, workspace_id: UUID, variant_ids: Collection[UUID], *, are_mixed: bool
) -> None:
    """Say of the medians of these printings whether they hold two prints of the card."""
    rows = session.scalars(
        select(PriceProduct)
        .join(PriceMatch, PriceMatch.product_id == PriceProduct.id)
        .where(PriceMatch.workspace_id == workspace_id, one_of(PriceMatch.variant_id, variant_ids))
    )
    session.execute(
        update(GradedMedian)
        .where(
            one_of(
                GradedMedian.product_id, {found for item in rows if (found := product_id_of(item))}
            ),
            GradedMedian.mixes_prints.is_not(are_mixed),
        )
        .values(mixes_prints=are_mixed)
    )


def of_products(
    session: Session, products: Iterable[PriceProduct | None]
) -> dict[UUID, list[GradedValue]]:
    """By our product. Nothing from a source that is turned off."""
    providers = get_settings().enabled_graded_sources
    ids = {item.id: found for item in products if item and (found := product_id_of(item))}
    if not ids or not providers:
        return {}
    known = {
        row.product_id: row
        for row in session.scalars(
            select(GradedMedian).where(
                one_of(GradedMedian.product_id, set(ids.values())),
                GradedMedian.provider.in_(providers),
            )
        )
    }
    return {
        ours: [
            GradedValue(
                grade=Decimal(grade),
                value=storable(Decimal(item["value"])),
                currency=row.currency,
                sales=item["sales"],
                days=item["days"],
                source=row.provider,
                mixes_prints=row.mixes_prints,
            )
            for grade, item in row.grades.items()
        ]
        for ours, theirs in ids.items()
        if (row := known.get(theirs))
    }


def in_currency(found: Iterable[GradedValue], currency: str, rates: Rates) -> list[GradedValue]:
    converted = []
    for item in found:
        value = rates.convert(item.value, item.currency, currency)
        if value is not None:
            converted.append(replace(item, value=value, currency=currency))
    return converted


def last_seen(session: Session, provider: str) -> datetime | None:
    return session.scalar(
        select(GradedMedian.seen_at)
        .where(GradedMedian.provider == provider)
        .order_by(GradedMedian.seen_at.desc())
        .limit(1)
    )


def purge(session: Session) -> None:
    session.execute(delete(GradedMedian))
