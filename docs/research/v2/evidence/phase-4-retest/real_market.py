"""The engines on the whole real market of 2026-12-29, with the medians of OnePrice and the graded sales that were read."""
import json,time,sys
from collections import Counter
from dataclasses import replace
from decimal import Decimal as D
import gradeorsell.models
from sqlalchemy import select
from gradeorsell.core.db import session_scope
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.buying.models import MarketCard
from gradeorsell.modules.buying.own_share import own_share
from gradeorsell.modules.intelligence import ranking,service
from gradeorsell.modules.intelligence.assessment import Buyer,assess
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.graded_values import Medians,SoldRaw
from gradeorsell.modules.pricing.models import PriceProduct
now=utcnow(); S=get_settings()
with session_scope() as db:
    K=json.load(open('/tmp/op_second.json'))
    import inspect
    medians.store(db,'oneprice',{k:Medians(graded=(),ungraded=SoldRaw(value=D(v[0]),currency='USD',sales=v[1],days=v[2],source='oneprice') if v else None) for k,v in K.items()},'USD',now)
    if 'rank' in sys.argv:
        t=time.time(); print(ranking.refresh(db,S,now),round(time.time()-t),'s')
    db.commit()
    usual=buying.standard_costs(); buyer=Buyer(replace(buying.STANDARD,least_gain=D('-0.99')),usual,own_share([]))
    asked=service.Asked(D(500))
    t=time.time(); ranked=service._ranked(db,asked); found=assess(db,ranked,buyer,now); print('ranked',len(ranked),'assess seconds',round(time.time()-t,1))
    for g in ('pokemon','one-piece'):
        c=[x for x in found.values() if x.product.game_slug==g]
        print(g,len(c),'value',sum(x.valuation.value is not None for x in c),'eligible',sum(x.verdict.is_eligible for x in c),'deal>0',sum(bool(x.deal and x.deal.gap>0) for x in c),'pays',sum(bool(x.deal and x.deal.pays) for x in c),Counter(x.for_resale for x in c))
    ex=service.explore(list(found.values()),asked); print('explorer',len(ex.cards),dict(ex.closed),dict(ex.reasons),ex.basket.refused)
    allg=list(db.scalars(select(PriceProduct).join(MarketCard,MarketCard.product_id==PriceProduct.id).where(MarketCard.facts.is_not(None),PriceProduct.amount.is_not(None))))
    F=assess(db,allg,buyer,now); G=[x for x in F.values() if x.grading]
    print('with grades',len(F),'range',len(G),Counter(x.grading.verdict for x in G))
    P=[x for x in G if x.grading.verdict=='pays']
    print('caution of pays',Counter(x.pick.offer.caution for x in P),'growth unknown',sum(x.pick.card.growth is None for x in P),'release unknown',sum(x.pick.card.released_on is None for x in P))
    ch=Counter()
    for x in P:
        for n,a in x.grading.sensitivity: ch[n]+=a<=0
    print('pays, but not with one worse assumption (usual rest)',dict(ch))
    import datetime
    one=0;few=0
    for x in P:
        s=[y for y in x.pick.facts.sold.get('10',()) if (now.date()-y.day).days<=90]
        d=Counter(y.day for y in s)
        if s and max(d.values())>len(s)/2: one+=1
        few+=len(s)<5
    print('tens: more than half on one day',one,'under 5',few)
    json.dump([[str(x.product.id),x.product.name,float(x.product.amount),float(x.grading.careful.average),x.pick.offer.caution] for x in P],open('/tmp/pays.json','w'))
