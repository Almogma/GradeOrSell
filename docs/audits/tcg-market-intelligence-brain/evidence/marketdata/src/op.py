"""One Piece: the whole market against OnePrice, and the share of eBay in the sales of single cards."""
import json
from compare import *
rs=[]
for r in R:
    if r['market']!='OP-EN': continue
    w,x=oneprice(r); r['why']=w
    if x: rs.append((float(r['amount'])/x['ref'],r,x))
print(len(rs),'of',sum(r['market']=='OP-EN' for r in R)); 
for name,f in [('all',lambda r:True),('score>=80',lambda r:r['score']>=80),('rec',lambda r:r['rec']),*[(b,lambda r,b=b:r['band']==b) for b in('20-50','50-100','100-250','250-2000')]]:
    q=[a for a,r,x in rs if f(r)]; n=len(q)
    print(name,n,'median',round(median(q),2),'off',sum(max(a,1/a)>1.25 for a in q),'gross',sum(max(a,1/a)>2 for a in q),'above 1.15 (is_above_sales)',sum(a>1.15 for a in q))
for a,r,x in rs:
    if r['rec'] or max(a,1/a)>2: print(f'{a:.2f}','REC' if r['rec'] else '',r['name'],r['number'],r['amount'],x['ref'],x['raw'],r['external_id'],r['score'])
