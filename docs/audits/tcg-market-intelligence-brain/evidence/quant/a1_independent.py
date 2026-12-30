import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
d=load(); d.to_pickle('/home/user/audit/lab/quant/market.pkl')
r=score(d)
with conn() as c:
    cur=c.execute("select product_id::text id,score::float ps,facts,character,jumped pj from market_signals"); s=pd.DataFrame(cur.fetchall(),columns=['id','ps','facts','pc','pj'])
m=r.merge(s,on='id',how='outer',indicator=True); print(m._merge.value_counts().to_dict())
m=m[m._merge=='both']
print('max |score diff|',(m.score-m.ps).abs().max(),'n>0.01',((m.score-m.ps).abs()>.0051).sum())
for p in P: x=(m[p]-m.facts.map(lambda f:f['parts'][p])).abs(); print(p,x.max(),(x>.051).sum())
print('chars',(m.whom!=m.pc).sum(),m[m.whom!=m.pc][['name','whom','pc']].head(8).to_string())
print('jumped',(m.jumped!=m.pj).sum(),'peers',(m.peers!=m.facts.map(lambda f:f['peers'])).sum())
cmp_=m.facts.map(lambda f:float(f['comparable']) if f['comparable'] else np.nan); print('comparable reldiff',(np.exp(m.fair)/cmp_-1).abs().where(cmp_>1).max(), 'unknown',(m.unknown!=m.facts.map(lambda f:len(f['unknown']))).sum())
print(m.groupby('mk').agg(n=('id','size'),maxd=('score',lambda x:(x-m.loc[x.index,'ps']).abs().max())))
print('--- where comparables differ')
x=m.assign(d=(m.comparables-m.facts.map(lambda f:f['parts']['comparables'])).abs()); y=x[x.d>.051]
print(y.groupby('mk').agg(n=('d','size'),mx=('d','max')), y.cheap.round(12).value_counts().head(5), y[['name','peers','others','cheap','comparables']].head(5).to_string())
# same with the production quirk for "V." and ties broken by unrounded floats
d2=d.copy(); d2.loc[d2.name.str.contains('Ethanbaron V. Nusjuro',regex=False),'whom']='st. ethanbaron . nusjuro'
r=pd.concat([combine(raw_parts(q)) for _,q in d2.groupby('mk')]).merge(s,on='id'); print('after the V. quirk: max',(r.score-r.ps).abs().max())
z=[]
for _,q in d2.groupby('mk'):
    q=raw_parts(q)
    t=q.cheap.round(10); print(q.mk.iloc[0],'exact ties at comparables (rounded 1e-10):',t[t.notna()].duplicated(keep=False).sum(),'value 0:',(t==0).sum())
print('band changes (80/90) independent vs production',((m.score>=80)!=(m.ps>=80)).sum(),((m.score>=90)!=(m.ps>=90)).sum())
