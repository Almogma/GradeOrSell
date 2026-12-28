from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field, SecretStr, StringConstraints

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient, client_network
from gradeorsell.core.queue import Enqueue, get_queue
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.core.web_push import Subscription
from gradeorsell.modules.messaging import service
from gradeorsell.modules.messaging.channels import ChannelName
from gradeorsell.modules.messaging.models import Destination

router = APIRouter(prefix="/messages", tags=["messages"])

MESSAGES_PER_USER = Limit("messages-user", 20, 3600)
CONFIRM_PER_IP = Limit("confirm-ip", 50, 900)
TELEGRAM_CHECKS_PER_USER = Limit("telegram-checks-user", 400, 3600)

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]


class DestinationOut(BaseModel):
    id: UUID
    channel: ChannelName
    label: str
    """The email address, or the name that a browser was given. Empty for Telegram."""
    address_hash: str
    """SHA-256 of the address. For a browser, of its endpoint, so that it finds itself."""
    created_at: datetime
    last_sent_at: datetime | None
    failed_at: datetime | None
    """When the last attempt failed. Null when it worked."""

    @classmethod
    def of(cls, destination: Destination) -> Self:
        return cls.model_validate(destination, from_attributes=True)


class Messages(BaseModel):
    email_ready: bool
    """Whether this server has a mail server to send with."""
    telegram_ready: bool
    push_key: str
    """What a browser needs to subscribe."""
    destinations: list[DestinationOut]


class ConfirmEmail(BaseModel):
    token: Annotated[SecretStr, Field(min_length=1, max_length=100)]


class TelegramLink(BaseModel):
    url: str


class BrowserSubscription(BaseModel):
    endpoint: Annotated[str, StringConstraints(max_length=1000)]
    p256dh: Annotated[str, StringConstraints(max_length=200)]
    auth: Annotated[str, StringConstraints(max_length=100)]
    label: ShortText = ""


@router.get("")
def get_messages(actor: CurrentActor, db: Db, settings: Config) -> Messages:
    return Messages(
        email_ready=settings.has_email,
        telegram_ready=settings.has_telegram,
        push_key=service.public_push_key(settings),
        destinations=[DestinationOut.of(item) for item in service.destinations(db, actor)],
    )


@router.post("/email", status_code=status.HTTP_202_ACCEPTED)
def ask_for_email(
    actor: CurrentActor,
    settings: Config,
    redis: RedisClient,
    enqueue: Annotated[Enqueue, Depends(get_queue)],
) -> None:
    """Sends a link to the email of the account. Alerts start once it was opened."""
    if not settings.has_email:
        raise service.ChannelOffError
    enforce(redis, MESSAGES_PER_USER, str(actor.user.id))
    enqueue(service.CONFIRM_EMAIL_TASK, str(actor.workspace_id), str(actor.user.id))


@router.post("/email/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_email(
    body: ConfirmEmail, request: Request, db: Db, settings: Config, redis: RedisClient
) -> None:
    enforce(redis, CONFIRM_PER_IP, client_network(request))
    service.confirm_email(db, settings, redis, body.token.get_secret_value())


@router.post("/telegram")
def connect_telegram(actor: CurrentActor, settings: Config, redis: RedisClient) -> TelegramLink:
    """A link that opens the bot. Works once, for a quarter of an hour."""
    enforce(redis, MESSAGES_PER_USER, str(actor.user.id))
    return TelegramLink(url=service.telegram_link(settings, redis, actor))


@router.post("/telegram/check", status_code=status.HTTP_204_NO_CONTENT)
def check_telegram(actor: CurrentActor, settings: Config, redis: RedisClient) -> None:
    """Ask Telegram whether the user pressed Start."""
    enforce(redis, TELEGRAM_CHECKS_PER_USER, str(actor.user.id))
    service.collect_telegram_chats(settings, redis)


@router.post("/browsers", status_code=status.HTTP_204_NO_CONTENT)
def add_browser(body: BrowserSubscription, actor: CurrentActor, db: Db, settings: Config) -> None:
    subscription = Subscription(body.endpoint, body.p256dh, body.auth)
    service.add_browser(db, settings, actor, subscription, body.label)


@router.post("/{destination_id}/test", status_code=status.HTTP_204_NO_CONTENT)
def send_test(
    destination_id: UUID, actor: CurrentActor, db: Db, settings: Config, redis: RedisClient
) -> None:
    enforce(redis, MESSAGES_PER_USER, str(actor.user.id))
    service.send_test(db, settings, actor, destination_id)


@router.delete("/{destination_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_destination(destination_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.remove(db, actor, destination_id)
