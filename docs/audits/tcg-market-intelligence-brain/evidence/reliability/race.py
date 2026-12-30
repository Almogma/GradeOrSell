import threading
from gradeorsell import models
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.modules.intelligence import ranking
def go(n):
    try:
        with session_scope() as s: print(n, ranking.refresh(s, get_settings(), utcnow()))
    except Exception as e: print(n, type(e).__name__, str(e.orig)[:90] if hasattr(e, "orig") else e)
ts = [threading.Thread(target=go, args=(i,)) for i in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
