"""A second proof at sign-in: a code from an authenticator app, or a recovery code."""

import secrets
from dataclasses import dataclass
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from gradeorsell.core import totp
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.encryption import decrypt, encrypt, encrypt_again
from gradeorsell.core.errors import AppError
from gradeorsell.core.security import hash_token
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity.models import TwoFactor, User

ISSUER = "GradeOrSell"
RECOVERY_CODES = 10
_GROUPS, _GROUP_LENGTH = 4, 4
_RECOVERY_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
"""Without I, O, 0 and 1, which look alike on paper."""


class SecondFactorRequiredError(AppError):
    status = 401
    code = "second_factor_required"
    message = "The password is right. A code from the authenticator app is needed too."


class SecondFactorRejectedError(AppError):
    status = 401
    code = "second_factor_rejected"
    message = "The code is wrong, too old or already used."


class WrongCodeError(AppError):
    code = "wrong_code"
    message = "The code is wrong, too old or already used."


class TwoFactorOnError(AppError):
    status = 409
    code = "two_factor_on"
    message = "Two-step sign-in is already on."


class TwoFactorOffError(AppError):
    status = 409
    code = "two_factor_off"
    message = "Two-step sign-in is not on."


@dataclass(frozen=True)
class Setup:
    secret: str
    uri: str


def _find(session: Session, user_id: UUID) -> TwoFactor | None:
    """Locked, so that two simultaneous requests cannot use one code twice."""
    return session.scalar(select(TwoFactor).where(TwoFactor.user_id == user_id).with_for_update())


def _confirmed(session: Session, user_id: UUID) -> TwoFactor | None:
    found = _find(session, user_id)
    return found if found and found.confirmed_at else None


def recovery_codes_left(session: Session, user_id: UUID) -> int | None:
    """None when two-step sign-in is off."""
    found = session.get(TwoFactor, user_id)
    return len(found.recovery_code_hashes) if found and found.confirmed_at else None


def start_setup(session: Session, settings: Settings, user: User) -> Setup:
    """Make a new secret. Nothing changes at sign-in until a code proves that the app has it."""
    found = _find(session, user.id)
    if found and found.confirmed_at:
        raise TwoFactorOnError
    if found is None:
        found = TwoFactor(user_id=user.id)
        session.add(found)
    secret = totp.new_secret()
    found.encrypted_secret = encrypt(settings.secrets_key, secret)
    return Setup(secret, totp.setup_uri(secret, issuer=ISSUER, account=user.email))


def confirm(session: Session, settings: Settings, user: User, code: str) -> list[str]:
    """Turn it on. Returns the recovery codes, which cannot be shown again."""
    found = _find(session, user.id)
    if found is None:
        raise TwoFactorOffError
    if found.confirmed_at:
        raise TwoFactorOnError
    if not _use_app_code(settings, found, code):
        raise WrongCodeError
    found.confirmed_at = utcnow()
    audit.record(session, "user.two_factor_on", actor_user_id=user.id)
    return _replace_recovery_codes(found)


def renew_recovery_codes(session: Session, settings: Settings, user: User, code: str) -> list[str]:
    found = _prove(session, settings, user, code)
    audit.record(session, "user.recovery_codes_renewed", actor_user_id=user.id)
    return _replace_recovery_codes(found)


def turn_off(session: Session, settings: Settings, user: User, code: str) -> None:
    session.delete(_prove(session, settings, user, code))
    audit.record(session, "user.two_factor_off", actor_user_id=user.id)


def remove(session: Session, user: User) -> None:
    """For administrators at the command line, when the phone and the codes are lost."""
    found = _confirmed(session, user.id)
    if found is None:
        raise TwoFactorOffError
    session.delete(found)
    audit.record(session, "user.two_factor_removed", subject_type="user", subject_id=user.id)


def change_key(session: Session, old: SecretStr, new: SecretStr) -> None:
    """The apps of all users keep working after the server's key changed."""
    for found in session.scalars(select(TwoFactor)):
        found.encrypted_secret = encrypt_again(old, new, found.encrypted_secret)


def check_sign_in(session: Session, settings: Settings, user: User, code: str | None) -> None:
    """Call after the password was right."""
    found = _confirmed(session, user.id)
    if found is None:
        return
    if not code:
        raise SecondFactorRequiredError
    if not _use(session, settings, found, code):
        audit.record(session, "session.rejected", subject_type="user", subject_id=user.id)
        # The error below rolls the request back; this record must survive it.
        session.commit()
        raise SecondFactorRejectedError


def require_code(session: Session, settings: Settings, user: User, code: str | None) -> None:
    """For steps that need the second proof again, when the user has one."""
    found = _confirmed(session, user.id)
    if found is not None and not (code and _use(session, settings, found, code)):
        raise WrongCodeError


def _prove(session: Session, settings: Settings, user: User, code: str) -> TwoFactor:
    found = _confirmed(session, user.id)
    if found is None:
        raise TwoFactorOffError
    if not _use(session, settings, found, code):
        raise WrongCodeError
    return found


def _use(session: Session, settings: Settings, found: TwoFactor, code: str) -> bool:
    return _use_app_code(settings, found, code) or _use_recovery_code(session, found, code)


def _use_app_code(settings: Settings, found: TwoFactor, code: str) -> bool:
    digits = "".join(code.split())
    if len(digits) != totp.DIGITS:
        return False
    secret = decrypt(settings.secrets_key, found.encrypted_secret)
    step = totp.matching_step(secret, digits, utcnow())
    # Each code works once, so one that was seen over a shoulder is worthless.
    if step is None or step <= found.last_used_step:
        return False
    found.last_used_step = step
    return True


def _use_recovery_code(session: Session, found: TwoFactor, code: str) -> bool:
    code_hash = _hash_recovery_code(code)
    if code_hash not in found.recovery_code_hashes:
        return False
    found.recovery_code_hashes = [
        other for other in found.recovery_code_hashes if other != code_hash
    ]
    audit.record(session, "user.recovery_code_used", actor_user_id=found.user_id)
    return True


def _replace_recovery_codes(found: TwoFactor) -> list[str]:
    codes = [_new_recovery_code() for _ in range(RECOVERY_CODES)]
    found.recovery_code_hashes = [_hash_recovery_code(code) for code in codes]
    return codes


def _new_recovery_code() -> str:
    return "-".join(
        "".join(secrets.choice(_RECOVERY_LETTERS) for _ in range(_GROUP_LENGTH))
        for _ in range(_GROUPS)
    )


def _hash_recovery_code(code: str) -> str:
    # 80 random bits, so a fast hash is enough here too.
    return hash_token("".join(filter(str.isalnum, code)).upper())
