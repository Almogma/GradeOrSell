"""Candidates of today's ranking, made by the app's own functions (for what the app would do; the checker does not use it)."""
import pickle,sys
from decimal import Decimal as D
from sqlalchemy import select
import gradeorsell.main
from gradeorsell.core.db import session_scope
from gradeorsell.modules.intelligence import service as S
from gradeorsell.modules.intelligence.basket import *
from gradeorsell.modules.intelligence.basket import _value,_total
from gradeorsell.modules.intelligence.appraisal import appraise
from gradeorsell.modules.buying.rules import Terms
from gradeorsell.modules.grading.economics import Costs
COSTS=Costs(D(0),D('0.1325'),D('0.40')); TERMS=Terms(shipping=D(5),tax_rate=D('0.18'),tax_from=D(75))
def candidates():
    out={}
    with session_scope() as s:
        sig=S._signals(s,S.Asked(D(1)))
        for w in(13,26,52):
            for risk,p in PROFILES.items():
                l=[]
                for g in sig:
                    if g.score>=p.least_score and (pay:=S._price_to_pay(g)) is not None:
                        c=S._candidate(g,appraise(pay,float(g.score),S._market(g.product),w,COSTS,TERMS))
                        if is_worth(c,p): l.append(c)
                out[risk,w]=l
        names={g.product_id:(g.product.name,g.product.set_name,g.product.rarity,float(S._price_to_pay(g) or 0),float(g.product.low or 0),float(g.price)) for g in sig}
    return out,names
if __name__=='__main__':
    pickle.dump(candidates(),open('/home/user/audit/lab/portfolio/cand.pkl','wb'))
