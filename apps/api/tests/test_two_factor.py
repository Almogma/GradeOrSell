"""Two-step sign-in."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, text

from conftest import PASSWORD, Register
from gradeorsell import cli
from gradeorsell.core import totp
from gradeorsell.core.config import Settings
from gradeorsell.core.queue import get_queue
from gradeorsell.modules.identity import notices, two_factor

LOGIN = "/api/v1/auth/login"
BASE = "/api/v1/me/two-factor"
EMAIL = "ada@example.com"


class Phone:
    """An authenticator app whose clock, and the server's, a test can move."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = datetime(2026, 12, 25, 12, tzinfo=UTC)
        self.secret = ""
        monkeypatch.setattr(two_factor, "utcnow", lambda: self.now)

    def next_code(self) -> str:
        self.now += timedelta(seconds=totp.STEP_SECONDS)
        return totp.code_for(self.secret, totp.step_at(self.now))


@pytest.fixture
def phone(monkeypatch: pytest.MonkeyPatch) -> Phone:
    return Phone(monkeypatch)


@pytest.fixture
def turn_on(register: Register, phone: Phone) -> Callable[[], tuple[TestClient, list[str]]]:
    def run() -> tuple[TestClient, list[str]]:
        browser = register(EMAIL)
        phone.secret = browser.post(f"{BASE}/setup", json={"password": PASSWORD}).json()["secret"]
        confirmed = browser.post(f"{BASE}/confirm", json={"code": phone.next_code()})
        assert confirmed.status_code == 200, confirmed.text
        return browser, confirmed.json()["recovery_codes"]

    return run


TurnOn = Callable[[], tuple[TestClient, list[str]]]


def _sign_in(client: TestClient, code: str | None = None) -> str:
    """The error code, or an empty text when it worked."""
    response = client.post(LOGIN, json={"email": EMAIL, "password": PASSWORD, "code": code})
    return "" if response.is_success else str(response.json()["error"]["code"])


