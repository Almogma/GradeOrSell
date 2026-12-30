from common import *
for t,w in (('2026-06-02',26),('2026-06-16',26),('2026-06-30',26),('2026-09-22',13),('2026-09-29',13),('2026-08-04',13)):
    R=ranked(t); R=R[(R['cat']==68)&~R.jumped&(R.mkt<=250)]; z=day(date.fromisoformat(t)+timedelta(7*w)).mkt.reindex(R.index)/R.mkt-1
    for lo,hi in ((90,101),(80,90),(0,101)):
        q=z[(R.score>=lo)&(R.score<hi)].dropna(); print(t,w,lo,len(q),'10%',round(q.quantile(.1),2),'median',round(q.median(),2),'90%',round(q.quantile(.9),2),end=' | ')
    print()
