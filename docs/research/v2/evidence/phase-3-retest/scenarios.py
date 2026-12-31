"""Scenarios of the retest of the valuation. They print what happens, not what should."""
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D
import pytest
from sqlalchemy import delete, select, text
from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.intelligence import evidence
from gradeorsell.modules.intelligence.valuation import valuation, range_of
from gradeorsell.modules.market_sales import collect, service
from gradeorsell.modules.market_sales.checking import check, Checked
from gradeorsell.modules.market_sales.models import MarketSale, MarketSaleSearch
from gradeorsell.modules.pricing.models import PriceProduct, GradedMedian
from test_market_sales import source, bulbasaur, Answers, row, EBAY, SOLD, CATALOG, PLAIN, TODAY  # noqa

def test_one_card_with_an_odd_answer(source, bulbasaur):
    with session_scope() as s:
        two=PriceProduct(**{c.name:getattr(bulbasaur,c.name) for c in PriceProduct.__table__.columns if c.name not in('id','external_id')},external_id='502:Normal'); s.add(two); s.flush(); other=two.id
    source.sales=[row(date=None)]
    for n in range(3):
        try: r=collect.collect(get_redis(),[bulbasaur.id,other])
        except Exception as e: r=f'{type(e).__name__}: {e}'
        print('\nPOISON round',n,r,'asked so far',[a for a,_ in source.asked])
    with session_scope() as s: s.execute(delete(PriceProduct).where(PriceProduct.id==other))

def test_mixed_prints(bulbasaur, settings, owner_engine):
    settings.graded_sales='oneprice'; today=utcnow().date()
    for flag,ago in((False,0),(True,0)):
        with session_scope() as s:
            s.execute(delete(GradedMedian))
            s.add(GradedMedian(provider='oneprice',product_id='501',ungraded={'value':'13','sales':30,'days':30},currency='USD',seen_at=utcnow(),mixes_prints=flag)); s.flush()
            p=s.get_one(PriceProduct,bulbasaur.id)
            e=evidence.gather(s,[p],{},today)[p.id]
            print('\nMIXED median says mixed:',flag,'| product.sold_mixes_prints',p.sold_mixes_prints,'| used as second source:',evidence.second(e,today),'| fault',e.fault)
            p.seen_at=utcnow()-timedelta(days=40); s.flush()
            e=evidence.gather(s,[p],{},today)[p.id]; print('STALE price 40 days old: value',valuation(e,today)); s.rollback()
    with session_scope() as s: s.execute(delete(GradedMedian))

@pytest.mark.parametrize('c',['Near Mint','Near Mint Holofoil','Moderately Played Holofoil','Unopened','LP',None])
def test_conditions(c):
    from gradeorsell.modules.market_sales.pokeinvest import _transaction
    t=_transaction(row(title=f'Bulbasaur \u00b7 {c} \u00b7 Normal \u00b7 English'),'USD')
    print('\nCONDITION',c,'->',t.condition,[x.reason for x in check([replace(t,sold_on=TODAY)],{'p':replace(PLAIN,finish='Normal',name='Bulbasaur')},TODAY)])

def test_titles():
    for t in ['Charizard 4/102 Base Set 1st Edition Holo','Charizard 4/102 Shadowless Base Set','Charizard 4/102 Base Set 2','Charizard 4/130 Base Set 2 Holo','Charizard 4/102 Base Set signed by Arita','Charizard 4/102 Base Set altered art','Charizard 4/102 Base Set Error no rarity','Glurak 4/102 Basis Set deutsch','Charizard 4/102 Base Set Celebrations 25th','Charizard 4/102 Base Set EX condition','Charizard 4/102 Base Set Heavy play','Charizard 4/102 Base Set PL','Charizard 4/102 Base Set Dutch','Charizard 4/102 Base Set read description','Charizard 4/102 Base Set HP poor','Charizard 4/102 Base Set Moderate Play','Charizard 4/102 Base Set CGC 9','Charizard 4/102 Base Set ungraded PSA ready','Charizard 4/102 + Blastoise 2/102 Base Set','Charizard 4/102 Base Set x1']:
        print('TITLE',t,'->',check([replace(SOLD,title=t)],{'p':PLAIN},TODAY)[0].reason)
def test_editions():
    j=replace(PLAIN,name='Flareon',number='3/64',set_name='Jungle')
    both={'1st':replace(j,finish='1st Edition Holofoil'),'unl':replace(j,finish='Unlimited Holofoil')}
    for t in ('Flareon 3/64 Jungle Holo 1st Edition','Flareon 3/64 Jungle Holo Unlimited','Flareon 3/64 Jungle Holo'):
        f=check([replace(SOLD,title=t)],both,TODAY)[0]; print('\nEDITION',t,'->',f.product,f.reason)
