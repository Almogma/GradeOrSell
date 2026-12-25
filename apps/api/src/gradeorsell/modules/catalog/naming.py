"""Take the names that shops and collection apps use apart. Pure functions, no database.

They write the printing into the name: "Nami (016) (Alternate Art) (JP)".
"""

import re
from dataclasses import dataclass

from gradeorsell.modules.catalog.identity import normalize

# For a source that knows there is one other artwork, but not what collectors call it.
SPECIAL_VERSION = "Special Version"

_ARTWORKS = {
    normalize(name)
    for name in (
        "Alternate Art",
        "Alternate Full Art",
        "Alternate Art Secret",
        "Full Art",
        "Manga",
        "Manga Alternate Art",
        "Parallel",
        "SP",
        "Special Alternate Art",
        "Wanted Poster",
    )
}

_BRACKETS = re.compile(r"\s*(?:\(([^()]*)\)|\[([^\[\]]*)\])")


@dataclass
class SplitName:
    name: str
    is_japanese: bool = False
    artwork: str = ""
    detail: str = ""
    is_reprint: bool = False


def is_artwork(text: str) -> bool:
    return normalize(text) in _ARTWORKS


def split_name(text: str, number: str) -> SplitName:
    """Take "Nami (016) (Alternate Art) (JP)" apart.

    Nothing is dropped except a repeated card number. What is not understood stays
    as detail, which is part of the card's identity, so two printings are never merged.
    """
    if text.startswith('"') and '""' in text:
        # Quoted twice by the exporting app.
        text = text.replace('""', '"').replace('" (', " (").removeprefix('"')
    printed = {normalize(number), normalize(number.rsplit("-", 1)[-1])} - {""}
    result = SplitName(name="")
    details: list[str] = []
    artworks: list[str] = []
    for match in _BRACKETS.finditer(text):
        part = (match[1] if match[1] is not None else match[2]).strip()
        key = normalize(part)
        if not key or key in printed:
            continue
        if key in ("jp", "japanese"):
            result.is_japanese = True
        elif key in _ARTWORKS:
            artworks.append(part)
        elif key == "reprint":
            result.is_reprint = True
        else:
            details.append(part)
    name = " ".join(_BRACKETS.sub(" ", text).split())
    before, dash, last = name.rpartition(" - ")
    if dash and normalize(last) in printed:
        name = before
    result.name = name
    result.artwork = ", ".join(artworks)
    result.detail = ", ".join(details)
    return result
