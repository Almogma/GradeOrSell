"""Messages outside the application, against a pretend mail server, Telegram and push service."""

import json
import re
import socketserver
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from email import message_from_bytes, policy
from email.message import EmailMessage
from hashlib import sha256
from typing import Any
from uuid import UUID

import httpx2
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from fastapi.testclient import TestClient
from kombu.exceptions import OperationalError
from pydantic import SecretStr
from sqlalchemy import Engine, text

from conftest import PASSWORD, Register
from gradeorsell.core import web_push
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings, SmtpSecurity, get_settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.ids import uuid7
from gradeorsell.core.queue import get_queue
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.identity import notices, password_links
from gradeorsell.modules.identity.service import workspace_ids
from gradeorsell.modules.messaging import service, texts
from gradeorsell.modules.notifications.models import Alert
from gradeorsell.modules.notifications.values import (
    Details,
    GainMove,
    GradedMove,
    PriceMove,
    WorthThePrice,
)
from gradeorsell.worker.app import app as worker

MESSAGES = "/api/v1/messages"
LOGIN = "/api/v1/auth/login"
BOT_TOKEN = "123:pretend"
ENDPOINT = "https://fcm.googleapis.com/fcm/send/abc"


# --- Pretend services


class _Mailbox(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _MailSession)
        self.mails: list[EmailMessage] = []
        self.refuses = False


class _MailSession(socketserver.StreamRequestHandler):
    server: _Mailbox

    def handle(self) -> None:
        self._say("220 pretend")
        for line in self.rfile:
            command = line.decode().split()[0].upper()
            if command == "MAIL" and self.server.refuses:
                self._say("451 try later")
            elif command == "DATA":
                self._say("354 go on")
                content = b""
                while (part := self.rfile.readline()) != b".\r\n":
                    content += part
                self.server.mails.append(message_from_bytes(content, policy=policy.default))
                self._say("250 ok")
            elif command == "QUIT":
                self._say("221 bye")
                return
            else:
                self._say("250 ok")

    def _say(self, line: str) -> None:
        self.wfile.write(f"{line}\r\n".encode())


@pytest.fixture
def mailbox(settings: Settings) -> Iterator[_Mailbox]:
    with _Mailbox() as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        settings.smtp_host, settings.smtp_port = "127.0.0.1", server.server_address[1]
        settings.smtp_security = SmtpSecurity.none
        settings.email_from = "GradeOrSell <cards@example.com>"
        yield server
        server.shutdown()


@dataclass
class Web:
    """What the outside world answers, and what it was asked."""

    answers: Callable[[httpx2.Request], httpx2.Response] = lambda _: httpx2.Response(201)
    requests: list[httpx2.Request] = field(default_factory=list)


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> Web:
    found = Web()

    def handle(_: Any, request: httpx2.Request) -> httpx2.Response:
        request.read()
        found.requests.append(request)
        response = found.answers(request)
        response.request = request
        return response

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", handle)
    return found


@pytest.fixture
def ada(register: Register) -> TestClient:
    browser = register("ada@example.com")
    _run_tasks_at_once(browser)
    return browser


def _run_tasks_at_once(browser: TestClient) -> None:
    def run(task: str, *arguments: str) -> None:
        if task == service.CONFIRM_EMAIL_TASK:
            workspace_id, user_id = map(UUID, arguments)
            service.send_email_link(get_settings(), get_redis(), workspace_id, user_id)
        elif task == notices.SEND_TASK:
            worker.tasks[task](*arguments)
        else:
            assert task == password_links.SEND_TASK
            password_links.send(get_settings(), get_redis(), *arguments)

    app: Any = browser.app
    app.dependency_overrides[get_queue] = lambda: run


def body_of(mail: EmailMessage) -> str:
    content: str = mail.get_content()
    return content


