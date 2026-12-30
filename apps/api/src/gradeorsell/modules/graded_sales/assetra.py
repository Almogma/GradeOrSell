"""Assetra's public interface: completed sales of graded cards, free and without a key.

It allows apps with a link back, and no reselling. It does not say how it gets the sales of the
marketplaces, so what comes from it is kept apart, for the people of one server only, and can be
deleted as a whole. See ADR 0037 and https://assetra.co/search.md.
"""

import re
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Self
from urllib.parse import urlsplit

from gradeorsell.modules.graded_sales.source import (
    GRADES,
    Allowance,
    ForSale,
    Grade,
    Known,
    KnownSet,
    Limits,
    Listed,
    Month,
    Sold,
)
from gradeorsell.modules.grading.worth import Graded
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
_NAMES = {code: name for name, code in _LANGUAGES.items()}
_BRANDS = {"one-piece": "one-piece", "pokemon": "pokemon", "dragon-ball-super": "dragon-ball"}
"""Our games, as the source calls them."""
_FOIL_IN_ADDRESS = re.compile(r"-no-[^/]*?-(reverse-holo|holo)-\d+$")


class Assetra:
    key = "assetra"
    name = "Assetra"
    # They allow 200 and 600.
    limits = Limits(
        whole=Allowance(190, 580), for_people=Allowance(40, 80), for_buying=Allowance(75, 300)
    )
    # Seen in the weekly sales of random cards: hardly any before, and level from here on. Only a
    # few famous cards go back further. See docs/research/DEMAND.md.
    complete_since = date(2026, 6, 1)

    def __init__(self, client: PoliteClient | None = None) -> None:
        # They allow 60 requests a minute.
        self._client = client or PoliteClient(_HOST, pause=1.1, attempts=2)

    def __enter__(self) -> Self:
        self._client.__enter__()
        return self

    def __exit__(self, *error: object) -> None:
        self._client.close()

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

    @staticmethod
    def has_lists_of(game: str, language: str) -> bool:
        return game in _BRANDS and language in _NAMES

    def sets(self, words: str, game: str, language: str) -> list[KnownSet]:
        answer = self._json(
            "/.well-known/search",
            {
                "type": "sets",
                "q": words,
                "brand": _BRANDS[game],
                "language": _NAMES[language],
                "output": "json",
            },
        )
        return [KnownSet(key=found["set_key"], name=found["name"]) for found in answer["sets"]]

    def all_sets(self, game: str, language: str, page: int) -> tuple[list[KnownSet], bool]:
        """A page of all its sets, fifty at a time, and whether more follow."""
        answer = self._json(
            "/sets",
            {
                "output": "json",
                "brand": _BRANDS[game],
                "language": _NAMES[language],
                "page": str(page),
            },
        )
        found = [
            KnownSet(key=item["set_key"], name=item["name"], year=int(item.get("year") or 0))
            for item in answer["sets"]
        ]
        return found, answer["next_page"] is not None

    def set_page(self, known: KnownSet, language: str, page: int) -> tuple[list[Listed], bool]:
        """What PSA has registered for a set, and whether more pages follow."""
        answer = self._json(
            f"/sets/{known.key}", {"view": "specs", "page": str(page), "output": "json"}
        )
        released_on = str((answer.get("set") or {}).get("release_date") or "")
        found = [
            Listed(
                external_id=url.rsplit("-", 1)[-1],
                title=item["name"] or "",
                set_name=known.name,
                number=item["number"] or "",
                variety=item["variety"] or _foil_of(url),
                language=language,
                sales=0,
                url=url,
                graded=int(item["psa_population"]),
                ten_estimate=_estimate(item),
                released_on=released_on,
            )
            for item in answer["specs"]
            # Without a count it is a group of the source's own, and these are often wrong.
            if item["psa_population"] is not None
            and _LANGUAGES.get(item["language"] or "") == language
            and ((url := item["card_url"] or "") == "" or _is_card(url))
        ]
        return found, answer["next_page"] is not None

    def about(self, entry: Listed) -> Known:
        """The newest ten sales at each of PSA's grades, and what PSA gave, in one request."""
        answer = self._json(urlsplit(entry.url).path, {"output": "json"})
        sold: dict[Grade, list[Sold]] = {grade: [] for grade in GRADES}
        since: dict[Grade, date] = {}
        quarter: dict[Grade, int] = {}
        new_tens = None
        for group in answer["sales_by_grade"]:
            for grade in GRADES:
                days = [
                    date.fromisoformat(sale["sold_at"][:10])
                    for sale in group["sales"]
                    if sale["slab"] == f"PSA {grade}"
                ]
                if days:
                    since[grade] = min(days)
                if group.get("label") == f"PSA {grade}":
                    quarter[grade] = int((group.get("sales_by_days") or {}).get("90") or 0)
                    if grade == "10":
                        new_tens = _added(group.get("population_change"))
                sold[grade] += [
                    Sold(
                        sold_on=date.fromisoformat(sale["sold_at"][:10]),
                        amount=Decimal(str(sale["price_usd"])),
                        currency=answer["currency"],
                        marketplace=sale["marketplace"] or "",
                        url=sale["assetra_record_url"],
                    )
                    for sale in group["sales"]
                    if _counts(sale, grade)
                ]
        return Known(
            sold=sold,
            graded=_graded(answer.get("populations") or []),
            since=since,
            quarter=quarter,
            months=_months(answer.get("value_history") or {}),
            new_tens=new_tens,
        )

    def tens_for_sale(self, game: str, language: str, page: int) -> tuple[list[ForSale], bool]:
        """Twenty at a time, of those that they find cheap against sales."""
        answer = self._json(
            "/.well-known/search",
            {
                "type": "live",
                "format": "buy_now",
                "brand": _BRANDS[game],
                "language": _NAMES[language],
                "grader": "PSA",
                "grade": "10",
                "deal": "true",
                "sort": "delta_low",
                "page": str(page),
                "output": "json",
            },
        )
        found = [
            ForSale(
                key=str(item["listing_id"]),
                external_id=item["card_url"].rsplit("-", 1)[-1],
                title=item["title"] or "",
                amount=Decimal(str(item["price_with_premium_usd"])),
                marketplace=item["marketplace"] or "",
                url=item["listing_url"],
                checked_at=datetime.fromisoformat(item["last_checked_at"]),
            )
            for item in answer["listings"]
            if _is_offer(item)
        ]
        return found, answer["next_page"] is not None

    def _json(self, path: str, params: Mapping[str, str]) -> dict[str, Any]:
        found = self._client.json(path, params=params)
        if not isinstance(found, dict):
            raise SourceUnavailableError(f"{path}: another shape")
        return found


