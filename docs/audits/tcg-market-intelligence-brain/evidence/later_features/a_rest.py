from data import *; import random,math; from decimal import Decimal as D; from dataclasses import replace; from statistics import median; from collections import Counter
from gradeorsell.modules.buying.rules import careful_price,Terms,Sold,ENOUGH_TENS
from gradeorsell.modules.buying.ready import bargain_of,Offered,Known
from gradeorsell.modules.buying.titles import doubts_of,Printing
from datetime import timedelta
random.seed(7); T=Terms(shipping=D(20),tax_rate=D('.18'),tax_from=D(75))
S=lambda days,a:Sold(TODAY-timedelta(days=days),D(str(a)))
def ready(price,sold,raw=10):
    t=careful_price(sold,TODAY,enough=5); return t,bargain_of(Offered(D(price),()),Known(t,sold,D(raw),None,None,D(0)),T,TODAY)
print('--- tax step: offers barely below the usual price')
for ten,offer in((56,55),(60,55),(70,55),(56,54)):
    t,b=ready(offer,[S(i,ten) for i in range(1,11)]); print(ten,offer,f'price diff {1-offer/ten:.0%}', b and f'shown saving {b.saving:.0%} paid {b.paid} usual {b.usual}')
print('--- pumped price: true 100, n invented sales at 200, newest first')
for n in range(3,8):
    t,b=ready(125,[S(1,200)]*n+[S(5+i,100) for i in range(10-n)]); print(n,t.value,t.is_sure,b and f'offer 125 shown {b.saving:.0%} cheaper {b.warnings}')
print('--- depressed: n sales at 80 of true 100')
for n in range(1,5):
    t=careful_price([S(1,80)]*n+[S(5+i,100) for i in range(10-n)],TODAY,enough=5); print(n,t.value,t.is_sure)
print('--- age of the newest sale behind a sure price'); ages=[];floor=Counter();win=[]
sures=[]
for r in rows:
    if not r['facts']: continue
    f=facts.from_store(r['facts']); s=sorted(f.sold.get('10',[]),key=lambda x:x.day,reverse=True)
    for g in('9','10'):
        for x in f.sold.get(g,[]): floor[min(int(x.amount)//10*10,150)]+=1
    t=careful_price(s,TODAY,enough=5)
    if t and t.is_sure: ages.append((TODAY-s[0].day).days); win.append((TODAY-s[-1].day).days); sures.append((r,s,f))
print(len(ages),'sure; newest older than 14d',sum(a>14 for a in ages),'30d',sum(a>30 for a in ages),'60d',sum(a>60 for a in ages)); print('all ten sales within 7 days',sum(w<=7 for w in win),'within 14',sum(w<=14 for w in win))
print('sale amounts by $10',sorted(floor.items()))
print('--- quarter 0/low by ten price'); 
print('--- false falls: no real change, sales redrawn from the card itself, 30 days, alert at -10% / -15%')
hit=Counter(); n=0; back=0
for r,s,f in sures:
    q=f.quarter.get('10',0); 
    if len(s)<10 or q<10: continue
    pool=[x.amount for x in s]; m=median(pool)
    for _ in range(20):
        n+=1; hist=[random.choice(pool) for _ in range(10)]
        def now(h): return min(median(h[:10]),median(h[:5]))
        base=now(hist); fired=set()
        for day in range(30):
            k=sum(random.random()<q/90/10 for _ in range(10)); hist=[random.choice(pool) for _ in range(k)]+hist
            for c in (90,85,80):
                if now(hist)<=base*c/100: fired.add(c)
        for c in fired: hit[c]+=1
print(n,{c:f'{v/n:.0%}' for c,v in sorted(hit.items())})
print('--- change of demand: same true demand, before~N, P(|change|>=20%)')
def pois(l):
    L=math.exp(-l);k=0;p=1
    while p>L: k+=1;p*=random.random()
    return k-1
for lam in(12,20,40,80,160):
    z=[(pois(lam),pois(lam)) for _ in range(6000)]; z=[(a,b) for a,b in z if b>=10]; print(lam,f'{sum(abs(a/b-1)>=.2 for a,b in z)/len(z):.0%}',f'>=50%: {sum(abs(a/b-1)>=.5 for a,b in z)/len(z):.0%}')
print('--- titles')
L=Printing(name='Monkey.D.Luffy (118) (Parallel)',number='OP13-118',set_name='Carrying On His Will',language='en',artwork='Alternate Art',detail='',finish='Foil',shares_number=True)
for t in ['PSA 10','PSA 10 candidate raw','PSA 10? pack fresh raw','potential PSA 10','PSA 10 ready','PSA 10 worthy','not PSA 10','like PSA 10','cracked case PSA 10','case only PSA 10','read description PSA 10','PSA 10 label only','PSA 10 (OC)','PSA 10 AUTO 10','pre-order PSA 10','slab guard for PSA 10','PSA 10 mystery pack','break spot PSA 10','art print PSA 10','PSA 10 tribute','PSA 10 magnet','facsimile PSA 10','AI art PSA 10']:
    print(f'{t:32}',doubts_of('Monkey D Luffy OP13-118 Alternate Art '+t,L,is_ten=True))
