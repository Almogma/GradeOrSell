"""One Piece with its second source, as the live server has it: what the rule of 25% leaves out."""
import json,sys,os; from dataclasses import replace; from datetime import date; from decimal import Decimal as D; from pathlib import Path; from collections import Counter; from statistics import median
from panel import MARKETS,Panel,listings,week_of
from gradeorsell.modules.intelligence.signals import rank,left_out
from gradeorsell.modules.graded_sales.oneprice import OnePrice
p=Panel(Path(sys.argv[1])); today=p.days[-1].date(); f=week_of(p,len(p.days)-1)
cards=listings(f[f.cat==68],today); s=rank(cards,today); by={c.key:c for c in cards}; print(len(s),'ranked; key',s[0].key)
C=Path('/tmp/op_second.json'); ids=sorted({str(i.key).split(':')[0] for i in s}); known=json.loads(C.read_text()) if C.exists() else {}
todo=[i for i in ids if i not in known]
with OnePrice() as o:
    for n in range(0,len(todo),50):
        for k,m in o.medians(todo[n:n+50]).items(): known[k]=[str(m.ungraded.value),m.ungraded.sales,m.ungraded.days] if m.ungraded else None
        C.write_text(json.dumps(known))
print('requests',-(-len(todo)//50))
fin=Counter(str(c.key).split(':')[0] for c in cards)
def sec(c):
    k=str(c.key).split(':')[0]; v=known.get(k); return D(v[0]) if v and v[2]<=90 and fin[k]==1 else None
new=[replace(c,second=sec(c)) for c in cards]; have=[by[i.key] for i in s if sec(by[i.key])]
r=[float(sec(c)/c.price) for c in have]; print('with second',len(have),'median second/price',round(median(r),2),'above +',sum(x>1/.75 for x in r),'below',sum(x<.8 for x in r))
print(Counter(left_out(c,today) for c in new if c.key in {i.key for i in s}))
t=rank(new,today); top=[i for i in s if i.score>=90]; gone=[i for i in top if i.key not in {j.key for j in t}]
print('ranked then',len(t),'| of the top tenth',len(top),'gone',len(gone))
