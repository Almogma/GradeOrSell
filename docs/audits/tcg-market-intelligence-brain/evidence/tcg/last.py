from common import *
import warnings;warnings.filterwarnings('ignore')
r=pd.read_pickle('/tmp/tc_r2.pkl'); c=cards()
r['ver']=r.name.map(version_of); r['kn']=~r.unknown.str.contains('comparables')
for cat,x in r.groupby('cat'):
    d=x[x.score>=90]
    print(C[cat],'peers==1',round((x.peers==1).mean(),3),'decile',round((d.peers==1).mean(),3),'| peers<4',round((x.peers<4).mean(),3),round((d.peers<4).mean(),3),'| peers<4 but comparables counted',round(((x.peers<4)&x.kn).mean(),3),round(((d.peers<4)&d.kn).mean(),3), '| shown comp although peers 1 in decile',int(((d.peers==1)&d.kn).sum()))
    n=x[x.ver.str.match(r'^\d+\w* .+')]; print(' version with a number inside',len(n),round(len(n)/len(x),3),n.ver.value_counts().head(5).to_dict(),'median peers',n.peers.median())
fs=sorted((D/'days').glob('*.parquet')); 
def have(day_): 
    s=set()
    for d in fs:
        if d.stem<=day_: s|=set(pd.read_parquet(d,columns=['pid']).pid)
    return s
old=have('2025-12-30'); mx=c.index.isin(old); 
y=r[(r['cat']==68)&~r.pid.isin(old)]
print('OP promos new',len(y),'of ranked',(r['cat']==68).sum(),'promo ranked',((r['cat']==68)&(r.set=='One Piece Promotion Cards')).sum(),'min pid',y.pid.min(),'pids of OP known a year ago above that',sum(p>y.pid.min() for p in old if p in c.index and c.loc[p,'set'].startswith(('OP','One Piece'))))
print('name says 2026/26-27/25-26',y.name.str.contains('2026|26-27|25-26').sum(), 'score>=80,<=250',((y.score>=80)&(y.mkt<=250)&~y.jumped).sum())
print(c[c.index.isin(r.pid)&c.name.str.contains('PSA Magazine')])
# result of young promos vs older ones, OP
for t in ('2026-03-10','2026-04-21','2026-06-02','2026-06-30'):
    T=date.fromisoformat(t); R=ranked(t); R=R[R['cat']==68]; o=have(str(T-timedelta(364))); 
    for w in (13,26):
        u=T+timedelta(7*w)
        if u>date(2026,12,29): continue
        z=day(u).mkt.reindex(R.index)/R.mkt-1; P=R.set=='One Piece Promotion Cards'; Y=~R.pid.isin(o)
        print(t,w,'files back to',fs[0].stem,'young promos',int((P&Y).sum()),round(z[P&Y].median(),2),'older promos',int((P&~Y).sum()),round(z[P&~Y].median(),2),'all',round(z.median(),2))
# PKM reprint-affected set share in the outlook: SwSh+ modern ranked & score>=80 with 2026 reprints