def token_in(mail: EmailMessage, page: str) -> str:
    found = re.search(rf"http://testserver/{page}#(\S+)", body_of(mail))
    assert found
    return found[1]


def workspace() -> UUID:
    with session_scope() as session:
        [found] = workspace_ids(session)
    return found


def add_alerts(count: int, *, days_ago: int = 0) -> None:
    workspace_id = workspace()
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        for number in range(count):
            moment = utcnow() - timedelta(days=days_ago)
            details = {"provider": f"source{number}", "last_seen": moment.isoformat()}
            session.add(
                Alert(workspace_id=workspace_id, kind="source", details=details, created_at=moment)
            )


def destinations(browser: TestClient) -> list[Any]:
    found: list[Any] = browser.get(MESSAGES).json()["destinations"]
    return found


# --- Email


def turn_on_email(ada: TestClient, mailbox: _Mailbox) -> None:
    assert ada.post(f"{MESSAGES}/email").status_code == 202
    token = token_in(mailbox.mails.pop(), "confirm-email")
    assert ada.post(f"{MESSAGES}/email/confirm", json={"token": token}).status_code == 204


def test_email_starts_when_the_link_was_opened(
    ada: TestClient, client: TestClient, mailbox: _Mailbox
) -> None:
    ada.patch("/api/v1/me/preferences", json={"locale": "he"})
    assert ada.get(MESSAGES).json()["email_ready"]
    assert ada.post(f"{MESSAGES}/email").status_code == 202
    assert destinations(ada) == []
    [mail] = mailbox.mails
    assert (mail["To"], mail["From"]) == ("ada@example.com", "GradeOrSell <cards@example.com>")
    assert "אישור" in mail["Subject"]

    # On a phone that is not signed in.
    token = token_in(mail, "confirm-email")
    assert client.post(f"{MESSAGES}/email/confirm", json={"token": token}).status_code == 204
    again = client.post(f"{MESSAGES}/email/confirm", json={"token": token})
    assert again.json()["error"]["code"] == "link_expired"
    [destination] = destinations(ada)
    assert (destination["channel"], destination["label"]) == ("email", "ada@example.com")


def test_email_without_a_mail_server(ada: TestClient) -> None:
    assert not ada.get(MESSAGES).json()["email_ready"]
    assert ada.post(f"{MESSAGES}/email").json()["error"]["code"] == "channel_off"


def test_alerts_go_out_once(ada: TestClient, mailbox: _Mailbox, settings: Settings) -> None:
    turn_on_email(ada, mailbox)
    assert service.send_alerts(workspace(), settings) == 0
    add_alerts(12)
    assert service.send_alerts(workspace(), settings) == 1
    assert service.send_alerts(workspace(), settings) == 0
    [mail] = mailbox.mails
    assert mail["Subject"] == "GradeOrSell: 12 new alerts"
    text_sent = body_of(mail)
    assert "SOURCE11" in text_sent
    assert "SOURCE1\N{POP DIRECTIONAL ISOLATE}" not in text_sent
    assert "And 2 more." in text_sent
    assert "http://testserver/alerts" in text_sent


def test_every_kind_of_alert_has_a_sentence() -> None:
    price: dict[str, Any] = {"before": Decimal(10), "amount": Decimal(15), "currency": "USD"}
    news: list[tuple[str, Details]] = [
        ("Nami", PriceMove(**price, fraction=Decimal("0.5"))),
        ("Nami", GradedMove(**price, fraction=Decimal("-0.5"))),
        ("Nami", GainMove(**price)),
        (
            "",
            WorthThePrice(
                **price,
                product_id=uuid7(),
                name="Nami",
                number="016",
                version="Parallel",
                set_name="Romance Dawn",
                language="ja",
                most=Decimal("16.5"),
                gain=Decimal("0.634"),
                average=Decimal("-0.123"),
                wanted=Decimal("0.5"),
            ),
        ),
    ]
    for locale, expected in (
        ("en", ["raw price up", "top grade down", "expected gain", "Not proven, and no offer"]),
        ("he", ["RAW", "ירד", "הרווח הצפוי", "זו לא הצעת מכירה"]),
    ):
        lines = texts.alerts(locale, news, len(news), "").body.splitlines()
        assert all(part in line for part, line in zip(expected, lines, strict=True))
        for part in ("Nami 016 Parallel", "15.00 USD", "16.50 USD", "+63%", "-12%"):
            assert part in lines[-1]


