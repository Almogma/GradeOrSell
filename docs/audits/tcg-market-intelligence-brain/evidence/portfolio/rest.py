import json,pickle,sys,numpy as np,pandas as pd
sys.path.insert(0,'/home/user/GradeOrSell/scripts/research')
from common import *
from common import _value
C,N=pickle.load(open('cand.pkl','rb')); L=json.load(open('../look.json')); P=pickle.load(open('panel.pkl','rb')); S=pd.read_parquet('sig2.parquet')
print('SMALLEST budget that buys anything'); 
for (r,w),l in C.items():
    if l: print(' ',r,w,'cheapest candidate $%.2f'%min(c.cost for c in l), 'first budget that buys', next((b for b in range(20,300) if choose(l,D(b),PROFILES[r]).cards),None))
    else: print(' ',r,w,'no candidate at any budget')
last={k:(P.market.iloc[-1][k],P.low.iloc[-1][k],P.mid.iloc[-1][k]) for k in P.market.columns if P.market.iloc[-1][k]>=20}
bykey={}
for k,v in last.items(): bykey.setdefault(k.split(':')[0],{})[k.split(':',1)[1]]=v
def mid(x):
    import re
    pid=re.search(r'product/(\d+)',x['printing']['url']).group(1); f=bykey.get(pid,{}); v=f.get(x['printing']['finish']); return v[2] if v else np.nan
print('AVAILABILITY: basket at the median offer (mid) instead of the market price; offers')
land=lambda p:(p+5)*1.18 if p+5>75 else p+5
for k in('100/balanced/52','500/conservative/52','500/balanced/52','500/aggressive/52','1000/aggressive/52','2500/aggressive/52','2500/balanced/52'):
    ch=L[k]['chosen']; m=[mid(x) for x in ch]; pay=[float(x['pay']) for x in ch]; low=[float(x['lowest_offer']) for x in ch]
    c=sum(land(max(a,b)) for a,b in zip(m,pay) if a==a); B=float(k.split('/')[0])
    print(' ',k,'n',len(ch),'mid known',sum(a==a for a in m),'median mid/pay %.2f'%np.nanmedian(np.array(m)/pay),'cost shown %.0f'%float(L[k]['basket']['cost']),'at median offer %.0f'%c,'over budget %+.0f'%(c-B),'| lowest offer = market price in',sum(abs(a-b)<.005 for a,b in zip(low,pay)),'| lowest under 80%% of market in %d'%sum(a<.8*b for a,b in zip(low,pay)))
print('LISTS within a budget')
for B in(100,250,500,1000):
    d=L[f'{B}/balanced/52']; ids={x['printing']['id'] for x in d['chosen']}; g=d['grading']; gp=sum(float(x['graded']['paid']) for x in g)
    print(' ',B,'basket %.0f'%float(d['basket']['cost']),'opportunities %d cost %.0f, in basket too %d'%(len(d['opportunities']),sum(float(x['cost']) for x in d['opportunities']),sum(x['printing']['id'] in ids for x in d['opportunities'])),'grading %d paid %.0f'%(len(g),gp),'basket+cheapest grading item %.0f'%(float(d['basket']['cost'])+min([float(x['graded']['paid']) for x in g],default=0)),'all',round(float(d['basket']['cost'])+gp))
print('GRADING rows: price against lowest offer')
for x in L['10000/balanced/52']['grading']:
    g=x['graded']; import re
    pid=re.search(r'product/(\d+)',x['printing']['url']).group(1); v=bykey.get(pid,{}).get(x['printing']['finish']); print(' ',x['printing']['name'],x['price'],'low/mid',v and v[1:],'paid',g['paid'],'landed+5(tax) %.2f'%land(float(x['price'])),'avg',g['average'])
print('BOOTSTRAP of today\'s baskets from past gains of the same market and band (all days, all cards to $250, not jumped, on offer)')
rng=np.random.default_rng(3); g=S[S.ok&~S.jumped&(S.now<=250)]
MK={('pokemon','en'):3,('one-piece','en'):68,('pokemon','ja'):85}
band=lambda s:90 if s>=90 else 80
for w in(52,26):
    G=g[g[f's{w}'].notna()&(g.score>=80)].assign(gain=lambda t:t[f's{w}']/t.paid-1,b=lambda t:np.where(t.score>=90,90,80)); grp={k:v.gain.to_numpy() for k,v in G.groupby(['market','b'])}; gday={k:v.gain.to_numpy() for k,v in G.groupby(['day','market','b'])}; days=sorted(G.day.unique())
    for r,B in(('balanced',100),('balanced',500),('conservative',500),('aggressive',500),('balanced',2500),('aggressive',2500)):
        b=choose(C[r,w],D(B),PROFILES[r])
        if not b.cards: continue
        pay=np.array([N[c.key][3] for c in b.cards]); cost=float(b.cost); K=[(MK[c.market],band(c.score)) for c in b.cards]
        def res(same):
            out=[]
            for _ in range(8000):
                dd=days[rng.integers(len(days))]; x=[]
                for k in K:
                    a=gday.get((dd,)+k) if same else grp[k]
                    if a is None or not len(a): a=grp[k]
                    x.append(a[rng.integers(len(a))])
                out.append((np.maximum(pay*(1+np.array(x))*.8675-.4,0)).sum()-cost)
            return np.array(out)
        i,s=res(False),res(True); q=lambda a:' '.join('%.0f'%z for z in np.percentile(a,[10,50,90]))
        n=b.net; print(' ',r,B,w,'weeks; printed %.0f %.0f %.0f'%(n.low,n.middle,n.high),'| independent',q(i),'| cards of the same week',q(s),'| P(below printed low) %.1f%%, above printed high %.1f%%'%(100*(s<float(n.low)).mean(),100*(s>float(n.high)).mean()),'mean %.0f, loss %.0f%%'%(s.mean(),100*(s<0).mean()))
