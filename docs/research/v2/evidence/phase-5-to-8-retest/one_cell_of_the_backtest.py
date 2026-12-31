"""The money of the backtest counted again with own code, straight from the downloaded files: ten cards by the score, 13 weeks."""
import sys,math,csv,random; sys.path.insert(0,'/home/user/GradeOrSell/scripts/research')
from pathlib import Path; from collections import defaultdict
import pandas as pd, panel as P
from concurrent.futures import ProcessPoolExecutor
D=Path(sys.argv[1]); random.seed(1)
def main():
    p=P.Panel(D); files=sorted((D/'days').glob('*.parquet')); names=[f.stem for f in files]
    # prices read again, not by the panel
    price,offer=[],[]
    for f in files:
        t=pd.read_parquet(f); a,b={},{}
        for pid,fin,m,l in zip(t.pid,t.fin,t.mkt,t.low):
            k=f'{pid}:{fin}'
            if k in a or k in b: continue
            if m==m and m>0: a[k]=m
            if l==l: b[k]=l
        price.append(a); offer.append(b)
    def low(i,k):
        for j in (i,i-1,i-2):
            if k in offer[j]: return offer[j][k]
    tasks=[]
    for i in range(P.QUARTER,len(p.days)-14):
        w=P.week_of(p,i)
        tasks+=[(p.days[i],c,x) for c,x in w.groupby('cat') if c in (3,68)]
    with ProcessPoolExecutor(2) as pool: found=[x for x in pool.map(P._ranked,tasks) if len(x)]
    out=defaultdict(list); dearer=0
    for x in found:
        day=x.day.iloc[0]; i=names.index(f'{day:%Y-%m-%d}'); m=x.market.iloc[0]
        rows=[(r.score,random.random(),r.key,r.whom) for r in x.itertuples() if not r.jumped]
        if len(rows)<100: continue
        seen=set(); sets=defaultdict(int); ten=[]
        for s,_,k,who in sorted(rows,reverse=True):
            if who in seen: continue
            seen.add(who); st=p.cards.at[k,'set']; sets[st]+=1
            if sets[st]<=3: ten.append(k)
            if len(ten)==10: break
        nets=[]
        for k in ten:
            now,then,l=price[i][k] if k in price[i] else None,price[i+1].get(k),low(i+1,k)
            if now is None or then is None or l is None or max(then,l)>now*1.05: continue
            order=max(now,then,l)+5; paid=order*1.18 if order>75 else order
            sold=price[i+14].get(k); got=max(sold*.95*.8675-.4-float(P_POST),0) if sold else 0
            nets.append(got/paid-1)
        if nets: out[m].append(sum(nets)/len(nets))
    for m,v in out.items(): print(P.MARKETS[m],len(v),'days, net',round(sum(v)/len(v),4))
from gradeorsell.modules.intelligence.trading import POSTAGE as P_POST
if __name__=='__main__': main()
