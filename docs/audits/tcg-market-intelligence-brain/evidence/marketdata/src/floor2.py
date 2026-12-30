import json
from collections import Counter
from graded_op import *
g=json.load(open(P+'assetra.json')); lo=[];hi=Counter()
for k,d in g.items():
    for x in d['sales_by_grade']:
        for s in x['sales']:
            if s['price_usd'] and s['price_usd']<50: lo.append((s['sold_at'],s['price_usd'],s['marketplace'],s['format'],s['slab']))
print(len(lo),Counter(x[2] for x in lo),Counter(x[3].split(',')[0] for x in lo),Counter(x[0][:7] for x in lo)); print(sorted(lo)[-12:])
m=Counter();n=Counter()
for r in rows:
    for gr in('10','9'):
        for a,b in r[8]['sold'].get(gr,[]): (m if float(b)<50 else n)[a[:7]]+=1
print('all stored below 50 by month',sorted(m.items())[-10:]); print('from 50',sorted(n.items())[-10:])
# what share of the 9s and 10s medians rest on a mix cut at 50
for gr in('10','9'):
    c=[r for r in rows if (v:=careful(r[8]['sold'].get(gr,[]),5 if gr=='10' else 3)) and v<75]; print(gr,'median under 75:',len(c))
