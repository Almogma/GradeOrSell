"""Rolled-back rankings: history missing, product gone, method changed, half stale; and who gets picked."""
from datetime import timedelta
from sqlalchemy import select, text, func
from sqlalchemy.orm import Session, joinedload
from gradeorsell import models
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import get_engine
from gradeorsell.modules.intelligence import ranking, service, signals
from gradeorsell.modules.intelligence.basket import PROFILES
from gradeorsell.modules.intelligence.models import MarketSignal as M, MarketRecord as R
now = utcnow()
def rows(s): s.expire_all(); return s.scalars(select(M).options(joinedload(M.product))).all()
def pickable(r): return {x.product_id for x in r if x.score >= 80 and service._price_to_pay(x) is not None}
with Session(get_engine()) as s:
    ranking.refresh(s, get_settings(), now); r = rows(s); jumped = {x.product_id for x in r if x.jumped}; normal = pickable(r)
    print("fresh: jumped", len(jumped), "pickable", len(normal), "jumped among pickable", len(normal & jumped)); s.rollback()
    ranking.refresh(s, get_settings(), now + timedelta(days=30)); r = rows(s)
    print("30 days outage: jumped flag", sum(x.jumped for x in r), "pickable that had the flag:", len(pickable(r) & jumped)); s.rollback()
    for days, name in ((29, "only the last 29 days of history"), (0, "no history at all")):
        s.execute(text("delete from price_snapshots where observed_at < :d"), {"d": now - timedelta(days=days)})
        ranking.refresh(s, get_settings(), now); r = rows(s)
        print(name, "-> ranked", len(r), "jumped", sum(x.jumped for x in r), "month unknown", sum(x.month_ago is None for x in r), "character unknown", sum("character" in x.facts["unknown"] for x in r), "pickable", len(pickable(r)), "of which really jumped", len(pickable(r) & jumped))
        s.rollback()
    # a method change in the middle of a month
    print("records now", s.execute(select(R.ranked_on, R.method, func.count()).group_by(R.ranked_on, R.method)).all())
    ranking.METHOD = 2; ranking.refresh(s, get_settings(), now)
    print("method 2, same month: signals", s.execute(select(M.method, func.count()).group_by(M.method)).all(), "records", s.execute(select(R.ranked_on, R.method, func.count()).group_by(R.ranked_on, R.method)).all())
    ranking.refresh(s, get_settings(), now + timedelta(days=5))
    print("next month: records", s.execute(select(R.ranked_on, R.method, func.count()).group_by(R.ranked_on, R.method)).all())
    s.execute(text("update market_records set ranked_on = ranked_on - 60")); print("shown side by side:", [(str(x.ranked_on), x.cards) for x in service._records(s)], "fields", list(service.Record.__dataclass_fields__))
    s.rollback()