@pytest.mark.parametrize(
    ("moment", "code"),
    [(59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (20000000000, "353130")],
)
def test_codes_match_the_published_examples(moment: int, code: str) -> None:
    """From appendix B of RFC 6238, the last six digits."""
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert totp.code_for(secret, moment // 30) == code


def test_a_code_is_needed_only_after_setup_is_confirmed(
    register: Register, client: TestClient, phone: Phone
) -> None:
    browser = register(EMAIL)
    setup = browser.post(f"{BASE}/setup", json={"password": PASSWORD}).json()
    assert f"secret={setup['secret']}" in setup["uri"]
    assert browser.get(BASE).json() == {"is_on": False, "recovery_codes_left": 0}
    assert _sign_in(client) == ""

    phone.secret = setup["secret"]
    assert browser.post(f"{BASE}/confirm", json={"code": phone.next_code()}).is_success
    assert browser.get(BASE).json() == {"is_on": True, "recovery_codes_left": 10}
    assert _sign_in(client) == "second_factor_required"
    assert _sign_in(client, phone.next_code()) == ""


def test_turning_it_on_ends_other_sessions(
    register: Register, client: TestClient, phone: Phone
) -> None:
    browser = register(EMAIL)
    assert _sign_in(client) == ""
    phone.secret = browser.post(f"{BASE}/setup", json={"password": PASSWORD}).json()["secret"]
    browser.post(f"{BASE}/confirm", json={"code": phone.next_code()})
    assert client.get("/api/v1/me").status_code == 401
    assert browser.get("/api/v1/me").status_code == 200


def test_each_code_works_once_and_not_for_long(
    turn_on: TurnOn, client: TestClient, phone: Phone
) -> None:
    turn_on()
    code = phone.next_code()
    assert _sign_in(client, code) == ""
    assert _sign_in(client, code) == "second_factor_rejected"

    late = phone.next_code()
    phone.now += timedelta(seconds=30)
    assert _sign_in(client, f"{late[:3]} {late[3:]}") == ""
    old = phone.next_code()
    phone.now += timedelta(seconds=90)
    assert _sign_in(client, old) == "second_factor_rejected"


def test_a_right_code_does_not_help_without_the_password(
    turn_on: TurnOn, client: TestClient, phone: Phone
) -> None:
    turn_on()
    body = {"email": EMAIL, "password": "not the password", "code": phone.next_code()}
    assert client.post(LOGIN, json=body).json()["error"]["code"] == "invalid_credentials"


def test_each_recovery_code_works_once(turn_on: TurnOn, client: TestClient) -> None:
    browser, codes = turn_on()
    assert len(set(codes)) == 10
    typed = codes[0].lower().replace("-", " ")
    assert _sign_in(client, typed) == ""
    assert _sign_in(client, codes[0]) == "second_factor_rejected"
    assert browser.get(BASE).json()["recovery_codes_left"] == 9


def test_new_recovery_codes_replace_the_old_ones(
    turn_on: TurnOn, client: TestClient, phone: Phone
) -> None:
    browser, old = turn_on()
    body = {"password": PASSWORD, "code": phone.next_code()}
    new = browser.post(f"{BASE}/recovery-codes", json=body).json()["recovery_codes"]
    assert _sign_in(client, old[0]) == "second_factor_rejected"
    assert _sign_in(client, new[0]) == ""


def test_turning_it_off_needs_the_password_and_a_code(
    turn_on: TurnOn, client: TestClient, phone: Phone
) -> None:
    browser, codes = turn_on()

    def turn_off(password: str, code: str) -> str:
        response = browser.post(f"{BASE}/turn-off", json={"password": password, "code": code})
        return "" if response.is_success else str(response.json()["error"]["code"])

    assert turn_off("not the password", codes[0]) == "wrong_password"
    assert turn_off(PASSWORD, "000000") == "wrong_code"
    assert _sign_in(client) == "second_factor_required"
    assert turn_off(PASSWORD, codes[0]) == ""
    assert turn_off(PASSWORD, phone.next_code()) == "two_factor_off"
    assert _sign_in(client) == ""


def test_an_open_session_cannot_replace_the_secret(turn_on: TurnOn, register: Register) -> None:
    browser, _ = turn_on()
    again = browser.post(f"{BASE}/setup", json={"password": PASSWORD})
    assert again.json()["error"]["code"] == "two_factor_on"
    other = register("bob@example.com")
    assert other.post(f"{BASE}/setup", json={"password": "wrong"}).status_code == 400


def test_guessing_codes_is_limited(turn_on: TurnOn, client: TestClient) -> None:
    turn_on()
    answers = [_sign_in(client, "000000") for _ in range(9)]
    assert answers[0] == "second_factor_rejected"
    assert answers[-1] == "rate_limited"


def test_secrets_and_codes_are_not_readable_in_the_database(
    turn_on: TurnOn, phone: Phone, owner_engine: Engine
) -> None:
    _, codes = turn_on()
    with owner_engine.connect() as connection:
        stored = str(connection.execute(text("SELECT * FROM two_factor")).one())
        actions = connection.execute(text("SELECT action FROM audit_logs")).scalars().all()
    assert phone.secret not in stored
    assert not any(code in stored for code in codes)
    assert "user.two_factor_on" in actions


def test_an_administrator_can_turn_it_off(
    turn_on: TurnOn, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    turn_on()
    monkeypatch.setattr("sys.argv", ["gradeorsell", "turn-off-two-factor", EMAIL])
    cli.main()
    assert _sign_in(client) == ""
    with pytest.raises(SystemExit, match="not on"):
        cli.main()


def test_deleting_the_account_needs_a_code_too(turn_on: TurnOn, phone: Phone) -> None:
    browser, _ = turn_on()
    without = browser.post("/api/v1/me/delete", json={"password": PASSWORD})
    assert without.json()["error"]["code"] == "wrong_code"
    body = {"password": PASSWORD, "code": phone.next_code()}
    assert browser.post("/api/v1/me/delete", json=body).status_code == 204


def test_turning_it_off_is_told_by_email(turn_on: TurnOn, phone: Phone, settings: Settings) -> None:
    settings.smtp_host, settings.email_from = "mail.example.com", "cards@example.com"
    browser, codes = turn_on()
    sent: list[tuple[str, ...]] = []
    app: Any = browser.app
    app.dependency_overrides[get_queue] = lambda: lambda *task: sent.append(task)
    body = {"password": PASSWORD, "code": codes[0]}
    assert browser.post(f"{BASE}/turn-off", json=body).is_success
    [(task, _, change)] = sent
    assert (task, change) == (notices.SEND_TASK, "two_factor_off")


def test_the_app_still_works_after_moving_to_a_server_with_its_own_key(
    turn_on: Callable[[], tuple[TestClient, list[str]]],
    phone: Phone,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    browser, _ = turn_on()
    settings.secrets_key = SecretStr("the key of the server, which is long")
    monkeypatch.setattr("sys.argv", ["gradeorsell", "settle-in"])
    cli.main()
    assert browser.get("/api/v1/me").status_code == 401
    login = {"email": EMAIL, "password": PASSWORD, "code": phone.next_code()}
    assert browser.post(LOGIN, json=login).status_code == 200
    # It is for once. A second time changes nothing.
    with pytest.raises(SystemExit, match="another key"):
        cli.main()
    assert browser.get("/api/v1/me").status_code == 200
