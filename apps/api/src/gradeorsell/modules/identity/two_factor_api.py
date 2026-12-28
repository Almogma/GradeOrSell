from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, SecretStr

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient
from gradeorsell.core.queue import Enqueue, get_queue
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.modules.identity import notices, service, two_factor

router = APIRouter(prefix="/me/two-factor", tags=["identity"])

# Guessing needs the password first. At this rate, a year of trying gives about one hit.
CODES_PER_USER = Limit("code-user", 10, 900)

Code = Annotated[SecretStr, Field(min_length=6, max_length=40)]


class TwoFactorState(BaseModel):
    is_on: bool
    recovery_codes_left: int


class PasswordProof(BaseModel):
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class Confirmation(BaseModel):
    code: Code


class PasswordAndCode(PasswordProof):
    code: Code
    """From the app, or a recovery code."""


class TwoFactorSetup(BaseModel):
    secret: str
    uri: str


class RecoveryCodes(BaseModel):
    recovery_codes: list[str]
    """Shown once. Only their hashes are stored."""


@router.get("")
def state(actor: CurrentActor, db: Db) -> TwoFactorState:
    left = two_factor.recovery_codes_left(db, actor.user.id)
    return TwoFactorState(is_on=left is not None, recovery_codes_left=left or 0)


@router.post("/setup")
def start_setup(
    body: PasswordProof, actor: CurrentActor, db: Db, settings: Config, redis: RedisClient
) -> TwoFactorSetup:
    """Start, or start again. Sign-in stays as it was until `/confirm`."""
    enforce(redis, CODES_PER_USER, str(actor.user.id))
    service.require_password(actor, body.password.get_secret_value())
    started = two_factor.start_setup(db, settings, actor.user)
    return TwoFactorSetup(secret=started.secret, uri=started.uri)


@router.post("/confirm")
def confirm(
    body: Confirmation, actor: CurrentActor, db: Db, settings: Config, redis: RedisClient
) -> RecoveryCodes:
    """Turn it on with a first code, and end every other session."""
    enforce(redis, CODES_PER_USER, str(actor.user.id))
    codes = two_factor.confirm(db, settings, actor.user, body.code.get_secret_value())
    service.end_other_sessions(db, actor)
    return RecoveryCodes(recovery_codes=codes)


@router.post("/recovery-codes")
def renew_recovery_codes(
    body: PasswordAndCode, actor: CurrentActor, db: Db, settings: Config, redis: RedisClient
) -> RecoveryCodes:
    """New codes. The old ones stop working."""
    enforce(redis, CODES_PER_USER, str(actor.user.id))
    service.require_password(actor, body.password.get_secret_value())
    return RecoveryCodes(
        recovery_codes=two_factor.renew_recovery_codes(
            db, settings, actor.user, body.code.get_secret_value()
        )
    )


@router.post("/turn-off", status_code=status.HTTP_204_NO_CONTENT)
def turn_off(
    body: PasswordAndCode,
    actor: CurrentActor,
    db: Db,
    settings: Config,
    redis: RedisClient,
    enqueue: Annotated[Enqueue, Depends(get_queue)],
) -> None:
    enforce(redis, CODES_PER_USER, str(actor.user.id))
    service.require_password(actor, body.password.get_secret_value())
    two_factor.turn_off(db, settings, actor.user, body.code.get_secret_value())
    notices.announce(enqueue, settings, actor.user.id, "two_factor_off")
