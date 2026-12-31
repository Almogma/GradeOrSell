import sys; sys.path.insert(0,'/home/user/audit/lab/additions')
from data import *; from decimal import Decimal as D; from datetime import timedelta; from collections import Counter
import random,math
from gradeorsell.modules.buying.rules import *; from gradeorsell.modules.buying import ready as R; from gradeorsell.modules.pricing.analysis import is_of_one_day
T=Terms(shipping=D(20),tax_rate=D('.18'),tax_from=D(75))
n=k=0
for r in rows:
    if not r['facts'] or not r['raw']: continue
    f=facts.from_store(r['facts']); s=sorted(f.sold.get('10',[]),key=lambda x:x.day,reverse=True)
    for i in range(len(s)-5):
        t=careful_price(s[i+1:],s[i].day,enough=5,quarter=f.quarter.get('10',0)); t=held_against(t,[t.value],9) if t else t
        if not(t and t.is_sure): continue
        n+=1; k+=R.bargain_of(R.Offered(s[i].amount,()),R.Known(t,s[i+1:],D(str(r['raw'])),None,None,D(0)),T,s[i].day) is not None
print('R5-02 ordinary sales called a bargain',k,'of',n,f'{k/n:.1%}')
sure=[];held=[];months=0
for r in rows:
    if not r['facts']: continue
    f=facts.from_store(r['facts']); s=f.sold.get('10',[]); q=f.quarter.get('10',0); months+=bool(f.months)
    a=careful_price(s,TODAY,enough=5,quarter=9999); b=careful_price(s,TODAY,enough=5,quarter=q)
    if a and a.is_sure: sure.append(q); (held.append(q) if not b.is_sure else 0)
print('R5-03 sure but for one day',len(sure),'held back now',len(held),sorted(held),'| facts with months',months)
random.seed(3)
def pois(l):
    L=math.exp(-l);k=0;p=1
    while p>L: k+=1;p*=random.random()
    return k-1
for q in (45,90,135,180,225,270,315,359):
    c=0
    for _ in range(4000):
        days=[];d=0
        while len(days)<10: days+=[d]*pois(q/90); d+=1
        c+=is_of_one_day([TODAY-timedelta(days=x) for x in days[:10]])
    print('chance of being held back, by sales a quarter',q,f'{c/4000:.0%}')
print('R5-04'); 
for m in ([],[(100,2)],[(100,9)]):
    s=[Sold(TODAY-timedelta(days=1+i),D(200)) for i in range(6)]+[Sold(TODAY-timedelta(days=10+i*4),D(100)) for i in range(4)]
    print(m,held_against(careful_price(s,TODAY,enough=5),[D(v) for v,_ in m],sum(x for _,x in m)))
print('busy card pushed by one seller in a day, no past / past of 100:',[held_against(careful_price([Sold(TODAY,D(200))]*10,TODAY,enough=5,quarter=400),[D(100)]*c,c*300).is_sure for c in (0,3)])
from gradeorsell.modules.buying.titles import doubts_of,Printing
L=Printing(name='Monkey.D.Luffy (118) (Parallel)',number='OP13-118',set_name='Carrying On His Will',language='en',artwork='Alternate Art',detail='',finish='Foil',shares_number=True)
for t in ['PSA 10','PSA 10 GEM MINT','read description PSA 10','PSA 10 (OC)','pre-order PSA 10','slab guard for PSA 10','break spot PSA 10','art print PSA 10','PSA 10 tribute','PSA 10 magnet','AI art PSA 10','PSA 10 with magnetic case','PSA 10 custom','PSA 10 digital','PSA 10 Graded Gem Mint Pop 12','PSA 10 magnetic holder']: print(f'{t:32}',doubts_of('Monkey D Luffy OP13-118 Alternate Art '+t,L,is_ten=True))
