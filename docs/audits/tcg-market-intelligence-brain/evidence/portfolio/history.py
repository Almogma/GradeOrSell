"""The app's own basket on past weeks (signals.rank on past prices, basket.choose), followed with the reviewer's own accounts.
Decided on day t with prices of t, bought a week later at max(market, lowest offer) if still on offer near the market, sold w weeks later."""
import sys,pickle,warnings,numpy as np,pandas as pd
from decimal import Decimal as D
sys.path.insert(0,'/home/user/GradeOrSell/scripts/research'); warnings.simplefilter('ignore')
from gradeorsell.modules.intelligence.basket import PROFILES,Candidate,choose
from gradeorsell.modules.intelligence.appraisal import appraise
from gradeorsell.modules.buying.rules import Terms
from gradeorsell.modules.grading.economics import Costs
from panel import at
COSTS=Costs(D(0),D('0.1325'),D('0.40')); TERMS=Terms(shipping=D(5),tax_rate=D('0.18'),tax_from=D(75))
MK={3:('pokemon','en'),68:('one-piece','en'),85:('pokemon','ja')}
P=pickle.load(open('panel.pkl','rb')); S=pd.read_parquet('sig.parquet')
last=P.market.ffill()
S['now']=at(P,P.market,S,0); S['low0']=at(P,P.low,S,0); wk=at(P,P.market,S,1); of=at(P,P.low,S,1)
S['paid']=np.fmax(wk,of); S['ok']=of<=1.1*np.fmin(wk,1.1*S.now)
for w in(13,26,52): S[f's{w}']=at(P,last,S,1+w); S[f'known{w}']=~np.isnan(at(P,P.market,S,1+w))
S['pay0']=np.fmax(S.now,S.low0)
land=lambda p:np.where(p+5>75,(p+5)*1.18,p+5)
S['cost']=land(S.paid)
SC={'app':(1,0),'post5':(1,5),'post15':(1,15),'sale-10%':(.9,0),'sale-10%,post5':(.9,5),'sale-10%,post15':(.9,15)}
def back(s,sc): f,post=SC[sc]; return np.maximum(s*f*(1-.1325)-.40-post,0)
rng=np.random.default_rng(1); out=[]; shown=[]
days=sorted(S.day.unique())
for day in days:
    d=S[(S.day==day)]
    pool=d[d.ok].reset_index(drop=True); pc=pool.cost.to_numpy(); order=np.argsort(pc); pc=pc[order]
    good=d[(d.score>=80)&~d.jumped&(d.pay0<=250)].set_index('key')
    for w0 in(52,26):
        able=[]
        for c in good.itertuples():
            a=appraise(D(str(round(c.pay0,2))),c.score,MK[c.market],w0,COSTS,TERMS)
            able.append(Candidate(c.Index,c.score,a.cost,a.net,c.whom,c.set,MK[c.market],4-c.unknown))
        for risk,p in PROFILES.items():
            if w0==26 and risk!='aggressive': continue
            for B in(100,250,500,1000,2500,5000,10000):
                b=choose(able,D(B),p)
                if not b.cards: out.append(dict(day=day,plan=w0,risk=risk,B=B,w=w0,n=0)); continue
                k=good.loc[[c.key for c in b.cards]]; k=k[k.ok]
                for w in(13,26,52):
                    if day+pd.Timedelta(weeks=w+1)>P.days[-1]: continue
                    sold=k[f's{w}'].fillna(0).to_numpy(); line=dict(day=day,plan=w0,risk=risk,B=B,w=w,n=len(k),lost_offer=len(b.cards)-len(k),cost=k.cost.sum(),missing=(~k[f'known{w}']).sum(),plo=float(b.net.low),pmi=float(b.net.middle),phi=float(b.net.high),pcost=float(b.cost))
                    # random cards of about the same cost, 100 baskets
                    lo=np.searchsorted(pc,k.cost.to_numpy()*.85); hi=np.maximum(np.searchsorted(pc,k.cost.to_numpy()*1.15),lo+1)
                    pick=order[np.minimum(rng.integers(lo,hi,(100,len(k))),len(pc)-1)]
                    rs=pool[f's{w}'].fillna(0).to_numpy()[pick]; rc=pool.cost.to_numpy()[pick].sum(1)
                    for sc in SC:
                        line['net '+sc]=back(sold,sc).sum()-line['cost']; r=(back(rs,sc).sum(1)/rc-1); line['rnd '+sc]=r.mean(); line['rndlost '+sc]=(r<0).mean(); line['beat '+sc]=(line['net '+sc]/line['cost']>r).mean() if line['cost'] else np.nan
                    out.append(line)
T=pd.DataFrame(out); T.to_parquet('hist.parquet'); S.to_parquet('sig2.parquet'); print(len(T),len(days))
