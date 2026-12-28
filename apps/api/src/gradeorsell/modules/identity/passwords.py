"""Refuses passwords that are long enough but would be among the first to be guessed."""

import re

from gradeorsell.core.errors import AppError

_FEWEST_CHARACTERS = 5
"""Different ones. "aaaaaaaaaaaa" and "121212121212" have fewer."""
_COMMON = frozenset(
    {
        "abc",
        "abcd",
        "abcdef",
        "admin",
        "administrator",
        "azerty",
        "changeme",
        "charizard",
        "dragon",
        "football",
        "gradeorsell",
        "iloveyou",
        "letmein",
        "login",
        "luffy",
        "master",
        "monkey",
        "naruto",
        "onepiece",
        "pass",
        "passw",
        "password",
        "pikachu",
        "pokemon",
        "princess",
        "qazwsx",
        "qazwsxedc",
        "qwe",
        "qwer",
        "qwert",
        "qwerty",
        "qwertyuiop",
        "qwertyuiopasdfghjkl",
        "secret",
        "sunshine",
        "superman",
        "test",
        "welcome",
    }
)
"""What is left of the usual passwords without their digits and signs."""


class WeakPasswordError(AppError):
    status = 422
    code = "weak_password"
    message = "This password is too easy to guess."


def require_strong(password: str, *personal: str) -> None:
    """`personal`: what a stranger knows or guesses first, such as the email address."""
    lowered = password.lower()
    letters = "".join(filter(str.isalpha, lowered))
    is_weak = (
        len(set(lowered)) < _FEWEST_CHARACTERS
        # Digits alone: a phone number, an identity number or a date.
        or not letters
        or _once(letters) in _COMMON
        or any(_is_only(lowered, part) for text in personal for part in (text, _name_in(text)))
    )
    if is_weak:
        raise WeakPasswordError


def _once(letters: str) -> str:
    """ "passwordpassword" is "password" again."""
    repeated = re.fullmatch(r"(.+?)\1+", letters)
    return repeated[1] if repeated else letters


def _name_in(email: str) -> str:
    return email.partition("@")[0]


def _is_only(password: str, known: str) -> bool:
    """Whether nothing but digits and signs was added to what is known."""
    known = known.strip().lower()
    if len(known) < 3 or known not in password:
        return False
    return not any(map(str.isalpha, password.replace(known, "")))
