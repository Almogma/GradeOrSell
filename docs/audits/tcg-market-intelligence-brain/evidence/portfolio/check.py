"""Independent checker: imports nothing of the app. Reads API answers plus the raw price list from the database (psql)."""
import json,subprocess,os,sys,re,collections
from decimal import Decimal as D
# the shown currency per dollar, as the app rounds it to four decimals, is the second argument
F=sys.argv[1] if len(sys.argv)>1 else '/home/user/audit/lab/look.json'
PER=D(sys.argv[2]) if len(sys.argv)>2 else D(1)      # units of the shown currency for a dollar
out=subprocess.run(['psql','-h','localhost','-U','gos_owner','-d','gos_lab','-At','-F','\t','-c',
 "select p.id,m.score,m.price,p.amount,p.low,p.sold,m.jumped,p.set_name,p.name,p.rarity,p.game_slug||'/'||p.language,m.character,m.facts->'unknown',p.finish,p.released_on from market_signals m join price_products p on p.id=m.product_id"],env={**os.environ,'PGPASSWORD':'owner'},capture_output=True,text=True,check=True).stdout
DB={r[0]:r for r in (l.split('\t') for l in out.splitlines())}
RULE={'conservative':(90,'0.15','0.60',1,2,4),'balanced':(80,'0.25','0.70',1,3,3),'aggressive':(80,'0.50','1',2,4,3)}  # as the page's text says
def cost(p): o=p+5; return o*D('1.18') if o>75 else o
problems=collections.Counter(); ex=collections.defaultdict(list); n=0; stats=[]
def bad(k,w): problems[k]+=1; ex[k].append(w)
for key,d in json.load(open(F)).items():
    b,risk,w=key.split('/'); B=D(b); least,one,mk,ch,st,parts=RULE[risk]; one=D(one); mk=D(mk)
    usd=B/PER; c=d['chosen']; n+=1
    ids=[x['printing']['id'] for x in c]
    if ids!=d['basket']['ids'] or len(set(ids))!=len(ids): bad('ids',key)
    true=D(0); shown=D(0); mkt=collections.defaultdict(D)
    for x in c:
        r=DB[x['printing']['id']]; price,low=D(r[2]),D(r[4]); pay=max(price,low); k=cost(pay); true+=k; shown+=D(x['cost']); mkt[r[10]]+=k
        if abs(k*PER-D(x['cost']))>D('0.0051'): bad('cost of a card',(key,x['cost'],k*PER))
        if low>price*D('1.1'): bad('no offer near price',key)
        if r[6]=='t': bad('jumped',key)
        if D(r[1])<least: bad('score',key)
        if 4-len(json.loads(r[12]))<parts: bad('parts',key)
        if k>one*usd: bad('card share over the page text',(key,round(k/usd*100)))
        if k>max(D(55),one*usd): bad('card share over text and 55',key)
    if true>usd: bad('OVER BUDGET',(key,true,usd))
    if shown>B: bad('sum of shown costs over budget',(key,shown,B))
    if abs(true*PER-D(d['basket']['cost']))>D('0.0051'): bad('basket cost',key)
    if D(d['basket']['cost'])+D(d['basket']['left'])!=B: bad('spent+kept!=budget as shown',(key,str(D(d['basket']['cost'])+D(d['basket']['left']))))
    for m,v in mkt.items():
        if v>mk*usd: bad('market share over the page text',(key,m,round(v/usd*100)))
        if v>max(D(55),one*usd,mk*usd): bad('market share over code',key)
    cs=collections.Counter(DB[i][11] for i in ids); ss=collections.Counter(DB[i][7] for i in ids)
    if cs and max(cs.values())>ch: bad('character',(key,cs.most_common(1)))
    if ss and max(ss.values())>st: bad('set',(key,ss.most_common(1)))
    for q in('low','middle','high'):
        if abs(sum(D(x['net'][q]) for x in c)-D(d['basket']['net'][q]))>D('0.01')*len(c): bad('net',key)
    for x in d['opportunities']:
        if D(x['cost'])>B: bad('opportunity over budget',key)
        if D(x['cost'])/PER>max(D(55),one*usd): bad('opportunity over card limit',(key))
    for g in d['grading']:
        if D(g['graded']['paid'])>B: bad('grading over budget',key)
        stats
    op=sum(D(x['cost']) for x in d['opportunities']); gr=sum(D(g['graded']['paid']) for g in d['grading'])
    stats.append((key,float(true*PER),float(op),float(gr)))
print(n,'answers checked'); 
for k,v in problems.items(): print(f'{k}: {v} | {collections.Counter(str(e) for e in ex[k]).most_common(6)}')
json.dump(stats,open('/home/user/audit/lab/portfolio/stats.json','w'))
