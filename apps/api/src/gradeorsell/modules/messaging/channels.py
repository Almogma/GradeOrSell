"""Ways to reach a user who does not have the application open."""

import json
import smtplib
import ssl
from collections.abc import Iterator
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Any, Literal, Protocol

import httpx2

from gradeorsell.core import web_push
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings, SmtpSecurity

ChannelName = Literal["email", "telegram", "push"]
_TIMEOUT = 10
_CUT_AFTER = 3500
"""Telegram takes 4096 characters, a push service about 4000 bytes."""


@dataclass(frozen=True)
class Message:
    title: str
    body: str
    url: str


class ChannelError(Exception):
    """The message did not go out. Trying again later can work."""


class AddressGoneError(ChannelError):
    """The user removed the subscription or blocked the bot. It will never work again."""


class Channel(Protocol):
    def send(self, address: str, message: Message) -> None:
        """Raises ChannelError when the service did not take the message."""


class EmailChannel:
    """The address is an email address."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def send(self, address: str, message: Message) -> None:
        mail = EmailMessage()
        mail["Subject"] = message.title
        mail["From"] = self._settings.email_from
        mail["To"] = address
        mail.set_content(f"{message.body}\n\n{message.url}\n")
        try:
            with self._connect() as server:
                server.send_message(mail)
        except (OSError, smtplib.SMTPException) as error:
            # The answer of a mail server can repeat the address, so only its kind is kept.
            raise ChannelError(type(error).__name__) from None

    def _connect(self) -> smtplib.SMTP:
        settings = self._settings
        server: smtplib.SMTP
        if settings.smtp_security is SmtpSecurity.tls:
            server = smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=_TIMEOUT,
                context=ssl.create_default_context(),
            )
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=_TIMEOUT)
        try:
            if settings.smtp_security is SmtpSecurity.starttls:
                server.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password.get_secret_value())
        except (OSError, smtplib.SMTPException):
            server.close()
            raise
        return server


class TelegramChannel:
    """The address is the number of a private chat with our bot."""

    def __init__(self, settings: Settings) -> None:
        # The token is part of every address, so errors must never repeat one.
        self._base = f"https://api.telegram.org/bot{settings.telegram_bot_token.get_secret_value()}"

    def send(self, address: str, message: Message) -> None:
        text = f"{message.title}\n\n{message.body[:_CUT_AFTER]}\n\n{message.url}"
        self._ask(
            "sendMessage", chat_id=address, text=text, link_preview_options={"is_disabled": True}
        )

    def bot_name(self) -> str:
        return str(self._ask("getMe")["username"])

    def started_chats(self) -> Iterator[tuple[str, str]]:
        """The secret and the chat of everybody who opened one of our links since the last time."""
        offset = 0
        while updates := self._ask("getUpdates", offset=offset, allowed_updates=["message"]):
            for update in updates:
                offset = max(offset, int(update["update_id"]) + 1)
                message = update.get("message", {})
                command, _, secret = message.get("text", "").partition(" ")
                chat = message.get("chat", {})
                if command == "/start" and secret and chat.get("type") == "private":
                    yield secret, str(chat["id"])

    def _ask(self, method: str, **arguments: Any) -> Any:
        try:
            with httpx2.Client(timeout=_TIMEOUT) as http:
                response = http.post(f"{self._base}/{method}", json=arguments)
                answer = response.json()
        except (httpx2.TransportError, ValueError) as error:
            raise ChannelError(type(error).__name__) from None
        if response.status_code == httpx2.codes.FORBIDDEN:
            raise AddressGoneError("blocked")
        if not response.is_success or not answer.get("ok"):
            raise ChannelError(str(response.status_code))
        return answer["result"]


class PushChannel:
    """The address is the subscription that a browser made, as JSON."""

    def __init__(self, settings: Settings) -> None:
        self._key = web_push.server_key(settings.secrets_key)
        self._contact = settings.public_origin

    @property
    def public_key(self) -> str:
        return web_push.encode_public_key(self._key)

    def send(self, address: str, message: Message) -> None:
        subscription = web_push.Subscription(**json.loads(address))
        content = json.dumps(
            {
                "title": message.title,
                "body": message.body[: _CUT_AFTER // 4],
                "url": message.url,
            },
            ensure_ascii=False,
        )
        headers = web_push.headers(self._key, subscription, self._contact, utcnow())
        try:
            with httpx2.Client(timeout=_TIMEOUT) as http:
                response = http.post(
                    subscription.endpoint,
                    content=web_push.encrypt(subscription, content.encode()),
                    headers=headers,
                )
        except httpx2.TransportError as error:
            raise ChannelError(type(error).__name__) from None
        if response.status_code in (httpx2.codes.NOT_FOUND, httpx2.codes.GONE):
            raise AddressGoneError("unsubscribed")
        if not response.is_success:
            raise ChannelError(str(response.status_code))


def enabled_channels(settings: Settings) -> dict[ChannelName, Channel]:
    """Push needs no account anywhere, so it is always there."""
    found: dict[ChannelName, Channel] = {"push": PushChannel(settings)}
    if settings.has_email:
        found["email"] = EmailChannel(settings)
    if settings.has_telegram:
        found["telegram"] = TelegramChannel(settings)
    return found
