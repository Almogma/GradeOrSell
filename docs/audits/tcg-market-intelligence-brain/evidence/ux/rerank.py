import gradeorsell.models  # noqa
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.modules.intelligence import ranking
with session_scope() as s: print(ranking.refresh(s, get_settings(), utcnow()))
