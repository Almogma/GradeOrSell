"""PokeInvest's public interface: single raw sales of English Pokémon cards.

It knows cards by their id at TCGplayer. Sales on TCGplayer come with the condition. Those on eBay
do not, and it does not say how it gets them. It asks for "Prices by PokeInvest" with a link where
its prices show, and does not allow passing them on. See https://www.pokeinvest.io.
"""

import re
from datetime import date
from decimal import Decimal
from typing import Any, Self

from gradeorsell.modules.market_sales.source import Condition, Transaction
from gradeorsell.modules.marketplaces.client import (
    NotThereError,
    PoliteClient,
    SourceUnavailableError,
)

_CONDITIONS: dict[str, Condition] = {
    "Near Mint": "near_mint",
    "Lightly Played": "lightly_played",
    "Moderately Played": "moderately_played",
    "Heavily Played": "heavily_played",
    "Damaged": "damaged",
}
_LISTING = re.compile(r"/itm/(\d+)")


class PokeInvest:
    key = "pokeinvest"
    name = "PokeInvest"
    game, language = "pokemon", "en"

    def __init__(self, api_key: str = "", client: PoliteClient | None = None) -> None:
        self._client = client or PoliteClient(
            "https://www.pokeinvest.io",
            pause=2,
            attempts=2,
        )
        self._headers = {"X-API-Key": api_key} if api_key else {}

    def __enter__(self) -> Self:
        self._client.__enter__()
        return self

    def __exit__(self, *error: object) -> None:
        self._client.close()

    @staticmethod
    def calls_per_day(*, has_key: bool) -> int:
        """They allow 10 a day without a key, and 500 a month with a free one."""
        return 16 if has_key else 9

    def raw_sales(self, product_id: str) -> list[Transaction]:
        try:
            answer = self._client.json(
                f"/api/sales/{product_id}", params={"grade": "RAW"}, headers=self._headers
            )
        except NotThereError:
            return []
        try:
            return [_transaction(sale, answer["currency"]) for sale in answer["sales"]]
        except (AttributeError, KeyError, TypeError, ValueError, ArithmeticError) as error:
            raise SourceUnavailableError(f"another shape: {type(error).__name__}") from error


def _transaction(sale: dict[str, Any], currency: str) -> Transaction:
    url = sale["url"] or ""
    listing = _LISTING.search(url)
    asked = sale.get("list_price_usd")
    is_offer = sale["sale_type"] == "best_offer"
    # "Lucario · Moderately Played · Reverse Holofoil · English". Titles on eBay are the sellers'.
    parts = sale["title"].split(" \u00b7 ") if sale["platform"] == "TCGplayer" else []
    condition, finish, language = parts[-3:] if len(parts) > 3 else (None, "", "")
    return Transaction(
        external_id=str(sale["sale_id"]),
        marketplace=sale["platform"],
        sold_on=date.fromisoformat(sale["date"]),
        price=Decimal(str(sale["price_usd"])),
        currency=currency,
        title=sale["title"],
        listing_id=listing[1] if listing else "",
        # The page links to it, so nothing but a web address gets through.
        url=url.partition("?")[0] if url.startswith("https://") else "",
        list_price=None if asked is None else Decimal(str(asked)),
        is_accepted_offer=True if is_offer else None,
        condition=_CONDITIONS.get(condition, "not_understood") if condition else None,
        finish=finish,
        language=language,
        grading_company=sale["grader"],
        grade=None if sale["grade"] is None else Decimal(str(sale["grade"])),
        sale_format="best_offer" if is_offer else "unknown",
        is_odd=bool(sale["outlier"]) or sale["status"] != "counted",
        record=sale,
    )
