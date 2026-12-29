from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID
from zoneinfo import available_timezones

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import AfterValidator, BaseModel, EmailStr, Field, SecretStr, StringConstraints
from sqlalchemy.orm import Session

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient, SessionToken, client_network
from gradeorsell.core.config import Settings
from gradeorsell.core.errors import NotFoundError
from gradeorsell.core.money import Currency
from gradeorsell.core.queue import Enqueue, get_queue
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity import notices, password_links, service, two_factor
from gradeorsell.modules.identity.models import User, UserSession
from gradeorsell.modules.identity.two_factor_api import CODES_PER_USER, Code

router = APIRouter(tags=["identity"])

# Narrow per address and account, wide per account, so that a stranger cannot
# easily lock the owner out by guessing.
LOGIN_PER_IP = Limit("login-ip", 50, 900)
LOGIN_PER_IP_AND_EMAIL = Limit("login-ip-email", 10, 900)
LOGIN_PER_EMAIL = Limit("login-email", 100, 900)
FORGOT_PER_IP = Limit("forgot-ip", 20, 3600)
FORGOT_PER_EMAIL = Limit("forgot-email", 3, 3600)
PASSWORD_PER_USER = Limit("password-user", 10, 900)

_TIME_ZONES = available_timezones()


def _known_time_zone(value: str) -> str:
    if value not in _TIME_ZONES:
        raise ValueError("unknown time zone")
    return value


NewPassword = Annotated[SecretStr, Field(min_length=12, max_length=128)]
LinkToken = Annotated[SecretStr, Field(min_length=1, max_length=100)]
OldPassword = Annotated[SecretStr, Field(min_length=1, max_length=128)]


class Preferences(BaseModel):
    currency: Currency
    locale: Literal["en", "he"]
    time_zone: str
    theme: Literal["system", "light", "dark"]


class PreferencesUpdate(BaseModel):
    """Omitted fields keep their value."""

    currency: Currency = "USD"
    locale: Literal["en", "he"] = "en"
    time_zone: Annotated[str, AfterValidator(_known_time_zone)] = "UTC"
    theme: Literal["system", "light", "dark"] = "system"


class CurrentUser(BaseModel):
    id: UUID
    email: str
    display_name: str
    role: Literal["user", "admin"]
    preferences: Preferences

    @classmethod
    def of(cls, user: User) -> Self:
        return cls.model_validate(user, from_attributes=True)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: NewPassword
    display_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ]


class LoginRequest(BaseModel):
    email: EmailStr
    password: OldPassword
    code: Code | None = None
    """For accounts with two-step sign-in: from the app, or a recovery code."""


class PasswordChange(BaseModel):
    current_password: OldPassword
    new_password: NewPassword


class AuthOptions(BaseModel):
    registration_open: bool
    password_links: bool
    """Whether a forgotten password can be replaced through a link by email."""


class ForgottenPassword(BaseModel):
    email: EmailStr


class PasswordFromLink(BaseModel):
    token: LinkToken
    new_password: NewPassword


class SessionOut(BaseModel):
    """A device or browser where the user is signed in."""

    id: UUID
    user_agent: str
    created_at: datetime
    last_seen_at: datetime
    is_current: bool

    @classmethod
    def of(cls, found: UserSession, actor: service.Actor) -> Self:
        return cls(
            id=found.id,
            user_agent=found.user_agent,
            created_at=found.created_at,
            last_seen_at=found.last_seen_at,
            is_current=found.token_hash == actor.token_hash,
        )


Queue = Annotated[Enqueue, Depends(get_queue)]


def _sign_in(
    db: Session,
    settings: Settings,
    request: Request,
    response: Response,
    user: User,
    old_token: str | None,
) -> None:
    """The browser forgets its earlier session, so that one must not stay open either."""
    service.log_out(db, old_token)
    token = service.start_session(db, settings, user, request.headers.get("user-agent", ""))
    # On a computer of one's own, the same installation can have a plain and a secure address.
    is_secure = settings.is_deployed or request.headers.get("origin", "").startswith("https://")
    _set_cookie(response, settings, token, is_secure=is_secure)


def _set_cookie(response: Response, settings: Settings, token: str, *, is_secure: bool) -> None:
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=settings.session_absolute_days * 86_400,
        path="/",
        httponly=True,
        secure=is_secure,
        samesite="lax",
    )


