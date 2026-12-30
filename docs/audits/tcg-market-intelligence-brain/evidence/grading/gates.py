import sys
sys.path.insert(0,'/home/user/audit/lab/grading')
from real import *
with session_scope() as db:
    C=[c for c in db.scalars(select(s.MarketCard).join(s.MarketCard.product).where(*collect.looked_at(today))).all() if c.facts]
    P=page(allp(C,.6)); by={c.product_id:c for c in C}
    for p in P:
        d=[x.day for x in p.facts.sold['10']]; print(nm(p),'sales of 10 in 90 days',p.facts.quarter.get('10'),'kept',len(d),'over days',(max(d)-min(d)).days,'newest',max(d),'needed',round(float(p.offer.needed),3),'assumed',round(float(p.offer.odds.ten),3),'PSA',round(float(p.offer.ten_rate),3),'cushion',round(float(p.offer.cushion),3))
    p=P[0]; c=by[p.product.id]; pr=c.product
    for what,kw in (('normal',{}),('cheapest offer 3x the price',dict(low=pr.amount*3)),('no offer at all',dict(low=None)),('raw sales a third of the price',dict(sold=pr.amount/3))):
        old={k:getattr(pr,k) for k in kw}
        with db.no_autoflush:
            for k,v in kw.items(): setattr(pr,k,v)
            q=s._pick(c,costs(False),terms(.6),today,0); sig=type('S',(),dict(product=pr,price=pr.amount,jumped=False))
            print(what,'| on grading list:',bool(page([q])),round(float(q.offer.profit),2),'| buying list _price_to_pay:',I._price_to_pay(sig))
            for k,v in old.items(): setattr(pr,k,v)
    db.rollback()
    S=[p for p in allp(C,.6) if isinstance(p.offer,Offer) and p.offer.caution is None]
    print('sure cards where grading at 60% beats selling raw at all: 11 told raw + page'); 
    # default /worth-buying (no cautions filter except unsure) and alert set
    A=[p for p in allp(C,.6) if p.offer.gain>=D('.5') and p.offer.caution!='unsure' and isinstance(p.offer,Offer)]; print('What to buy default list, checked cards',len(A),'negative average',sum(p.offer.profit<=0 for p in A)); 
    w=[p for p in S if p.offer.gain>=D('.5')]; w=sorted(w,key=lambda p:-p.offer.gain)[:5]
    for p in w: print(nm(p),'gain',round(float(p.offer.gain),2),'avg',round(float(p.offer.profit),2),'p10',round(float(p.offer.odds.ten),3))
