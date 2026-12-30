import pandas as pd,numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
T=pd.read_parquet('hist.parquet'); N=T[T.n==0]; print('empty baskets',N.groupby(['plan','risk']).size().to_dict()); T=T[T.n>0].copy()
SC=['app','post5','post15','sale-10%','sale-10%,post5','sale-10%,post15']
T['half']=np.where(T.day<pd.Timestamp('2025-07-01'),1,2)
def tab(g):
    r={'days':len(g),'n':g.n.mean(),'spent':g.cost.mean()}
    for s in SC:
        x=g['net '+s]/g.cost; r[s]=x.mean(); r['lost '+s]=(x<0).mean()
    x=g['net app']/g.cost; r['worst']=x.min(); r['rnd']=g['rnd app'].mean(); r['rndlost']=g['rndlost app'].mean(); r['beat']=g['beat app'].mean(); r['rnd post5-10%']=g['rnd sale-10%,post5'].mean()
    return pd.Series(r)
print(T.groupby(['plan','w','risk','B']).apply(tab).round(2).to_string())
print('\nby half, $500 and $2500'); print(T[T.B.isin([500,2500])].groupby(['plan','w','risk','B','half']).apply(lambda g:pd.Series({'days':len(g),'app':(g['net app']/g.cost).mean(),'lost':(g['net app']<0).mean(),'worst':(g['net app']/g.cost).min(),'-10%+5':(g['net sale-10%,post5']/g.cost).mean(),'lost2':(g['net sale-10%,post5']<0).mean(),'rnd':g['rnd app'].mean()})).round(2).to_string())
H=T[T.plan==T.w]; print('\nprinted range against real result (same plan as horizon)')
print(H.groupby(['plan','risk','B']).apply(lambda g:pd.Series({'days':len(g),'below low':(g['net app']<g.plo).mean(),'below middle':(g['net app']<g.pmi).mean(),'above high':(g['net app']>g.phi).mean(),'printed lo/mi/hi % of cost':' '.join(f'{(g[c]/g.pcost).mean():.0%}' for c in('plo','pmi','phi')),'real p10/50/90':' '.join(f'{q:.0%}' for q in (g['net app']/g.cost).quantile([.1,.5,.9]))})).to_string())
print('\nmissing prices at sale, share of cards',T.missing.sum()/T.n.sum(),'not on offer a week later',T.lost_offer.sum()/(T.n+T.lost_offer).sum())
