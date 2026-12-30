"""End to end on gos_quant: change rows, ranking.refresh, GET /market-intelligence, put everything back."""
import os,json,contextlib
assert 'gos_quant' in os.environ['GOS_DATABASE_URL']
import psycopg
from datetime import datetime,UTC
from fastapi.testclient import TestClient
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.main import create_app
from gradeorsell.modules.intelligence import ranking
NOW=datetime(2026,12,30,12,tzinfo=UTC)
db=psycopg.connect('postgresql://gos_owner:owner@localhost:5432/gos_quant',autocommit=True)
c=TestClient(create_app()); cred=dict(email='quant@example.com',password='correct horse battery')
if c.post('/api/v1/auth/register',json=dict(cred,display_name='q')).status_code!=201: assert c.post('/api/v1/auth/login',json=cred).status_code==200
def refresh():
    with session_scope() as s: return ranking.refresh(s,get_settings(),NOW)
def get(**k):
    r=c.get('/api/v1/market-intelligence',params={'budget':500,'risk':'balanced','weeks':'52',**k}); assert r.status_code==200,r.text[:300]; return r.json()
def state(ids,**k):
    d=get(**k); row={i:x for i,*x in db.execute("select product_id::text,score::float,jumped,facts->'parts',price::float from market_signals where product_id=any(%s::uuid[])",[list(ids)]).fetchall()}
    opp=[o['printing']['id'] for o in d['opportunities']]
    return {i:dict(score=row[i][0] if i in row else None,jumped=row[i][1] if i in row else None,parts=row[i][2] if i in row else None,list=opp.index(i)+1 if i in opp else None,basket=i in d['basket']['ids'],
        seen=next(({q:o[q] for q in('lowest_offer','month_change','unknown','comparable','character_change','others')} for o in d['opportunities']+d['chosen'] if o['printing']['id']==i),None)) for i in ids},d
@contextlib.contextmanager
def change(ids):
    ids=list(ids); a=db.execute("select id,amount,low,currency,seen_at,sold from price_products where id=any(%s::uuid[])",[ids]).fetchall()
    b=db.execute("select product_id,observed_at,amount,currency from price_snapshots where product_id=any(%s::uuid[])",[ids]).fetchall() if len(ids)<5000 else None
    try: yield
    finally:
        with db.cursor() as q:
            q.executemany("update price_products set amount=%s,low=%s,currency=%s,seen_at=%s,sold=%s where id=%s",[(*x[1:],x[0]) for x in a])
            if b is not None:
                q.execute("delete from price_snapshots where product_id=any(%s::uuid[])",[ids]); q.executemany("insert into price_snapshots values(%s,%s,%s,%s)",b)
def setp(i,amount=None,low=None,ago=()):
    if amount is not None: db.execute("update price_products set amount=%s where id=%s",[amount,i]); db.execute("insert into price_snapshots values(%s,'2026-12-29 21:00+00',%s,'USD') on conflict do nothing",[i,amount])
    if low is not None: db.execute("update price_products set low=%s where id=%s",[low,i])
    for day,v in ago: db.execute("delete from price_snapshots where product_id=%s and observed_at>=%s and observed_at<'2026-12-29 19:00+00'",[i,day]); db.execute("insert into price_snapshots values(%s,%s,%s,'USD') on conflict do nothing",[i,day,v])
