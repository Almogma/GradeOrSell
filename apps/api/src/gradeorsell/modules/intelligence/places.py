"""The place of a number among others. A pure function."""

from collections.abc import Sequence


def places_of(values: Sequence[float | None]) -> list[float | None]:
    """The place of each among those that are known, from 0 to 100. Equal ones share a place."""
    # Equal numbers can differ in the last digit, by the order in which they were added.
    values = [None if value is None else round(value, 9) for value in values]
    known = sorted(value for value in values if value is not None)
    places: dict[float, float] = {}
    start = 0
    while start < len(known):
        end = start
        while end < len(known) and known[end] == known[start]:
            end += 1
        places[known[start]] = (start + 1 + end) / 2 / len(known) * 100
        start = end
    return [None if value is None else places[value] for value in values]
