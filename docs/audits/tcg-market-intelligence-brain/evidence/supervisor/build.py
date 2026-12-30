"""Fill gos_lab from the downloaded lists/days, through the app's own parser and storage."""
import json,sys,gzip
from datetime import date,datetime,time,UTC,timedelta
from pathlib import Path
from decimal import Decimal
import pandas as pd
from sqlalchemy import select,text,insert
from gradeorsell.core.db import session_scope
from gradeorsell import models
from gradeorsell.modules.marketplaces import tcgcsv
from gradeorsell.modules.marketplaces.provider import PastPrices,Quote
from gradeorsell.modules.pricing.sync import save
from gradeorsell.modules.pricing.history import save_past
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.buying import collect
from gradeorsell.modules.buying.models import MarketCard,MarketSet
from gradeorsell.modules.graded_sales.source import Listed
D=Path('/home/user/audit/data')
latest=pd.read_parquet(D/'days'/f'{sys.argv[1]}.parquet')
now=datetime.combine(date.fromisoformat(sys.argv[1]),time(20,30),UTC)
f=lambda v: None if pd.isna(v) else float(v)
for cat in tcgcsv.CATEGORIES:
    p=D/'lists'/f'{cat.id}.json'
    if not p.exists(): continue
    L=json.loads(p.read_text()); prods={}
    for x in L['products']: prods.setdefault(x['groupId'],[]).append(x)
    pr={g:x for g,x in latest[latest['cat']==cat.id].groupby('grp')}
    n=0
    with session_scope() as s:
        for g in L['groups']:
            if g['groupId'] not in pr: continue
            prices=[dict(productId=r.pid,subTypeName=r.fin,marketPrice=f(r.mkt),lowPrice=f(r.low)) for r in pr[g['groupId']].itertuples()]
            n+=save(s,'tcgcsv',tcgcsv.parse_group(cat,g,prods.get(g['groupId'],[]),prices),seen_at=now)
    print(cat.game,cat.language,n,flush=True)
for file in sorted((D/'days').glob('*.parquet'))[-60:-1]:
    d=date.fromisoformat(file.stem); x=pd.read_parquet(file)
    q={f'{r.pid}:{r.fin}':(Quote(Decimal(str(r.mkt)),'USD',None) if not pd.isna(r.mkt) and r.mkt else None) for r in x.itertuples()}
    with session_scope() as s: save_past(s,'tcgcsv',PastPrices(datetime.combine(d,time(20),UTC),q))
# graded facts kept by the project (shared data, no collection)
rows=[];sets=[];mode=None
for line in gzip.open('/mnt/project-files/what-to-buy/tools/market.sql.gz','rt'):
    if line.startswith('COPY public.market_cards'): mode='c';continue
    if line.startswith('COPY public.market_sets'): mode='s';continue
    if line.startswith('\\.'): mode=None
    if mode=='c': rows.append(line.rstrip('\n').split('\t'))
    if mode=='s': sets.append(line.rstrip('\n').split('\t'))
un=lambda v: None if v=='\\N' else json.loads(v.replace('\\\\','\\'))
entries={}
for r in rows:
    e=un(r[2]); entries.setdefault((e['language'],e['set_name']),{})[e['external_id']]=(e,r)
with session_scope() as s:
    c=k=0
    for g,l,name,key,read in sets:
        if key=='\\N': continue
        products=s.scalars(select(PriceProduct).where(PriceProduct.game_slug==g,PriceProduct.language==l,PriceProduct.set_name==name,PriceProduct.kind=='card')).all()
        kt=set(key.split('-'))
        def sc(d):
            u=set(next(iter(d.values()))[0]['url'].split('/')[-1].split('-')); return len(kt&u)/len(kt|{w for w in u if w in ('one','piece','pokemon')})
        cand=sorted(((sc(d),sn,d) for (lang,sn),d in entries.items() if lang==l),key=lambda t:-t[0])
        if not cand or cand[0][0]<.6: print('no group',name,cand[:1] and cand[0][:2]); continue
        pool=list(cand[0][2].values())
        listed=[Listed(**v[0]) for v in pool]
        by={v[0]['external_id']:v for v in pool}
        for pid,e in collect.matches(products,listed).items():
            v=by[e.external_id]
            s.merge(MarketCard(product_id=pid,provider='assetra',entry=v[0],ten_estimate=None if v[1][3]=='\\N' else Decimal(v[1][3]),facts=un(v[1][4]),checked_at=None if v[1][5]=='\\N' else datetime.fromisoformat(v[1][5]+':00'))); c+=1; k+=v[1][4]!='\\N'
    print('graded',c,'with facts',k,'of',len(rows),sum(r[4]!='\\N' for r in rows))
