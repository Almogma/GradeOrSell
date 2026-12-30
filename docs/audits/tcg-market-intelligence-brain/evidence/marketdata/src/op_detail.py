"""At most 18 single-card requests at OnePrice: who reported the raw sales, and what condition."""
import json,time,urllib.request,random
from collections import Counter
from compare import *
g=['516836','454536','454513','539195','580050','586024','623072','658340','675637','681872']
rec=[r['external_id'].split(':')[0] for r in R if r['rec'] and r['market']=='OP-EN']
ag=[r['x']['id'] for r in S if r['market']=='OP-EN' and r['x'] and r['cls']=='agree']; random.Random(1).shuffle(ag)
out={}
for i in dict.fromkeys(g+rec[:3]+ag[:5]):
    try: out[i]=json.load(urllib.request.urlopen(urllib.request.Request('https://oneprice.io/api/card/'+i,headers={'User-Agent':'market-data-check/1.0'}),timeout=30))
    except Exception as e: print(i,e)
    time.sleep(1.5)
json.dump(out,open(P+'raw/oneprice_detail.json','w')); print(len(out)); n={r['external_id'].split(':')[0]:r for r in R}; tot=Counter()
for i,d in out.items():
    raw=[s for s in d['sales'] if s['grade'] is None]; tot.update(s['source'] for s in raw)
    print(i,'GROSS' if i in g else 'rec' if i in rec else 'agree',n[i]['name'],'mkt',n[i]['amount'],'low',n[i]['low'],'median',(d['price_table']['raw'] or {}).get('price'),'|',[(s['source'][:3],s['sold'][2:],s['price'],s['condition']) for s in raw[:9]])
print(tot)
