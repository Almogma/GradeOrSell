"""PriceCharting's estimates, with a paid key. For the person who runs the server only."""

from decimal import Decimal
from typing import Any

from gradeorsell.core.config import Settings
from gradeorsell.modules.lookups.source import Found, LookupSource, Wanted, fits, words_of
from gradeorsell.modules.marketplaces.client import PoliteClient

_HOST = "https://www.pricecharting.com"
_PRODUCTS = 2
# The names of the fields come from video games. For cards they mean these grades.
_GRADES = {
    "loose-price": "",
    "new-price": "8",
    "graded-price": "9",
    "box-only-price": "9.5",
    "manual-only-price": "PSA 10",
    "bgs-10-price": "BGS 10",
    "condition-17-price": "CGC 10",
}


class PriceCharting:
    calls = 1 + _PRODUCTS

    def __init__(self, settings: Settings, client: PoliteClient | None = None) -> None:
        self._key = settings.pricecharting_token.get_secret_value()
        # They allow one request a second.
        self._client = client or PoliteClient(_HOST, pause=1.05, attempts=2)

    def find(self, wanted: Wanted) -> list[Found]:
        """All grades at once, so the wanted grade does not matter."""
        printing = Wanted(**{**vars(wanted), "grade": "raw"})
        with self._client as client:
            listed = client.json(
                "/api/products", params={"t": self._key, "q": " ".join(words_of(printing))}
            )
            products = [
                item for item in listed.get("products", []) if fits(item["product-name"], printing)
            ]
            return [
                found
                for item in products[:_PRODUCTS]
                for found in _estimates(
                    client.json("/api/product", params={"t": self._key, "id": str(item["id"])}),
                    printing,
                )
            ]


def _estimates(product: dict[str, Any], wanted: Wanted) -> list[Found]:
    return [
        Found(
            kind="estimate",
            title=f"{product['product-name']} ({product['console-name']})",
            url=f"{_HOST}/offers?product={product['id']}",
            amount=Decimal(int(product[field])) / 100,
            currency="USD",
            grade=grade,
        )
        for field, grade in _GRADES.items()
        if product.get(field) and not (wanted.is_sealed and grade)
    ]


SOURCE = LookupSource(
    key="pricecharting",
    name="PriceCharting",
    settings_needed=("GOS_PRICECHARTING_TOKEN",),
    calls_per_day=None,
    is_on=lambda settings: bool(settings.pricecharting_token.get_secret_value()),
    create=PriceCharting,
    may_show_to_others=False,
)
