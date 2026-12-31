"""One round of the shadow portfolios with the real cards of 2026-12-29 and invented later prices, and its results worked out again
from the stored rows by other code. Needs a scratch database that has been ranked today."""
import random,json
from collections import Counter,defaultdict
from datetime import timedelta
from decimal import Decimal as D
import gradeorsell.models
from sqlalchemy import select,text,create_engine
from sqlalchemy.exc import DBAPIError
from gradeorsell.core.db import session_scope
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.modules.intelligence import shadow_trading as T
from gradeorsell.modules.intelligence.models import *
from gradeorsell.modules.pricing.models import PriceProduct
S=get_settings(); now=utcnow(); R=random.Random(3); day=now.date()
def go(n):
    with session_scope() as db: r=T.run(db,S,n); db.commit(); return r
print(0,go(now)); print('again',go(now))
with session_scope() as db: ids=list(db.scalars(select(ShadowCandidate.product_id).where(ShadowCandidate.made_on==day)))
gone=set(R.sample(ids,40)); print('candidates',len(ids))
for d in (1,7,30):
    with session_scope() as db:
        for p in db.scalars(select(PriceProduct).where(PriceProduct.id.in_(ids))):
            if p.id in gone and d>1: continue
            f=D(str(round(R.lognormvariate(0,.03 if d==1 else .2),4))); p.amount=(p.amount*f).quantize(D('.01')); p.low=None if R.random()<.05 else (p.amount*D(str(round(R.uniform(.7,1.05),3)))).quantize(D('.01')); p.seen_at=now+timedelta(days=d)
        db.commit()
    print(d,go(now+timedelta(days=d)))
def landed(x): o=x+5; return o*D('1.18') if o>75 else o
def sale(x): return max(x*D('.95')*(1-D('.1325'))-D('5.4'),D(0))
with session_scope() as db:
    print('costs',db.get(ShadowRound,day).costs)
    C={c.product_id:c.facts for c in db.scalars(select(ShadowCandidate).where(ShadowCandidate.made_on==day))}
    M=defaultdict(dict)
    for m in db.scalars(select(ShadowMark)): M[m.days][m.product_id]=m
    P={(p.strategy,p.budget):p.cards for p in db.scalars(select(ShadowPortfolio))}
    bad=0;n=0;worst=0
    for r in db.scalars(select(ShadowResult)):
        if r.strategy=='benchmark':
            nets=[]
            for k,c in C.items():
                f=M[1][k].pay
                if f is None or f>D(c['pay'])*D('1.05'): continue
                paid=landed(max(D(c['pay']),f)); m=M[r.days][k].price; nets.append((sale(m) if m is not None else 0)/paid-1)
            net=sum(nets)/len(nets)
        else:
            left=r.budget; got=D(0); spent=D(0)
            for card in P[r.strategy,r.budget]:
                from uuid import UUID
                k=UUID(card['id']); f=M[1][k].pay; c=C[k]
                if f is None or f>D(c['pay'])*D('1.05'): continue
                paid=landed(max(D(c['pay']),f))
                if paid>left: continue
                left-=paid; spent+=paid; m=M[r.days][k].price; got+=sale(m) if m is not None else 0
            net=(left+got)/r.budget-1
        n+=1; e=abs(net-r.net); worst=max(worst,e); bad+=e>D('.000002')
    print('results',n,'different',bad,'largest difference',worst, Counter(r.strategy for r in db.scalars(select(ShadowResult))))
    for s in ('long_term','heat','random','benchmark','diversified','undervalued','grading','grading_open'):
        print(s,[ (len(P.get((s,b),[])),str(sum(D(c['cost']) for c in P.get((s,b),[])))) for b in (D(50),D(500),D(5000))])
for q in ('update shadow_results set net=1','delete from shadow_marks','truncate shadow_results','delete from shadow_rounds','update shadow_portfolios set is_replay=false','alter table shadow_results disable trigger all'):
    try:
        with session_scope() as db: x=db.execute(text(q)); print('ALLOWED',q,x.rowcount); db.rollback()
    except DBAPIError as e: print('refused',q,'|',str(e.orig).splitlines()[0])
