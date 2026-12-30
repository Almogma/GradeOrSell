import resource, time
from sqlalchemy.orm import Session
from gradeorsell import models
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import get_engine
from gradeorsell.modules.intelligence import ranking
with Session(get_engine()) as s:
    a = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss; t = time.time()
    print(ranking.refresh(s, get_settings(), utcnow()), round(time.time() - t, 1), "s", a // 1024, "->", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, "MB"); s.rollback()
