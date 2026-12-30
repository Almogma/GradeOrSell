import json,time,urllib.request,random,os
from collections import Counter
from graded_op import rows,careful,op,P
rnd=random.Random(20261230)
def key(r): return r[4]+r[5]
L=json.load(open('/home/user/audit/lab/look.json')); rec={o['printing']['url'].split('/product/')[1].split('/')[0] for d in L.values() for o in d['grading']}
pick=[r for r in rows if r[0].split(':')[0] in rec]
for k,n in(('pokemonen',14),('pokemonja',10),('one-pieceen',10)):
    pool=sorted((r for r in rows if key(r)==k and r not in pick and careful(r[8]['sold'].get('10',[]),5)),key=lambda r:(careful(r[8]['sold']['10'],5),r[0]))
    step=len(pool)/n; s=rnd.random()*step; pick+=[pool[int(s+i*step)] for i in range(n)]
if __name__=='__main__':
    f=P+'assetra.json'; got=json.load(open(f)) if os.path.exists(f) else {}
    for r in pick:
        if r[0] in got: continue
        u=r[7]['url']+'?output=json'
        try: got[r[0]]=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'market-data-check/1.0'}),timeout=40))
        except Exception as e: print(r[0],e)
        time.sleep(2.1)
    json.dump(got,open(f,'w')); print(len(got),'cards')
    fm=Counter();mk=Counter();cp=Counter();gone=new=0; iden=Counter()
    for r in pick:
        d=got.get(r[0]); 
        if not d: continue
        now=[]
        for g in d['sales_by_grade']:
            for s in g['sales']:
                if s['slab'] in('PSA 10','PSA 9'):
                    fm[(s['format'] or '').split(',')[0]]+=1; mk[s['marketplace']]+=1; cp[s['copy']]+=1; now.append((s['slab'][4:],s['sold_at'][:10],float(s['price_usd'] or 0)))
        ns=set(now)
        for g in('10','9'):
            old={(g,a,float(b)) for a,b in r[8]['sold'].get(g,[])}; last=min([x[1] for x in ns if x[0]==g],default='9')
            gone+=sum(1 for o in old if o not in ns and o[1]>last)
        new+=0
        a=careful(r[8]['sold']['10'],5); c=d['card']
        print(r[1],'|',r[2],'|',r[3],'|',r[5],'->',c['title'],c['card_number'],c['set_name'],c['variety'],c['language'],'| 10:',a,'n90',r[8]['quarter'].get('10'),'9:',careful(r[8]['sold'].get('9',[]),3),'raw',r[6])
    print(fm,mk,cp,'stored sales newer than the oldest shown and now gone:',gone)
