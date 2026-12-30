from common import *
import runpy,io,contextlib
import gradeorsell.modules.intelligence.signals as S
with contextlib.redirect_stdout(io.StringIO()): B=runpy.run_path('/home/user/audit/lab/tcg/basket_t.py',run_name='x')
rr=B['r']; tc=B['true_chars']; old=rr.score
name2={}
f=frame(); L={c:listings(x) for c,x in f.groupby('cat')}
c=cards()
orig=S.character_of
new={}
for cat,ls in L.items():
    m={}
    for l in ls:
        ch=orig(l.name); row={'cat':cat,'name':l.name,'char':ch}; t=tc(pd.Series(row)); m[l.name]=t[0] if len(t)==1 else ' & '.join(sorted(t))
    S.character_of=lambda n,m=m:m[n]
    for s in S.rank(ls,date(2026,12,29)): new[s.key]=s.score
rr=rr.assign(new=pd.Series(new))
rr['chg']=(rr.new-rr.score)
for cat,x in rr.groupby('cat'):
    a=set(x[x.score>=90].index); b=set(x[x.new>=90].index); print(C[cat],'top decile kept',round(len(a&b)/len(a),3),'cards moving >20 points',round((x.chg.abs()>20).mean(),3),'max',round(x.chg.max(),1),round(x.chg.min(),1))
    print(x[(x.new>=90)&(x.score<90)].sort_values('chg',ascending=False)[['name','set','mkt','score','new']].head(8).round(1).to_string(index=False)); print('leaving',x[(x.new<90)&(x.score>=90)].name.head(12).tolist())
