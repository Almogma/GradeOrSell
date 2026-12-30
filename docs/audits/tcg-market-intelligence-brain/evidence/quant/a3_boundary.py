"""Production signals.rank / appraise / choose at the edges."""
from datetime import date,timedelta; from decimal import Decimal as D; from dataclasses import replace
import math,traceback,psycopg
from gradeorsell.modules.intelligence import signals as S
from gradeorsell.modules.intelligence.outlook import past_range,MARKETS,HORIZONS,BANDS,_PAST
from gradeorsell.modules.intelligence.appraisal import appraise
from gradeorsell.modules.buying.rules import Terms
from gradeorsell.modules.grading.economics import Costs
T=date(2026,12,30)
def L(i,name='Pikachu',price='50',low='45',q='45',m='48',**k):
    return S.Listing(i,name,k.get('set','A'),k.get('rarity','R'),'Holo',D(price),None if low is None else D(low),k.get('rel',date(2020,1,1)),None if m is None else D(m),None if q is None else D(q))
def show(t,cards):
    try:
        r=S.rank(cards,T); print(f'{t}: n={len(r)}',[(s.key,round(s.score,2),{p:round(v,1) for p,v in s.parts.items()},s.unknown,s.comparable and round(s.comparable,2),s.jumped) for s in r[:3]])
    except Exception as e: print(t,'RAISES',type(e).__name__,e)
show('empty',[]); show('one card',[L(1)]); show('one card, nothing known',[L(1,q=None,m=None)])
show('4 equal cards',[L(i) for i in range(4)])
show('two cards, all but offers equal',[L(1,low='49'),L(2,low='40')])
show('low = 0',[L(1,low='0'),L(2)]); show('low 0.01',[L(1,low='0.01'),L(2)]); show('low none',[L(1,low=None),L(2)])
show('price exactly 20 / 2000 / 2000.01',[L(1,price='20',low='20'),L(2,price='2000',low='2000'),L(3,price='2000.01',low='2000')])
show('low exactly 1.1x / a cent above',[L(1,low='55'),L(2,low='55.01')])
show('month: +25% exactly / a cent above',[L(1,price='125',low='120',m='100'),L(2,price='125.01',low='120',m='100')])
show('quarter 0',[L(1,q='0'),L(2)])
show('month 0',[L(1,m='0'),L(2)]); show('quarter 0.0001',[L(1,q='0.0001'),*[L(i) for i in range(2,7)]])
show('negative price',[L(1,price='-5'),L(2)])
try: show('NaN low',[L(1,low='NaN'),L(2)])
except Exception as e: print(e)
show('released today',[L(1,rel=T),L(2)]); show('no name',[L(1,name=''),L(2,name=''),L(3,name='')])
print('appraise extremes')
terms=Terms(shipping=D(5),tax_rate=D('0.18'),tax_from=D(75)); costs=Costs(grading=D(0),selling_rate=D('0.1325'),selling_fixed=D('0.4'))
for p in ('0.01','20','69.99','70','70.01','250'):
    a=appraise(D(p),85,('pokemon','en'),52,costs,terms); print(p,a.cost,[round(x,2) for x in (a.net.low,a.net.middle,a.net.high)],'middle/cost',round(a.net.middle/a.cost,3))
for sc in (0,49.99,50,79.99,80,89.99,90,100): print(sc,past_range(('pokemon','en'),52,sc).middle,end=' | ')
print()
# monotone bands
for m in MARKETS:
  for h in HORIZONS:
    t=_PAST[m][h]
    for f in ('low','middle','high'):
        v=[getattr(x,f) for x in t]
        if v!=sorted(v,reverse=True): print('band not monotone',m,h,f,v)
print('jump of the usual net at the band border, $60 card, 52w:',[(m,round(appraise(D(60),90,m,52,costs,terms).net.middle-appraise(D(60),89.99,m,52,costs,terms).net.middle,2)) for m in MARKETS])
# rounding: float ties
import pandas as pd
d=pd.read_pickle('/home/user/audit/lab/quant/market.pkl')
num=lambda v: None if pd.isna(v) else D(str(v))
def run(x): return {s.key:s for s in S.rank([S.Listing(r.id,r.name,r.set,r.rarity,r.finish,D(str(r.price)),num(r.low),r.rel.date(),num(r.month),num(r.quarter)) for r in x.itertuples(index=False)],T)}
orig=S._percentiles
for mk,x in d.groupby('mk'):
    S._percentiles=orig; a=run(x); b=run(x.sample(frac=1,random_state=1)); S._percentiles=lambda v:orig([None if q is None else round(q,10) for q in v]); c=run(x)
    print(mk,'same cards in another order: max score change',max(abs(a[k].score-b[k].score) for k in a),'n',sum(a[k].score!=b[k].score for k in a),'| rounded to 1e-10 before ranking: max',round(max(abs(a[k].score-c[k].score) for k in a),3),'max part',round(max(abs(a[k].parts['comparables']-c[k].parts['comparables']) for k in a),3),'n',sum(abs(a[k].score-c[k].score)>1e-9 for k in a))
