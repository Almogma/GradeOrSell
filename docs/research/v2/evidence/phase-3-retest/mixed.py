from datetime import timedelta
from sqlalchemy import delete, update
from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import session_scope
from gradeorsell.modules.intelligence import evidence
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.models import PriceProduct, GradedMedian
from test_market_sales import bulbasaur  # noqa
def test_mixed_after_a_month(bulbasaur, settings):
    settings.graded_sales='oneprice'
    for days in (1,35):
        with session_scope() as s:
            s.execute(delete(GradedMedian))
            s.add(GradedMedian(provider='oneprice',product_id='501',ungraded={'value':'13','sales':30,'days':30},currency='USD',seen_at=utcnow()-timedelta(days=days),mixes_prints=True)); s.flush()
            medians.count_sales(s,utcnow()); s.flush(); p=s.get_one(PriceProduct,bulbasaur.id)
            print('\nMIXED read',days,'days ago: flag on product',p.sold_mixes_prints,'second',evidence.second(evidence.gather(s,[p],{},utcnow().date())[p.id],utcnow().date()))
    with session_scope() as s: s.execute(delete(GradedMedian))
