"""Production _pick/judge on real shared facts + raw prices of 2026-12-29. Share scenarios, page list, pool gem share."""
import sys,json,pickle
sys.path.insert(0,'/home/user/audit/lab/grading')
from decimal import Decimal as D
from datetime import date
from collections import Counter
from statistics import median
import gradeorsell.models
from dataclasses import replace
from sqlalchemy import select
from gradeorsell.core.db import session_scope
from gradeorsell.modules.buying import service as s, collect
from gradeorsell.modules.buying.rules import *
from gradeorsell.modules.grading.scenario import starting_costs
from gradeorsell.modules.intelligence import service as I
class Rt:
    def convert(self,a,b,c): return a
today=date(2026,12,30)
def costs(bulk): return s._costs(starting_costs("USD",lambda a:a).model_copy(update={"has_bulk":bulk}),Rt())
def terms(sh): return Terms(D(str(sh)),D('-0.99'),s.SHIPPING,s.TAX_RATE,s.TAX_FROM)
def allp(cards,sh,bulk=False): return [p for c in cards if (p:=s._pick(c,costs(bulk),terms(sh),today,0))]
def page(picks,budget=500):
    return I._grading(picks,I.Asked(budget=D(budget)))
def nm(p): return f"{p.product.name[:38]} [{p.product.number}] {p.product.language}"
if __name__=='__main__':
  with session_scope() as db:
    cards=db.scalars(select(s.MarketCard).join(s.MarketCard.product).where(*collect.looked_at(today))).all()
    withf=[c for c in cards if c.facts]
    print('cards',len(cards),'with facts',len(withf))
    for bulk in (False,True):
      print('=== bulk',bulk)
      for sh in (1,.6,.4,.25):
        P=allp(cards,sh,bulk); O=[p for p in P if isinstance(p.offer,Offer)]; sure=[p for p in O if p.offer.caution is None]
        pay=[p for p in sure if p.offer.profit>0]; 
        fit=[p for p in pay if p.offer.paid<=500]
        g50=[p for p in sure if p.offer.gain>=D('.5')]
        print('share',sh,'offers',len(O),'sure',len(sure),'gain>=50%',len(g50),'pay on avg',len(pay),'within 500',len(fit),'median profit of pay',round(float(median([p.offer.profit for p in pay])),2) if pay else None,'median rate',round(float(median([p.offer.rate for p in pay])),3) if pay else None)
    P=allp(cards,.6); base=page(P); O=[p for p in P if isinstance(p.offer,Offer)]
    print('cautions',Counter(p.offer.caution for p in O)); 
    print('ten rate median',median([float(p.offer.ten_rate) for p in O]))
    print('PAGE LIST'); 
    for p in base:
        o=p.offer; pr=p.product
        f=lambda x:round(float(x),2)
        print(nm(p),'| raw',f(p.card.price),'low',pr.low and f(pr.low),'ten',f(p.ten.value),'n',p.ten.sales,'nine',p.card.nine and (f(p.card.nine.value),p.card.nine.is_sure),'rate',f(o.ten_rate),'pop',p.graded,'p10',f(o.odds.ten),'need',None if o.needed is None else round(float(o.needed),3),'avg',f(o.profit),f(o.rate),'paid',f(o.paid),'if',f(o.if_ten),f(o.if_nine),f(o.if_lower),'growth',o and p.card.growth and f(p.card.growth))
    keep={x:[p.product.id for p in page(allp(cards,x))] for x in (1,.6,.4,.25)}
    ids=[p.product.id for p in base]
    for x in (1,.4,.25):
        q={p.product.id:p for p in allp(cards,x)}; print('page cards still paying at',x,sum(q[i].offer.profit>0 for i in ids),'of',len(ids),'avg profit',round(float(sum(q[i].offer.profit for i in ids)/len(ids)),2) if ids else '')
    # low above price
    lows=[p for p in O if p.offer.caution is None and p.offer.profit>0]
    print('all paying: low>mkt',sum(1 for p in lows if p.product.low and p.product.low>p.card.price),'low>1.1mkt',sum(1 for p in lows if p.product.low and p.product.low>p.card.price*I.NEAR),'low none',sum(1 for p in lows if p.product.low is None),'NEAR',I.NEAR)
    for p in lows:
        lw=p.product.low
        if lw and lw>p.card.price:
            c=replace(p.card,price=lw); print('  low>price',nm(p),float(p.card.price),float(lw),'avg',round(float(p.offer.profit),2))
    allo=[p for p in O if p.product.low]; print('offers with low>mkt',sum(p.product.low>p.card.price for p in allo),'>NEAR',sum(p.product.low>p.card.price*I.NEAR for p in allo),'of',len(allo))
    print('growth unknown among sure',sum(p.card.growth is None for p in O if p.offer.caution is None),'of',sum(p.offer.caution is None for p in O))
    nn=Counter(('none' if p.card.nine is None else 'sure' if p.card.nine.is_sure else 'unsure') for p in O if p.offer.caution is None); print('nine',nn)
    # attractive only by ten: gain>=50% yet average negative
    g=[p for p in O if p.offer.caution is None and p.offer.gain>=D('.5')]; print('gain>=50%, avg<=0:',sum(p.offer.profit<=0 for p in g),'of',len(g))
    est=[p for p in P if not isinstance(p.offer,Offer)]; print('estimates only with gain>=.5 shown in What to buy:',sum(p.offer.gain>=D('.5') for p in est),'of',len(est))
    print('needed vs assumed: sure cards needed is None',sum(p.offer.needed is None for p in O if p.offer.caution is None))
    m=[(float(p.offer.needed)/float(p.offer.ten_rate)) for p in lows]; print('needed/PSA rate among paying: ',sorted(round(x,2) for x in m))
    rows=[dict(name=nm(p),raw=float(p.card.price),ten=float(p.ten.value),nine=None if p.card.nine is None else float(p.card.nine.value),nine_ok=p.card.nine is not None and p.card.nine.is_sure,n=p.graded,t=p.card.graded.ten,n9=p.card.graded.nine,low=p.product.low and float(p.product.low),profit=float(p.offer.profit),paid=float(p.offer.paid),needed=float(p.offer.needed) if p.offer.needed is not None else None,onpage=p.product.id in ids,q=p.facts.quarter.get('10'),sold=[float(x.amount) for x in p.facts.sold['10']],soldd=[(x.day.isoformat(),float(x.amount)) for x in p.facts.sold['10']],new=p.card.growth and float(p.card.growth),grades=dict(p.card.graded.grades)) for p in lows]
    pickle.dump(rows,open('/home/user/audit/lab/grading/rows.pkl','wb'))
