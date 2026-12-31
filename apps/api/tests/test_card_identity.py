"""Whom a card shows, what kind of product it is, and since when it is out."""

import json
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from gradeorsell.modules.intelligence.identity import (
    characters_of,
    oddity_of,
    out_since,
    shown_on,
    version_of,
)
from gradeorsell.modules.intelligence.signals import Listing, rank
from gradeorsell.modules.intelligence.species import SPECIES

IDENTITIES = Path(__file__).parents[3] / "docs/research/v2/evidence/identities.json"
JUDGED = json.loads(IDENTITIES.read_text(encoding="utf-8"))["cards"]
NOT_TOLD = {"Pokemon Enterprise - 097/093"}
"""The source gives this one no type, so nobody can tell that it is a thing."""
TODAY = date(2026, 12, 29)


@pytest.mark.parametrize(
    "card", [pytest.param(card, id=f"{card['set']}: {card['name']}") for card in JUDGED]
)
def test_a_card_is_what_a_person_says_it_is(card: dict[str, Any]) -> None:
    assert oddity_of(card["name"], card["set"], card["rarity"]) == card["oddity"]
    if card["name"] not in NOT_TOLD:
        assert set(characters_of(card["name"], card["type"])) == set(card["shows"])


@pytest.mark.parametrize(
    ("name", "shown", "version"),
    [
        ("Charizard ex - 203/193", ("Charizard",), ""),
        ("Mewtwo VMAX (Alternate Art Secret)", ("Mewtwo",), "alternate art secret"),
        ("Blaine's Charizard", ("Charizard",), ""),
        ("Dark Golbat", ("Golbat",), ""),
        ("Farfetch\u2019d", ("Farfetch'd",), ""),
        ("Flabebe", ("Flabébé",), ""),
        ("NidoranF", ("Nidoran",), ""),
        ("Mr. Mime", ("Mr. Mime",), ""),
        ("Porygon-Z LV.X", ("Porygon-Z",), ""),
        ("Garchomp C Lv.X", ("Garchomp",), ""),
        ("Primal Groudon EX", ("Groudon",), ""),
        ("Mewtwo & Mew GX (Secret)", ("Mewtwo", "Mew"), "secret"),
        ("Captain.D.Test (016) (Parallel)", ("Captain.D.Test",), "parallel"),
        ("Captain.D.Test (016)", ("Captain.D.Test",), ""),
        ("Test-Oh", ("Test-Oh",), ""),
        ("DON!! Card (Magellan)", ("Magellan",), ""),
        (
            "DON!! Card (Ace) (Special DON!! Set Vol. 2)",
            ("Portgas.D.Ace",),
            "special don!! set vol. 2",
        ),
        ("DON!! Card (Luffy vs. Crocodile) (Gold)", ("Monkey.D.Luffy", "Crocodile"), "gold"),
        ("DON!! Card (Egghead) (Gold)", (), "gold"),
        ("Basic Fire Energy (Full Art)", (), "full art"),
        ("Bold, Brave and Test!!", ("Bold, Brave and Test!!",), ""),
    ],
)
def test_names_are_read(name: str, shown: tuple[str, ...], version: str) -> None:
    assert (shown_on(name), version_of(name)) == (shown, version)


def test_a_thing_is_no_character() -> None:
    assert characters_of("Dive Ball", "Item") == characters_of("Gum-Gum Test", "Event") == ()
    assert characters_of("Serena", "Trainer - Supporter") == ("serena",)


