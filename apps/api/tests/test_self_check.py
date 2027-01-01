"""What scripts/update.sh asks after each update of a server."""

import sys
from typing import Any

import pytest

from conftest import Register
from gradeorsell import cli
from gradeorsell.modules.identity import service as identity
from gradeorsell.self_check import broken_pages
from test_cards import add, make_collection


def test_every_list_opens_and_the_user_sees_no_new_session(register: Register) -> None:
    ada = register("ada@example.com")
    add(ada, make_collection(ada))
    register("bea@example.com")
    opened, broken = broken_pages()
    assert broken == []
    # The lists of both, and the page of the only card.
    assert opened > 2 * 50
    assert opened % 2 == 0
    assert len(ada.get("/api/v1/me/sessions").json()) == 1


def test_a_page_that_fails_is_named_without_its_data(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fails(*_: Any) -> None:
        raise ArithmeticError("a private value")

    register("ada@example.com")
    monkeypatch.setattr(identity, "sessions", fails)
    monkeypatch.setattr(sys, "argv", ["gradeorsell", "check-pages"])
    with pytest.raises(SystemExit, match=r"do not open:\n/api/v1/me/sessions: 500$"):
        cli.main()
