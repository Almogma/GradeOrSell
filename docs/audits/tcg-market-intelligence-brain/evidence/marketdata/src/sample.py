"""Draw the sample BEFORE any outside price is looked at. Seed 20261230."""
import random,json,csv
from load import *
SEED=20261230; rnd=random.Random(SEED); PER=13; REC=30
def band(p): p=float(p); return '20-50' if p<50 else '50-100' if p<100 else '100-250' if p<=250 else '250-2000'
def era(r):
    y=r['released_on'].year
    if r['game_slug']=='one-piece': return 'promo' if 'Promotion' in r['set_name'] else str(y)
    return '1996-2003' if y<=2003 else '2004-2010' if y<=2010 else '2011-2016' if y<=2016 else '2017-2019' if y<=2019 else '2020-2022' if y<=2022 else '2023+'
R=ranked(); L=look()
rec={o['printing']['id'] for d in L.values() for part in ('chosen','opportunities') for o in d[part]}
chosen={o['printing']['id'] for d in L.values() for o in d['chosen']}
grad={o['printing']['id'] for d in L.values() for o in d['grading']}
for r in R:
    r['id']=str(r['id']); r['market']={'pokemonen':'PKM-EN','one-pieceen':'OP-EN','pokemonja':'PKM-JA'}[r['game_slug']+r['language']]
    r['band']=band(r['amount']); r['era']=era(r); r['rec']=r['id'] in rec; r['chosen']=r['id'] in chosen; r['grad']=r['id'] in grad
if __name__=='__main__':
    out=[]
    for m in ('PKM-EN','OP-EN','PKM-JA'):
        for b in ('20-50','50-100','100-250','250-2000'):
            pool=sorted((r for r in R if r['market']==m and r['band']==b),key=lambda r:(r['era'],r['rarity'],r['external_id']))
            step=len(pool)/PER; start=rnd.random()*step        # systematic, sorted by era and rarity
            out+=[dict(r,part='stratum',frame=len(pool)) for r in (pool[int(start+i*step)] for i in range(PER))]
    have={r['id'] for r in out}
    pool=sorted((r for r in R if r['rec'] and r['id'] not in have),key=lambda r:r['external_id'])
    out+=[dict(r,part='recommended',frame=len(pool)) for r in rnd.sample(pool,REC)]
    json.dump(out,open('/home/user/audit/lab/marketdata/sample.json','w'),default=str,indent=0)
    from collections import Counter
    print(len(out),Counter(r['market'] for r in out),sum(r['rec'] for r in out)); print(Counter((r['market'],r['era']) for r in out)); print(Counter(r['finish'] for r in out))
