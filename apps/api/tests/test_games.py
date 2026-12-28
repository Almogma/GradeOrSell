"""Each game is described in one place, and everything else follows from it."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.modules.catalog.games import BY_SLUG, GAMES, GameProfile
from gradeorsell.modules.importing.interpreting import LANGUAGES
from gradeorsell.modules.marketplaces.tcgcsv import CATEGORIES


def test_the_database_knows_exactly_these_games(owner_engine: Engine) -> None:
    """A game needs a row, which a migration adds, because the cards refer to it."""
    with owner_engine.connect() as connection:
        rows = connection.execute(text("SELECT slug, name FROM games ORDER BY position")).all()
    assert [tuple(row) for row in rows] == [(game.slug, game.name) for game in GAMES]
    assert {category.game for category in CATEGORIES} <= set(BY_SLUG)


@pytest.mark.parametrize("game", GAMES, ids=lambda game: game.slug)
def test_a_profile_makes_sense(game: GameProfile) -> None:
    for values in (game.rarities, game.editions, game.finishes, game.artworks, game.languages):
        assert len(set(values)) == len(values)
    assert len({rarity.code for rarity in game.rarities}) == len(game.rarities)
    assert set(game.languages) <= set(LANGUAGES.values())
    assert (len(game.mark), 0 <= game.hue < 360) == (2, True)
    if game.set_in_number:
        assert game.set_code_of(game.number_example)


def test_games_can_be_told_apart() -> None:
    assert len({game.mark for game in GAMES}) == len({game.hue for game in GAMES}) == len(GAMES)


def test_a_set_is_read_from_a_number() -> None:
    one_piece = BY_SLUG["one-piece"]
    assert one_piece.set_code_of("op05-119") == "OP05"
    assert one_piece.set_code_of("P-001") == ""
    assert BY_SLUG["pokemon"].set_code_of("199/165") == ""


def test_the_page_gets_the_whole_profile(register: Register) -> None:
    browser: TestClient = register("ada@example.com")
    first, *_ = browser.get("/api/v1/catalog/games").json()
    assert (first["slug"], first["number_example"]) == ("one-piece", "OP05-119")
    assert {"code": "SEC", "name": "Secret Rare"} in first["rarities"]
    assert first["set_in_number"].startswith("(")
