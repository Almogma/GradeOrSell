"""Accounts, sessions and preferences."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, CursorResult, delete, func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import RegistrationMode, Settings
from gradeorsell.core.db import bind_workspace
from gradeorsell.core.errors import AppError, ForbiddenError, NotAuthenticatedError, NotFoundError
from gradeorsell.core.ids import uuid7
from gradeorsell.core.security import (
    hash_password,
    hash_token,
    needs_rehash,
    new_session_token,
    verify_password,
)
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity.models import (
    User,
    UserPreferences,
    UserSession,
    Workspace,
    WorkspaceMember,
)
from gradeorsell.modules.identity.passwords import require_strong

_LAST_SEEN_PRECISION = timedelta(minutes=5)
_REGISTRATION_LOCK = 7_201_001
_LONGEST_USER_AGENT = 300


class RegistrationClosedError(AppError):
    status = 403
    code = "registration_closed"
    message = "New accounts cannot be created here."


class EmailTakenError(AppError):
    status = 409
    code = "email_taken"
    message = "An account with this email already exists."


class InvalidCredentialsError(AppError):
    status = 401
    code = "invalid_credentials"
    message = "The email or password is wrong."


class WrongPasswordError(AppError):
    status = 400
    code = "wrong_password"
    message = "The current password is wrong."


@dataclass(frozen=True)
class Actor:
    """The signed-in user and the workspace this request works in."""

    user: User
    workspace_id: UUID
    workspace_role: str
    token_hash: str

    def require_editor(self) -> None:
        if self.workspace_role not in ("owner", "editor"):
            raise ForbiddenError

    @property
    def is_admin(self) -> bool:
        return self.user.role == "admin"

    def require_admin(self) -> None:
        if not self.is_admin:
            raise ForbiddenError


def workspace_ids(session: Session) -> list[UUID]:
    return list(session.scalars(select(WorkspaceMember.workspace_id).distinct()))


def owner_of(session: Session, workspace_id: UUID) -> Actor:
    """For background work in a workspace. It acts as the owner, without a session."""
    member = session.scalars(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.role == "owner")
        .order_by(WorkspaceMember.created_at)
        .limit(1)
    ).one()
    return _acting(session, member)


def member_of(session: Session, workspace_id: UUID, user_id: UUID) -> Actor:
    """For background work that a user asked for."""
    return _acting(session, session.get_one(WorkspaceMember, (workspace_id, user_id)))


def _acting(session: Session, member: WorkspaceMember) -> Actor:
    return Actor(
        user=session.get_one(User, member.user_id),
        workspace_id=member.workspace_id,
        workspace_role=member.role,
        token_hash="",
    )


def registration_is_open(session: Session, settings: Settings) -> bool:
    match settings.registration_mode:
        case RegistrationMode.open:
            return True
        case RegistrationMode.first_user:
            return session.scalar(select(User.id).limit(1)) is None
        case RegistrationMode.closed:
            return False


def register(
    session: Session, settings: Settings, *, email: str, password: str, display_name: str
) -> User:
    # Without the lock, two simultaneous requests could both become the first user.
    session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _REGISTRATION_LOCK})
    if not registration_is_open(session, settings):
        raise RegistrationClosedError
    is_first = session.scalar(select(User.id).limit(1)) is None
    # Where anyone can register, being first must not grant control of the server.
    is_admin = is_first and settings.registration_mode is RegistrationMode.first_user
    return create_user(
        session, email=email, password=password, display_name=display_name, is_admin=is_admin
    )


def create_user(
    session: Session, *, email: str, password: str, display_name: str, is_admin: bool
) -> User:
    require_strong(password, email, display_name)
    user = User(
        email=email.strip(),
        display_name=display_name,
        password_hash=hash_password(password),
        role="admin" if is_admin else "user",
        preferences=UserPreferences(),
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as error:
        raise EmailTakenError from error
    workspace = Workspace(id=uuid7(), name=display_name)
    bind_workspace(session, workspace.id)
    session.add(workspace)
    session.flush()
    session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="owner"))
    audit.record(
        session,
        "user.created",
        actor_user_id=user.id,
        subject_type="user",
        subject_id=user.id,
        details={"role": user.role},
    )
    session.flush()
    return user


def _find_by_email(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))


def log_in(session: Session, *, email: str, password: str) -> User:
    user = _find_by_email(session, email)
    password_is_right = verify_password(password, user.password_hash if user else None)
    if user is None or not password_is_right or not user.is_active:
        if user is not None:
            audit.record(session, "session.rejected", subject_type="user", subject_id=user.id)
            # The error below rolls the request back; this record must survive it.
            session.commit()
        raise InvalidCredentialsError
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    return user


def start_session(session: Session, settings: Settings, user: User, user_agent: str = "") -> str:
    """Return the token for the cookie. Only its hash is stored."""
    token = new_session_token()
    session.add(
        UserSession(
            token_hash=hash_token(token),
            user_id=user.id,
            expires_at=utcnow() + timedelta(days=settings.session_absolute_days),
            user_agent=user_agent.replace("\0", "")[:_LONGEST_USER_AGENT],
        )
    )
    audit.record(session, "session.started", actor_user_id=user.id)
    session.flush()
    return token


def _is_alive(settings: Settings, now: datetime) -> tuple[ColumnElement[bool], ...]:
    return (
        UserSession.expires_at > now,
        UserSession.last_seen_at > now - timedelta(days=settings.session_idle_days),
    )


def authenticate(session: Session, settings: Settings, token: str | None) -> Actor:
    """Resolve a session cookie and bind the database session to the user's workspace."""
    if not token:
        raise NotAuthenticatedError
    now = utcnow()
    found = session.scalar(
        select(UserSession)
        .options(joinedload(UserSession.user).joinedload(User.preferences))
        .where(UserSession.token_hash == hash_token(token), *_is_alive(settings, now))
    )
    if found is None or not found.user.is_active:
        raise NotAuthenticatedError
    # Users have exactly one workspace until sharing is built.
    membership = session.scalar(
        select(WorkspaceMember)
        .where(WorkspaceMember.user_id == found.user_id)
        .order_by(WorkspaceMember.created_at)
        .limit(1)
    )
    if membership is None:
        raise NotAuthenticatedError
    if now - found.last_seen_at > _LAST_SEEN_PRECISION:
        found.last_seen_at = now
    bind_workspace(session, membership.workspace_id)
    return Actor(
        user=found.user,
        workspace_id=membership.workspace_id,
        workspace_role=membership.role,
        token_hash=found.token_hash,
    )


