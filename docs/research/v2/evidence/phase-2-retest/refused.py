"""The application's own check on real days: set after set, as sync does it, the answer of a day beside the day before."""
import pickle,glob,json; from datetime import date; from decimal import Decimal as D
from gradeorsell.modules.marketplaces import plausible
from gradeorsell.modules.marketplaces.plausible import Comparison,ImplausibleAnswerError
R='/home/user/audit/data/lists/'
F={date.fromisoformat(f[9:19]):pickle.load(open(f,'rb')) for f in sorted(glob.glob('/tmp/day-*.pkl'))}
for lim in (2,3,4,5):
    plausible.MANY_TIMES=D(lim); n=0
    for c,game in((3,'Pokémon en'),(68,'One Piece en')):
        j=json.load(open(R+f'{c}.json')); g={str(i['productId']):i['groupId'] for i in j['products']}; order=[x['groupId'] for x in j['groups']]
        for b in F:
            a=date.fromordinal(b.toordinal()-1)
            if a not in F: continue
            n+=1; per={}
            for k,v in F[b].items():
                G=g.get(k.split(':')[0])
                if G: per.setdefault(G,{})[k]=(D(str(v)) if v else None,'USD')
            q=Comparison(); done=0
            try:
                for G in order:
                    if G not in per: continue
                    q.add({k:(D(str(F[a][k])) if F[a].get(k) else None,'USD') for k in per[G]},per[G].items())
                    if q.is_enough: q.check(game); q=Comparison(); done+=1
            except ImplausibleAnswerError as e: print('limit',lim,b,e,'| set',next(x['name'] for x in j['groups'] if x['groupId']==G),'| sets not reached',len([x for x in order[order.index(G):] if x in per]),'of',len(per))
    print('limit',lim,'game-days',n)
