"""Mistakes here attach the wrong price to a card, so the rules are tested one by one."""

from dataclasses import replace

import pytest

from gradeorsell.modules.catalog.identity import CardIdentity, same_name

LUFFY = CardIdentity(
    game="one-piece",
    kind="card",
    set_code="OP05",
    set_name="Awakening of the New Era",
    number="OP05-119",
    name="Monkey.D.Luffy",
    language="en",
    rarity="SEC",
)


@pytest.mark.parametrize(
    "difference",
    [
        {"language": "ja"},
        {"rarity": "SP"},
        {"edition": "1st Edition"},
        {"finish": "Foil"},
        {"artwork": "Manga"},
        {"detail": "Winner"},
        {"is_promo": True},
        {"is_reprint": True},
    ],
)
def test_every_difference_in_printing_is_another_variant(difference: dict[str, object]) -> None:
    other = replace(LUFFY, **difference)  # type: ignore[arg-type]
    assert other.definition_key == LUFFY.definition_key
    assert other.variant_key != LUFFY.variant_key


def test_writing_style_does_not_make_another_card() -> None:
    other = replace(LUFFY, set_code="op05", number="op05-119 ", rarity="sec", artwork=" STANDARD ")
    assert (other.set_key, other.definition_key, other.variant_key) == (
        LUFFY.set_key,
        LUFFY.definition_key,
        LUFFY.variant_key,
    )


def test_a_sealed_product_never_matches_a_card() -> None:
    card = replace(LUFFY, number="", name="Romance Dawn")
    assert replace(card, kind="sealed").definition_key != card.definition_key


def test_separators_inside_values_do_not_collide() -> None:
    first = replace(LUFFY, artwork="a|b", detail="c")
    second = replace(LUFFY, artwork="a", detail="b|c")
    assert first.variant_key != second.variant_key


def test_names_ignore_punctuation_only() -> None:
    assert same_name("Monkey.D.Luffy", "monkey d. luffy")
    assert not same_name("Nami", "Nami & Zoro")
