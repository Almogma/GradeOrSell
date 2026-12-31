"""Real days one after the other: would the answer of a day be refused after the day before?"""
import json,time,sys,pickle,os; from datetime import date,timedelta; from collections import defaultdict
from gradeorsell.modules.marketplaces.tcgcsv import TcgCsvProvider
R='/home/user/audit/data/lists/'; g={}; nm={}
for c in(3,68,85):
    j=json.load(open(R+f'{c}.json'))
    for i in j['products']: g[str(i['productId'])]=i['groupId']
    for x in j['groups']: nm[x['groupId']]=x['name']
p=TcgCsvProvider()
for s,n in((date.fromisoformat(sys.argv[1]),int(sys.argv[2])),):
    old={}
    for k in range(n):
        d=s+timedelta(k); f=f'/tmp/day-{d}.pkl'
        if not os.path.exists(f):
            q=p.past_prices(d); time.sleep(8)
            if q is None: print(d,'none'); continue
            pickle.dump({a:(float(b.amount) if b else None) for a,b in q.quotes.items()},open(f,'wb'))
        new=pickle.load(open(f,'rb'))
        t=defaultdict(lambda:[0,0,0])
        for a,b in new.items():
            o=old.get(a); G=g.get(a.split(':')[0])
            if o and b and G: t[G][0]+=1; t[G][1]+=b>=o*2; t[G][2]+=b*2<=o
        r=sorted(((round(max(v[1:])/v[0],2),nm[G],v) for G,v in t.items() if v[0]>=20),reverse=True)[:2]
        print(d,len(new),r,flush=True); old=new
