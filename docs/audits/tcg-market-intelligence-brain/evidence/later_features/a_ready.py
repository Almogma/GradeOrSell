from data import *; from decimal import Decimal as D; from collections import defaultdict; from dataclasses import replace
from gradeorsell.modules.buying.rules import careful_price,Terms,Sold,ENOUGH_TENS
from gradeorsell.modules.buying.ready import bargain_of,Offered,Known,_falls
T=Terms(shipping=D(20),tax_rate=D('.18'),tax_from=D(75))
import inspect; from gradeorsell.modules.buying import service; print({k:str(getattr(service,k)) for k in dir(service) if 'SHIP' in k or 'TAX' in k})
sure=[];b=defaultdict(lambda:[0,0,0,0]); half=[]
band=lambda v:'<75' if v<75 else '75-150' if v<150 else '150-400' if v<400 else '400+'
def try_(amt,sold,today,raw):
    t=careful_price(sold,today,enough=ENOUGH_TENS)
    if not(t and t.is_sure and t.sales>=ENOUGH_TENS): return None,None
    return t,bargain_of(Offered(amt,()),Known(t,sold,D(str(raw)),None,None,D(0)),T,today)
for r in rows:
    if not r['facts'] or not r['raw']: continue
    s=sorted(facts.from_store({**r['facts']}).sold.get('10',[]),key=lambda x:x.day,reverse=True)
    t=careful_price(s,TODAY,enough=ENOUGH_TENS)
    if t and t.is_sure: sure.append(r); b['falls'][0]+=1; b['falls'][1]+=_falls(s)
    for i in range(len(s)-5):   # the sale, judged by what was known before it
        t,f=try_(s[i].amount,s[i+1:],s[i].day,r['raw'])
        if t is None: continue
        for k in (band(t.value),'all'): b[k][0]+=1; b[k][1]+=f is not None; b[k][2]+=s[i].amount<t.value*D('.6')
        if f: half.append(float(f.saving))
print('sure cards',len(sure)); print('falls warning',b.pop('falls')[:2])
for k,v in b.items(): print(k,'ordinary sales',v[0],'called a bargain',v[1],f'{v[1]/v[0]:.0%}')
