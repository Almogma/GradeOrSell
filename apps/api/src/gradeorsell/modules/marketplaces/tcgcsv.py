"""TCGplayer's daily market prices, as published by tcgcsv.com. English, in US dollars.

TCGplayer calculates its market price from recent sales on its own site. We cannot see
those sales, so for us it is an estimate. It is for a Near Mint copy.
"""

import json
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from io import BytesIO
from typing import Any

from py7zr import SevenZipFile
from py7zr.io import BytesIOFactory

from gradeorsell.modules.catalog.games import Trait
from gradeorsell.modules.marketplaces.client import NotThereError, PoliteClient
from gradeorsell.modules.marketplaces.pictures import picture_address
from gradeorsell.modules.marketplaces.provider import (
    Catalog,
    ListedProduct,
    PastPrices,
    ProviderRights,
    Quote,
)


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


# What they call the traits of a card. It differs by game, and nothing is called two things.
TRAITS: dict[str, Trait] = {
    "Color": "color",
    "InkType": "color",
    "CardType": "type",
    "Card Type": "type",
    "Stage": "stage",
    "Subtypes": "family",
    "Character Traits": "family",
    "Era": "era",
}

SHOP = "https://www.tcgplayer.com/"
# Taken down on 2026-12-31 because of its cost. It may return as a paid service, which needs the
# owner's yes, so what reads it stays. Days that were filled in before are not touched.
ARCHIVE_IS_OPEN = False
FIRST_ARCHIVE = date(2024, 2, 8)
# One a month, and one a week for a little over the 13 weeks that the ranking looks back. Each is
# a few megabytes from a site that one person runs, so we do not take all of them.
WEEKLY_FOR = timedelta(weeks=14)
SUNDAY = 6
# The largest price file has a few hundred kilobytes.
MAX_FILE = 20_000_000


def _default_client() -> PoliteClient:
    # They ask for at least 100 ms between requests.
    return PoliteClient("https://tcgcsv.com", pause=0.15)


class TcgCsvProvider:
    key = "tcgcsv"
    name = "TCGplayer market price (TCGCSV)"
    rights = ProviderRights(may_show_to_others=False)
    is_near_mint = True
    is_low_for_ebay = False
    catalog: Catalog = "tcgplayer"

    def __init__(self, client: Callable[[], PoliteClient] = _default_client) -> None:
        self._client = client

    def covers(self, game: str, language: str) -> bool:
        return any((item.game, item.language) == (game, language) for item in CATEGORIES)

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

    def past_days(self, today: date) -> list[date]:
        if not ARCHIVE_IS_OPEN:
            return []
        days = (FIRST_ARCHIVE + timedelta(n) for n in range((today - FIRST_ARCHIVE).days))
        return [
            day
            for day in days
            if day.day == 1 or (day.weekday() == SUNDAY and today - day <= WEEKLY_FOR)
        ]

    def past_prices(self, day: date) -> PastPrices | None:
        with self._client() as client:
            try:
                archive = client.content(f"/archive/tcgplayer/prices-{day}.ppmd.7z")
            except NotThereError:
                return None
        # They publish every day at about this time.
        published = datetime.combine(day, time(20), UTC)
        return PastPrices(published, parse_archive(archive))


def parse_archive(archive: bytes) -> dict[str, Quote | None]:
    """Read our games from one day's archive, whose files are named day/category/group/prices."""
    categories = "|".join(str(category.id) for category in CATEGORIES)
    wanted = re.compile(rf"[\d-]+/(?:{categories})/\d+/prices")
    files = BytesIOFactory(MAX_FILE)
    with SevenZipFile(BytesIO(archive)) as opened:
        names = [name for name in opened.getnames() if wanted.fullmatch(name)]
        opened.extract(targets=names, factory=files)
    quotes = {}
    for name in names:
        file = files.get(name)  # type: ignore[no-untyped-call]
        file.seek(0)
        for price in json.loads(file.read())["results"]:
            quotes[_external_id(price)] = _quote(price)
    return quotes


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
        listed.append(
            ListedProduct(
                external_id=_external_id(price),
                game=category.game,
                kind="card" if number or rarity else "sealed",
                language=category.language,
                set_code=group.get("abbreviation") or "",
                set_name=group["name"],
                name=product["name"],
                number=number,
                rarity=rarity,
                finish=price["subTypeName"],
                url=_page_of(product),
                quote=_quote(price),
                traits=_traits(details),
                released_on=_day(group.get("publishedOn")),
                # Without a picture they still give an address, of nothing.
                picture_url=picture_address(product.get("imageUrl"))
                if product.get("imageCount", 1)
                else "",
            )
        )
    return listed


def _page_of(product: dict[str, Any]) -> str:
    """Its page at the shop. An address of another place is none of a product."""
    address = product.get("url")
    if isinstance(address, str) and address.startswith(SHOP):
        return address
    return f"{SHOP}product/{int(product['productId'])}"


def _traits(details: dict[str, str]) -> dict[Trait, list[str]]:
    found = {}
    for name, trait in TRAITS.items():
        # "Red;Blue" is a card of two colours.
        values = [value.strip() for value in details.get(name, "").split(";")]
        if values := [value for value in values if value]:
            found[trait] = values
    return found


def _day(text: str | None) -> date | None:
    return datetime.fromisoformat(text).date() if text else None


def _external_id(price: dict[str, Any]) -> str:
    return f"{price['productId']}:{price['subTypeName']}"


def _quote(price: dict[str, Any]) -> Quote | None:
    market = _amount(price.get("marketPrice"))
    return Quote(market, "USD", _amount(price.get("lowPrice"))) if market else None


def _amount(value: float | None) -> Decimal | None:
    # Through text, which gives the digits that were sent and not their binary neighbour.
    return None if value is None else Decimal(str(value))