def log_out(session: Session, token: str | None) -> None:
    if token:
        session.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))


def require_password(actor: Actor, password: str) -> None:
    """An open session alone must not be enough to change how a user signs in."""
    if not verify_password(password, actor.user.password_hash):
        raise WrongPasswordError


def sessions(session: Session, settings: Settings, actor: Actor) -> Sequence[UserSession]:
    """Where the user is signed in, the last used first."""
    return session.scalars(
        select(UserSession)
        .where(UserSession.user_id == actor.user.id, *_is_alive(settings, utcnow()))
        .order_by(UserSession.last_seen_at.desc(), UserSession.id.desc())
    ).all()


def end_session(session: Session, actor: Actor, session_id: UUID) -> None:
    found = session.scalar(
        select(UserSession).where(
            UserSession.id == session_id, UserSession.user_id == actor.user.id
        )
    )
    if found is None:
        raise NotFoundError
    session.delete(found)
    audit.record(session, "session.ended", actor_user_id=actor.user.id)


def end_other_sessions(session: Session, actor: Actor) -> None:
    session.execute(
        delete(UserSession).where(
            UserSession.user_id == actor.user.id, UserSession.token_hash != actor.token_hash
        )
    )


def change_password(session: Session, actor: Actor, *, current: str, new: str) -> None:
    """Change the password and end every other session."""
    require_password(actor, current)
    require_strong(new, actor.user.email, actor.user.display_name)
    actor.user.password_hash = hash_password(new)
    end_other_sessions(session, actor)
    audit.record(session, "user.password_changed", actor_user_id=actor.user.id)


def set_password(session: Session, user: User, new: str) -> None:
    """For whoever proved in another way that the account is theirs. Ends all sessions."""
    user.password_hash = hash_password(new)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    audit.record(session, "user.password_reset", subject_type="user", subject_id=user.id)


def end_all_sessions(session: Session) -> None:
    session.execute(delete(UserSession))


def user_with_email(session: Session, email: str) -> User:
    user = _find_by_email(session, email)
    if user is None:
        raise NotFoundError("No account has this email.")
    return user


def reset_password(session: Session, *, email: str, new: str) -> None:
    """For administrators at the command line."""
    require_strong(new, email)
    set_password(session, user_with_email(session, email), new)


def purge_expired_sessions(session: Session, settings: Settings) -> int:
    now = utcnow()
    result = session.execute(
        delete(UserSession).where(
            or_(
                UserSession.expires_at <= now,
                UserSession.last_seen_at <= now - timedelta(days=settings.session_idle_days),
            )
        )
    )
    return result.rowcount if isinstance(result, CursorResult) else 0