def test_alerts_that_were_read_or_are_old_stay_inside(
    ada: TestClient, mailbox: _Mailbox, settings: Settings, owner_engine: Engine
) -> None:
    turn_on_email(ada, mailbox)
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE message_destinations SET told_until = '2020-01-01'"))
    add_alerts(1, days_ago=5)
    add_alerts(1)
    ada.post("/api/v1/alerts/read", json={})
    assert service.send_alerts(workspace(), settings) == 0
    add_alerts(1, days_ago=5)
    assert service.send_alerts(workspace(), settings) == 0


def test_a_failed_message_is_sent_later(
    ada: TestClient, mailbox: _Mailbox, settings: Settings
) -> None:
    turn_on_email(ada, mailbox)
    add_alerts(1)
    mailbox.refuses = True
    assert service.send_alerts(workspace(), settings) == 0
    [destination] = destinations(ada)
    assert destination["failed_at"]
    failed = ada.post(f"{MESSAGES}/{destination['id']}/test")
    assert (failed.status_code, failed.json()["error"]["code"]) == (502, "not_delivered")

    mailbox.refuses = False
    assert service.send_alerts(workspace(), settings) == 1
    [destination] = destinations(ada)
    assert destination["failed_at"] is None
    assert destination["last_sent_at"]
    assert mailbox.mails[-1]["Subject"] == "GradeOrSell: 1 new alert"


def test_a_changed_server_secret_is_a_failure_and_no_crash(
    ada: TestClient, mailbox: _Mailbox, settings: Settings
) -> None:
    turn_on_email(ada, mailbox)
    add_alerts(1)
    settings.secrets_key = SecretStr("another")
    assert service.send_alerts(workspace(), settings) == 0
    assert destinations(ada)[0]["failed_at"]


def test_messages_continue_after_moving_to_a_server_with_its_own_key(
    ada: TestClient, mailbox: _Mailbox, settings: Settings
) -> None:
    turn_on_email(ada, mailbox)
    old, settings.secrets_key = settings.secrets_key, SecretStr("the key of the server")
    with session_scope() as session:
        service.change_key(session, workspace(), old, settings.secrets_key)
    [destination] = destinations(ada)
    assert ada.post(f"{MESSAGES}/{destination['id']}/test").status_code == 204


def test_other_users_cannot_touch_a_destination(
    ada: TestClient, mailbox: _Mailbox, register: Register
) -> None:
    turn_on_email(ada, mailbox)
    [destination] = destinations(ada)
    bob = register("bob@example.com")
    assert destinations(bob) == []
    url = f"{MESSAGES}/{destination['id']}"
    assert bob.post(f"{url}/test").status_code == 404
    assert bob.delete(url).status_code == 404
    assert ada.delete(url).status_code == 204
    assert destinations(ada) == []


def test_addresses_are_encrypted(ada: TestClient, mailbox: _Mailbox, owner_engine: Engine) -> None:
    turn_on_email(ada, mailbox)
    with owner_engine.connect() as connection:
        stored = connection.scalar(text("SELECT encrypted_address FROM message_destinations"))
    assert "ada" not in stored


# --- Forgotten passwords


