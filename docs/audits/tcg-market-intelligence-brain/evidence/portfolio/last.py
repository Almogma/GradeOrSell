import json,pickle,sys,re,numpy as np,pandas as pd
from collections import Counter
sys.path.insert(0,'/home/user/GradeOrSell/scripts/research')
from common import *
C,N=pickle.load(open('cand.pkl','rb')); L=json.load(open('../look.json')); S=pd.read_parquet('sig2.parquet')
full=[d for k,d in L.items() if d['chosen']]; print('non-empty baskets',len(full))
nm=lambda d,f:sum(any(f(x['printing']) for x in d['chosen']) for d in full)
print('with a World Championship card',nm(0,lambda p:'World Champ' in p['set_name']),'with DON',nm(0,lambda p:'DON!!' in p['name']),'names',Counter(x['printing']['name']+'|'+x['printing']['set_name'] for d in full for x in d['chosen']).most_common(6))
print('all one market',sum(len({(x['printing']['game'],x['printing']['language']) for x in d['chosen']})==1 for d in full))
real=[(k,c) for k,d in L.items() for c,n in Counter(re.sub(r'^.*?(\w+)$',r'\1',x['character']) for x in d['chosen']).items() if n>1]; print('same last word of the character',real[:10])
for r in PROFILES:
    a=sorted([c for c in C[r,52]],key=lambda c:(-c.score,c.cost)); print(r,'worth',len(a),'score of the 150th',a[149].score if len(a)>149 else None)
G=S[S.ok&~S.jumped&(S.score>=80)&(S.now<=250)&S.s52.notna()].copy(); G['p']=pd.cut(G.paid,[0,40,70,100,150,260]); G['half']=np.where(G.day<pd.Timestamp('2025-07-01'),1,2)
for m in(3,68):
    print(m); print(G[G.market==m].groupby(['p','half']).apply(lambda g:pd.Series({'n':len(g),'median price change 52w':(g.s52/g.paid-1).median(),'median net of cost':((g.s52*.8675-.4)/g.cost-1).median(),'lost':((g.s52*.8675-.4)<g.cost).mean()})).round(2).to_string())
T=pd.read_parquet('hist.parquet'); t=T[(T.plan==52)&(T.w==52)&(T.n>0)]; u=t[t.B==2500].groupby('risk')[['n','cost','net sale-10%,post5','net app']].mean(); print(u.round(0))
