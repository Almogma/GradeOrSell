"""eBay's official interfaces: what is for sale now, and what was sold if eBay allows it.

The key is free. Sold items need eBay's approval of the "Marketplace Insights API", which few
get, so they are a source of their own with its own switch. Pages of eBay are never read.

Answers are never kept: the owner of the key declares to eBay that its data is not stored.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from gradeorsell.core.config import Settings
from gradeorsell.modules.lookups.source import (
    Found,
    LookupSource,
    Offered,
    Wanted,
    fits,
    words_of,
)
from gradeorsell.modules.marketplaces.client import PoliteClient

_HOST = "https://api.ebay.com"
_SCOPE = f"{_HOST}/oauth/api_scope"
_MOST = 50
MOST_OFFERS = 200
"""In one answer. eBay allows no more."""
# Collectible card games, and in it the single cards.
_ALL_CATEGORIES, _SINGLE_CARDS = "2536", "183454"
_GRADED = "2750"
"""eBay's number for the condition of a card in a slab."""
PICTURES = "https://i.ebayimg.com/"
"""The web application allows eBay's pictures from this place alone: see apps/web/src/proxy.ts."""


class _Ebay:
    # One for the key of the hour, one for the search.
    calls = 1
    _scope = _SCOPE

    def __init__(self, settings: Settings, client: PoliteClient | None = None) -> None:
        self._settings = settings
        self._client = client or PoliteClient(_HOST, pause=0, attempts=2)

    def _search(self, path: str, query: dict[str, str]) -> dict[str, Any]:
        settings = self._settings
        with self._client as client:
            token = client.token(
                "/identity/v1/oauth2/token",
                user=settings.ebay_client_id,
                password=settings.ebay_client_secret.get_secret_value(),
                scope=self._scope,
            )
            answer: dict[str, Any] = client.json(
                path,
                params=query,
                headers={
                    "Authorization": f"Bearer {token}",
                    "X-EBAY-C-MARKETPLACE-ID": settings.ebay_marketplace,
                },
            )
        return answer


def _category(wanted: Wanted) -> str:
    return _ALL_CATEGORIES if wanted.is_sealed else _SINGLE_CARDS


class EbayListings(_Ebay):
    def find(self, wanted: Wanted) -> list[Found]:
        answer = self._search(
            "/buy/browse/v1/item_summary/search",
            {
                "q": " ".join(words_of(wanted)),
                "category_ids": _category(wanted),
                "filter": "buyingOptions:{FIXED_PRICE|AUCTION}",
                "limit": str(_MOST),
            },
        )
        return [
            found
            for item in answer.get("itemSummaries", [])
            if fits(item["title"], wanted) and (found := _listing(item))
        ]

    def offers(self, words: str, least: Decimal, most: Decimal, country: str) -> list[Offered]:
        """Single cards at these prices in dollars that are sent to the country, cheapest first."""
        answer = self._search(
            "/buy/browse/v1/item_summary/search",
            {
                "q": words,
                "category_ids": _SINGLE_CARDS,
                "filter": "buyingOptions:{FIXED_PRICE|AUCTION},"
                f"price:[{least:.2f}..{most:.2f}],priceCurrency:USD,deliveryCountry:{country}",
                "sort": "price",
                "limit": str(MOST_OFFERS),
            },
        )
        return [
            Offered(
                found=found,
                picture_url=picture if picture.startswith(PICTURES) else "",
                country=(item.get("itemLocation") or {}).get("country", ""),
                is_graded=item.get("conditionId") == _GRADED,
            )
            for item in answer.get("itemSummaries", [])
            if (found := _listing(item))
            for picture in [(item.get("image") or {}).get("imageUrl", "")]
        ]


class EbaySales(_Ebay):
    _scope = f"{_SCOPE}/buy.marketplace.insights"

    def find(self, wanted: Wanted) -> list[Found]:
        answer = self._search(
            "/buy/marketplace_insights/v1_beta/item_sales/search",
            {
                # Here a comma means "and", and a space means "or".
                "q": ",".join(words_of(wanted)),
                "category_ids": _category(wanted),
                "limit": str(_MOST),
            },
        )
        found = [
            Found(
                kind="sold",
                title=item["title"],
                url=item.get("itemWebUrl", ""),
                amount=Decimal(item["lastSoldPrice"]["value"]),
                currency=item["lastSoldPrice"]["currency"],
                at=datetime.fromisoformat(item["lastSoldDate"]),
            )
            for item in answer.get("itemSales", [])
            if fits(item["title"], wanted) and item.get("lastSoldPrice")
        ]
        return sorted(found, key=lambda item: str(item.at), reverse=True)


def _listing(item: dict[str, Any]) -> Found | None:
    # An item can be both. Then the fixed price says what it costs now.
    is_auction = "FIXED_PRICE" not in item.get("buyingOptions", [])
    price = item.get("currentBidPrice" if is_auction else "price") or item.get("price")
    if not price:
        return None
    ends = item.get("itemEndDate") if is_auction else None
    return Found(
        kind="auction" if is_auction else "asking",
        title=item["title"],
        url=item["itemWebUrl"],
        amount=Decimal(price["value"]),
        currency=price["currency"],
        at=datetime.fromisoformat(ends) if ends else None,
    )


LISTINGS = LookupSource(
    key="ebay",
    name="eBay",
    settings_needed=("GOS_EBAY_CLIENT_ID", "GOS_EBAY_CLIENT_SECRET"),
    calls_per_day=5000,
    may_keep=False,
    is_on=lambda settings: settings.has_ebay,
    create=EbayListings,
)
SALES = LookupSource(
    key="ebay_sold",
    name="eBay, sold",
    settings_needed=("GOS_EBAY_SOLD",),
    calls_per_day=5000,
    may_keep=False,
    is_on=lambda settings: settings.has_ebay and settings.ebay_sold,
    create=EbaySales,
)
