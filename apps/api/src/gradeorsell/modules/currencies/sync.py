"""The European Central Bank's daily reference rates, as served by frankfurter.dev.

The rates are free to use when the bank is named as their source. They are reference
rates: a bank or a card company gives a worse one.
"""

import json
from collections.abc import Iterator
from datetime import date
from decimal import Decimal, InvalidOperation
from itertools import batched
from typing import Any, get_args

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.money import Currency
from gradeorsell.modules.currencies.models import ExchangeRate
from gradeorsell.modules.currencies.service import EURO
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError

SYNC_JOB = "currencies.sync"
FIRST_DAY = date(2010, 1, 1)
QUOTES = tuple(code for code in get_args(Currency) if code != EURO)
ROWS_AT_ONCE = 5000


def default_client() -> PoliteClient:
    return PoliteClient("https://api.frankfurter.dev", pause=0.5)


def sync(session: Session, client: PoliteClient) -> int:
    """Add the days since the last one that is here, or all of them the first time."""
    last = session.scalar(select(func.max(ExchangeRate.rate_date)))
    path = f"/v2/rates?providers=ecb&from={last or FIRST_DAY}&quotes={','.join(QUOTES)}"
    added = 0
    for rows in batched(_read(client.text(path)), ROWS_AT_ONCE, strict=False):
        # A published rate does not change, so the one that is here stays.
        statement = insert(ExchangeRate).values(list(rows)).on_conflict_do_nothing()
        added += len(session.execute(statement.returning(ExchangeRate.currency)).all())
    return added


def _read(text: str) -> Iterator[dict[str, Any]]:
    try:
        for item in json.loads(text, parse_float=Decimal):
            rate = Decimal(item["rate"])
            if item["base"] != EURO or item["quote"] not in QUOTES or not 0 < rate < 10**6:
                raise SourceUnavailableError("exchange rates: unexpected content")
            yield {
                "rate_date": date.fromisoformat(item["date"]),
                "currency": item["quote"],
                "per_euro": rate,
            }
    except (ValueError, KeyError, TypeError, InvalidOperation) as error:
        raise SourceUnavailableError("exchange rates: not readable") from error