@pytest.mark.parametrize(
    ("name", "card_type", "shown"),
    [
        ("Misty", "Trainer - Supporter", ("Misty",)),
        ("Misty's Determination - 104/108", "Supporter", ("Misty",)),
        ("Misty's Tears", "Trainer", ("Misty",)),
        ("Misty & Lorelei (Full Art)", "Supporter", ("Misty", "Lorelei")),
        ("Tate & Liza's Training - 070/076", "Trainer - Supporter", ("Tate", "Liza")),
        ("Boss's Orders [Giovanni]", "Supporter", ("Giovanni",)),
        ("Professor's Research [Professor Oak]", "Supporter", ("Professor Oak",)),
        ("Impostor Professor Oak", "Trainer", ("Professor Oak",)),
        ("Crasher Wake\u2019s Fervor", "Trainer - Supporter", ("Crasher Wake",)),
        ("N (Full Art)", "Supporter", ("N",)),
        ("Computer Search", "Trainer", ()),
        ("Switch", "Trainer", ()),
        ("Judge", "Supporter", ()),
        ("Fossil Excavation", "Trainer - Supporter", ()),
        ("Clefairy Doll", "Trainer", ("Clefairy",)),
        ("Exeggcutor", "Grass", ("Exeggutor",)),
        ("Drowsee", "Psychic", ("Drowzee",)),
        ("Mr.1", "Character", ("Mr. 1",)),
        ("Mr. 1 (Daz.Bonez) (Alternate Art)", "Character", ("Mr. 1",)),
        ("Buckin", "Character", ("Miss Buckingham Stussy",)),
    ],
)
def test_a_person_has_one_name_on_all_cards(
    name: str, card_type: str, shown: tuple[str, ...]
) -> None:
    """Asked for by the retest: "Misty's Favor" was a character of its own, and so was "Potion"."""
    assert shown_on(name, card_type) == shown


def test_four_cards_sold_as_one_are_no_card() -> None:
    assert oddity_of("Mewtwo V-UNION [Set of 4]", "SWSH Promos", "Promo") == "bundle"


def test_no_species_is_hidden_by_another() -> None:
    assert len(SPECIES) == len(set(SPECIES)) == 1024
    assert [name for name in SPECIES if shown_on(name) != (name,)] == []


def test_a_card_is_as_old_as_its_first_price() -> None:
    listed, first = date(2022, 9, 30), date(2026, 3, 3)
    assert out_since(listed, first) == first
    assert out_since(listed, None) == out_since(listed, date(2020, 1, 1)) == listed
    assert out_since(None, first) is None


def listing(name: str, **changes: Any) -> Listing:
    price = Decimal(40)
    card = Listing(
        key=name,
        name=name,
        set_name="Test Set",
        rarity="Rare",
        finish="Foil",
        price=price,
        low=price,
        released_on=TODAY - timedelta(days=900),
        month_ago=price,
        quarter_ago=price,
        priced_on=TODAY,
        moved_on=TODAY - timedelta(days=5),
        weekly_lows=(price,) * 4,
    )
    return replace(card, **changes)


def test_young_promos_and_odd_products_are_no_cards_to_rank_or_compare_with() -> None:
    old = [listing(f"Eevee ({n})") for n in range(3)]
    alone = {signal.key: signal for signal in rank(old, TODAY)}
    odd = [
        listing("Eevee (3)", first_priced_on=TODAY - timedelta(days=30)),
        listing("Eevee (4)", set_name="World Championship Decks"),
        listing("Eevee (Jumbo)"),
        listing("Eevee (Misprint)"),
        listing("Eevee (5)", rarity="Unconfirmed"),
    ]
    found = {signal.key: signal for signal in rank([*old, *odd], TODAY)}
    assert found == alone
    assert found["Eevee (0)"].others == 2


def test_a_card_out_for_months_compares_but_is_not_ranked() -> None:
    half_a_year = listing("Eevee (1)", first_priced_on=TODAY - timedelta(days=180))
    [found] = rank([listing("Eevee (0)"), half_a_year], TODAY)
    assert (found.key, found.others) == ("Eevee (0)", 1)


def test_a_pair_belongs_to_both() -> None:
    """The one with more cards speaks for it, and it counts among the cards of each."""
    cards = [
        *(listing(f"Eevee ({n})") for n in range(3)),
        listing("Snorlax"),
        listing("Snorlax & Eevee GX"),
    ]
    found = {signal.key: signal for signal in rank(cards, TODAY)}
    assert found["Snorlax & Eevee GX"].characters == ("eevee", "snorlax")
    assert found["Snorlax & Eevee GX"].others == 3
    assert found["Snorlax"].others == 1


def test_a_card_of_nobody_says_that_its_character_is_not_known() -> None:
    cards = [listing(f"DON!! Card ({n}) (Gold)") for n in ("Egghead", "Heroines Special Set")]
    for signal in rank(cards, TODAY):
        assert (signal.characters, signal.others) == ((), 0)
        assert {"breadth", "character"} <= set(signal.unknown)