def test_a_forgotten_password(ada: TestClient, client: TestClient, mailbox: _Mailbox) -> None:
    _run_tasks_at_once(client)
    assert client.get("/api/v1/auth/options").json()["password_links"]
    forgot, reset = "/api/v1/auth/password/forgot", "/api/v1/auth/password/reset"
    assert client.post(forgot, json={"email": "nobody@example.com"}).status_code == 202
    assert mailbox.mails == []
    assert client.post(forgot, json={"email": "ADA@example.com"}).status_code == 202
    assert client.post(forgot, json={"email": "ada@example.com"}).status_code == 202
    first, second = (token_in(mail, "reset-password") for mail in mailbox.mails)

    new = {"new_password": "a brand new password"}
    assert client.post(reset, json={"token": first, "new_password": "short"}).status_code == 422
    # A refused password does not use up the link.
    for easy in ("password1234", "ada@example.com"):
        weak = client.post(reset, json={"token": first, "new_password": easy})
        assert weak.json()["error"]["code"] == "weak_password"
    assert client.post(reset, json={"token": first, **new}).status_code == 204
    notice = mailbox.mails[-1]
    assert (notice["to"], notice["subject"]) == (
        "ada@example.com",
        "GradeOrSell: your password was changed",
    )
    assert new["new_password"] not in body_of(notice)
    # Every session ended, and the other link is worthless now.
    assert ada.get("/api/v1/me").status_code == 401
    for token in (first, second, "made-up"):
        answer = client.post(reset, json={"token": token, **new})
        assert answer.json()["error"]["code"] == "link_expired"
    old = client.post(LOGIN, json={"email": "ada@example.com", "password": PASSWORD})
    assert old.status_code == 401
    now = client.post(LOGIN, json={"email": "ada@example.com", "password": new["new_password"]})
    assert now.status_code == 200


def test_a_changed_password_is_told_by_email(ada: TestClient, mailbox: _Mailbox) -> None:
    ada.patch("/api/v1/me/preferences", json={"locale": "he"})
    body = {"current_password": PASSWORD, "new_password": "a brand new password"}
    assert ada.post("/api/v1/me/password", json=body).is_success
    [mail] = mailbox.mails
    assert mail["to"] == "ada@example.com"
    assert mail["subject"] == texts.account_changed("he", "password", "").title
    assert "http://testserver/settings" in body_of(mail)


def test_the_password_changes_even_when_the_notice_cannot_be_queued(
    ada: TestClient, mailbox: _Mailbox
) -> None:
    def broken(*_: str) -> None:
        raise OperationalError

    app: Any = ada.app
    app.dependency_overrides[get_queue] = lambda: broken
    body = {"current_password": PASSWORD, "new_password": "a brand new password"}
    assert ada.post("/api/v1/me/password", json=body).is_success
    assert mailbox.mails == []


def test_no_password_links_without_a_mail_server(client: TestClient) -> None:
    assert not client.get("/api/v1/auth/options").json()["password_links"]
    answer = client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"})
    assert answer.status_code == 404


def test_password_links_are_limited(client: TestClient, mailbox: _Mailbox) -> None:
    _run_tasks_at_once(client)
    asked = [
        client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"}).status_code
        for _ in range(4)
    ]
    assert asked == [202, 202, 202, 429]


# --- Telegram


def telegram(updates: list[Any]) -> Callable[[httpx2.Request], httpx2.Response]:
    def answer(request: httpx2.Request) -> httpx2.Response:
        base, _, method = str(request.url).rpartition("/")
        assert base == f"https://api.telegram.org/bot{BOT_TOKEN}"
        body = json.loads(request.content)
        if method == "getMe":
            result: Any = {"username": "cards_bot"}
        elif method == "getUpdates":
            result = [item for item in updates if item["update_id"] >= body["offset"]]
        else:
            if body["chat_id"] == "666":
                return httpx2.Response(403, json={"ok": False})
            result = {}
        return httpx2.Response(200, json={"ok": True, "result": result})

    return answer


def started(number: int, chat: int, secret: str, kind: str = "private") -> Any:
    message = {"text": f"/start {secret}", "chat": {"id": chat, "type": kind}}
    return {"update_id": number, "message": message}