def _estimate(item: Mapping[str, Any]) -> str:
    """Only of a PSA 10. For other cards they estimate another grade."""
    is_ten = item.get("estimated_value_grade") == "PSA 10"
    return str(item.get("estimated_value_usd") or "") if is_ten else ""


def _months(history: Mapping[str, Any]) -> tuple[Month, ...]:
    """Of a PSA 10. For cards that sell more in another grade, they show that one."""
    if (history.get("grader"), history.get("grade")) != ("PSA", "10"):
        return ()
    return tuple(
        Month(item["month"], Decimal(str(item["value_usd"])), int(item["sales"] or 0))
        for item in history["months"]
        if item["value_usd"]
    )


def _added(change: Mapping[str, Any] | None) -> int | None:
    """In the last 30 days, unless they have been counting for a shorter time."""
    return None if not change or change.get("partial") else int(change["copies"])


def _graded(populations: Iterable[Mapping[str, Any]]) -> Graded | None:
    """How often PSA gave each grade. The sales are of use without it."""
    for found in populations:
        if found["grader"] == "PSA" and found["total"]:
            counts = {item["label"]: int(item["count"]) for item in found["integers"]}
            return Graded(
                ten=counts["10"], nine=counts["9"], total=int(found["total"]), grades=counts
            )
    return None


def _is_card(url: str) -> bool:
    return url.startswith(_HOST + _CARDS)


def _foil_of(url: str) -> str:
    """Old sets have two foils of a number without a word for either, except in the address."""
    found = _FOIL_IN_ADDRESS.search(url)
    return found[1].replace("-", " ").title() if found else ""


def _is_offer(item: Mapping[str, Any]) -> bool:
    """One ordinary card at a fixed price, whose printing is known."""
    return bool(
        item["price_type"] == "asking_price"
        and item["grade"] == "PSA 10"
        and item["price_with_premium_usd"]
        and item["last_checked_at"]
        and not item["whole_lot"]
        and not item["warnings"]
        and _is_card(item["card_url"] or "")
        and (item["listing_url"] or "").startswith("https://")
    )


def _counts(sale: Mapping[str, Any], grade: Grade) -> bool:
    """Really sold, and an ordinary copy: the source remarks "Signed", "Error" or "unpaid"."""
    return bool(
        sale["slab"] == f"PSA {grade}"
        and not sale["copy"]
        and sale["price_usd"]
        and sale["price_usd"] > 0
        and _is_card(sale["assetra_record_url"] or "")
    )
