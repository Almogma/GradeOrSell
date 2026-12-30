import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
rng=np.random.default_rng(3)
d=pd.read_pickle('market.pkl') if False else pd.read_pickle('/home/user/audit/lab/quant/market.pkl')
r=score(d).reset_index(drop=True); S=pd.read_pickle('/home/user/audit/lab/quant/scores.pkl'); Z=pd.read_pickle('/home/user/audit/lab/quant/panel.pkl')
MKS=['pokemon en','one-piece en','pokemon ja']
elig=lambda x:(~x.jumped)&(x.price.clip(lower=x.low)<=250)
def top(x,s,k): 
    return set(x.index[np.argsort(-s,kind='stable')[:k]])
print('## weights: Dirichlet(1,1,1,1), 1000 draws; share of production top kept')
for mk in MKS:
    x=r[r.mk==mk].reset_index(drop=True); e=x[elig(x)]; A=x[P].to_numpy(); base=x.mean_.to_numpy(); dec=len(x)//10
    W=rng.dirichlet([1]*4,1000); W2=rng.dirichlet([10]*4,1000)
    E=e.index.to_numpy(); 
    def kept(W):
        o=[];
        b10=set(E[np.argsort(-base[E])[:10]]); bd=set(np.argsort(-base)[:dec])
        for w in W:
            s=A@w; o.append((len(b10&set(E[np.argsort(-s[E])[:10]]))/10,len(bd&set(np.argsort(-s)[:dec]))/dec,pd.Series(s).corr(pd.Series(base),'spearman')))
        return np.array(o)
    for n,w in (('any',W),('near equal (each 25+-7)',W2)):
        o=kept(w); print(mk,n,'top10 mean/p10',o[:,0].mean().round(2),np.percentile(o[:,0],10).round(2),'decile',o[:,1].mean().round(2),np.percentile(o[:,1],10).round(2),'rank corr',o[:,2].mean().round(2),np.percentile(o[:,2],10).round(2))
    for i,p in enumerate(P):
        w=np.ones(4); w[i]=0; o=kept([w])[0]; print('   without',p,'top10',o[0],'decile',round(o[1],2),'corr',round(o[2],2))
print('## turnover week to week, last 26 weeks')
last=S.t.max()
for mk in MKS:
    m=S[S.mk==mk]; T=[]; 
    by={t:x for t,x in m[m.t>=last-26].groupby('t')}
    def sets(x):
        e=x[elig(x)&(x.unknown<=1)&(x.score>=80)]; return set(e.sort_values('score',ascending=False).id[:10]),set(x[x.score>=90].id),set(x[x.score>=80].id)
    q={t:sets(x) for t,x in by.items()}
    for lag in (1,4,13):
        v=np.array([[len(q[t][j]&q[t-lag][j])/max(1,len(q[t-lag][j])) for j in range(3)] for t in q if t-lag in q]); print(mk,'lag',lag,'w: stay in top10',v[:,0].mean().round(2),'90 band',v[:,1].mean().round(2),'80 band',v[:,2].mean().round(2))
    p=m[m.t>=last-26].pivot(index='t',columns='id',values='score'); dd=p.diff().abs().stack(); print('   |score change| in a week: median',dd.median().round(1),'p90',dd.quantile(.9).round(1),' cards that were ever >=80 in 26 weeks / size of band',int((p>=80).any().sum()),int((p.iloc[-1]>=80).sum()))
    # which part moves
    for c in P:
        pp=m[m.t>=last-26].pivot(index='t',columns='id',values=c).diff().abs().stack(); print('     ',c,'mean |change|',pp.mean().round(2),end='')
    print()
print('## noise in prices: Roll estimate from weekly changes, last 52 weeks, cards from $20')
mk_=Z['raw'].iloc[-53:]; lw=Z['low'].iloc[-53:]; keep=(mk_.iloc[-1]>=20)&(mk_.iloc[-1]<=2000)&(mk_.notna().sum()>=50); cards=Z['cards']
lp=np.log(mk_.loc[:,keep]); ds=lp.diff(); ro=(np.log(lw.loc[:,keep]/mk_.loc[:,keep])); dro=ro.diff()
SD={}
for mk in MKS:
    c=cards.index[(cards.mk==mk)].intersection(lp.columns)
    a,b=ds[c],ds[c].shift(1); ok=a.notna()&b.notna()
    f=lambda a,b:np.where(a.notna()&b.notna(),a*b,np.nan)
    clip=lambda x:x.clip(-.7,.7)
    cov=lambda q:np.nanmean(f(clip(q),clip(q.shift(1))),axis=0)
    cp,co=cov(ds[c]),cov(dro[c]); np_=np.sqrt(np.clip(-np.nanmean(cp),0,None)); no=np.sqrt(np.clip(-np.nanmean(co),0,None))
    SD[mk]=(np_,no); print(mk,len(c),'weekly |log change| price median/mean',np.nanmedian(ds[c].abs()).round(4),np.nanmean(ds[c].abs()).round(3),'noise sd price',round(float(np_),3),'offer/price ratio',round(float(no),3),'weekly sd of offer ratio',np.nanstd(clip(dro[c])).round(3),'share of weeks price stands still',np.nanmean((ds[c].abs()<1e-9).where(ds[c].notna())).round(2))
print('## noise simulation, 300 draws (Roll noise; student t4 shape)')
for mk in MKS:
    x=d[d.mk==mk].reset_index(drop=True); b=combine(raw_parts(x)); b=b.set_index('id')
    e=b[elig(b)&(b.unknown<=1)&(b.score>=80)]; t10=e.sort_values('score',ascending=False).index[:10]; b80=e.index; b90=e.index[e.score>=90]
    for name,(sp,so) in dict(half=(SD[mk][0]/2,SD[mk][1]/2),estimated=SD[mk],offers_only=(0,SD[mk][1]),price_only=(SD[mk][0],0),flat2_5=(.02,.05)).items():
        out=[];sc=[]
        for _ in range(100 if mk=='pokemon en' else 200):
            t=lambda n:rng.standard_t(4,n)/np.sqrt(2)
            y=x.copy(); q=np.exp(sp*t(len(y))); y['price']=y.price*q; y['low']=y.low*q*np.exp(so*t(len(y))) if so or 1 else y.low
            z=combine(raw_parts(y)).set_index('id'); z2=z[elig(z)&(z.unknown<=1)&(z.score>=80)].sort_values('score',ascending=False).index
            s=z.score
            out.append((np.isin(t10,z2[:10]).mean(),np.isin(b80,z2).mean(),np.isin(b90,s.index[s>=90]).mean())); sc.append(s.reindex(b80))
        o=np.array(out).mean(0); print(mk,name,f'sd {sp:.3f}/{so:.3f}','top10 stays',o[0].round(2),'80 band stays buyable',o[1].round(2),'90 stays 90',o[2].round(2),'sd of a score (band 80+)',pd.concat(sc,axis=1).std(axis=1).median().round(1))
