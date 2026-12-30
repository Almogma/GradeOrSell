"""Is the source missing cheap sales? Prices of all stored PSA sales near $50; sales next to the counted number."""
from collections import Counter
from graded_op import *
for g in('10','9'):
    a=[float(x) for r in rows for _,x in r[8]['sold'].get(g,[])]
    print('PSA',g,len(a),'sales; $ bins',{b:sum(b<=x<b+5 for x in a) for b in range(10,100,5)},'below 50:',sum(x<50 for x in a))
    med=[(careful(r[8]['sold'].get(g,[]),5 if g=='10' else 3),r) for r in rows]; med=[(m,r) for m,r in med if m]
    print('  cards with a price',len(med),' price 45-70:',sum(45<=m<=70 for m,r in med),' <45:',sum(m<45 for m,r in med))
    for lo,hi in((0,75),(75,150),(150,1e9)):
        q=[]
        for m,r in med:
            if r[4]!='one-piece': continue
            o=op.get(r[0].split(':')[0],{}).get('prices',{}).get('PSA '+g)
            if o and o.get('price') and lo<=m<hi: q.append(m/o['price'])
        if q: print('  OP, Assetra price',lo,hi,'n',len(q),'median ratio to OnePrice',round(median(q),2),'>1.25:',sum(x>1.25 for x in q),'<0.8:',sum(x<.8 for x in q))
import json
dup=same=tot=0
for r in rows:
    for g in('10','9'):
        s=[tuple(x) for x in r[8]['sold'].get(g,[])]; tot+=len(s); c=Counter(s); dup+=sum(v-1 for v in c.values())
print('stored sales',tot,'same day and same price on one card and grade',dup)
print('all-English/JA cents not in whole cents (converted):',sum(1 for r in rows for g in('10','9') for _,x in r[8]['sold'].get(g,[]) if len(x.split('.')[-1])>2 and '.' in x))
q=[(r[8]['quarter'].get('10',0),len(r[8]['sold'].get('10',[]))) for r in rows]
print('PSA 10: fewer than 5 sales in 90 d',sum(a<5 for a,b in q),'of',len(q),' more than 10 (only 10 stored)',sum(a>10 for a,b in q))
L=json.load(open('/home/user/audit/lab/look.json')); G={}
for d in L.values():
    for o in d['grading']: G[o['printing']['id']]=o
from load import con
with con() as c:
    for i,o in G.items():
        f,e,n=c.execute("select m.facts,m.entry,p.external_id from market_cards m join price_products p on p.id=m.product_id where p.id=%s",(i,)).fetchone()
        o1=op.get(n.split(':')[0],{}).get('prices',{})
        print(o['printing']['name'],o['printing']['number'],o['printing']['set_name'],o['price'],o['graded']['ten'],'avg',o['graded']['average'],'| 9s',[x for _,x in f['sold']['9']],'| 10s',[x for _,x in f['sold']['10']],f['quarter'],e['title'],e['variety'],e['set_name'],e['url'],{k:v['price'] for k,v in o1.items() if k in('PSA 10','PSA 9','ungraded')})
