import json,statistics as st
from collections import defaultdict
g=[r for r in json.load(open('/home/user/GradeOrSell/docs/audits/tcg-market-intelligence-brain/golden/market_sample.json')) if r['kind']!='raw' and r['source_value_usd'] and r['our_price_usd']]
print(len(g),g[0])
L=lambda p:(p+20)*1.18 if p+20>75 else p+20
o=defaultdict(list)
for r in g:
    if '10' not in r['kind']+r['part']+r['finish']: continue
    a,b=float(r['our_price_usd']),float(r['source_value_usd']); s=1-L(b)/L(a)
    o[('<75' if a<75 else '75-150' if a<150 else '150+',r['source'])].append(s>=.1 and b>=.6*a)
for k,v in sorted(o.items()): print(k,'an offer at the true price is shown as a bargain:',sum(v),'of',len(v))
