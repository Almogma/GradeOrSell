"""LF-01, LF-03, LF-04, LF-06 with the application's own functions and really paid prices."""
import sys; sys.path.insert(0,'/home/user/audit/lab/additions')
from data import *; import json; from decimal import Decimal as D; from collections import defaultdict; from datetime import timedelta
from gradeorsell.modules.buying.rules import careful_price,held_against,Terms,Sold,ENOUGH_TENS
from gradeorsell.modules.buying.ready import bargain_of,Offered,Known
T=Terms(shipping=D(20),tax_rate=D('.18'),tax_from=D(75))
b=defaultdict(lambda:[0,0]); worst=1
for r in rows:
    if not r['facts'] or not r['raw']: continue
    s=sorted(facts.from_store(r['facts']).sold.get('10',[]),key=lambda x:x.day,reverse=True)
    for i in range(len(s)-5):
        t=held_against(careful_price(s[i+1:],s[i].day,enough=ENOUGH_TENS),[],0)
        if not(t and t.is_sure): continue
        f=bargain_of(Offered(s[i].amount,()),Known(t,s[i+1:],D(str(r['raw'])),None,None,D(0)),T,s[i].day)
        k='75-150' if t.value<150 else '150-400' if t.value<400 else '400+'
        for x in (k,'all'): b[x][0]+=1; b[x][1]+=f is not None
        if f: assert s[i].amount<=t.value*D('.9') and f.saving>=D('.1')
for k,v in b.items(): print('LF-06 a sale that really happened, judged by the sales before it:',k,v,f'{v[1]/v[0]:.1%}')
# LF-03: every offer from 1 to 2000 against every usual price
bad=0;n=0
for ten in list(range(75,500,7)):
    sold=[Sold(TODAY-timedelta(days=i*3),D(ten)) for i in range(1,11)]; t=careful_price(sold,TODAY,enough=5)
    for o in range(1,ten+20):
        f=bargain_of(Offered(D(o),()),Known(t,sold,D(1),None,None,D(0)),T,TODAY)
        if f: n+=1; bad+= D(o)>D(ten)*D('.9')
print('LF-03 offers listed',n,'less than 10% cheaper by themselves',bad)
# LF-01: true price from the second source as the offer
g=[r for r in json.load(open('/home/user/GradeOrSell/docs/audits/tcg-market-intelligence-brain/golden/market_sample.json')) if r['kind']!='raw' and r['source_value_usd'] and r['our_price_usd']]
from gradeorsell.modules.buying.rules import Price
c=defaultdict(lambda:[0,0])
for r in g:
    if '10' not in r['kind']+r['part']+r['finish']: continue
    a,o=D(str(r['our_price_usd'])),D(str(r['source_value_usd'])); t=held_against(Price(a,10,True),[],0)
    f=bargain_of(Offered(o,()),Known(t,[Sold(TODAY,a)]*10,D(1),None,None,D(0)),T,TODAY)
    k='<75' if a<75 else '75+'; c[k][0]+=1; c[k][1]+=f is not None
print('LF-01 offer at the second source\'s price called a bargain',dict(c))
# LF-04: n of ten sales at double, spread over days, true 100 the months before
for n in range(3,8):
    s=[Sold(TODAY-timedelta(days=1+i),D(200)) for i in range(n)]+[Sold(TODAY-timedelta(days=10+i*4),D(100)) for i in range(10-n)]
    p=careful_price(s,TODAY,enough=5); h=held_against(p,[D(100)]*3,9); q=held_against(p,[],0)
    print('LF-04',n,'of 10 pushed: price',p.value,'sure with a past',h.is_sure,'sure without a past',q.is_sure)
for f in (1.1,1.2,1.24): 
    s=[Sold(TODAY-timedelta(days=1+i),D(str(100*f))) for i in range(7)]+[Sold(TODAY-timedelta(days=20+i*4),D(100)) for i in range(3)]
    print('LF-04 pushed by',f,held_against(careful_price(s,TODAY,enough=5),[D(100)]*3,9))
