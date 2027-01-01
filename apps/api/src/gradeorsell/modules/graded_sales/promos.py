"""Which promotional card of a source is one of ours. Pure functions, no database.

Promotional cards are in no set. The same card is given out again and again, with the same number
and often the same picture, and only a stamp or the foil differs. One copy costs a dollar and the
next one a thousand. What tells them apart is where they were given out: shops write it in brackets
behind the name, and the grading company files them under it. So the two have to say the same
occasion and the same rank, word for word. What only looks alike is left out.
"""

import re
from collections import Counter
from collections.abc import Collection, Hashable, Iterable, Sequence
from dataclasses import dataclass

from gradeorsell.modules.graded_sales.matching import is_name, is_number, set_words
from gradeorsell.modules.graded_sales.source import KnownSet, Listed

type Occasion = frozenset[str]
"""The words that say where, and for what rank, a card was given out."""

_SPELLINGS = (
    (re.compile(r"\bcs ?(?=\d\d)"), "championship "),
    # "2025-26" and "25-26" are one season.
    (re.compile(r"\b(?:20)?(\d\d) (?:20)?(\d\d)\b"), r"\1to\2"),
    # The regional tournaments count seasons where the shops count volumes.
    (re.compile(r"\b(?:vol(?:ume)?|season) ?(\d+)\b"), r"vol\1"),
    (re.compile(r"\bregionals\b"), "regional"),
    (re.compile(r"\bparticipant\b"), "participation"),
    (re.compile(r"\bround ?1 promo(?:tion)?\b"), "round 1"),
)
_SAYS_NOTHING = frozenset(
    {"a", "and", "cards", "exclusive", "for", "game", "no", "of", "one", "pack", "packs"}
    | {"piece", "promo", "promos", "set", "the", "ver", "x"}
)
_ADDRESS = re.compile(r"/(?:\d{4}-)?([^/?#]+?)-\d+(?:\.md)?(?:[?#].*)?$")
"""Ends in the number of the entry, after the words on the label."""
_SAID_BY_ADDRESS = frozenset(
    {"alt", "art", "holo", "non", "op", "p", "pc", "pcc", "prerelease", "promotional"}
    | {"tournament", "vol"}
)
"""Of an address: what is not about the occasion, or says it in short."""
_NUMBER = re.compile(r"(?:eb|op|p|prb|st|v)?\d+")
_YEAR = re.compile(r"20\d\d")
_VOLUME = re.compile(r"vol\d+")
_FEWEST_WORDS = 2
"""Of the name of a pack. "Championship" alone could be any of them."""


@dataclass(frozen=True)
class Promo[Key: Hashable]:
    """A promotional printing of ours."""

    key: Key
    name: str
    number: str
    occasion: Occasion


def occasion_of(*texts: str) -> Occasion:
    text = set_words(" ".join(texts))
    for spelling, common in _SPELLINGS:
        text = spelling.sub(common, text)
    words = frozenset(text.split()) - _SAYS_NOTHING
    if {"tournament", "winner"} <= words and any(map(_VOLUME.fullmatch, words)):
        # The cards for the winners of a tournament pack are also called a winner pack.
        words -= {"tournament"}
    if "regional" in words:
        # Everybody gets these. Only the ranks above that are always named.
        words -= {"participation"}
    return words


def packs_for(printings: Iterable[Promo[Hashable]], known: Iterable[KnownSet]) -> list[KnownSet]:
    """The sets of the source that can have one of these printings.

    One that holds the leftovers of all occasions has a name that says nothing, and is one of them.
    """
    wanted = {printing.occasion for printing in printings}
    found = []
    for candidate in known:
        words = occasion_of(candidate.name)
        if not words or (
            len(words) >= _FEWEST_WORDS
            and any(_without_years(words) - {"tournament"} <= occasion for occasion in wanted)
        ):
            found.append(candidate)
    return found


def is_contradicted(occasion: Occasion, entry: Listed) -> bool:
    """Whether the page with the sales is that of another card than the list says.

    The address repeats the label. It often leaves words out, which means nothing. A word of its own
    does: the list had "Promotion Pack 2022" where the sales were of "Bandai Card Games Fest 23-24".
    """
    found = _ADDRESS.search(entry.url)
    if not found:
        return False
    title = "".join(re.findall(r"[a-z0-9]+", set_words(entry.title)))
    said = occasion_of(found[1].replace("-", " "))
    return any(
        not _NUMBER.fullmatch(word) and word not in title
        for word in said - occasion - occasion_of(entry.set_name) - _SAID_BY_ADDRESS
    )


def match[Key: Hashable](
    printings: Collection[Promo[Key]], pack: KnownSet, listed: Sequence[Listed]
) -> dict[Key, Listed]:
    """The printings that are surely one entry of this pack, and whose entry is surely theirs."""
    # "Tournament Pack Vol.1" of 2025 is not the first one of 2022, whose name is the same. Where
    # we know a card of that year, the pack is the later one.
    dated = {
        printing.occasion - {str(year)}
        for printing in printings
        for year in _years(pack)
        if str(year) in printing.occasion
    }
    fitting = {
        printing.key: [
            entry
            for entry in listed
            if is_number(printing.number, entry.number)
            and is_name(printing.name, entry.title)
            and _is_occasion(printing.occasion, occasion_of(pack.name, entry.variety), pack, dated)
        ]
        for printing in printings
    }
    occasions = {printing.key: printing.occasion for printing in printings}
    taken = Counter(entry for entries in fitting.values() for entry in entries)
    return {
        key: entries[0]
        for key, entries in fitting.items()
        if len(entries) == 1
        and taken[entries[0]] == 1
        and entries[0].url
        and not is_contradicted(occasions[key], entries[0])
    }


def _is_occasion(
    ours: Occasion, theirs: Occasion, pack: KnownSet, dated: Collection[Occasion]
) -> bool:
    if not ours or not theirs:
        # Nothing says which one it is, and there is always more than one.
        return False
    if ours == theirs:
        return ours not in dated
    years = ours - theirs
    return (
        theirs == _without_years(ours)
        # The leftovers are of all years, so there is nothing to compare with.
        and (not occasion_of(pack.name) or years <= {str(year) for year in _years(pack)})
    )


def _years(pack: KnownSet) -> tuple[int, ...]:
    """What was given out at the end of a year is often filed under the next one."""
    return (pack.year, pack.year - 1) if occasion_of(pack.name) and pack.year else ()


def _without_years(words: Occasion) -> Occasion:
    return frozenset(word for word in words if not _YEAR.fullmatch(word))
