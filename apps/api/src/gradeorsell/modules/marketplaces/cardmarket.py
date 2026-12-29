"""Cardmarket's price trend for Japanese One Piece cards, from its public daily files.

Cardmarket is a European marketplace. It calculates the trend from sales on its own site,
which we cannot see, so for us it is an estimate. The files name no artwork. Where one
number has several versions, the price tells the plain one apart, or else a person does.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from decimal import Decimal
from typing import Any

from gradeorsell.modules.catalog.identity import Kind
from gradeorsell.modules.catalog.naming import SPECIAL_VERSION
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError
from gradeorsell.modules.marketplaces.provider import ListedProduct, ProviderRights, Quote

# Their number for the game, which is in the names of the files.
ONE_PIECE = "18"
GAME, LANGUAGE = "one-piece", "ja"

# Japanese cards have expansions of their own. Only the names of the packs say which.
_JAPANESE = " (Non-English)"
_PACK = re.compile(r"^(?P<set>.+?) Booster(?: Box)?$")
_NUMBERED = re.compile(r"^(?P<name>.+?)\s*\((?P<number>(?P<code>[A-Z]+\d*)-\d+)\)$")
# A special version costs many times the plain one. Closer prices do not tell them apart.
CLEAR_DIFFERENCE = 2


def _default_client() -> PoliteClient:
    return PoliteClient("https://downloads.s3.cardmarket.com/productCatalog", pause=1)


class CardmarketProvider:
    key = "cardmarket"
    name = "Cardmarket price trend"
    rights = ProviderRights(may_show_to_others=False)
    is_near_mint = False
    # 0.69 of completed eBay sales in the middle of 36 parallels, compared in December 2026.
    is_low_for_ebay = True

    def __init__(self, client: Callable[[], PoliteClient] = _default_client) -> None:
        self._client = client

    def covers(self, game: str, language: str) -> bool:
        return (game, language) == (GAME, LANGUAGE)

    def version(self) -> str:
        with self._client() as client:
            return client.last_modified(f"/priceGuide/price_guide_{ONE_PIECE}.json")

    def parts(self) -> list[str]:
        return [ONE_PIECE]

    def products(self, part: str) -> Iterator[list[ListedProduct]]:
        with self._client() as client:
            packs = client.json(f"/productList/products_nonsingles_{part}.json")["products"]
            cards = client.json(f"/productList/products_singles_{part}.json")["products"]
            prices = client.json(f"/priceGuide/price_guide_{part}.json")["priceGuides"]
        quotes = {price["idProduct"]: _quote(price) for price in prices}
        names = japanese_sets(packs)
        if not names:
            raise SourceUnavailableError("cardmarket: no Japanese expansions")
        for expansion, set_name in names.items():
            yield [
                *_sealed(set_name, _of(expansion, packs), quotes),
                *_cards(set_name, _of(expansion, cards), quotes),
            ]


def _of(expansion: int, products: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [product for product in products if product["idExpansion"] == expansion]


def japanese_sets(packs: list[dict[str, Any]]) -> dict[int, str]:
    """The name of each Japanese expansion that is sold in boosters, by its id."""
    names: dict[int, str] = {}
    for product in packs:
        name = product["name"]
        if name.endswith(_JAPANESE) and (pack := _PACK.match(name.removesuffix(_JAPANESE))):
            # Promotional packs of the same set have a longer name.
            known = names.get(product["idExpansion"], pack["set"])
            names[product["idExpansion"]] = min(known, pack["set"], key=len)
    return names


def _sealed(
    set_name: str, packs: list[dict[str, Any]], quotes: dict[int, Quote | None]
) -> list[ListedProduct]:
    return [
        _listed(
            product["idProduct"],
            quotes,
            kind="sealed",
            set_name=set_name,
            name=product["name"].removesuffix(_JAPANESE),
        )
        for product in packs
        if product["name"].endswith(_JAPANESE)
    ]


def _cards(
    set_name: str, cards: list[dict[str, Any]], quotes: dict[int, Quote | None]
) -> list[ListedProduct]:
    versions = defaultdict(list)
    for card in cards:
        # DON!! cards have no number, so nothing says which one a product is.
        # They write a quote inside a name twice.
        if printed := _NUMBERED.match(card["name"].replace('""', '"')):
            versions[printed["code"], printed["number"], printed["name"]].append(card["idProduct"])
    if not versions:
        return []
    [(code, count)] = Counter(code for code, _, _ in versions).most_common(1)
    # A reprint set takes cards from everywhere, so it has no code and no guests.
    is_reprint_set = count < len(versions) / 2
    if is_reprint_set:
        code = ""
    listed = []
    for (own_code, number, name), ids in versions.items():
        # Another set's card in this one is there because of its new artwork.
        is_guest = not is_reprint_set and own_code != code
        for product_id, label in tell_apart(sorted(ids), quotes, is_guest=is_guest).items():
            listed.append(
                _listed(
                    product_id,
                    quotes,
                    kind="card",
                    set_code=code,
                    set_name=set_name,
                    name=f"{name} ({label})" if label else name,
                    number=number,
                )
            )
    return listed


def tell_apart(
    ids: Sequence[int], quotes: dict[int, Quote | None], *, is_guest: bool
) -> dict[int, str]:
    """What to call each version of one card. The plain version has no label.

    A "Version 2" is one that only a person can recognize.
    """
    by_number = {product_id: f"Version {n}" for n, product_id in enumerate(ids, 1)}
    if len(ids) == 1:
        return {ids[0]: SPECIAL_VERSION if is_guest else ""}
    amounts = {product_id: quote.amount for product_id in ids if (quote := quotes.get(product_id))}
    if is_guest or len(amounts) < len(ids):
        return by_number
    plain, second, *more = sorted(ids, key=lambda product_id: amounts[product_id])
    if amounts[second] < CLEAR_DIFFERENCE * amounts[plain]:
        return by_number
    return {**by_number, plain: ""} if more else {plain: "", second: SPECIAL_VERSION}


def _listed(
    product_id: int,
    quotes: dict[int, Quote | None],
    *,
    kind: Kind,
    set_name: str,
    name: str,
    set_code: str = "",
    number: str = "",
) -> ListedProduct:
    return ListedProduct(
        external_id=str(product_id),
        game=GAME,
        kind=kind,
        language=LANGUAGE,
        set_code=set_code,
        set_name=set_name,
        name=name,
        number=number,
        rarity="",
        finish="",
        url=f"https://www.cardmarket.com/en/OnePiece/Products?idProduct={product_id}",
        quote=quotes.get(product_id),
    )


def _quote(price: dict[str, Any]) -> Quote | None:
    # Zero means that they have no trend for it.
    trend = price["trend"]
    return Quote(Decimal(str(trend)), "EUR", _amount(price["low"])) if trend else None


def _amount(value: float | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))
