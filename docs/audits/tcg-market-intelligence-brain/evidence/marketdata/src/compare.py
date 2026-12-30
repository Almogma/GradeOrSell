"""Rules fixed before the first look: agreement within 25% (ratio 0.8..1.25), mismatch beyond, gross beyond 2x.
Reference Pokemon: middle of Cardmarket avg7, avg30, trend (EUR, sales; ECB rate of the day). OP: OnePrice sold median."""
import json,re
from statistics import median
from collections import defaultdict,Counter
from fetch_dex import ids_of,P
from sample import R
S=json.load(open(P+'sample.json')); dex=json.load(open(P+'raw/dex.json')); M=json.load(open(P+'dexmatch.json'))
FX=json.load(open(P+'raw/fx.json'))['rates']['USD']
CM={p['idProduct']:p for p in json.load(open(P+'raw/pg_6.json'))['priceGuides']}
CN={p['idProduct']:p for p in json.load(open(P+'raw/ps_6.json'))['products']}
OP=json.load(open(P+'raw/oneprice.json'))
finishes=defaultdict(set)
import psycopg
from load import con
with con() as c:
    for e, in c.execute("select external_id from price_products where amount is not null"): finishes[e.split(':')[0]].add(e.split(':')[1])
def cardmarket(r):
    m=M[r['id']]['hits']
    if len(m)!=1: return 'no safe match',None
    full=dex.get(('en' if r['market']=='PKM-EN' else 'ja')+'/cards/'+m[0]); pid=int(r['external_id'].split(':')[0]); fin=r['finish']
    if '1st Edition' in fin or 'Unlimited' in fin: return 'Cardmarket mixes 1st edition and unlimited',None
    v=[x for x in full.get('variants_detailed') or [] if x.get('thirdParty',{}).get('tcgplayer') in (pid,None)]
    cms={i[0] for i in ids_of(full,'cardmarket')}
    want={x['thirdParty']['cardmarket'] for x in full.get('variants_detailed') or [] if x.get('thirdParty',{}).get('tcgplayer')==pid and x['thirdParty'].get('cardmarket')}
    ids=want or cms
    if len(ids)!=1: return f'{len(ids)} Cardmarket ids',None
    i=ids.pop()
    if i not in CM or i not in CN: return 'not in the price guide',None
    base=re.sub(r"\(.*|\[.*| - .*",'',r['name']).lower().split()
    if not any(w in CN[i]['name'].lower() for w in base if len(w)>2): return 'name differs at Cardmarket: '+CN[i]['name'],None
    types={x.get('type') for x in full.get('variants_detailed') or []}
    fs=finishes[str(pid)]
    if fin=='Reverse Holofoil': s='-holo'
    elif fin=='Holofoil' and 'Normal' in fs: return 'holo and normal share one Cardmarket product',None
    else: s=''
    p=CM[i]; vals=[p[k+s] for k in('avg7','avg30','trend') if p.get(k+s)]
    if not p.get('avg30'+s) : return 'no sale in 30 days at Cardmarket',None
    if len(vals)<2: return 'too few Cardmarket averages',None
    return 'ok',dict(ref=median(vals)*FX,native=round(median(vals),2),cur='EUR',src='Cardmarket',id=i,cmname=CN[i]['name'],url=f'https://api.tcgdex.net/v2/{"en" if r["market"]=="PKM-EN" else "ja"}/cards/{m[0]}',raw={k:p[k+s] for k in('low','trend','avg1','avg7','avg30')},dexid=m[0])
def oneprice(r):
    pid=r['external_id'].split(':')[0]
    if len(finishes[pid])>1: return 'two finishes in one product',None
    c=OP.get(pid)
    if not c: return 'not at OnePrice',None
    u=c['prices'].get('ungraded')
    if not u or not u.get('price'): return 'no raw median at OnePrice',None
    if u['sales']<3: return 'fewer than 3 sales',None
    return 'ok',dict(ref=u['price'],native=u['price'],cur='USD',src='OnePrice',id=pid,cmname=c['title'],url='https://oneprice.io'+c['url'],raw=dict(sales=u['sales'],days=u['days'],version=c['version'],label=c['label']))
def wilson(k,n,z=1.96):
    if not n: return (0,0)
    p=k/n; d=1+z*z/n; c=p+z*z/2/n; h=z*((p*(1-p)/n+z*z/4/n/n)**.5); return (c-h)/d,(c+h)/d
for r in S:
    r['why'],r['x']=(oneprice if r['market']=='OP-EN' else cardmarket)(r)
    if r['x']: r['ratio']=float(r['amount'])/r['x']['ref']; q=max(r['ratio'],1/r['ratio']); r['cls']='agree' if q<=1.25 else 'mismatch' if q<=2 else 'gross'
if __name__=='__main__':
    ok=[r for r in S if r['x']]
    print('verified',len(ok),'of',len(S),Counter(r['market'] for r in ok)); print(Counter(r['why'] for r in S if not r['x']))
    def line(name,rs):
        n=len(rs); 
        if not n: print(name,0); return
        c=Counter(r['cls'] for r in rs); bad=n-c['agree']; a,b=wilson(bad,n); g1,g2=wilson(c['gross'],n); med=median(r['ratio'] for r in rs)
        adj=sum(max(r['ratio']/med,med/r['ratio'])>1.25 for r in rs); ag=sum(max(r['ratio']/med,med/r['ratio'])>2 for r in rs)
        print(f"{name:32} n={n:3} agree {c['agree']:3} mismatch {c['mismatch']:3} gross {c['gross']:3} | off {bad/n:.0%} [{a:.0%},{b:.0%}] gross {c['gross']/n:.0%} [{g1:.0%},{g2:.0%}] | median ratio {med:.2f} adj>25% {adj/n:.0%} adj>2x {ag/n:.0%} | up {sum(r['ratio']>1.25 for r in rs)} down {sum(r['ratio']<.8 for r in rs)}")
    st=[r for r in ok if r['part']=='stratum']
    line('all',ok); line('stratum part',st); line('recommended',[r for r in ok if r['rec']])
    for m in('PKM-EN','OP-EN','PKM-JA'):
        line(m,[r for r in st if r['market']==m])
        for b in('20-50','50-100','100-250','250-2000'): line('  '+m+' '+b,[r for r in st if r['market']==m and r['band']==b])
        for e in sorted({r['era'] for r in st if r['market']==m}): line('  '+m+' '+e,[r for r in st if r['market']==m and r['era']==e])
    print()
    for r in sorted(ok,key=lambda r:-r['ratio']):
        if r['cls']!='agree': print(r['cls'],r['market'],'REC' if r['rec'] else '',r['name'],r['number'],r['set_name'],r['finish'],'| mkt',r['amount'],'low',r['low'],'ref',round(r['x']['ref'],1),f"{r['ratio']:.2f}",r['x']['cmname'],r['x']['raw'],r['x']['id'],r['external_id'])
