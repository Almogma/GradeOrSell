from data import *; from collections import defaultdict; import random,statistics as st
from gradeorsell.modules.buying.demand import *
from gradeorsell.modules.intelligence.characters import followings,Card
from gradeorsell.modules.intelligence.signals import character_of
C=date(2026,6,1); cards=[]; q=[]
for r in rows:
    if not r['facts']: continue
    f=facts.from_store(r['facts']); 
    d=demand_of(f.quarter,f.months,TODAY,C)
    if d is None: continue
    cards.append((r,Card(r['game'],r['name'],d),f))
print('counted',len(cards)); 
from collections import Counter
print('pace',Counter(c.demand.pace for _,c,_ in cards)); print('no turnover',sum(c.demand.turnover is None for _,c,_ in cards),'empty months',sum(not f.months for *_,f in cards))
# quarter against own month counts
bad=[(f.quarter.get('10',0),sum(m.sales for m in f.months[-3:]),r['name']) for r,_,f in cards if f.months]
print('months last',Counter(f.months[-1].month for *_,f in cards if f.months))
print('today used names', [f'{m.month}:{m.sales}' for m in cards[0][2].months])
fo=followings(c for _,c,_ in cards)
top=sorted(fo.values(),key=lambda x:-x.demand.quarter)
print(len(top),'characters')
for x in top[:15]:
    mine=[c for r,c,_ in cards if (c.game,character_of(c.name))==x.character]
    m=max(c.demand.quarter for c in mine); langs=Counter(r['lang'] for r,c,_ in cards if (c.game,character_of(c.name))==x.character)
    print(x.character,x.name,'cards',x.cards,'q',x.demand.quarter,'largest card share',f'{m/x.demand.quarter:.0%}',x.demand.turnover,x.change and round(x.change,2),dict(langs))
print('one card is more than half of its character:',sum(max(c.demand.quarter for _,c,_ in cards if (c.game,character_of(c.name))==x.character)>x.demand.quarter/2 for x in top),'of',len(top))
# is "change" more than noise? Shuffle months within market: sampling error for Poisson with these counts
z=[x for x in top if x.change is not None]
import math
sig=[abs(math.log(1+x.change) if x.change>-1 else 9)>1.96*math.sqrt(1/max(x.demand.turnover.recent,.5)+1/x.demand.turnover.before) for x in z]
print('change shown',len(z),'beyond 95% counting error',sum(sig),'abs>=.2:',sum(abs(x.change)>=.2 for x in z), 'abs>=.2 within noise',sum(abs(x.change)>=.2 and not s for x,s in zip(z,sig)))
