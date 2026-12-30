import pandas as pd; from datetime import date; from decimal import Decimal as D
from gradeorsell.modules.intelligence import signals as S
d=pd.read_pickle('/home/user/audit/lab/quant/market.pkl'); num=lambda v: None if pd.isna(v) else D(str(v))
def run(x): return {s.key:s.score for s in S.rank([S.Listing(r.id,r.name,r.set,r.rarity,r.finish,D(str(r.price)),num(r.low),r.rel.date(),num(r.month),num(r.quarter)) for r in x.itertuples(index=False)],date(2026,12,30))}
for mk,x in d.groupby('mk'):
    a=run(x); m=[];b8=[];b9=[]
    for k in range(10): b=run(x.sample(frac=1,random_state=k)); m.append(max(abs(a[i]-b[i]) for i in a)); b8.append(sum((a[i]>=80)!=(b[i]>=80) for i in a)); b9.append(sum((a[i]>=90)!=(b[i]>=90) for i in a))
    print(mk,'10 orders: max change',round(max(m),2),'cards that cross 80',max(b8),'cross 90',max(b9))
