"""Rank the lab market as of 2026-12-30 and print what the page would recommend."""
import json
from datetime import datetime,UTC
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy import text
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.main import create_app
from gradeorsell.modules.intelligence import ranking
with session_scope() as s:
    s.execute(text("insert into exchange_rates(currency,rate_date,per_euro) values ('USD','2026-12-29',1.05),('ILS','2026-12-29',3.8) on conflict do nothing")) if s.scalar(text("select to_regclass('exchange_rates')")) else None
with session_scope() as s: print(ranking.refresh(s,get_settings(),datetime(2026,12,30,12,tzinfo=UTC)))
c=TestClient(create_app())
r=c.post('/api/v1/auth/register',json=dict(email='lab@example.com',password='correct horse battery',display_name='lab'))
if r.status_code!=201: r=c.post('/api/v1/auth/login',json=dict(email='lab@example.com',password='correct horse battery')); print(r.status_code)
out={}
for b in (20,50,100,250,500,1000,2500,5000,10000):
  for risk in ('conservative','balanced','aggressive'):
    for w in ('13','26','52'):
      x=c.get('/api/v1/market-intelligence',params=dict(budget=b,risk=risk,weeks=w))
      if x.status_code!=200: print(x.status_code,x.text[:300]); raise SystemExit
      out[f'{b}/{risk}/{w}']=x.json()
json.dump(out,open('/home/user/audit/lab/look.json','w'))
for k,d in out.items():
  if k.endswith('52') : print(k,len(d['chosen']),'cost',d['basket']['cost'][:7],'net',[d['basket']['net'][q][:7] for q in ('low','middle','high')],'fit',d['fitting'])
d=out['500/balanced/52']
for part in('chosen','opportunities'):
  print(part)
  for o in d[part]: print(' ',o['score'],o['printing']['name'],'|',o['printing']['version'],'|',o['printing']['set_name'],o['price'][:7],'low',o['lowest_offer'],'cost',o['cost'][:6],'comp',o['comparable'] and o['comparable'][:6],o['unknown'])
print('grading',[(g['printing']['name'],g['price'][:6],g['graded']['average'][:6]) for g in d['grading']])
