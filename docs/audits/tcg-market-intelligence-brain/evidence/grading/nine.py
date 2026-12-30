import sys; sys.path.insert(0,'/home/user/audit/lab/grading')
from real import *
with session_scope() as db:
    C=[c for c in db.scalars(select(s.MarketCard).join(s.MarketCard.product).where(*collect.looked_at(today))).all() if c.facts]
    for p in page(allp(C,.6)): o=p.offer.odds; print(nm(p),[round(float(x),2) for x in (o.ten,o.nine,o.lower)])
    for sh in (.55,.5): 
        q={p.product.id:p for p in allp(C,sh)}; O=[p for p in q.values() if isinstance(p.offer,Offer) and p.offer.caution is None and p.offer.profit>0]; ids=[p.product.id for p in page(allp(C,.6))]; print(sh,'pay of 301',len(O),'six avg',float(sum(q[i].offer.profit for i in ids)/6))
