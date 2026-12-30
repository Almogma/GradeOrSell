"""Fetch a source's prices and keep every change. Runs in the worker."""

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.identity.service import workspace_ids
from gradeorsell.modules.marketplaces.provider import ListedProduct, PriceProvider
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.matching import card_key, number_key
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot
from gradeorsell.modules.pricing.service import match_cards

# A card with a code for the online game is in every pack, and belongs to no set.
NOT_COLLECTED = {"Code Card"}


def sync(provider: PriceProvider, part: str) -> str:
    """Safe to repeat and to interrupt: each batch is saved on its own."""
    products = changes = 0
    for batch in provider.products(part):
        with session_scope() as session:
            changes += save(session, provider.key, batch, seen_at=utcnow())
        products += len(batch)
    return f"{products} products, {changes} price changes"


def save(
    session: Session, provider: str, batch: Iterable[ListedProduct], *, seen_at: datetime
) -> int:
    """Return how many prices are new or different."""
    listed = {product.external_id: product for product in batch}
    if not listed:
        return 0
    before = {
        row.external_id: (row.amount, row.currency)
        for row in session.execute(
            select(PriceProduct.external_id, PriceProduct.amount, PriceProduct.currency).where(
                PriceProduct.provider == provider, PriceProduct.external_id.in_(listed)
            )
        )
    }
    statement = insert(PriceProduct)
    fixed = {"id", "provider", "external_id", "sold", "sold_mixes_prints"}
    ids = {
        row.external_id: row.id
        for row in session.execute(
            statement.on_conflict_do_update(
                index_elements=["provider", "external_id"],
                set_={
                    column.name: statement.excluded[column.name]
                    for column in PriceProduct.__table__.columns
                    if column.name not in fixed
                },
            ).returning(PriceProduct.id, PriceProduct.external_id),
            [
                {"id": uuid7(), "provider": provider, "seen_at": seen_at, **_values(product)}
                for product in listed.values()
            ],
        )
    }
    changed = [
        {
            "product_id": ids[external_id],
            "observed_at": seen_at,
            "amount": product.quote.amount if product.quote else None,
            "currency": product.quote.currency if product.quote else None,
        }
        for external_id, product in listed.items()
        if _price(product) != before.get(external_id, (None, None))
    ]
    if changed:
        session.execute(insert(PriceSnapshot).on_conflict_do_nothing(), changed)
    return len(changed)


def _price(product: ListedProduct) -> tuple[object, object]:
    return (product.quote.amount, product.quote.currency) if product.quote else (None, None)


def _values(product: ListedProduct) -> dict[str, object]:
    return {
        "external_id": product.external_id,
        "game_slug": product.game,
        "kind": product.kind,
        "language": product.language,
        "set_code": product.set_code,
        "set_name": product.set_name,
        "name": product.name,
        "number": product.number,
        "number_key": number_key(product.kind, product.number, product.name),
        "rarity": product.rarity,
        "finish": product.finish,
        "url": product.url,
        "card_key": ""
        if product.kind != "card" or product.rarity in NOT_COLLECTED
        else card_key(product.number, split_name(product.name, product.number).name),
        "traits": dict(product.traits),
        "released_on": product.released_on,
        "picture_url": product.picture_url,
        "amount": product.quote.amount if product.quote else None,
        "low": product.quote.low if product.quote else None,
        "currency": product.quote.currency if product.quote else None,
    }


def match_all_workspaces() -> int:
    """New products and prices can match cards that had no match before."""
    with session_scope() as session:
        session.execute(select(func.refresh_price_statistics()))
        workspaces = workspace_ids(session)
        medians.count_sales(session, utcnow())
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            match_cards(session, workspace_id, only_new=False)
    return len(workspaces)
