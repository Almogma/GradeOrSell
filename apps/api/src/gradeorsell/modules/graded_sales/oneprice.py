"""OnePrice's public interface: medians of graded sales of English One Piece cards.

It knows cards by their id at TCGplayer, so nothing has to be matched by name. It asks for
"Prices by OnePrice" with a link where its prices show. See https://oneprice.io/api.
"""

from collections.abc import Collection, Mapping
from decimal import Decimal
from types import TracebackType
from typing import Any, Self

from gradeorsell.modules.graded_sales.source import GRADES
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError
from gradeorsell.modules.pricing.graded_values import GradedValue, Medians, SoldRaw
from gradeorsell.modules.pricing.sale_values import ENOUGH_SALES


class OnePrice:
    key = "oneprice"
    name = "OnePrice"
    game, language, currency = "one-piece", "en", "USD"
    per_call = 50
    """Cards that count as one call. Without a key they allow 50 calls a day."""

    def __init__(self, client: PoliteClient | None = None) -> None:
        self._client = client or PoliteClient("https://oneprice.io", pause=1.5, attempts=2)

    def __enter__(self) -> Self:
        self._client.__enter__()
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self._client.__exit__(kind, error, trace)

    def medians(self, product_ids: Collection[str]) -> dict[str, Medians]:
        """For each that was asked for, also when nothing is known about it."""
        answer = self._client.json("/api/cards", params={"ids": ",".join(product_ids)})
        try:
            known = {str(card["id"]): _medians(card["prices"]) for card in answer["cards"]}
        except (AttributeError, KeyError, TypeError, ValueError, ArithmeticError) as error:
            raise SourceUnavailableError(f"another shape: {type(error).__name__}") from error
        return {product_id: known.get(product_id, Medians()) for product_id in product_ids}


def _medians(prices: Mapping[str, Any]) -> Medians:
    raw = _enough(prices.get("ungraded"))
    return Medians(
        tuple(_values(prices)),
        SoldRaw(
            value=Decimal(str(raw["price"])),
            currency=OnePrice.currency,
            sales=int(raw["sales"]),
            days=int(raw["days"]),
            source=OnePrice.key,
        )
        if raw
        else None,
    )


def _enough(found: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
    return found if found and found["price"] and found["sales"] >= ENOUGH_SALES else None


def _values(prices: Mapping[str, Any]) -> list[GradedValue]:
    return [
        GradedValue(
            grade=Decimal(grade),
            value=Decimal(str(found["price"])),
            currency=OnePrice.currency,
            sales=int(found["sales"]),
            days=int(found["days"]),
            source=OnePrice.key,
        )
        for grade in GRADES
        if (found := _enough(prices.get(f"PSA {grade}")))
    ]
