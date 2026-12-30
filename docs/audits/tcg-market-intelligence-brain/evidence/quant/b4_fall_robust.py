import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
S=pd.read_pickle('/home/user/audit/lab/quant/out.pkl'); Z=pd.read_pickle('/home/user/audit/lab/quant/panel.pkl')
S['m']=S.price/S.month-1; S['q']=S.price/S.quarter-1
B=S[(S.t%4==0)&S.ok&(S.unknown<=1)&S.m.notna()]
print('## cards from 80 by the change of the last month')
b=B[B.score>=80].assign(f=lambda t:pd.cut(t.m,[-1,-.25,-.1,.25],labels=['fell >25%','fell 10-25%','other']))
print(b.groupby(['mk','half','f'],observed=True).agg(n=('id','size'),g13=('g13','median'),lo13=('g13',lambda v:v.quantile(.1)),g26=('g26','median'),lo26=('g26',lambda v:v.quantile(.1)),g52=('g52','median')).round(2).to_string())
n=S[(S.t==S.t.max())&S.ok&(S.score>=80)&(S.unknown<=1)]; print('today, buyable from 80:',n.groupby('mk').m.agg(size='size',fell10=lambda v:(v<=-.1).sum(),fell25=lambda v:(v<=-.25).sum(),med='median').round(2).to_string())
print('## did the price fall lift the score? OP cards from 80 that fell >25%: parts now / month ago')
# robust character part
import warnings; warnings.simplefilter('ignore')
from concurrent.futures import ProcessPoolExecutor
def variant(i):
    M,L,C=Z['mkt'],Z['low'],Z['cards']; d=C.assign(price=M.iloc[i],low=L.iloc[i],month=M.iloc[i-4],quarter=M.iloc[i-13],week=M.iloc[i-1]); d=d[d.price>=5].reset_index(names='id'); today=M.index[i]
    o=[]
    for mk,x in d.groupby('mk'):
        r=combine(raw_parts(x,today)); lim=np.log(1.5); q=x.assign(quarter=x.price/np.exp(np.log(x.price/x.quarter).clip(-lim,lim)))
        z=combine(raw_parts(q,today)); r['sw']=z.score; r['cw']=z.character
        known=r[[RAW[p] for p in P]].notna().to_numpy(); r['sk']=pct(np.where(known,r[P],0).sum(1)/known.sum(1)).to_numpy(); r['t']=i; o.append(r[['id','t','mk','score','sw','sk','character','cw','unknown','jumped','price','low']])
    return pd.concat(o)
with ProcessPoolExecutor(4) as p: V=pd.concat(p.map(variant,range(16,125,4)))
M,L=Z['mkt'].to_numpy(),Z['low'].to_numpy(); c=pd.Series(range(M.shape[1]),Z['mkt'].columns)[V.id].to_numpy(); t=V.t.to_numpy()
V['g']=M[np.minimum(t+27,150),c]/np.fmax(M[np.minimum(t+1,150),c],L[np.minimum(t+1,150),c])-1; V.loc[t+27>150,'g']=np.nan; V=V[V.g.notna()]
for mk,x in V.groupby('mk'): print(mk,'rank corr 26w:',{k:round(np.nanmean([y[k].corr(y.g,'spearman') for _,y in x.groupby('t')]),3) for k in('score','sw','sk','character','cw')},'median of 80+:',{k:round(x[(x[k]>=80)&~x.jumped&(x.price<=250)].g.median(),3) for k in('score','sw','sk')})
print('sw: changes of other cards cut at +-50%; sk: mean over the known parts only')
print('sk: share of 80+ with an unknown part',{k:round((V[V[k]>=80].unknown>0).mean(),3) for k in('score','sk')})
from gradeorsell.modules.marketplaces.plausible import Comparison; from decimal import Decimal as D
for nm,f,cur in(('x3.7 with the label USD',3.7,'USD'),('x3.7 with the label ILS',3.7,'ILS'),('x150 with the label JPY',150,'JPY'),('x150 with the label USD',150,'USD'),('cents instead of dollars',100,'USD')):
    k=Comparison(); k.add({str(i):(D(10),'USD') for i in range(100)},[(str(i),(D(10)*D(str(f)),cur)) for i in range(100)])
    try: k.check('x'); print('plausibility:',nm,'-> accepted')
    except Exception as e: print('plausibility:',nm,'-> refused')
d=score(pd.read_pickle('/home/user/audit/lab/quant/market.pkl')); g=d[(d.score>=80)&~d.jumped&(d.price<=250)&(d.unknown<=1)]
print('character part >=60 (shown as "Character rising") though the others fell:'); print(g[g.ochg.notna()].assign(w=lambda t:(t.character>=60)&(t.ochg<-.005)).groupby('mk').agg(n=('id','size'),w=('w','sum'),worst=('ochg','min')).to_string())
print('median change of others by market',d.groupby('mk').ochg.median().round(3).to_dict(),'change needed for part 60',{m:round(x.ochg[x.character>=60].min(),3) for m,x in d.groupby('mk')})
