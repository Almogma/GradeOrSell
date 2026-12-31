"""Keeps single sales, and gives those that count."""

from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.db import one_of
from gradeorsell.modules.market_sales.checking import Checked
from gradeorsell.modules.market_sales.models import MarketSale, MarketSaleSearch


def keep(session: Session, provider: str, checked: Iterable[Checked[UUID]], now: datetime) -> int:
    """Again reported, a sale is judged anew: the source or our rules may know better by now."""
    rows = [
        {
            "provider": provider,
            "external_id": sale.external_id,
            "product_id": item.product,
            "marketplace": sale.marketplace,
            "listing_id": sale.listing_id,
            "url": sale.url,
            "title": sale.title,
            "sold_on": sale.sold_on,
            "price": sale.price,
            "currency": sale.currency,
            "list_price": sale.list_price,
            "is_accepted_offer": sale.is_accepted_offer,
            "shipping": sale.shipping,
            "buyer_premium": sale.buyer_premium,
            "condition": sale.condition,
            "grading_company": sale.grading_company,
            "grade": sale.grade,
            "sale_format": sale.sale_format,
            "held_back": item.reason,
            "record": sale.record,
            "retrieved_at": now,
        }
        for item in checked
        for sale in (item.sale,)
    ]
    if rows:
        new = insert(MarketSale)
        session.execute(
            new.on_conflict_do_update(
                index_elements=["provider", "external_id"],
                set_={
                    name: new.excluded[name]
                    for name in rows[0]
                    if name not in ("provider", "external_id")
                },
            ),
            rows,
        )
    return len(rows)


def note_search(
    session: Session, provider: str, product_number: str, found: int, now: datetime
) -> None:
    values = {"asked_at": now, "found": found}
    session.execute(
        insert(MarketSaleSearch)
        .values(provider=provider, product_number=product_number, **values)
        .on_conflict_do_update(index_elements=["provider", "product_number"], set_=values)
    )


def searched(session: Session, provider: str) -> dict[str, datetime]:
    rows = session.execute(
        select(MarketSaleSearch.product_number, MarketSaleSearch.asked_at).where(
            MarketSaleSearch.provider == provider
        )
    )
    return {row.product_number: row.asked_at for row in rows}


def count(session: Session, provider: str) -> int:
    return session.scalars(
        select(func.count()).select_from(MarketSale).where(MarketSale.provider == provider)
    ).one()


def raw_sales(
    session: Session, products: Collection[UUID], since: date
) -> Mapping[UUID, Sequence[MarketSale]]:
    """Those of raw copies that count, the oldest first."""
    found: dict[UUID, list[MarketSale]] = defaultdict(list)
    for sale in session.scalars(
        select(MarketSale)
        .where(
            one_of(MarketSale.product_id, products),
            MarketSale.sold_on >= since,
            MarketSale.held_back.is_(None),
            MarketSale.grade.is_(None),
        )
        .order_by(MarketSale.sold_on, MarketSale.external_id)
    ):
        found[sale.product_id].append(sale)
    return found


def held_back(
    session: Session, products: Collection[UUID], since: date
) -> Mapping[UUID, Mapping[str, int]]:
    """How many do not count, by the reason."""
    found: dict[UUID, Counter[str]] = defaultdict(Counter)
    for product_id, reason, count in session.execute(
        select(MarketSale.product_id, MarketSale.held_back, func.count())
        .where(
            one_of(MarketSale.product_id, products),
            MarketSale.sold_on >= since,
            MarketSale.held_back.is_not(None),
        )
        .group_by(MarketSale.product_id, MarketSale.held_back)
    ):
        found[product_id][reason or ""] = count
    return found


def purge(session: Session, provider: str) -> int:
    """For when the source may no longer be used."""
    session.execute(delete(MarketSaleSearch).where(MarketSaleSearch.provider == provider))
    gone = session.execute(
        delete(MarketSale).where(MarketSale.provider == provider).returning(MarketSale.external_id)
    )
    return len(gone.all())


def all_raw_sales(session: Session, product_id: UUID, since: date) -> Sequence[MarketSale]:
    """Also those that are held back, the newest first."""
    return session.scalars(
        select(MarketSale)
        .where(
            MarketSale.product_id == product_id,
            MarketSale.sold_on >= since,
            MarketSale.grade.is_(None),
        )
        .order_by(MarketSale.sold_on.desc(), MarketSale.external_id)
    ).all()
