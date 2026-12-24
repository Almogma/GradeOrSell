"""Import every model, so that metadata is complete for migrations and relationships."""

from gradeorsell.core.db import Base
from gradeorsell.modules.audit.models import AuditLog
from gradeorsell.modules.collections.models import Collection
from gradeorsell.modules.identity.models import (
    User,
    UserPreferences,
    UserSession,
    Workspace,
    WorkspaceMember,
)
from gradeorsell.modules.system.models import JobRun

__all__ = [
    "AuditLog",
    "Base",
    "Collection",
    "JobRun",
    "User",
    "UserPreferences",
    "UserSession",
    "Workspace",
    "WorkspaceMember",
]
