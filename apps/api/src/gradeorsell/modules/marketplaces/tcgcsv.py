"""TCGplayer's daily market prices, as published by tcgcsv.com. English, in US dollars.

TCGplayer calculates its market price from recent sales on its own site. We cannot see
those sales, so for us it is an estimate. It is for a Near Mint copy.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from gradeorsell.modules.marketplaces.client import PoliteClient
from gradeorsell.modules.marketplaces.provider import ListedProduct, ProviderRights, Quote


@dataclass(frozen=True)
class Category:
    id: int
    game: str
    language: str = "en"


CATEGORIES = (
    Category(68, "one-piece"),
    Category(3, "pokemon"),
    Category(85, "pokemon", "ja"),
    Category(93, "naruto-card-game"),
    Category(27, "dragon-ball-super"),
    Category(80, "dragon-ball-fusion-world"),
    Category(71, "lorcana"),
)


def _default_client() -> PoliteClient:
    # They ask for at least 100 ms between requests.
    return PoliteClient("https://tcgcsv.com", pause=0.15)


class TcgCsvProvider:
    key = "tcgcsv"
    name = "TCGplayer market price (TCGCSV)"
    rights = ProviderRights(may_show_to_others=False)

    def __init__(self, client: Callable[[], PoliteClient] = _default_client) -> None:
        self._client = client

    def version(self) -> str:
        with self._client() as client:
            return client.text("/last-updated.txt").strip()

    def parts(self) -> list[str]:
        return [str(category.id) for category in CATEGORIES]

    def products(self, part: str) -> Iterator[list[ListedProduct]]:
        category = next(item for item in CATEGORIES if str(item.id) == part)
        root = f"/tcgplayer/{category.id}"
        with self._client() as client:
            for group in client.json(f"{root}/groups")["results"]:
                path = f"{root}/{group['groupId']}"
                products = client.json(f"{path}/products")["results"]
                prices = client.json(f"{path}/prices")["results"]
                yield parse_group(category, group, products, prices)


def parse_group(
    category: Category,
    group: dict[str, Any],
    products: list[dict[str, Any]],
    prices: list[dict[str, Any]],
) -> list[ListedProduct]:
    """One entry for each product and finish that has a price line."""
    by_id = {product["productId"]: product for product in products}
    listed = []
    for price in prices:
        product = by_id.get(price["productId"])
        if product is None:
            continue
        details = {item["name"]: item["value"] for item in product.get("extendedData", [])}
        number, rarity = details.get("Number", ""), details.get("Rarity", "")
        market = _amount(price.get("marketPrice"))
        finish = price["subTypeName"]
        listed.append(
            ListedProduct(
                external_id=f"{product['productId']}:{finish}",
                game=category.game,
                kind="card" if number or rarity else "sealed",
                language=category.language,
                set_code=group.get("abbreviation") or "",
                set_name=group["name"],
                name=product["name"],
                number=number,
                rarity=rarity,
                finish=finish,
                url=product["url"],
                quote=Quote(market, "USD", _amount(price.get("lowPrice"))) if market else None,
            )
        )
    return listed


def _amount(value: float | None) -> Decimal | None:
    # Through text, which gives the digits that were sent and not their binary neighbour.
    return None if value is None else Decimal(str(value))
