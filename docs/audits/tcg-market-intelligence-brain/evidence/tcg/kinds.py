from common import *
import json
r=pd.read_pickle('/tmp/tc_r2.pkl'); r['d']=r.score>=90; r['q']=r.low/r.mkt
r['era']=pd.cut(r.yr,[1990,2003,2010,2016,2020,2030],labels=['WotC','EX/DP','BW/XY','SM','SwSh+'])
for c,x in r[r['cat']!=68].groupby('cat'): print(C[c],x.groupby('era',observed=True).agg(n=('d','size'),decile=('d','mean'),low_mkt=('q','median'),off=('p_offers','median'),comp=('p_comparables','median')).round(2).to_string())
print('by 1st ed/unlimited',r[r['cat']==3].groupby('fin').agg(n=('d','size'),decile=('d','mean'),low=('q','median')).round(2).to_string())
for c,x in r.groupby('cat'):
    g=x.groupby('set').agg(n=('d','size'),top=('d','sum'),share=('d','mean'),b=('score',lambda s:(s>=80).sum())).sort_values('top',ascending=False).head(14); print(C[c]); print(g.round(2).to_string())
s=r[r.set.isin(['World Championship Decks','Jumbo Cards','League & Championship Cards','Prize Pack Series Cards'])]
print(s.groupby('set').agg(n=('d','size'),top=('d','sum'),b80=('score',lambda s:(s>=80).sum())))
print(s[(s.score>=90)&(s.set.isin(['World Championship Decks','Jumbo Cards']))][['score','name','set','mkt','comp','mid_peers','peers']].round(1).to_string(index=False))
# where do the wrongly split Pokemon stand
import runpy,io,contextlib
with contextlib.redirect_stdout(io.StringIO()): B=runpy.run_path('/home/user/audit/lab/tcg/basket_t.py',run_name='x'); 
rr=B['r'].copy(); p=rr[rr['cat']!=68]; p=p[p.hp!='']
p['kind']=['multi' if len(t)>1 else 'ok' if t[0]==ch else 'split' for t,ch in zip(p.true,p.char)]
print(p.groupby(['cat','kind']).agg(n=('score','size'),med=('score','median'),top10=('score',lambda s:(s>=90).mean()),top20=('score',lambda s:(s>=80).mean()),breadth=('p_breadth','median'),unk=('unknown',lambda s:s.str.contains('character').mean())).round(2))
# species with >=2 labels among possible balanced buys
e=rr[(rr.score>=80)&~rr.jumped&(rr.mkt<=250)].explode('true'); g=e.groupby(['cat','true']).char.agg(lambda s:sorted(set(s))); g=g[g.map(len)>=2]; print(len(g)); print(g.to_string())
g2=e.assign(m=e['cat'].map(lambda c:'pkm' if c!=68 else 'op')).groupby(['m','true']).char.agg(lambda s:len(set(s))); print('max labels',g2.sort_values(ascending=False).head(12).to_dict())
o=rr[rr['cat']==68]; print('OP: DON share ranked',(o.char=='don!! card').mean(),'in decile',(o[o.score>=90].char=='don!! card').mean(),'median score',o[o.char=='don!! card'].score.median()); d=o[o.char=='don!! card']; print(d[['p_breadth','p_character','p_comparables','p_offers']].median().to_dict())
