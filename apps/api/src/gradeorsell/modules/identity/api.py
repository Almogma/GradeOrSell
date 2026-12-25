from typing import Annotated, Literal, Self
from uuid import UUID
from zoneinfo import available_timezones

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import AfterValidator, BaseModel, EmailStr, Field, SecretStr, StringConstraints

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient, SessionToken, client_ip
from gradeorsell.core.config import Settings
from gradeorsell.core.errors import NotFoundError
from gradeorsell.core.money import Currency
from gradeorsell.core.queue import Enqueue, get_queue
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity import password_links, service, two_factor
from gradeorsell.modules.identity.models import User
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


def _set_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=settings.session_absolute_days * 86_400,
        path="/",
        httponly=True,
        secure=settings.is_deployed,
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
) -> CurrentUser:
    enforce(redis, Limit("register-ip", settings.registrations_per_hour, 3600), client_ip(request))
    user = service.register(
        db,
        settings,
        email=body.email,
        password=body.password.get_secret_value(),
        display_name=body.display_name,
    )
    _set_cookie(response, settings, service.start_session(db, settings, user))
    return CurrentUser.of(user)


@router.post("/auth/login")
def log_in(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Db,
    settings: Config,
    redis: RedisClient,
) -> CurrentUser:
    ip, email = client_ip(request), body.email.lower()
    enforce(redis, LOGIN_PER_IP, ip)
    enforce(redis, LOGIN_PER_IP_AND_EMAIL, f"{ip}|{email}")
    enforce(redis, LOGIN_PER_EMAIL, email)
    user = service.log_in(db, email=body.email, password=body.password.get_secret_value())
    if body.code:
        enforce(redis, CODES_PER_USER, str(user.id))
    code = body.code.get_secret_value() if body.code else None
    two_factor.check_sign_in(db, settings, user, code)
    _set_cookie(response, settings, service.start_session(db, settings, user))
    return CurrentUser.of(user)


@router.post("/auth/password/forgot", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    body: ForgottenPassword,
    request: Request,
    settings: Config,
    redis: RedisClient,
    enqueue: Annotated[Enqueue, Depends(get_queue)],
) -> None:
    """The answer is the same whether or not there is such an account."""
    if not settings.has_email:
        raise NotFoundError
    enforce(redis, FORGOT_PER_IP, client_ip(request))
    enforce(redis, FORGOT_PER_EMAIL, body.email.lower())
    enqueue(password_links.SEND_TASK, body.email)


@router.post("/auth/password/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    body: PasswordFromLink, request: Request, db: Db, settings: Config, redis: RedisClient
) -> None:
    """Ends every session. Signing in asks for the second step as usual."""
    enforce(redis, LOGIN_PER_IP, client_ip(request))
    password_links.use(
        db, redis, body.token.get_secret_value(), body.new_password.get_secret_value()
    )


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def log_out(response: Response, db: Db, settings: Config, token: SessionToken) -> None:
    service.log_out(db, token)
    clear_cookie(response, settings)


def clear_cookie(response: Response, settings: Settings) -> None:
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
def change_password(body: PasswordChange, actor: CurrentActor, db: Db, redis: RedisClient) -> None:
    enforce(redis, PASSWORD_PER_USER, str(actor.user.id))
    service.change_password(
        db,
        actor,
        current=body.current_password.get_secret_value(),
        new=body.new_password.get_secret_value(),
    )
