"""The real release days and three odd answers, through the application's own sync. Prints what happens."""
import json,pickle
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D
import pytest
from sqlalchemy import func, select, update
from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import session_scope
from gradeorsell.modules.marketplaces.provider import Quote
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.pricing.sync import sync
from test_pricing import PLAIN, InventedSource, publish, usd  # noqa
from test_plausible import MANY, InBatches, stored
R='/home/user/audit/data/lists/'
class Days(InventedSource):
    def __init__(self, cat, day, change=None):
        j=json.load(open(R+f'{cat}.json')); g={str(i['productId']):i['groupId'] for i in j['products']}; per={}
        for k,v in pickle.load(open(f'/tmp/day-{day}.pkl','rb')).items():
            if (G:=g.get(k.split(':')[0])): per.setdefault(G,[]).append(replace(PLAIN,external_id=k,number='X-1',game='pokemon' if cat!=68 else 'one-piece',quote=Quote(D(str(v)),'USD',None) if v else None))
        self.b=[per[x['groupId']] for x in j['groups'] if x['groupId'] in per]
        if change is not None: self.b[change]=[replace(i,quote=i.quote and replace(i.quote,amount=i.quote.amount*100)) for i in self.b[change]]
    def products(self, part): yield from self.b
@pytest.mark.parametrize(('cat','a','b'),[(3,'2026-07-16','2026-07-17'),(3,'2026-09-15','2026-09-16'),(68,'2026-02-19','2026-02-20'),(3,'2026-11-05','2026-11-11'),(68,'2026-08-26','2026-09-01')])
def test_release(publish,cat,a,b):
    print('\nRELEASE',cat,a,b,sync(Days(cat,a),'all'),'=>',sync(Days(cat,b),'all'))
def test_wrong_scale(publish):
    big=5
    sync(Days(68,'2026-08-26'),'all'); print('\nSCALE one set x100, next day:',sync(Days(68,'2026-08-27',big),'all'))
    with session_scope() as s: s.execute(update(PriceProduct).values(seen_at=utcnow()-timedelta(days=4)))
    print('SCALE the same after four days without any answer:',sync(Days(68,'2026-08-30',big),'all'))
