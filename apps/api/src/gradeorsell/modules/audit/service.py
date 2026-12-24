from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.core.db import WORKSPACE_KEY
from gradeorsell.modules.audit.models import AuditLog


def record(
    session: Session,
    action: str,
    *,
    actor_user_id: UUID | None = None,
    subject_type: str | None = None,
    subject_id: UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Add an entry to the caller's transaction, so it exists only if the change does.

    Never put passwords, tokens or email addresses in `details`.
    """
    session.add(
        AuditLog(
            workspace_id=session.info.get(WORKSPACE_KEY),
            actor_user_id=actor_user_id,
            action=action,
            subject_type=subject_type,
            subject_id=subject_id,
            details=details or {},
        )
    )
