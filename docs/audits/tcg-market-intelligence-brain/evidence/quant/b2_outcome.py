"""Past outcomes: weights, standing still, old jumps, selection by stale prices. Independent score."""
import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
rng=np.random.default_rng(5)
S=pd.read_pickle('/home/user/audit/lab/quant/scores.pkl'); Z=pd.read_pickle('/home/user/audit/lab/quant/panel.pkl')
M,L=Z['mkt'].to_numpy(),Z['low'].to_numpy(); col=pd.Series(range(M.shape[1]),Z['mkt'].columns); n=len(M)
S['c']=col[S.id].to_numpy()
def at(A,t,c): 
    o=np.full(len(t),np.nan); k=(t>=0)&(t<n); o[k]=A[t[k],c[k]]; return o
t,c=S.t.to_numpy(),S.c.to_numpy()
S['paid']=np.fmax(at(M,t+1,c),at(L,t+1,c))
for w in (13,26,52): S[f'g{w}']=at(M,t+1+w,c)/S.paid-1
still=(np.abs(np.diff(np.log(M),axis=0))<1e-9).astype(float); still[np.isnan(np.diff(np.log(M),axis=0))]=np.nan; still=np.vstack([np.full(M.shape[1],np.nan),still])
cs=pd.DataFrame(still).rolling(26,min_periods=8).mean().to_numpy(); S['still']=at(cs,t,c)
S['half']=np.where(S.day<'2025-07-01',1,2)
S['ok']=(~S.jumped)&(S.price.clip(lower=S.low)<=250)
S.to_pickle('/home/user/audit/lab/quant/out.pkl')
print('## evidence for the weights: rank correlation with 26-week change (days every 4 weeks), 300 random weightings')
X=S[(S.t%4==0)&S.g26.notna()]; W=np.vstack([np.ones(4)/4,np.eye(4),rng.dirichlet([1]*4,300)])
IC={}
for (mk,h),x in X.groupby(['mk','half']):
    acc=[]
    for _,y in x.groupby('t'):
        A=(y[P].to_numpy()@W.T); R=pd.DataFrame(A).rank().to_numpy(); g=y.g26.rank().to_numpy(); R=(R-R.mean(0))/R.std(0); g=(g-g.mean())/g.std(); acc.append((R*g[:,None]).mean(0))
    v=np.mean(acc,0); IC[mk,h]=v; print(mk,h,'days',len(acc),'equal',v[0].round(3),'single parts',dict(zip(P,v[1:5].round(3))),'share of random weights that beat equal',(v[5:]>v[0]).mean().round(2),'best random',v[5:].max().round(3))
for mk in ('pokemon en','one-piece en','pokemon ja'):
    a,b=IC[mk,1][5:],IC[mk,2][5:]; k=a.argmax(); print(mk,'best weights of half 1',W[5+k].round(2),'half 1',a[k].round(3),'-> half 2',b[k].round(3),'equal in half 2',IC[mk,2][0].round(3),'corr of the weightings between halves',np.corrcoef(a,b)[0,1].round(2))
print('## stands still'); now=S[S.t==S.t.max()]
for mk,x in now.groupby('mk'):
    q=pd.cut(x.still,[-.01,.1,.5,.8,1]); print(mk,x.assign(q=q).groupby('q',observed=True).agg(n=('id','size'),med=('score','median'),s80=('score',lambda s:(s>=80).mean()),s90=('score',lambda s:(s>=90).mean()),offers=('offers','median')).round(2).to_string()); b=x[(x.score>=80)&x.ok&(x.unknown<=1)]; print('   buyable from 80:',len(b),'stood still >=80% of weeks',(b.still>=.8).sum(),'>=50%',(b.still>=.5).sum(),'corr score~still',round(x.score.corr(x.still,'spearman'),2))
print('## result of the 80+ band by standing still (26w and 52w, bought a week later; days every 4 weeks)')
B=S[(S.score>=80)&S.ok&(S.t%4==0)]; B=B.assign(q=pd.cut(B.still,[-.01,.1,.5,.8,1]))
print(B.groupby(['mk','q'],observed=True).agg(n=('id','size'),g26=('g26','median'),lo26=('g26',lambda v:v.quantile(.1)),g52=('g52','median')).round(2).to_string())
print('## old jumps: rose >50% between 13 and 4 weeks ago, and less than 25% since')
B=S[(S.t%4==0)&S.ok&S.month.notna()&S.quarter.notna()]; old=(B.month/B.quarter>1.5)
for thr in (0,80):
    y=B[B.score>=thr]; o=old[y.index]; a=y.assign(o=o)
    print('score >=',thr); print(a.groupby(['mk','half','o']).agg(n=('id','size'),g13=('g13','median'),g26=('g26','median'),lo26=('g26',lambda v:v.quantile(.1))).round(2).to_string())
x=now[now.ok&(now.score>=80)&(now.unknown<=1)]; o=x.month/x.quarter; print('today buyable from 80 that rose >25/50/100% between 13 and 4 weeks ago',(o>1.25).sum(),(o>1.5).sum(),(o>2).sum(),'of',len(x))
print('## jumped cards'); B=S[(S.t%4==0)&(S.price<=250)]; print(B.groupby(['mk','half','jumped']).agg(n=('id','size'),g13=('g13','median'),g26=('g26','median')).round(2).to_string())
print('## unknown parts, results'); print(B[~B.jumped].assign(u=B.unknown>0).groupby(['mk','half','u']).agg(n=('id','size'),score=('score','median'),g26=('g26','median')).round(2).to_string())
