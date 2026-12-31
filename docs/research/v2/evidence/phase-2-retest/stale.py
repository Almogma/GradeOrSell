"""The ranking of the application on the audit's copy of the market, with the clock going on and no new price."""
import gradeorsell.main, time
from datetime import timedelta
from sqlalchemy import select,func,text
from gradeorsell.core.db import session_scope
from gradeorsell.core.config import get_settings
from gradeorsell.modules.intelligence import ranking
from gradeorsell.modules.intelligence.models import *
from gradeorsell.modules.pricing.models import PriceProduct
with session_scope() as s: t0=s.scalar(select(func.max(PriceProduct.seen_at)))
print('newest price',t0)
for d in (0,3,4,30):
    a=time.time()
    with session_scope() as s:
        r=ranking.refresh(s,get_settings(),t0+timedelta(days=d,minutes=5))
        q=s.execute(select(MarketRanking.game_slug,MarketRanking.language,MarketRanking.ranked,MarketRanking.left_out).where(MarketRanking.ranked_on==(t0+timedelta(days=d,minutes=5)).date())).all()
        print('+',d,r,round(time.time()-a,1),'s','records',s.scalar(select(func.count()).select_from(MarketRecord)),[(x[0],x[1],x[2],x[3]) for x in q] if d in(0,4) else '')
