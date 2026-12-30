from common import *
import warnings;warnings.filterwarnings('ignore')
from events import path,near
r=pd.read_pickle('/tmp/tc_r2.pkl')
# 1 promos really younger than a year: no price line at all in any weekly file up to a year ago
old=set()
for d in (D/'days').glob('*.parquet'):
    if d.stem<='2025-12-30': old|=set(pd.read_parquet(d,columns=['pid']).pid)
y=r[~r.pid.isin(old)] if 'pid' in r else r
print('ranked but no price line a year ago',y.groupby('cat').size().to_dict(),'of',r.groupby('cat').size().to_dict(),'decile',y[y.score>=90].groupby('cat').size().to_dict(),'>=80 & <=250 & not jumped',y[(y.score>=80)&(y.mkt<=250)&~y.jumped].groupby('cat').size().to_dict())
print(y.groupby(['cat','set','rel']).size().sort_values(ascending=False).head(16))
print(y[y.score>=80][['score','name','set','rel','mkt']].sort_values('score',ascending=False).head(30).round(1).to_string(index=False))
# 2 how these young promos did historically vs others: signal days
def ch(a,b,c):
    A=ranked(str(a)); p=day(b).mkt; A['c']=p.reindex(A.index)/A.mkt-1; return A[A['cat']==c]
days_=sorted(date.fromisoformat(x.stem) for x in (D/'days').glob('*.parquet')); last=days_[-1]
print('One Piece by signal day: median change to +13w and to +26w; score>=80 / all / DON>=80 / DON all')
out=[]
for i in range(13,len(days_)-13,6):
    t=days_[i]; R=ranked(str(t))
    row=[str(t)]
    for w in (13,26,52):
        u=t+timedelta(7*w)
        if u>last: continue
        p=day(u).mkt
        for c in C:
            A=R[R['cat']==c]; x=p.reindex(A.index)/A.mkt-1; n=C[c]
            row+= [f'{n} {w}w hi {x[A.score>=80].median():.2f} all {x.median():.2f}'+(f' DONhi {x[(A.score>=80)&(A.char=="don!! card")].median():.2f}' if c==68 else '')]
        wc=R[R.set.isin(['World Championship Decks'])]; x=p.reindex(wc.index)/wc.mkt-1; row+=[f'WCD {w}w {x.median():.2f}']
    print(' | '.join(row))
path('2025-11-11',3,'Surging Sparks','',weeks=(4,8,13,26,52))
path('2025-09-30',68,'^OP0[1-9]','(Hancock|Ace|Luffy \(061|Bon|Sanji|Cavendish|Rayleigh|Uso-Hachi|Rosinante|Limejuice)',weeks=(4,8,13,26,52),n=25)
path('2026-09-22',68,'','Mihawk',weeks=(1,2,4,8,13),n=12)
path('2026-11-10',68,'(EB05|OP13|OP01)','(Jewelry Bonney|Luffy|Trafalgar Law \(002)',weeks=(1,2,4,7),n=12)
path('2026-03-24',68,'','(Re-Quasar|Borsalino)',weeks=(1,2,4,8,13),n=8,minp=2)
