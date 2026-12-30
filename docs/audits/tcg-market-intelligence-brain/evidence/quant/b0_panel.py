"""Weekly scores for all weeks (independent implementation) and prices, cached."""
import sys,json; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
D=Path('/home/user/audit/data'); MK={3:'pokemon en',68:'one-piece en',85:'pokemon ja'}
rows=[]
for c in MK:
    L=json.loads((D/f'lists/{c}.json').read_text()); G={g['groupId']:g for g in L['groups']}
    for x in L['products']:
        e={i['name']:i['value'] for i in x.get('extendedData',[])}; g=G[x['groupId']]
        if e.get('Number') or e.get('Rarity'): rows.append((x['productId'],MK[c],x['name'],g['name'],pd.Timestamp(g['publishedOn'][:10]),e.get('Number',''),e.get('Rarity','')))
C=pd.DataFrame(rows,columns=['pid','mk','name','set','rel','number','rarity']).drop_duplicates('pid').set_index('pid')
F=[]
for f in sorted((D/'days').glob('*.parquet')):
    x=pd.read_parquet(f); x=x[x.pid.isin(C.index)]; x['day']=pd.Timestamp(f.stem); F.append(x)
F=pd.concat(F); F['id']=F.pid.astype(str)+':'+F.fin
piv=lambda v:F.pivot_table(index='day',columns='id',values=v,aggfunc='first')
mkt=piv('mkt'); mkt=mkt.where(mkt>0); raw=mkt; mkt=mkt.ffill(limit=2); low=piv('low').reindex(columns=mkt.columns).ffill(limit=2); mid=piv('mid').reindex(columns=mkt.columns).ffill(limit=2)
cards=F.drop_duplicates('id')[['id','pid','fin']].join(C,on='pid').set_index('id').reindex(mkt.columns).rename(columns={'fin':'finish'})
cards['whom']=cards.name.map(who); cards['ver']=cards.name.map(ver)
def one(i):
    d=cards.assign(price=mkt.iloc[i],low=low.iloc[i],month=mkt.iloc[i-4],quarter=mkt.iloc[i-13],week=mkt.iloc[i-1]); d=d[d.price>=5].reset_index(names='id')
    r=score(d,today=mkt.index[i]); r['day']=mkt.index[i]; r['t']=i
    return r[['id','t','day','mk','whom','set','rarity','price','low','score','mean_','unknown','jumped','month','quarter',*P,*RAW.values()]]
if __name__=='__main__':
    with ProcessPoolExecutor(4) as p: S=pd.concat(p.map(one,range(13,len(mkt)),chunksize=4),ignore_index=True)
    S.to_pickle('/home/user/audit/lab/quant/scores.pkl'); pd.to_pickle(dict(mkt=mkt,low=low,mid=mid,cards=cards,raw=raw),'/home/user/audit/lab/quant/panel.pkl'); print(len(S),S.day.min(),S.day.max(),S.groupby('mk').id.nunique())
