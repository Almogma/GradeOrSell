"""Decimal amounts with a currency. Floating point never touches money."""

from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, PlainSerializer, WithJsonSchema

Currency = Literal["USD", "EUR", "GBP", "ILS", "JPY", "AUD", "CAD", "CHF"]


def _refuse_numbers(value: Any) -> Any:
    # A JSON number has already been through floating point in most clients.
    if not isinstance(value, str | Decimal):
        raise ValueError("send amounts as strings")
    return value


_SMALLEST = Decimal("0.0001")


def storable(amount: Decimal) -> Decimal:
    """With the decimals that an amount can have here. The median of two prices can have more."""
    return amount.quantize(_SMALLEST)


def plain(amount: Decimal) -> str:
    """129.9000 becomes 129.9, never 1.299E+2."""
    text = format(amount, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


Amount = Annotated[
    Decimal,
    BeforeValidator(_refuse_numbers),
    Field(ge=0, max_digits=15, decimal_places=4, allow_inf_nan=False),
    PlainSerializer(plain, return_type=str),
    WithJsonSchema({"type": "string", "examples": ["129.90"]}),
]


Calculated = Annotated[
    Decimal,
    PlainSerializer(lambda value: plain(storable(value)), return_type=str),
    WithJsonSchema({"type": "string", "examples": ["129.90"]}),
]
"""An amount in an answer that was calculated: a sum, a median, or one in another currency.

It can be larger, or have more decimals, than an `Amount`, which is what someone may send.
"""


def _rounded(amount: Decimal) -> str:
    return plain(amount.quantize(Decimal("0.01")))


Result = Annotated[
    Decimal,
    PlainSerializer(_rounded, return_type=str),
    WithJsonSchema({"type": "string", "examples": ["-12.5"]}),
]
"""A calculated amount, rounded only when it is shown. It can be negative."""

Ratio = Annotated[
    Decimal,
    PlainSerializer(lambda value: plain(value.quantize(Decimal("0.0001"))), return_type=str),
    WithJsonSchema({"type": "string", "examples": ["0.7726"]}),
]
"""A calculated fraction, where 1 is 100%."""
