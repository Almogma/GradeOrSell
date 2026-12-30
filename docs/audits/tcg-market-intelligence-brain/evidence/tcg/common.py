import json,re,sys,pickle
from pathlib import Path
from decimal import Decimal
from datetime import date,timedelta
import pandas as pd, numpy as np
from gradeorsell.modules.intelligence.signals import *
from gradeorsell.modules.intelligence.signals import _usual_prices,_can_be_ranked
D=Path('/home/user/audit/data'); C={3:'PKM-EN',68:'OP-EN',85:'PKM-JA'}
def money(v): return None if v is None or pd.isna(v) or v<=0 else Decimal(str(round(float(v),2)))
def cards():
    p=Path('/tmp/tc_cards.pkl')
    if p.exists(): return pd.read_pickle(p)
    rows=[]
    for c in C:
        L=json.loads((D/'lists'/f'{c}.json').read_text()); g={x['groupId']:x for x in L['groups']}
        for i in L['products']:
            d={e['name']:e['value'] for e in i.get('extendedData',[])}; G=g[i['groupId']]
            rows.append(dict(pid=i['productId'],name=i['name'],set=G['name'],rel=G['publishedOn'][:10],number=d.get('Number',''),rarity=d.get('Rarity',''),ct=d.get('Card Type') or d.get('CardType') or '',stage=d.get('Stage',''),hp=d.get('HP','')))
    df=pd.DataFrame(rows).drop_duplicates('pid').set_index('pid'); df=df[(df.number!='')|(df.rarity!='')]; df.to_pickle(p); return df
def day(d): return pd.read_parquet(D/'days'/f'{d}.parquet').assign(key=lambda x:x.pid.astype(str)+':'+x.fin).drop_duplicates('key').set_index('key')
def frame(T='2026-12-29'):
    T=date.fromisoformat(T); n=day(T).join(cards(),on='pid',how='inner')
    m=day(T-timedelta(28)).mkt; q=day(T-timedelta(91)).mkt
    n['month']=m.reindex(n.index); n['quarter']=q.reindex(n.index); return n[n.mkt>=5]
def listings(f): return [Listing(r.Index,r.name_,r.set,r.rarity,r.fin,money(r.mkt),money(r.low),date.fromisoformat(r.rel),money(r.month),money(r.quarter)) for r in f.rename(columns={'name':'name_'}).itertuples()]
def ranked(T='2026-12-29'):
    f=frame(T); out=[]
    for c,x in f.groupby('cat'):
        for s in rank(listings(x),date.fromisoformat(T)):
            out.append(dict(key=s.key,score=s.score,char=s.character,others=s.others,chg=s.character_change,comp=s.comparable and float(s.comparable),peers=s.peers,jumped=s.jumped,unknown=','.join(s.unknown),**{'p_'+k:v for k,v in s.parts.items()}))
    return pd.DataFrame(out).set_index('key').join(f)