def test_telegram(ada: TestClient, web: Web, settings: Settings) -> None:
    assert ada.post(f"{MESSAGES}/telegram").json()["error"]["code"] == "channel_off"
    settings.telegram_bot_token = SecretStr(BOT_TOKEN)
    updates: list[Any] = [
        started(1, 5, "made-up"),
        {"update_id": 2},
        {"update_id": 3, "message": {"text": "hello", "chat": {"id": 5, "type": "private"}}},
    ]
    web.answers = telegram(updates)
    url = ada.post(f"{MESSAGES}/telegram").json()["url"]
    secret = url.removeprefix("https://t.me/cards_bot?start=")
    # Telegram takes at most 64 letters, digits, dashes and underscores.
    assert re.fullmatch(r"[\w-]{1,64}", secret)
    assert ada.post(f"{MESSAGES}/telegram/check").status_code == 204
    assert destinations(ada) == []

    # In a group, everybody would read about the collection.
    updates += [started(4, -9, secret, "group"), started(5, 77, secret)]
    ada.post(f"{MESSAGES}/telegram/check")
    [destination] = destinations(ada)
    assert destination["channel"] == "telegram"
    assert ada.post(f"{MESSAGES}/{destination['id']}/test").status_code == 204
    sent = json.loads(web.requests[-1].content)
    assert sent["chat_id"] == "77"
    assert "http://testserver/alerts" in sent["text"]


def test_a_blocked_bot_is_forgotten(ada: TestClient, web: Web, settings: Settings) -> None:
    settings.telegram_bot_token = SecretStr(BOT_TOKEN)
    updates: list[Any] = []
    web.answers = telegram(updates)
    secret = ada.post(f"{MESSAGES}/telegram").json()["url"].partition("=")[2]
    updates.append(started(1, 666, secret))
    ada.post(f"{MESSAGES}/telegram/check")
    [destination] = destinations(ada)
    assert ada.post(f"{MESSAGES}/{destination['id']}/test").status_code == 502
    assert destinations(ada) == []


def test_telegram_that_does_not_answer(ada: TestClient, web: Web, settings: Settings) -> None:
    settings.telegram_bot_token = SecretStr(BOT_TOKEN)
    web.answers = lambda _: httpx2.Response(502, text="not JSON")
    answer = ada.post(f"{MESSAGES}/telegram")
    assert answer.json()["error"]["code"] == "not_delivered"
    assert BOT_TOKEN not in answer.text
    assert ada.post(f"{MESSAGES}/telegram/check").status_code == 204


# --- Browsers


def test_the_example_of_the_standard() -> None:
    """RFC 8291, section 5."""
    ours = web_push.decode("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw")
    subscription = web_push.Subscription(
        endpoint=ENDPOINT,
        p256dh="BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNto"
        "IAiw4",
        auth="BTBZMqHH6r4Tts7J_aSIgg",
    )
    encrypted = web_push.encrypt(
        subscription,
        b"When I grow up, I want to be a watermelon",
        key=ec.derive_private_key(int.from_bytes(ours), ec.SECP256R1()),
        salt=web_push.decode("DGv6ra1nlYgDCS1FRnbzlw"),
    )
    assert web_push.encode(encrypted) == (
        "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmY"
        "WAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexS"
        "gSxsj_Qulcy4a-fN"
    )


