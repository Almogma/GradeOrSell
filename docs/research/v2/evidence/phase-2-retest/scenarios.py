"""Scenarios of the second retest. They describe what happens, not what should."""
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
import pytest
from sqlalchemy import text, update, delete, func, select
from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import session_scope
from gradeorsell.modules.pricing.models import PriceProduct, PriceOffer
from gradeorsell.modules.intelligence import ranking
from gradeorsell.modules.intelligence.models import MarketRecord, MarketSignal, MarketRanking
from gradeorsell.modules.pricing.sync import sync
from gradeorsell.modules.marketplaces.plausible import ImplausibleAnswerError
from test_pricing import publish, ada, usd, Sync  # noqa
from test_plausible import InBatches, MANY, stored

def test_a_new_set_after_an_outage(publish):
    """A set of 60 whose prices halve in the days of its release, seen again after a few days. Another set beside it."""
    publish(*MANY)
    other=[replace(m, external_id='b'+m.external_id) for m in MANY]
    sync(InBatches(*other),'all',is_trusted=True)
    fell=[replace(m, quote=usd('1')) for m in MANY]
    up=[replace(m, quote=usd('3')) for m in other]
    out=[]
    for day in range(3):
        try: out.append(sync(InBatches(*fell,*up),'all'))
        except ImplausibleAnswerError as e: out.append(str(e))
    with session_scope() as s:
        out.append(s.execute(text("select left(external_id,1), min(amount), max(amount) from price_products group by 1")).all())
    print('\nOUTAGE', out)

def test_half_is_gone(publish):
    publish(*MANY)
    print('\nTRUNC', sync(InBatches(*MANY[:31]),'all'))

@pytest.mark.parametrize('sql',['TRUNCATE market_records','ALTER TABLE market_records DISABLE TRIGGER ALL','DELETE FROM price_products','INSERT INTO market_records SELECT * FROM market_records'])
def test_record(publish, sql):
    publish(*MANY)
    with session_scope() as s:
        p=s.scalar(select(PriceProduct.id).limit(1))
        s.execute(MarketRecord.__table__.insert(),[dict(ranked_on=utcnow().date(),product_id=p,method=2,score=1,price=1)])
    r='ok'
    try:
        with session_scope() as s: s.execute(text(sql))
    except Exception as e: r=str(e).splitlines()[0][:120]
    with session_scope() as s: print('\nRECORD',sql,'->',r,'| rows left',s.scalar(select(func.count()).select_from(MarketRecord)))
