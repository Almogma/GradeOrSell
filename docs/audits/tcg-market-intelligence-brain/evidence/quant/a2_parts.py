"""Correlations, effective weights, unknown parts, bias, extremes, float ties."""
import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
d=pd.read_pickle('market.pkl') if 0 else pd.read_pickle('/home/user/audit/lab/quant/market.pkl'); r=score(d)
pd.set_option('display.width',200)
for mk,x in r.groupby('mk'):
    print('==',mk,len(x)); print(x[P].corr('spearman').round(2).to_string())
    v=x.mean_.var(ddof=0); 
    print('effective weight (cov(part/4,mean)/var):',{p:round(np.cov(x[p]/4,x.mean_,ddof=0)[0,1]/v,2) for p in P},'part sd',x[P].std().round(1).to_dict(),'corr with score',{p:round(x[p].corr(x.score,'spearman'),2) for p in P})
    print('unknown share',{p:round(x[RAW[p]].isna().mean(),3) for p in P})
    for p in ['character','comparables']:
        u=x[x[RAW[p]].isna()]; k=x[x[RAW[p]].notna()]
        if len(u): print('  unknown',p,'n',len(u),'median score',u.score.median().round(1),'vs known',k.score.median().round(1),'| >=80',round((u.score>=80).mean(),3),'vs',round((k.score>=80).mean(),3),'| >=90',round((u.score>=90).mean(),3),'vs',round((k.score>=90).mean(),3),'median breadth part',u.breadth.median().round(0),k.breadth.median().round(0))
    x=x.assign(q=pd.qcut(x.price,5,labels=False,duplicates='drop'),year=x.rel.dt.year)
    g=x.groupby('q').agg(lo=('price','min'),hi=('price','max'),med=('score','median'),s80=('score',lambda s:(s>=80).mean()),**{p:(p,'median') for p in P}); print(g.round(2).to_string())
    x['era']=pd.cut(x.year,[1990,2003,2010,2016,2019,2022,2030],labels=['-2003','04-10','11-16','17-19','20-22','23+'])
    print(x.groupby('era',observed=True).agg(n=('id','size'),med=('score','median'),s80=('score',lambda s:(s>=80).mean()),**{p:(p,'median') for p in P}).round(2).to_string())
    top=x.rarity.value_counts().head(8).index; print(x[x.rarity.isin(top)].groupby('rarity').agg(n=('id','size'),med=('score','median'),s80=('score',lambda s:(s>=80).mean())).round(2).to_string())
    print('spearman score~price',round(x.score.corr(x.price,'spearman'),3),'score~own 13w change',round(x.score.corr(x.price/x.quarter,'spearman'),3))
    # distinct values
    print('distinct breadth values',x.breadth_n.nunique(),'mean of the parts for a score of 80 / 90',x[x.score>=80].mean_.min().round(1),x[x.score>=90].mean_.min().round(1),'IQR of mean',np.percentile(x.mean_,[25,75]).round(1))
    print('points of score per point of mean around 80:',round(((x.mean_>x[x.score>=80].mean_.min()-1)&(x.mean_<x[x.score>=80].mean_.min()+1)).mean()*100/2,2))
r['has_unknown']=r.unknown>0