class Browser:
    """Subscribes, and reads what it gets, as the push API of a browser does."""

    def __init__(self) -> None:
        self._key = ec.generate_private_key(ec.SECP256R1())
        self._auth = b"0123456789abcdef"

    def subscription(self, endpoint: str = ENDPOINT) -> dict[str, str]:
        return {
            "endpoint": endpoint,
            "p256dh": web_push.encode_public_key(self._key),
            "auth": web_push.encode(self._auth),
            "label": "Phone",
        }

    def read(self, content: bytes) -> Any:
        salt, theirs, encrypted = content[:16], content[21:86], content[86:]
        shared = self._key.exchange(
            ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), theirs)
        )
        ours = web_push.decode(web_push.encode_public_key(self._key))
        info = b"WebPush: info\x00" + ours + theirs

        def derive(salt: bytes, secret: bytes, info: bytes, length: int) -> bytes:
            return HKDF(hashes.SHA256(), length, salt, info).derive(secret)

        secret = derive(self._auth, shared, info, 32)
        key = derive(salt, secret, b"Content-Encoding: aes128gcm\x00", 16)
        nonce = derive(salt, secret, b"Content-Encoding: nonce\x00", 12)
        return json.loads(AESGCM(key).decrypt(nonce, encrypted, None).rstrip(b"\x02"))


def test_a_browser_gets_alerts(ada: TestClient, web: Web, settings: Settings) -> None:
    browser = Browser()
    for _ in range(2):
        added = ada.post(f"{MESSAGES}/browsers", json=browser.subscription())
        assert added.status_code == 204, added.text
    [destination] = destinations(ada)
    assert (destination["channel"], destination["label"]) == ("push", "Phone")
    assert destination["address_hash"] == sha256(ENDPOINT.encode()).hexdigest()
    add_alerts(1)
    assert service.send_alerts(workspace(), settings) == 1

    [request] = web.requests
    assert str(request.url) == ENDPOINT
    assert browser.read(request.content)["title"] == "GradeOrSell: 1 new alert"

    # The service checks this with the key that the browser subscribed with.
    token, _, key = request.headers["authorization"].removeprefix("vapid t=").partition(", k=")
    assert key == ada.get(MESSAGES).json()["push_key"]
    unsigned, _, signature = token.rpartition(".")
    raw = web_push.decode(signature)
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), web_push.decode(key)).verify(
        encode_dss_signature(int.from_bytes(raw[:32]), int.from_bytes(raw[32:])),
        unsigned.encode(),
        ec.ECDSA(hashes.SHA256()),
    )
    claims = json.loads(web_push.decode(unsigned.partition(".")[2]))
    assert claims["aud"] == "https://fcm.googleapis.com"

    web.answers = lambda _: httpx2.Response(410)
    add_alerts(1)
    assert service.send_alerts(workspace(), settings) == 0
    assert destinations(ada) == []


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://fcm.googleapis.com/x",
        "https://fcm.googleapis.com:8000/x",
        "https://fcm.googleapis.com@redis/x",
        "https://redis:6379/x",
        "https://evil-fcm.googleapis.com/x",
        "https://push.apple.com.evil.example/x",
        "https://[bad/x",
    ],
)
def test_only_real_push_services(ada: TestClient, endpoint: str) -> None:
    answer = ada.post(f"{MESSAGES}/browsers", json=Browser().subscription(endpoint))
    assert answer.json()["error"]["code"] == "unusable_subscription"


def test_a_subscription_with_a_broken_key(ada: TestClient) -> None:
    broken = {**Browser().subscription(), "p256dh": "AAAA"}
    answer = ada.post(f"{MESSAGES}/browsers", json=broken)
    assert answer.json()["error"]["code"] == "unusable_subscription"


def test_devices_are_limited(ada: TestClient) -> None:
    codes = [
        ada.post(f"{MESSAGES}/browsers", json=Browser().subscription(f"{ENDPOINT}{number}"))
        for number in range(21)
    ]
    assert codes[-1].json()["error"]["code"] == "too_many_destinations"
    assert all(answer.status_code == 204 for answer in codes[:-1])


def test_the_server_key_stays_the_same() -> None:
    keys = {
        web_push.encode_public_key(web_push.server_key(SecretStr(secret)))
        for secret in ("one", "one", "two")
    }
    assert len(keys) == 2
