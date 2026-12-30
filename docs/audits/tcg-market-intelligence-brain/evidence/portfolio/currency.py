"""The API on my own copy of the database, in shekel, euro, yen with awkward rates and awkward budgets."""
import json,random,sys,time
from fastapi.testclient import TestClient
from sqlalchemy import text
from gradeorsell.core.db import session_scope
from gradeorsell.main import create_app
import sqlalchemy as sa
own=sa.create_engine('postgresql+psycopg://gos_owner:owner@localhost/po_test_lab')
c=TestClient(create_app())
r=c.post('/api/v1/auth/register',json=dict(email='po@example.com',password='correct horse battery',display_name='po'))
if r.status_code!=201: r=c.post('/api/v1/auth/login',json=dict(email='po@example.com',password='correct horse battery'))
print(r.status_code)
rnd=random.Random(5); t=time.time(); n=0
for cur,usd,per in [('JPY','1.0837','183.777'),('ILS','1.1111','3.33337')]:
    with own.begin() as s:
        s.execute(text("delete from exchange_rates"))
        s.execute(text("insert into exchange_rates(currency,rate_date,per_euro) values ('USD','2026-12-29',:u)"),dict(u=usd))
        if cur!='EUR': s.execute(text("insert into exchange_rates(currency,rate_date,per_euro) values (:c,'2026-12-29',:u)"),dict(c=cur,u=per))
    r=c.patch('/api/v1/auth/me/preferences',json={'currency':cur}); r=c.patch('/api/v1/me/preferences',json={'currency':cur}) if r.status_code==404 else r; assert r.status_code==200,r.text
    out={}
    rate=float(per)/float(usd)
    B=[20,50,100,250,500,1000,2500,5000,10000]+[round(rnd.uniform(25,12000)*rate,2) for _ in range(12)]
    for b in [x for x in B if x<=1000000]:
        for risk in('conservative','balanced','aggressive'):
            x=c.get('/api/v1/market-intelligence',params=dict(budget=b,risk=risk,weeks='52')); assert x.status_code==200,x.text; n+=1
            d=x.json(); assert d['currency']==cur; out[f'{b}/{risk}/52']=d
    from decimal import Decimal as D
    rr=(D(per)/D(usd)).quantize(D('0.0001'))
    f=f'/home/user/audit/lab/portfolio/cur_{cur}_{usd}.json'; json.dump(out,open(f,'w')); print(f,rr,n,round(time.time()-t))
