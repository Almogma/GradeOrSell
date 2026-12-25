from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import StreamingResponse

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.core.storage import ObjectStorage, get_storage
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity import service as identity
from gradeorsell.modules.identity import two_factor
from gradeorsell.modules.identity.api import clear_cookie
from gradeorsell.modules.identity.two_factor_api import CODES_PER_USER, Code, PasswordProof
from gradeorsell.modules.own_data import service

router = APIRouter(prefix="/me", tags=["identity"])

# Each one reads everything the user has.
DOWNLOADS_PER_USER = Limit("own-data-user", 5, 3600)


class DeleteAccount(PasswordProof):
    code: Code | None = None
    """For accounts with two-step sign-in."""


@router.get(
    "/data",
    response_class=StreamingResponse,
    responses={200: {"content": {"application/zip": {}}}},
)
def download_own_data(
    actor: CurrentActor,
    db: Db,
    redis: RedisClient,
    storage: Annotated[ObjectStorage, Depends(get_storage)],
) -> StreamingResponse:
    """Every record and photo of the account, as one ZIP file."""
    enforce(redis, DOWNLOADS_PER_USER, str(actor.user.id))
    audit.record(db, "user.data_downloaded", actor_user_id=actor.user.id)
    return StreamingResponse(
        service.download(actor, storage),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="gradeorsell-data.zip"'},
    )


@router.post("/delete", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    body: DeleteAccount,
    response: Response,
    actor: CurrentActor,
    db: Db,
    settings: Config,
    redis: RedisClient,
) -> None:
    """Delete the account with everything in it. This cannot be undone."""
    enforce(redis, CODES_PER_USER, str(actor.user.id))
    identity.require_password(actor, body.password.get_secret_value())
    two_factor.require_code(
        db, settings, actor.user, body.code.get_secret_value() if body.code else None
    )
    service.delete_account(db, actor)
    clear_cookie(response, settings)
