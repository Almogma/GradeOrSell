"""What the page's six grading cards bring with the PSA 9 price that includes sales under $50."""
import sys; sys.path.insert(0,'/home/user/audit/lab/grading')
from real import *
OP9={}
with session_scope() as db:
    cards=db.scalars(select(s.MarketCard).join(s.MarketCard.product).where(*collect.looked_at(today))).all()
    P=allp([c for c in cards if c.facts],.6); base=page(P)
    fix={'184/162':45,'211/182':20}
    for p in base:
        n=p.card.nine; v=fix.get(p.product.number)
        def upc(x): 
            from gradeorsell.modules.grading.fees import charge_for
            return max(D(0),charge_for(x,has_bulk=False).amount-charge_for(p.product.amount,has_bulk=False).amount)
        from gradeorsell.modules.grading.fees import charge_for
        cst=costs(False).of(charge_for(p.product.amount,has_bulk=False).amount)
        def j(c): o=judge(c,cst,upc,terms(.6),today); return o and (round(float(o.profit),2),o.caution)
        print(nm(p),'nine',n and float(n.value),'odds9',round(float(p.offer.odds.nine),2),'now',j(p.card), 'with',v,j(replace(p.card,nine=Price(D(v),5,True))) if v else '', 'raw+15%',j(replace(p.card,price=p.card.price*D('1.15'))))
    # break: cards that are 'sure', their 9 price rests on sales from 50 up although cheaper ones existed in April
    o=[p for p in P if isinstance(p.offer,Offer) and p.offer.caution is None]
    k=[p for p in o if p.card.nine and D(50)<=p.card.nine.value<75]; print('sure cards',len(o),'nine 50-75',len(k),'ten 50-75',sum(50<=p.ten.value<75 for p in o))
