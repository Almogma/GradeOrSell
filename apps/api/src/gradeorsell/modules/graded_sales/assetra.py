"""Assetra's public interface: completed sales of graded cards, free and without a key.

It allows apps with a link back, and no reselling. It does not say how it gets the sales of the
marketplaces, so what comes from it is kept apart, for the people of one server only, and can be
deleted as a whole. See ADR 0037 and https://assetra.co/search.md.
"""

from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from types import TracebackType
from typing import Any, Self
from urllib.parse import urlsplit

from gradeorsell.modules.graded_sales.source import Grade, Listed, Sold
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError

_HOST = "https://assetra.co"
_CARDS = "/comps/"
_MOST = "20"
_LANGUAGES = {
    "English": "en",
    "Japanese": "ja",
    "Korean": "ko",
    "Chinese": "zh",
    "French": "fr",
    "German": "de",
    "Italian": "it",
    "Spanish": "es",
    "Portuguese": "pt",
    "Indonesian": "id",
    "Thai": "th",
}


class Assetra:
    key = "assetra"
    name = "Assetra"

    def __init__(self, client: PoliteClient | None = None) -> None:
        # They allow 60 requests a minute.
        self._client = client or PoliteClient(_HOST, pause=1.1, attempts=2)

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

    def search(self, words: str) -> list[Listed]:
        answer = self._json(
            "/.well-known/search", {"type": "cards", "q": words, "limit": _MOST, "output": "json"}
        )
        return [
            Listed(
                external_id=str(card["id"]),
                title=card["title"] or "",
                set_name=card["set_name"] or "",
                number=card["card_number"] or "",
                variety=card["variety"] or "",
                language=_LANGUAGES.get(card["language"] or "", ""),
                sales=int(card["sales_recorded"] or 0),
                url=card["url"],
            )
            for card in answer["cards"]
            if _is_card(card["url"])
        ]

    def sales(self, entry: Listed, grade: Grade) -> list[Sold]:
        """The newest ones at PSA's grade, 25 at most."""
        answer = self._json(
            urlsplit(entry.url).path,
            {"view": "grade", "grader": "PSA", "grade": grade, "output": "json"},
        )
        return [
            Sold(
                sold_on=date.fromisoformat(sale["sold_at"][:10]),
                amount=Decimal(str(sale["price_usd"])),
                currency=answer["currency"],
                marketplace=sale["marketplace"] or "",
                url=sale["assetra_record_url"],
            )
            for sale in answer["sales"]
            if _counts(sale, grade)
        ]

    def _json(self, path: str, params: Mapping[str, str]) -> dict[str, Any]:
        found = self._client.json(path, params=params)
        if not isinstance(found, dict):
            raise SourceUnavailableError(f"{path}: another shape")
        return found


def _is_card(url: str) -> bool:
    return url.startswith(_HOST + _CARDS)


def _counts(sale: Mapping[str, Any], grade: Grade) -> bool:
    """One card, really sold, and with a clean grade: "9 MINT", and not "9 (OC)"."""
    words = str(sale["grade"]).split()
    return bool(
        sale["market_state"] == "sold"
        and sale["card_count"] == 1
        and sale["grader"] == "PSA"
        and words[:1] == [grade]
        and "(" not in sale["grade"]
        and sale["price_usd"]
        and sale["price_usd"] > 0
        and _is_card(sale["assetra_record_url"] or "")
    )
