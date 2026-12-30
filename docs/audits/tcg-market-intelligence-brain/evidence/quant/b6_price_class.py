import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
S=pd.read_pickle('/home/user/audit/lab/quant/out.pkl'); S=S[(S.t>=26)&(S.t%2==0)&S.g52.notna()&~S.jumped&(S.price<=250)]
Z=pd.read_pickle('/home/user/audit/lab/quant/panel.pkl'); M,L=Z['mkt'].to_numpy(),Z['low'].to_numpy(); c=S.c.to_numpy();t=S.t.to_numpy()
S=S[L[t+1,c]<=1.1*np.fmin(M[t+1,c],1.1*M[t,c])]; S['band']=pd.cut(S.score,[0,50,80,90,100],right=False,labels=[0,50,80,90]).fillna(90)
q=S.groupby(['mk','band','half'],observed=True).g52.quantile([.1,.5,.9]).unstack(); print(q.round(2).to_string())
a=S[S.score>=80].assign(p=lambda d:pd.cut(d.price,[19.9,30,50,70,120,250])); q=a.groupby(['mk','band','p','half'],observed=True).g52.quantile([.1,.5]).unstack().groupby(level=[0,1,2],observed=True).min(); print('weaker half by price\n',q.round(2).unstack(2).to_string())