@router.get("/auth/options")
def auth_options(db: Db, settings: Config) -> AuthOptions:
    return AuthOptions(
        registration_open=service.registration_is_open(db, settings),
        password_links=settings.has_email,
    )


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: Db,
    settings: Config,
    redis: RedisClient,
    old_token: SessionToken,
) -> CurrentUser:
    enforce(
        redis, Limit("register-ip", settings.registrations_per_hour, 3600), client_network(request)
    )
    user = service.register(
        db,
        settings,
        email=body.email,
        password=body.password.get_secret_value(),
        display_name=body.display_name,
    )
    _sign_in(db, settings, request, response, user, old_token)
    return CurrentUser.of(user)


@router.post("/auth/login")
def log_in(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Db,
    settings: Config,
    redis: RedisClient,
    old_token: SessionToken,
) -> CurrentUser:
    ip, email = client_network(request), body.email.lower()
    enforce(redis, LOGIN_PER_IP, ip)
    enforce(redis, LOGIN_PER_IP_AND_EMAIL, f"{ip}|{email}")
    enforce(redis, LOGIN_PER_EMAIL, email)
    user = service.log_in(db, email=body.email, password=body.password.get_secret_value())
    if body.code:
        enforce(redis, CODES_PER_USER, str(user.id))
    code = body.code.get_secret_value() if body.code else None
    two_factor.check_sign_in(db, settings, user, code)
    _sign_in(db, settings, request, response, user, old_token)
    return CurrentUser.of(user)


@router.post("/auth/password/forgot", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    body: ForgottenPassword,
    request: Request,
    settings: Config,
    redis: RedisClient,
    enqueue: Queue,
) -> None:
    """The answer is the same whether or not there is such an account."""
    if not settings.has_email:
        raise NotFoundError
    enforce(redis, FORGOT_PER_IP, client_network(request))
    enforce(redis, FORGOT_PER_EMAIL, body.email.lower())
    enqueue(password_links.SEND_TASK, body.email)


@router.post("/auth/password/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    body: PasswordFromLink,
    request: Request,
    db: Db,
    settings: Config,
    redis: RedisClient,
    enqueue: Queue,
) -> None:
    """Ends every session. Signing in asks for the second step as usual."""
    enforce(redis, LOGIN_PER_IP, client_network(request))
    user_id = password_links.use(
        db, redis, body.token.get_secret_value(), body.new_password.get_secret_value()
    )
    notices.announce(enqueue, settings, user_id, "password")


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def log_out(response: Response, db: Db, settings: Config, token: SessionToken) -> None:
    service.log_out(db, token)
    clear_cookie(response, settings)


def clear_cookie(response: Response, settings: Settings) -> None:
    # Card photos stay in the browser for a day, where the next person at this device finds them.
    response.headers["Clear-Site-Data"] = '"cache"'
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.is_deployed,
        samesite="lax",
    )


@router.get("/me")
def current_user(actor: CurrentActor) -> CurrentUser:
    return CurrentUser.of(actor.user)


@router.patch("/me/preferences")
def update_preferences(body: PreferencesUpdate, actor: CurrentActor, db: Db) -> Preferences:
    changes = body.model_dump(exclude_unset=True)
    for name, value in changes.items():
        setattr(actor.user.preferences, name, value)
    audit.record(
        db, "user.preferences_changed", actor_user_id=actor.user.id, details={"changed": changes}
    )
    return Preferences.model_validate(actor.user.preferences, from_attributes=True)


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: PasswordChange,
    actor: CurrentActor,
    db: Db,
    settings: Config,
    redis: RedisClient,
    enqueue: Queue,
) -> None:
    enforce(redis, PASSWORD_PER_USER, str(actor.user.id))
    service.change_password(
        db,
        actor,
        current=body.current_password.get_secret_value(),
        new=body.new_password.get_secret_value(),
    )
    notices.announce(enqueue, settings, actor.user.id, "password")


@router.get("/me/sessions")
def list_sessions(actor: CurrentActor, db: Db, settings: Config) -> list[SessionOut]:
    """Where the user is signed in, the last used first."""
    return [SessionOut.of(found, actor) for found in service.sessions(db, settings, actor)]


@router.post("/me/sessions/end-others", status_code=status.HTTP_204_NO_CONTENT)
def end_other_sessions(actor: CurrentActor, db: Db) -> None:
    """Sign out everywhere else."""
    service.end_other_sessions(db, actor)
    audit.record(db, "session.others_ended", actor_user_id=actor.user.id)


@router.delete("/me/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def end_session(session_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.end_session(db, actor, session_id)
