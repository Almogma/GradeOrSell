"""Compares an answer with the records it was written from. Pure functions."""

import re
from collections.abc import Iterable
from decimal import Decimal

_LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\s]*)\)")
_ID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
_CARD = re.compile(rf"/cards/({_ID})")
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# Not a part of a word or a card number such as OP01-016.
_NUMBER = re.compile(
    r"(?<![\w.,])(?<!\w-)(?<!\d/)(?P<sign>[$€£¥₪]\s?)?(?P<digits>\d+(?:,\d{3})*(?:\.\d+)?)"
    r"(?P<percent>\s?%)?(?![\w-]|/\d)"
)
_ANY_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_SMALL = 12
_YEARS = range(1990, 2101)


def keep_known_links(answer: str, records: Iterable[str]) -> str:
    """Links may only lead to cards that were looked up. Others become plain text."""
    known = "\n".join(records)

    def replace(link: re.Match[str]) -> str:
        card = _CARD.fullmatch(link[2])
        return link[0] if card and card[1] in known else link[1]

    return _LINK.sub(replace, answer)


def unsupported_numbers(answer: str, sources: Iterable[str]) -> list[str]:
    """Numbers in the answer that no source has, also not rounded.

    Small counts and years are left out, because they are rarely a claim about a card.
    """
    text = _DATE.sub(" ", _LINK.sub(r"\1", answer))
    known = {
        Decimal(number)
        for source in sources
        # The digits inside an id say nothing about a card.
        for number in _ANY_NUMBER.findall(
            re.sub(r"(?<=\d),(?=\d{3}\b)", "", re.sub(_ID, " ", source))
        )
    }
    found = []
    for match in _NUMBER.finditer(text):
        value = Decimal(match["digits"].replace(",", ""))
        is_plain = not match["sign"] and not match["percent"]
        if is_plain and value == int(value) and (value <= _SMALL or int(value) in _YEARS):
            continue
        shown = value.as_tuple().exponent
        places = Decimal(1).scaleb(shown if isinstance(shown, int) else 0)
        candidates = known | {item * 100 for item in known} if match["percent"] else known
        # Half a unit of the last digit, so rounding up, down or half-even all count.
        if not any(abs(item - value) <= places / 2 for item in candidates):
            found.append(match[0].strip())
    return list(dict.fromkeys(found))
