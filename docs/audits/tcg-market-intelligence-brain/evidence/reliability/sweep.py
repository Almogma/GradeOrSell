"""Ranks as if the source stopped now and N days went by. Each in a transaction that is rolled back."""
from datetime import timedelta
from sqlalchemy import select, func, text
from gradeorsell import models
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import get_engine
from sqlalchemy.orm import Session
from gradeorsell.modules.intelligence import ranking
from gradeorsell.modules.intelligence.models import MarketSignal as M
base = None
print("days  ranked  jumped  month0%  week0%  character_unknown  zero_char_change  rankcorr  top80_kept")
for n in (0, 3, 7, 14, 21, 30, 60, 91, 120):
    with Session(get_engine()) as s:
        ranking.refresh(s, get_settings(), utcnow() + timedelta(days=n)); s.flush()
        r = s.scalars(select(M)).all(); k = len(r)
        sc = {x.product_id: float(x.score) for x in r}
        base = base or sc
        both = [i for i in sc if i in base]
        def ranks(d): return {i: p for p, i in enumerate(sorted(both, key=lambda i: d[i]))}
        a, b = ranks(base), ranks(sc); m = len(both); rho = 1 - 6 * sum((a[i]-b[i])**2 for i in both) / (m*(m*m-1))
        top = {i for i in base if base[i] >= 80}
        print(f"{n:4} {k:7} {sum(x.jumped for x in r):7} {sum(x.month_ago==x.price for x in r)/k:8.0%} {sum(x.week_ago==x.price for x in r)/k:7.0%} {sum('character' in x.facts['unknown'] for x in r)/k:12.0%} {sum(x.facts['character_change'] in (0, 0.0) for x in r)/k:17.0%} {rho:14.3f} {sum(sc.get(i,0)>=80 for i in top)/len(top):8.0%}", "ranked_on", r[0].ranked_on if r else None)
        s.rollback()
