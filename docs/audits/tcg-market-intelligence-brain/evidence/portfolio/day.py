"""One day of small price moves: a third of the prices change by about 2%; the whole ranking is made again."""
import random,pickle,gradeorsell.main
from datetime import datetime,UTC
from common import *
from gradeorsell.modules.intelligence import ranking as R, signals as G
from gradeorsell.modules.pricing import history
from gradeorsell.modules.intelligence.outlook import MARKETS,DEAREST
now=datetime(2026,12,30,12,tzinfo=UTC); L=[]
with session_scope() as s:
    for m in MARKETS:
        P=R._products(s,'tcgcsv',m); e=history.earlier_prices(s,P,[7,30,91],now)
        L.append((m,[R._listing(p,e.get(p.id,{})) for p in P],{p.id:p.sold is not None and p.is_above_sales for p in P}))
def cards(ls,risk,w=52):
    out=[]
    for (m,_,ab),l in zip(L,ls):
        by={x.key:x for x in l}
        for g in G.rank(l,now.date()):
            x=by[g.key]; p=PROFILES[risk]
            if g.score<p.least_score or g.jumped or x.low>x.price*G.NEAR or ab[g.key] or max(x.price,x.low)>DEAREST: continue
            a=appraise(max(x.price,x.low),round(g.score,2),m,w,COSTS,TERMS)
            c=Candidate(g.key,round(g.score,2),a.cost,a.net,g.character,x.set_name,m,4-len(g.unknown))
            if is_worth(c,p): out.append(c)
    return out
base=[l for _,l,_ in L]; rnd=random.Random(3)
from dataclasses import replace
def noisy(q,sd):
    return [[replace(x,price=(x.price*D(str(round(1+rnd.gauss(0,sd),4)))).quantize(D('0.01'))) if rnd.random()<q else x for x in l] for l in base]
runs=[noisy(1/3,.02) for _ in range(5)]
for risk in PROFILES:
    b0=cards(base,risk); bs=[cards(r,risk) for r in runs]
    for B in(100,500,1000,2500):
        k=lambda l:{c.key for c in choose(l,D(B),PROFILES[risk]).cards}
        a=k(b0); same=[len(a&k(x))/max(1,len(a)) for x in bs]; print(risk,B,len(a),'of these still chosen after a day of small moves: ',[f'{x:.0%}' for x in same])
