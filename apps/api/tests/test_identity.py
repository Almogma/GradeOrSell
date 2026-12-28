from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import PASSWORD, Register
from gradeorsell.api_deps import client_network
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
    assert client.get("/api/v1/auth/options").json()["registration_open"] is True
    assert client.post(REGISTER, json=_account("ada@example.com")).json()["role"] == "admin"
    assert client.get("/api/v1/auth/options").json()["registration_open"] is False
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


SESSIONS = "/api/v1/me/sessions"


def test_open_sessions_are_listed_and_can_be_ended(
    register: Register, new_client: Callable[[], TestClient]
) -> None:
    here, phone, tablet = register("ada@example.com"), new_client(), new_client()
    phone.headers["user-agent"] = "Phone " + "x" * 400
    for browser in (phone, tablet):
        browser.post(LOGIN, json={"email": "ada@example.com", "password": PASSWORD})

    found = here.get(SESSIONS).json()
    assert [entry["is_current"] for entry in found].count(True) == 1
    assert all("token" not in key for entry in found for key in entry)
    [other] = [entry for entry in found if entry["user_agent"].startswith("Phone")]
    assert len(other["user_agent"]) == 300

    assert here.delete(f"{SESSIONS}/{other['id']}").status_code == 204
    assert phone.get(ME).status_code == 401
    assert tablet.get(ME).status_code == here.get(ME).status_code == 200
    assert here.delete(f"{SESSIONS}/{other['id']}").status_code == 404

    assert here.post(f"{SESSIONS}/end-others").status_code == 204
    assert tablet.get(ME).status_code == 401
    assert [entry["is_current"] for entry in here.get(SESSIONS).json()] == [True]


def test_sessions_of_others_are_out_of_reach(register: Register) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    [session] = ada.get(SESSIONS).json()
    assert bob.delete(f"{SESSIONS}/{session['id']}").status_code == 404
    assert bob.post(f"{SESSIONS}/end-others").status_code == 204
    assert ada.get(ME).status_code == 200


def test_signing_in_ends_the_earlier_session_of_the_browser(
    register: Register, new_client: Callable[[], TestClient]
) -> None:
    browser, copy = register("ada@example.com"), new_client()
    copy.cookies.set("gos_session", browser.cookies["gos_session"])
    assert copy.get(ME).status_code == 200
    browser.post(LOGIN, json={"email": "ada@example.com", "password": PASSWORD})
    assert browser.get(ME).status_code == 200
    assert copy.get(ME).status_code == 401


def test_signing_out_clears_the_browser_cache(register: Register) -> None:
    left = register("ada@example.com").post("/api/v1/auth/logout")
    assert left.headers["clear-site-data"] == '"cache"'


@pytest.mark.parametrize(
    "password",
    [
        "password1234",
        "Password!2026",
        "passwordpassword",
        "qwertyuiop12",
        "aaaaaaaaaaaaaa",
        "121212121212",
        "0541234567890",
        "ada.collector1",
        "ada.collector@example.com",
    ],
)
def test_passwords_that_are_easy_to_guess_are_refused(client: TestClient, password: str) -> None:
    body = _account("ada.collector@example.com") | {"password": password}
    refused = client.post(REGISTER, json=body)
    assert (refused.status_code, refused.json()["error"]["code"]) == (422, "weak_password")
    assert password not in refused.text


@pytest.mark.parametrize(
    "password",
    ["correct horse battery", "my password is a long one", "סיסמה ארוכה מאוד", "xk29-vq81-mm30"],
)
def test_other_passwords_are_accepted(client: TestClient, password: str) -> None:
    body = _account("ada@example.com") | {"password": password}
    assert client.post(REGISTER, json=body).status_code == 201


def test_a_weak_password_cannot_be_chosen_later(register: Register) -> None:
    ada = register("ada@example.com")
    body = {"current_password": PASSWORD, "new_password": "password1234"}
    refused = ada.post("/api/v1/me/password", json=body)
    assert refused.json()["error"]["code"] == "weak_password"


@pytest.mark.parametrize(
    ("host", "network"),
    [
        ("203.0.113.7", "203.0.113.7"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:3:4:5:6", "2001:db8:1:2::/64"),
        ("2001:db8:1:2:ffff::1", "2001:db8:1:2::/64"),
        ("2001:db8:1:3::1", "2001:db8:1:3::/64"),
        ("testclient", "unknown"),
    ],
)
def test_attempts_are_counted_by_network(host: str, network: str) -> None:
    assert client_network(Request({"type": "http", "client": (host, 1)})) == network
