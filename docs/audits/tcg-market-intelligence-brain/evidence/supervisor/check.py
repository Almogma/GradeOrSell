"""The supervisor's own look at the most serious claims, on the lab copy of the real market."""
import json,re,sys
import gradeorsell.models
from datetime import date
from decimal import Decimal as D
from pathlib import Path
from collections import Counter
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import contains_eager
from gradeorsell.core.db import session_scope
from gradeorsell.core.config import get_settings
from gradeorsell.modules.intelligence.models import MarketSignal
from gradeorsell.modules.intelligence.service import _price_to_pay
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.buying.service import _pick,UsualDollars
from gradeorsell.modules.buying.models import MarketCard
from gradeorsell.modules.buying.rules import Terms,Offer
from gradeorsell.modules.grading.economics import Costs
data=Path('/home/user/audit/data/days')
y=pd.read_parquet(data/'2025-12-30.parquet'); y=y[y.mkt.notna()]; ago=set(y.pid.astype(str)+':'+y.fin)
with session_scope() as s:
    sig=s.scalars(select(MarketSignal).join(MarketSignal.product).options(contains_eager(MarketSignal.product))).all()
    op=sorted([x for x in sig if x.product.game_slug=='one-piece'],key=lambda x:-x.score)
    don=[x for x in op if x.product.name.startswith('DON!!')]
    print('OP ranked',len(op),'DON',len(don),'characters of DON',Counter(x.character for x in don).most_common(3))
    top=op[:round(len(op)*.1)]; print('top tenth',len(top),'DON',sum(x in don for x in top),'top20',sum(x in don for x in op[:20]))
    young=[x for x in op if x.product.external_id not in ago]
    print('no price a year ago',len(young),'promo group',sum(x.product.set_name=='One Piece Promotion Cards' for x in young),{x.product.released_on for x in young if x.product.set_name=='One Piece Promotion Cards'},'recommendable',sum(x.score>=80 and _price_to_pay(x) is not None for x in young))
    rec=[x for x in sig if x.score>=80 and _price_to_pay(x) is not None]
    print('recommendable all',len(rec),'WC decks',sum('World Championship' in x.product.set_name for x in rec),'jumbo',sum('Jumbo' in x.product.set_name for x in rec),'DON',sum(x in don for x in rec))
    print('Lugia',[(str(x.score),str(x.price),x.product.set_name,_price_to_pay(x)) for x in sig if x.product.name.startswith('Lugia EX') and 'BW83' in x.product.number])
    # GE-03
    costs=UsualDollars(None,False,Costs(D('8.20'),D('0.1325'),D('0.40'))); t=Terms(shipping=D(5),tax_rate=D('.18'),tax_from=D(75))
    ids={x.product_id for x in rec}; n=w=0
    for m in s.scalars(select(MarketCard).join(MarketCard.product).options(contains_eager(MarketCard.product)).where(MarketCard.facts.is_not(None))):
        p=_pick(m,costs,t,date(2026,12,30),0)
        if not p or not isinstance(p.offer,Offer) or p.offer.caution: continue
        raw=p.card.price; fee=p.offer.paid-t.landed(raw); inc=p.offer.profit+p.offer.paid-fee-(raw*D('.8675')-D('.4'))
        n+=1
        if p.offer.profit<0<inc:
            w+=1; print('  wrong text',p.product.name,raw,round(p.offer.profit,2),round(inc,2),'shown on the page:',m.product_id in ids)
    print('judged',n,'wrong',w,'recommendable with facts',sum(1 for m in s.scalars(select(MarketCard).where(MarketCard.facts.is_not(None))) if m.product_id in ids))
L=json.load(open('/home/user/audit/lab/look.json'))
rows={}
for k,d in L.items():
    for part in ('chosen','opportunities'):
        for o in d[part]: rows.setdefault(o['printing']['id'],(o['printing']['set_name'],o['printing']['name']))
print('distinct shown',len(rows),'WC',sum('World Championship' in a for a,_ in rows.values()),'DON',sum('DON' in b for _,b in rows.values()),'OP promos',sum('Promotion' in a for a,_ in rows.values()))
