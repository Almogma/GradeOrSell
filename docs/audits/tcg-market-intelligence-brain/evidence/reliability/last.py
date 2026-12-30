from datetime import timedelta
from sqlalchemy import text
from sqlalchemy.orm import Session
from gradeorsell import models
from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import get_engine
from gradeorsell.modules.intelligence import service
from gradeorsell.modules.price_updates.rules import is_due
now = utcnow()
with Session(get_engine()) as s:
    # ranked, then the source stops for 40 days
    s.execute(text("delete from market_records")); s.execute(text("insert into market_records select ranked_on-40, product_id, method, score, price from market_signals"))
    print("record after a 40 day outage:", service._records(s))
    s.rollback()
print("round due when the last one is stamped 5 days ahead (clock was wrong):", is_due(now + timedelta(days=5), 1, now))
