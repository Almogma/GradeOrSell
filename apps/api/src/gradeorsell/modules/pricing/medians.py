"""Medians of graded sales that a source took, by the product at TCGplayer."""

from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.config import get_settings
from gradeorsell.core.db import one_of
from gradeorsell.core.money import storable
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.inventory.models import OwnedCard, held_by
from gradeorsell.modules.marketplaces.registry import with_product_ids_of
from gradeorsell.modules.pricing.graded_values import DEAR, TEN, GradedValue, Medians, SoldRaw
from gradeorsell.modules.pricing.models import GradedMedian, PriceMatch, PriceProduct
from gradeorsell.modules.pricing.sale_values import NEWEST
from gradeorsell.modules.pricing.service import is_current

_FINISHES = ("Normal", "Foil")
"""Those of the game that has medians."""
STILL_COUNTS = timedelta(days=30)
"""Since the source was asked. Then its sales are no longer of late."""


def product_id_of(product: PriceProduct) -> str | None:
    is_listed = product.provider in with_product_ids_of("tcgplayer")
    return product.external_id.partition(":")[0] if is_listed else None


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


def numbers_of(session: Session, products: Sequence[UUID], game: str, language: str) -> list[str]:
    """TCGplayer's ids of those of this game and language, in the same order and each once."""
    found = {
        item.id: item
        for item in session.scalars(
            select(PriceProduct).where(
                one_of(PriceProduct.id, products),
                PriceProduct.game_slug == game,
                PriceProduct.language == language,
            )
        )
    }
    numbers = (product_id_of(found[key]) for key in products if key in found)
    return [number for number in dict.fromkeys(numbers) if number]


def seen(session: Session, provider: str) -> dict[str, datetime]:
    """Those that were asked for everything that is kept today."""
    rows = session.execute(
        select(GradedMedian.product_id, GradedMedian.seen_at).where(
            GradedMedian.provider == provider, GradedMedian.ungraded.is_not(None)
        )
    )
    return {row.product_id: row.seen_at for row in rows}


def count_priced(session: Session, provider: str, product_ids: Collection[str]) -> int:
    """How many of them have the median of a grade."""
    return session.scalars(
        select(func.count())
        .select_from(GradedMedian)
        .where(
            GradedMedian.provider == provider,
            GradedMedian.product_id.in_(product_ids),
            GradedMedian.grades != {},
        )
    ).one()


