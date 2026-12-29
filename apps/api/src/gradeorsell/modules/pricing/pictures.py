"""A picture for every card and sealed product, from the catalogs of the price sources."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.core.db import one_of
from gradeorsell.modules.catalog.models import CardVariant
from gradeorsell.modules.marketplaces.pictures import larger
from gradeorsell.modules.pricing.matching import Likeness, Printing, find_picture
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
    similar_url: str = ""
    """What to show where the first one is missing at the source, which we cannot know."""

    @property
    def large_url(self) -> str:
        return larger(self.small_url)


def pictures(
    session: Session,
    variants: Sequence[CardVariant],
    matches: Mapping[UUID, tuple[PriceMatch, PriceProduct | None]],
) -> dict[UUID, Picture]:
    """By variant. The product that gives the price also gives the picture, if it has one."""
    # Where a person said that it is none of the products, no picture of them helps.
    wanted = [variant for variant in variants if not _is_none_of_them(matches.get(variant.id))]
    if not wanted:
        return {}
    possible = look_alikes(
        session,
        wanted,
        one_of(PriceProduct.provider, current_sources()),
        PriceProduct.picture_url != "",
    )
    found: dict[UUID, Picture] = {}
    for variant in wanted:
        likeness: Likeness
        printing, products = printing_of(variant), possible[variant.id]
        _, priced = matches.get(variant.id, (None, None))
        # The product that gives the price also gives the picture, if it has one.
        if priced and priced.picture_url:
            url, likeness = priced.picture_url, "same"
        elif best := _best(printing, products):
            url, likeness = best
        else:
            continue
        other = _best(printing, [item for item in products if item.picture_url != url])
        found[variant.id] = Picture(url, likeness, other[0] if other else "")
    return found


def _is_none_of_them(match: tuple[PriceMatch, PriceProduct | None] | None) -> bool:
    return match is not None and match[0].is_manual and match[1] is None


def _best(card: Printing, products: Sequence[PriceProduct]) -> tuple[str, Likeness] | None:
    if found := find_picture(card, [listed_printing(item) for item in products]):
        index, likeness = found
        return products[index].picture_url, likeness
    return None
