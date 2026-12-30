import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
S=pd.read_pickle('/home/user/audit/lab/quant/out.pkl'); B=S[(S.t%4==0)&S.ok&(S.unknown<=1)&(S.score>=80)]
def f(k,b): print(B.assign(q=pd.cut(k,b)).groupby(['mk','half','q'],observed=True).agg(n=('id','size'),lo52=('g52',lambda v:v.quantile(.1)),g26=('g26','median'),g52=('g52','median')).round(2).to_string())
print('by price'); f(B.price,[19,30,50,70,120,250]); print('by score'); f(B.score,[79.9,85,90,95,98,100])
x=B[(B.t<=98)]; print('top 10 of each day (one a character, three a set) against the rest of the 80+ band, 26w, median change:')
def ten(y): y=y.sort_values('score',ascending=False); y=y[~y.duplicated('whom')]; return y[y.groupby('set').cumcount()<3].head(10).index
top=np.concatenate([ten(y) for _,y in B.groupby(['mk','t'])]); print(B.assign(top=B.index.isin(top)).groupby(['mk','half','top']).agg(n=('id','size'),g26=('g26','median'),lo26=('g26',lambda v:v.quantile(.1)),g52=('g52','median')).round(2).to_string())
