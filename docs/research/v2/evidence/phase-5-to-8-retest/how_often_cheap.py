import sys; sys.path.insert(0,'/home/user/audit/lab/additions')
from data import *; from decimal import Decimal as D; from collections import Counter
from gradeorsell.modules.buying import ready as R
from gradeorsell.modules.buying.rules import *
T=Terms(shipping=D(20),tax_rate=D('.18'),tax_from=D(75))
def run(low,least):
    R.LOWEST=D(str(low)); n=k=0; per=Counter()
    for r in rows:
        if not r['facts'] or not r['raw']: continue
        s=sorted(facts.from_store(r['facts']).sold.get('10',[]),key=lambda x:x.day,reverse=True)
        for i in range(len(s)-5):
            t=held_against(careful_price(s[i+1:],s[i].day,enough=5),[],0)
            if not(t and t.is_sure): continue
            f=R.bargain_of(R.Offered(s[i].amount,()),R.Known(t,s[i+1:],D(str(r['raw'])),None,None,D(0)),T,s[i].day)
            n+=1; k+=f is not None; per[len(s)-i-1]+=f is not None
    return n,k,f'{k/n:.1%}',dict(per)
for l in (1,.2,.1,0): print('at most',l,'of the sales as low:',run(l,75))
