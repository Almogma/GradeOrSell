"""What the valuation says of the ranked One Piece cards, with the medians of OnePrice read on the same day."""
import json,sys; from collections import Counter; from datetime import date; from decimal import Decimal as D; from pathlib import Path
from panel import *; from gradeorsell.modules.intelligence.signals import rank
from gradeorsell.modules.intelligence.valuation import *
p=Panel(Path(sys.argv[1])); today=p.days[-1].date(); f=week_of(p,len(p.days)-1); cards=listings(f[f.cat==68],today); by={c.key:c for c in cards}
K=json.load(open('/tmp/op_second.json')); fin=Counter(str(c.key).split(':')[0] for c in cards); R=Counter(); C=Counter(); n=Counter()
for i in rank(cards,today):
    c=by[i.key]; k=str(c.key).split(':')[0]; v=K.get(k) if fin[k]==1 else None
    m=Middle(D(v[0]),v[1],v[2],today) if v else None
    r=valuation(Evidence(c.price,today,today,middle=m),today); R[r.refusal or 'value']+=1
    if r.value: C[r.value.confidence]+=1
    if m: n['under 5' if m.sales<5 else 'to 19' if m.sales<20 else '20 on']+=1
print(dict(R),dict(C),'sales in the medians',dict(n))
