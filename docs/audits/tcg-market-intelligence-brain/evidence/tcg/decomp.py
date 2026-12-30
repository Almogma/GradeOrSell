from common import *
from gradeorsell.modules.intelligence.signals import _usual_prices
from math import log,exp
f=frame(); r=pd.read_pickle('/tmp/tc_r.pkl'); T=date(2026,12,29); res={}
for c,x in f.groupby('cat'):
    comp=[l for l in listings(x) if l.price>=10 and T-l.released_on>=timedelta(60)]; u=_usual_prices(comp)
    for l in comp: res[l.key]=(exp(u[l.key][0]),u[l.key][1])
r['mid_peers']=[res[k][0] for k in r.index]; r['prem']=r.comp/r.mid_peers
r['yr']=r.rel.str[:4].astype(int); r.to_pickle('/tmp/tc_r2.pkl')
d=r[r.score>=90]
for c,x in d.groupby('cat'):
    a=x[(x.mkt>=x.mid_peers)]; b=a[(a.p_comparables>=70)]
    print(C[c],'decile',len(x),'priced at/above the middle of its peers',len(a),round(len(a)/len(x),3),'... yet comparables part >=70',len(b),round(len(b)/len(x),3), 'premium factor median',round(x.prem.median(),2),'peers>=4 but price above peers mid & called cheap (comp>price)',((x.mkt>=x.mid_peers)&(x.comp>x.mkt)).sum())
    print(b.sort_values('comp',ascending=False)[['name','set','mkt','mid_peers','comp','others']].head(12).round(1).to_string(index=False))
    w=x.assign(ratio=x.comp/x.mkt).sort_values('ratio',ascending=False).head(14)
    print('biggest claims',w[['name','set','rarity','fin','mkt','mid_peers','peers','comp','ratio']].round(1).to_string(index=False))
