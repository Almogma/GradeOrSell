"""Own price falls, order of the rows, persons on trainer cards, near-standing prices."""
import sys,random,re; from dataclasses import replace; from decimal import Decimal as D; from pathlib import Path; from collections import Counter,defaultdict; from datetime import timedelta
from panel import MARKETS,Panel,listings,week_of
from gradeorsell.modules.intelligence.signals import rank,left_out
p=Panel(Path(sys.argv[1])); today=p.days[-1].date(); f=week_of(p,len(p.days)-1)
for cat,part in f.groupby('cat'):
    cards=listings(part,today); s=rank(cards,today); B={i.key:i for i in s}; by={c.key:c for c in cards}
    sh=cards[:]; random.Random(1).shuffle(sh); T={i.key:i.score for i in rank(sh,today)}
    print(MARKETS[cat],len(s),'biggest change by order of rows',max(abs(T[k]-B[k].score) for k in T))
    up=Counter(); n=0; big=0
    for k in random.Random(7).sample(list(B),12):
        n+=1
        for q in('0.9','0.8'):
            c=replace(by[k],price=(by[k].price*D(q)).quantize(D('.01')),moved_on=today); r={i.key:i.score for i in rank([c if x.key==k else x for x in cards],today)}
            d=r.get(k,0)-B[k].score; up[q]+=d>0.5; big=max(big,d)
    print('  own price falls: score rises',dict(up),'of',n,'most',round(big,1))
    w=[by[i.key] for i in s]; print('  character unknown',sum(not i.characters for i in s),'of',len(s),'| parts unknown',Counter(x for i in s for x in i.unknown),'| top tenth with 2+ unknown',sum(len(i.unknown)>1 for i in s if i.score>=90))
    tr=[(i.characters,by[i.key].name,round(i.score)) for i in s if 'Supporter' in by[i.key].card_type or 'Trainer' in by[i.key].card_type]
    g=defaultdict(set)
    for ch,nme,_ in tr:
        for c in ch: g[c].add(nme)
    print('  trainer cards',len(tr),'characters',len(g),sorted(g)[:200])
