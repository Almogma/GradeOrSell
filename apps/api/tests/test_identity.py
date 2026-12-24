from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import PASSWORD, Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import RegistrationMode, Settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.identity import service

LOGIN = "/api/v1/auth/login"
REGISTER = "/api/v1/auth/register"
ME = "/api/v1/me"


def _account(email: str) -> dict[str, str]:
    return {"email": email, "password": PASSWORD, "display_name": "Collector"}


def test_register_sign_out_and_sign_in(register: Register) -> None:
    browser = register("Ada@example.com")
    assert browser.get(ME).json()["email"] == "Ada@example.com"

    assert browser.post("/api/v1/auth/logout").status_code == 204
    assert browser.get(ME).json()["error"]["code"] == "not_authenticated"

    signed_in = browser.post(LOGIN, json={"email": "ada@EXAMPLE.com", "password": PASSWORD})
    assert signed_in.status_code == 200
    assert browser.get(ME).status_code == 200


def test_signing_out_ends_the_session_on_the_server(register: Register) -> None:
    browser = register("ada@example.com")
    stolen = browser.cookies["gos_session"]
    browser.post("/api/v1/auth/logout")
    browser.cookies.set("gos_session", stolen)
    assert browser.get(ME).status_code == 401


def test_session_cookie_is_protected(client: TestClient) -> None:
    cookie = client.post(REGISTER, json=_account("ada@example.com")).headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_tokens_and_passwords_are_not_stored(register: Register, owner_engine: Engine) -> None:
    token = register("ada@example.com").cookies["gos_session"]
    with owner_engine.connect() as connection:
        stored = connection.execute(text("SELECT token_hash FROM user_sessions")).scalar_one()
        password = connection.execute(text("SELECT password_hash FROM users")).scalar_one()
    assert token not in stored
    assert password.startswith("$argon2id$")


def test_email_is_unique_whatever_its_case(client: TestClient) -> None:
    client.post(REGISTER, json=_account("ada@example.com"))
    again = client.post(REGISTER, json=_account("ADA@example.com"))
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "email_taken"


def test_unknown_email_and_wrong_password_look_the_same(
    register: Register, client: TestClient
) -> None:
    register("ada@example.com")
    wrong = client.post(LOGIN, json={"email": "ada@example.com", "password": "not the password"})
    unknown = client.post(LOGIN, json={"email": "bob@example.com", "password": "not the password"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_a_rejected_sign_in_is_audited(
    register: Register, client: TestClient, owner_engine: Engine
) -> None:
    register("ada@example.com")
    client.post(LOGIN, json={"email": "ada@example.com", "password": "not the password"})
    with owner_engine.connect() as connection:
        actions = connection.execute(text("SELECT action FROM audit_logs")).scalars().all()
    assert "session.rejected" in actions


def test_validation_errors_do_not_repeat_the_password(client: TestClient) -> None:
    response = client.post(REGISTER, json=_account("ada@example.com") | {"password": "hunter2"})
    assert response.status_code == 422
    assert "hunter2" not in response.text
    assert response.json()["error"]["fields"][0]["field"] == "password"


def test_repeated_guesses_are_limited(register: Register, client: TestClient) -> None:
    register("ada@example.com")
    guess = {"email": "ada@example.com", "password": "not the password"}
    codes = [client.post(LOGIN, json=guess).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    blocked = client.post(LOGIN, json=guess)
    assert int(blocked.headers["retry-after"]) > 0


def test_sign_in_is_refused_when_limits_cannot_be_checked(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from redis.exceptions import ConnectionError as RedisConnectionError

    def broken(*_: object) -> None:
        raise RedisConnectionError

    monkeypatch.setattr(get_redis(), "eval", broken)
    response = client.post(LOGIN, json={"email": "ada@example.com", "password": PASSWORD})
    assert response.status_code == 503


def test_only_the_first_user_can_register_and_becomes_admin(
    settings: Settings, client: TestClient
) -> None:
    settings.registration_mode = RegistrationMode.first_user
    assert client.get("/api/v1/auth/options").json() == {"registration_open": True}
    assert client.post(REGISTER, json=_account("ada@example.com")).json()["role"] == "admin"
    assert client.get("/api/v1/auth/options").json() == {"registration_open": False}
    second = client.post(REGISTER, json=_account("bob@example.com"))
    assert second.json()["error"]["code"] == "registration_closed"


def test_two_people_cannot_both_be_the_first_user(settings: Settings, client: TestClient) -> None:
    settings.registration_mode = RegistrationMode.first_user

    def attempt(number: int) -> int:
        status: int = client.post(REGISTER, json=_account(f"user{number}@example.com")).status_code
        return status

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(attempt, range(4))) == [201, 403, 403, 403]


def test_open_registration_does_not_grant_admin(client: TestClient) -> None:
    assert client.post(REGISTER, json=_account("ada@example.com")).json()["role"] == "user"


@pytest.mark.parametrize(("column", "days"), [("expires_at", 31), ("last_seen_at", 8)])
def test_old_sessions_stop_working_and_are_purged(
    register: Register, owner_engine: Engine, settings: Settings, column: str, days: int
) -> None:
    browser = register("ada@example.com")
    with owner_engine.begin() as connection:
        connection.execute(
            text(f"UPDATE user_sessions SET {column} = :then"),  # noqa: S608
            {"then": utcnow() - timedelta(days=days)},
        )
    assert browser.get(ME).status_code == 401
    with session_scope() as session:
        assert service.purge_expired_sessions(session, settings) == 1


def test_disabled_accounts_lose_access_at_once(register: Register, owner_engine: Engine) -> None:
    browser = register("ada@example.com")
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET is_active = false"))
    assert browser.get(ME).status_code == 401
    login = browser.post(LOGIN, json={"email": "ada@example.com", "password": PASSWORD})
    assert login.status_code == 401


def test_changing_the_password_ends_other_sessions(
    register: Register, new_client: Callable[[], TestClient]
) -> None:
    here, elsewhere = register("ada@example.com"), new_client()
    elsewhere.post(LOGIN, json={"email": "ada@example.com", "password": PASSWORD})

    body = {"current_password": "wrong", "new_password": "another long password"}
    assert here.post("/api/v1/me/password", json=body).json()["error"]["code"] == "wrong_password"

    assert here.post("/api/v1/me/password", json=body | {"current_password": PASSWORD}).is_success
    assert here.get(ME).status_code == 200
    assert elsewhere.get(ME).status_code == 401


def test_preferences_change_one_at_a_time(register: Register) -> None:
    browser = register("ada@example.com")
    browser.patch("/api/v1/me/preferences", json={"currency": "ILS"})
    changed = browser.patch("/api/v1/me/preferences", json={"time_zone": "Asia/Jerusalem"}).json()
    assert changed == {
        "currency": "ILS",
        "locale": "en",
        "time_zone": "Asia/Jerusalem",
        "theme": "system",
    }


@pytest.mark.parametrize("change", [{"currency": "XXX"}, {"time_zone": "../x"}, {"theme": None}])
def test_invalid_preferences_are_rejected(register: Register, change: dict[str, object]) -> None:
    response = register("ada@example.com").patch("/api/v1/me/preferences", json=change)
    assert response.status_code == 422
