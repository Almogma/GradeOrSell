"""A picture for every card and sealed product, from the catalogs of the price sources."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.core.db import one_of
from gradeorsell.modules.catalog.models import CardVariant
from gradeorsell.modules.marketplaces.pictures import larger
from gradeorsell.modules.pricing.matching import Likeness, find_picture
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.pricing.service import (
    current_sources,
    listed_printing,
    look_alikes,
    printing_of,
)


@dataclass(frozen=True)
class Picture:
    small_url: str
    likeness: Likeness

    @property
    def large_url(self) -> str:
        return larger(self.small_url)


def pictures(
    session: Session,
    variants: Sequence[CardVariant],
    matches: Mapping[UUID, tuple[PriceMatch, PriceProduct | None]],
) -> dict[UUID, Picture]:
    """By variant. The product that gives the price also gives the picture, if it has one."""
    found: dict[UUID, Picture] = {}
    others: dict[UUID, CardVariant] = {}
    for variant in variants:
        match, product = matches.get(variant.id, (None, None))
        if product and product.picture_url:
            found[variant.id] = Picture(product.picture_url, "same")
        # Where a person said that it is none of the products, no picture of them helps.
        elif match is None or product or not match.is_manual:
            others[variant.id] = variant
    if not others:
        return found
    possible = look_alikes(
        session,
        list(others.values()),
        one_of(PriceProduct.provider, current_sources()),
        PriceProduct.picture_url != "",
    )
    for variant_id, variant in others.items():
        products = possible[variant_id]
        best = find_picture(printing_of(variant), [listed_printing(item) for item in products])
        if best:
            index, likeness = best
            found[variant_id] = Picture(products[index].picture_url, likeness)
    return found