def store(
    session: Session,
    provider: str,
    found: Mapping[str, Medians],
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
                for item in values.graded
            },
            "ungraded": {
                "value": str(raw.value),
                "sales": raw.sales,
                "days": raw.days,
            }
            if (raw := values.ungraded)
            else {},
            "currency": currency,
            "seen_at": now,
        }
        for product_id, values in found.items()
    ]
    new = insert(GradedMedian)
    session.execute(
        new.on_conflict_do_update(
            index_elements=["provider", "product_id"],
            set_={
                name: new.excluded[name] for name in ("grades", "ungraded", "currency", "seen_at")
            },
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


def compare_tens(session: Session, workspace_id: UUID, tens: Mapping[UUID, Decimal | None]) -> None:
    """Keep what another source says, in dollars, that a PSA 10 of these printings is worth."""
    rows = session.execute(
        select(PriceMatch.variant_id, PriceProduct)
        .join(PriceProduct, PriceMatch.product_id == PriceProduct.id)
        .where(PriceMatch.workspace_id == workspace_id, one_of(PriceMatch.variant_id, tens))
    )
    said = {ours: tens[variant_id] for variant_id, item in rows if (ours := product_id_of(item))}
    for known in session.scalars(
        select(GradedMedian).where(
            one_of(GradedMedian.product_id, said), GradedMedian.currency == "USD"
        )
    ):
        known.other_ten = said[known.product_id]


def set_print_known(
    session: Session, workspace_id: UUID, variant_id: UUID, *, is_known: bool
) -> None:
    """Whether a person said which sales are of this printing."""
    session.execute(
        update(PriceMatch)
        .where(PriceMatch.workspace_id == workspace_id, PriceMatch.variant_id == variant_id)
        .values(is_print_known=is_known)
    )


def of_printings(
    session: Session, workspace_id: UUID, products: Mapping[UUID, PriceProduct | None]
) -> dict[UUID, list[GradedValue]]:
    """By printing, given with its product.

    When its print is known, a median of both prints says nothing about it.
    """
    given = _of_products(session, products.values())
    mixed = {ours for ours, found in given.items() if any(item.mixes_prints for item in found)}
    asked = {ours for ours, item in products.items() if item and item.id in mixed}
    known = set(
        session.scalars(
            select(PriceMatch.variant_id).where(
                PriceMatch.workspace_id == workspace_id,
                one_of(PriceMatch.variant_id, asked),
                PriceMatch.is_print_known,
            )
        )
        if asked
        else ()
    )
    return {
        variant_id: given[item.id]
        for variant_id, item in products.items()
        if item and item.id in given and variant_id not in known
    }


def _of_products(
    session: Session, products: Iterable[PriceProduct | None]
) -> dict[UUID, list[GradedValue]]:
    """By our product. Nothing from a source that is turned off."""
    return {
        ours: [_value(row, Decimal(grade), item) for grade, item in row.grades.items()]
        for ours, row in _known(session, products).items()
    }


def _value(row: GradedMedian, grade: Decimal, item: Mapping[str, Any]) -> GradedValue:
    """Its source and our limit for a dear card are both in dollars."""
    value = storable(Decimal(item["value"]))
    other = row.other_ten if grade == TEN else None
    return GradedValue(
        grade=grade,
        value=value,
        currency=row.currency,
        sales=item["sales"],
        days=item["days"],
        source=row.provider,
        mixes_prints=row.mixes_prints,
        other=other,
        is_alone=other is None and value >= DEAR,
    )


def of_ungraded(session: Session, products: Iterable[PriceProduct | None]) -> dict[UUID, SoldRaw]:
    """By our product, where the source knows of enough sales.

    It does not separate the finishes of a product, so one that has several is left out.
    """
    return {
        ours: SoldRaw(
            value=storable(Decimal(row.ungraded["value"])),
            currency=row.currency,
            sales=row.ungraded["sales"],
            days=row.ungraded["days"],
            source=row.provider,
            seen_on=row.seen_at.date(),
            mixes_prints=row.mixes_prints,
        )
        for ours, row in _of_one_finish(session, products).items()
        if row.ungraded
    }


def tens_of(
    session: Session, products: Iterable[PriceProduct], now: datetime
) -> dict[UUID, GradedValue]:
    """What a PSA 10 sold for, by our product. Only what was seen lately, is of one printing and is
    in dollars, so that it can be held against another source."""
    return {
        ours: _value(row, TEN, row.grades[str(TEN)])
        for ours, row in _of_one_finish(session, products).items()
        if str(TEN) in row.grades
        and row.currency == "USD"
        and not row.mixes_prints
        and row.seen_at >= now - STILL_COUNTS
    }


def _of_one_finish(
    session: Session, products: Iterable[PriceProduct | None]
) -> dict[UUID, GradedMedian]:
    """Without the products that have several: the source does not separate them."""
    products = [item for item in products if item is not None]
    providers = {item.id: item.provider for item in products}
    known = _known(session, products)
    asked = {found for item in products if item.id in known and (found := product_id_of(item))}
    listed = Counter(
        (provider, external_id.partition(":")[0])
        for provider, external_id in session.execute(
            select(PriceProduct.provider, PriceProduct.external_id).where(
                PriceProduct.provider.in_(with_product_ids_of("tcgplayer")),
                one_of(
                    PriceProduct.external_id,
                    {f"{product_id}:{finish}" for product_id in asked for finish in _FINISHES},
                ),
            )
        )
    )
    return {
        ours: row for ours, row in known.items() if listed[providers[ours], row.product_id] == 1
    }


def count_sales(session: Session, now: datetime) -> None:
    """Keep beside each price what raw copies sold for, so that it can count instead.

    Where one price stands for two prints of a card, it only says that the price is in doubt.
    """
    kept = session.scalars(select(PriceProduct).where(PriceProduct.sold.is_not(None))).all()
    asked = session.execute(
        select(GradedMedian.product_id, GradedMedian.mixes_prints).where(
            GradedMedian.ungraded.is_not(None),
            GradedMedian.seen_at >= now - STILL_COUNTS,
            one_of(GradedMedian.provider, get_settings().enabled_graded_sources),
        )
    )
    mixed = {row.product_id: row.mixes_prints for row in asked}
    products = {
        item.id: item
        for item in session.scalars(
            select(PriceProduct).where(
                PriceProduct.provider.in_(with_product_ids_of("tcgplayer")),
                one_of(
                    PriceProduct.external_id,
                    {f"{product_id}:{finish}" for product_id in mixed for finish in _FINISHES},
                ),
            )
        )
    }
    sold = of_ungraded(session, products.values())
    for item in {**{item.id: item for item in kept}, **products}.values():
        found = sold.get(item.id)
        counts = found and found.days <= NEWEST.days and found.currency == item.currency
        value = found.value if found and counts else None
        item.sold = value
        item.sold_mixes_prints = value is not None and mixed.get(product_id_of(item) or "", False)


def _known(session: Session, products: Iterable[PriceProduct | None]) -> dict[UUID, GradedMedian]:
    providers = get_settings().enabled_graded_sources
    ids = {item.id: found for item in products if item and (found := product_id_of(item))}
    if not ids or not providers:
        return {}
    rows = session.scalars(
        select(GradedMedian).where(
            one_of(GradedMedian.product_id, set(ids.values())),
            GradedMedian.provider.in_(providers),
        )
    )
    # The first source that is on comes last here, so that its answer is the one that stays.
    known = {
        row.product_id: row
        for row in sorted(rows, key=lambda row: providers.index(row.provider), reverse=True)
    }
    return {ours: row for ours, theirs in ids.items() if (row := known.get(theirs))}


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
