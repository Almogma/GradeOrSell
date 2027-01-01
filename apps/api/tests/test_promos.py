"""Which promotional card is which. Every price and card is invented, the wording is real."""

import pytest

from gradeorsell.modules.graded_sales.promos import (
    Promo,
    is_contradicted,
    match,
    occasion_of,
    packs_for,
)
from gradeorsell.modules.graded_sales.source import KnownSet, Listed

LEFTOVERS = KnownSet("one-piece-promos", "One Piece Promos", 2022)


def pack(name: str, year: int = 2024) -> KnownSet:
    return KnownSet(name.casefold().replace(" ", "-"), f"One Piece {name}", year)


def entry(number: str, title: str, variety: str = "", url: str = "https://a.example/1") -> Listed:
    return Listed("1", title, "", number, variety, "en", 0, url)


def law(details: str, number: str = "P-009") -> Promo[str]:
    return Promo(details, "Trafalgar Law", number, occasion_of(details))


@pytest.mark.parametrize(
    ("ours", "theirs"),
    [
        ("CS 2023 Event Pack", "One Piece Championship 2023 Event Pack"),
        ("CS 25-26 Celebration Pack", "One Piece Championship 2025-26 Celebration Pack"),
        ("Judge Pack Vol. 2", "One Piece Judge Pack Volume 2"),
        ("Tournament Pack Vol. 3, Winner", "Tournament Pack Vol.3-Winner"),
        ("Winner Pack Vol. 4", "Winner Pack Vol.4"),
        ("Offline Regional 2024 Vol. 2, Participant", "Offline Regionals Pack 2024 Vol.2"),
        ("Regional Participation Pack 2026 Vol.1", "Regionals Pack 2026 Season 1"),
        ("Round 1 Promo", "One Piece Round1 Promotion Pack"),
    ],
)
def test_the_same_occasion_in_other_words(ours: str, theirs: str) -> None:
    assert occasion_of(ours) == occasion_of(theirs)


@pytest.mark.parametrize(
    ("ours", "theirs"),
    [
        ("Event Pack Vol. 2", "Event Pack Vol.3"),
        ("CS 2023 Event Pack", "Championship 2023 Celebration Pack"),
        ("CS 2024 Event Pack Finalist", "Championship 2024 Event Pack"),
        ("Offline Regional 2024 Vol. 2", "Online Regionals Pack 2024 Vol.2"),
        ("Offline Regional 2024 Vol. 2, Finalist", "Offline Regionals Pack 2024 Vol.2"),
        ("Tournament Pack Vol. 3, Participant", "Tournament Pack Vol.3-Winner"),
        ("Winner Pack Vol. 1", "Tournament Pack Vol.1"),
        ("1st Anniversary Tournament", "1st Anniversary Tournament-Winner"),
        ("Treasure Cup", "Treasure Cup-Top 64"),
        ("Japanese 1st Anniversary Set", "English Version 1st Anniversary Set"),
    ],
)
def test_another_occasion_or_rank(ours: str, theirs: str) -> None:
    printing = law(ours)
    assert match([printing], LEFTOVERS, [entry("009", "Trafalgar Law", theirs)]) == {}


def test_number_and_name_have_to_agree_too() -> None:
    printing, winner = law("Winner Pack Vol. 1"), "Winner Pack Vol.1"
    right = entry("009", "Trafalgar Law", winner)
    assert match([printing], LEFTOVERS, [right]) == {printing.key: right}
    assert match([printing], LEFTOVERS, [entry("010", "Trafalgar Law", winner)]) == {}
    assert match([printing], LEFTOVERS, [entry("009", "Monkey D. Luffy", winner)]) == {}
    # Nobody has sold it.
    assert match([printing], LEFTOVERS, [entry("009", "Trafalgar Law", winner, url="")]) == {}


@pytest.mark.parametrize(
    ("ours", "address", "is_another"),
    [
        ("Winner Pack Vol. 1", "2022-trafalgar-law-one-piece-promos-no-009-12345", False),
        ("Winner Pack Vol. 1", "2022-trafalgar-law-promos-no-p-009-pack-vol-winner-1-12345", False),
        ("CS 25-26 Event Pack", "2025-trafalgar-law-championship-26-event-pack-no-009-123", False),
        ("Promotion Pack 2022", "2024-trafalgar-law-no-p-009-card-games-fest-23-24-12345", True),
        ("Event Pack Vol. 2", "2023-trafalgar-law-japanese-promos-no-009-123", True),
        ("Event Pack Vol. 2", "2023-trafalgar-law-one-piece-event-pack-vol3-no-009-123", True),
        ("Event Pack Vol. 2", "2023-trafalgar-law-event-pack-vol2-no-009-finalist-123", True),
        ("Event Pack Vol. 2", "another-form", False),
    ],
)
def test_the_address_names_another_card(ours: str, address: str, is_another: bool) -> None:
    printing = law(ours)
    listed = entry("009", "Trafalgar Law", ours, url=f"https://a.example/comps/{address}")
    assert is_contradicted(printing.occasion, listed) is is_another
    assert (match([printing], LEFTOVERS, [listed]) == {}) is is_another


def test_what_fits_twice_is_left_out() -> None:
    words = "Winner Pack Vol. 1"
    listed = [entry("009", "Trafalgar Law", words)]
    twins = [law(words), Promo("twin", "Trafalgar Law", "OP05-009", occasion_of(words))]
    # Only the last digits are on the label, and both cards have them.
    assert match(twins, LEFTOVERS, listed) == {}
    both = [*listed, entry("009", "Trafalgar Law", words, url="https://a.example/2")]
    assert match(twins[:1], LEFTOVERS, both) == {}


def test_a_card_or_label_without_an_occasion_is_never_guessed() -> None:
    assert match([law("")], LEFTOVERS, [entry("009", "Trafalgar Law")]) == {}
    assert match([law("Judge")], LEFTOVERS, [entry("009", "Trafalgar Law")]) == {}


def test_the_first_pack_of_another_year() -> None:
    """The volumes start again, and the name of the set does not say so."""
    listed = [entry("009", "Trafalgar Law")]
    this_year = law("Tournament Pack 2025 Vol. 1")
    assert match([this_year], pack("Tournament Pack Vol.1", 2025), listed)
    assert match([this_year], pack("Tournament Pack Vol.1", 2022), listed) == {}
    old = law("Tournament Pack Vol. 1")
    # It is enough that we know any card of the later one.
    other = Promo("other", "Nami", "OP01-016", this_year.occasion)
    assert match([old, other], pack("Tournament Pack Vol.1", 2025), listed) == {}
    assert match([old, other], pack("Tournament Pack Vol.1", 2022), listed)


def test_only_packs_that_can_have_a_wanted_card_are_read() -> None:
    known = [
        LEFTOVERS,
        pack("Event Pack Vol.4"),
        pack("Event Pack Vol.5"),
        pack("Championship 2024 Event Pack"),
        pack("Paramount War"),
        pack("Championship"),
    ]
    wanted = [law("Event Pack Vol. 4"), law("CS 2024 Event Pack Finalist")]
    assert packs_for(wanted, known) == [known[0], known[1], known[3]]
