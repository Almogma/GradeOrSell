from common import *
import warnings;warnings.filterwarnings('ignore')
f=frame(); r=pd.read_pickle('/tmp/tc_r.pkl')
T=pd.Timestamp('2026-12-29'); f['rel']=pd.to_datetime(f.rel)
g=f[(f.mkt>=10)&(T-f.rel>=pd.Timedelta(days=60))].copy()
g['ver']=g.name.map(version_of); g['yr']=g.rel.dt.year
g['n_set']=g.groupby(['cat','set','rarity','fin','ver']).mkt.transform('size')
k=['cat','rarity','fin','ver']
g['n_mk']=g.groupby(k).mkt.transform('size'); g['med_mk']=g.groupby(k).mkt.transform('median')
g['fb']=g.n_set<4
r=r.join(g[['ver','yr','n_set','n_mk','med_mk','fb']],rsuffix='_g')
print('fallback share of ranked',r.groupby('cat').fb.mean().round(3).to_dict(),'top decile',r[r.score>=90].groupby('cat').fb.mean().round(3).to_dict())
yr=g.groupby(k).yr.agg(['min','max','size'])
r=r.join(yr,on=k); r['span']=r['max']-r['min']
print('fallback with span>=10y',{c:round(((x.fb)&(x.span>=10)).mean(),3) for c,x in r.groupby('cat')},'in decile',{c:round(((x.fb)&(x.span>=10)).mean(),3) for c,x in r[r.score>=90].groupby('cat')})
# biggest market-wide groups with span and price dispersion by era
g['era']=pd.cut(g.yr,[1990,2003,2010,2016,2020,2030],labels=['WotC','EX/DP','BW/XY','SM','SwSh+'])
use=r[r.fb].groupby(k).size().sort_values(ascending=False).head(14)
for key,n in use.items():
    q=g[(g['cat']==key[0])&(g.rarity==key[1])&(g.fin==key[2])&(g.ver==key[3])]
    print(key,'used by',n,'group',len(q),'median by era',{e:(round(v,1),int(m)) for e,v,m in zip(*[q.groupby('era',observed=True).mkt.agg(['median','size']).reset_index().T.values[i] for i in range(3)])})
# within-set version: multiple brackets
def vs(n): return [p.strip('()[] ') for p in re.findall(r"\([^()]*\)|\[[^\[\]]*\]",n) if not p.strip('()[] ').isdigit()]
r['br']=r.name.map(lambda n:len(vs(n))); print('>=2 word brackets',r.groupby('cat').br.apply(lambda s:(s>=2).mean()).round(3).to_dict())
print(r[r.br>=2].ver.value_counts().head(15).to_dict())
for v in ['staff','gold','(alternate art)']:
    pass
q=g[(g['cat']==68)]; print(q.groupby(['rarity','ver']).mkt.agg(['median','size']).sort_values('size',ascending=False).head(45).to_string())
# version hidden in ver: manga marker
m=q[q.name.str.contains('Manga')]; print(m[['name','set','rarity','mkt','ver']].sort_values('mkt').to_string())
