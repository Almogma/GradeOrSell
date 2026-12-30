from common import *
import subprocess
r=ranked(); r.to_pickle('/tmp/tc_r.pkl')
print(r.groupby('cat').size().to_dict(),'jumped',r.groupby('cat').jumped.sum().to_dict())
pd.set_option('display.width',260,'display.max_colwidth',60)
for c,x in r.groupby('cat'):
    t=x[~x.jumped].head(26)
    print('\n##',C[c]); print(t[['score','name','set','rarity','fin','mkt','low','comp','peers','others','chg','char','p_offers','p_breadth','p_character','p_comparables']].round(2).to_string(index=False))
    d=x.head(int(len(x)*.1)); vc=d.char.value_counts(); al=x.char.value_counts()
    print('top decile',len(d),'chars',d.char.nunique()); print({k:(int(v),int(al[k])) for k,v in vc.head(20).items()})
    b=x.drop_duplicates('char').sort_values('others',ascending=False).head(20); top20=set(b.char)
    print('highest breadth',[(k,int(o)+1) for k,o in zip(b.char,b.others)]); print('share of all',round(x.char.isin(top20).mean(),3),'share of decile',round(d.char.isin(top20).mean(),3))
    print('corr of score with parts',{p:round(x['score'].rank().corr(x['p_'+p].rank()),2) for p in PARTS})
    print('median mkt/breadth decile',d.mkt.median(),d.others.median(),'all',x.mkt.median(),x.others.median())
