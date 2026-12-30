from common import *
f=day('2026-12-29').join(cards(),on='pid',how='inner'); f['month']=np.nan; f['quarter']=np.nan
T=date(2026,12,29)
ok=f[(f.mkt>=20)&(f.mkt<=2000)&(f.low>0)&(f.low<=f.mkt*1.1)&(pd.to_datetime(f.rel)<=pd.Timestamp('2025-12-29'))].copy()
ok['ch']=ok.name.map(character_of); f['ch']=f.name.map(character_of)
ok.to_pickle('/tmp/tc_ok.pkl'); f.to_pickle('/tmp/tc_f.pkl')
print('rankable',ok.groupby('cat').size().to_dict())
for c,x in ok.groupby('cat'):
    print('\n==',c,'distinct',x.ch.nunique(),'empty',(x.ch=='').sum())
    print(x.ch.value_counts().head(25).to_dict())
    # characters only once in market>=10
    print('sample chars', x.drop_duplicates('ch').sample(90,random_state=3)[['name','ch']].values.tolist())
