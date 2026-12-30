import json,time,urllib.request,os
from statistics import median
from datetime import date
from load import con
P='/home/user/audit/lab/marketdata/raw/'
with con() as c:
    rows=c.execute("""select p.external_id,p.name,p.number,p.set_name,p.game_slug,p.language,p.amount,m.entry,m.facts,m.ten_estimate from market_cards m join price_products p on p.id=m.product_id where m.facts is not null""").fetchall()
op=json.load(open(P+'oneprice.json')); need=sorted({r[0].split(':')[0] for r in rows if r[4]=='one-piece'}-op.keys())
f=P+'oneprice2.json'
if not os.path.exists(f):
    got={};calls=0
    for i in range(0,len(need),50):
        a=json.load(urllib.request.urlopen(urllib.request.Request('https://oneprice.io/api/cards?ids='+','.join(need[i:i+50]),headers={'User-Agent':'market-data-check/1.0'}))); calls+=1; time.sleep(1.5)
        for x in a['cards']: got[str(x['id'])]=x
    json.dump(got,open(f,'w')); print('calls',calls)
op|=json.load(open(f)); T=date(2026,12,30)
def careful(s,enough):
    s=sorted(((date.fromisoformat(d),float(a)) for d,a in s),reverse=True); rec=[a for d,a in s if (T-d).days<=90]; u=rec if len(rec)>=enough else [a for d,a in s]
    return min(median(u),median(u[:5])) if len(u)>=3 else None
if __name__=='__main__':
    for g,en in(('10',5),('9',3)):
        q=[]
        for r in rows:
            if r[4]!='one-piece': continue
            c=op.get(r[0].split(':')[0]); o=(c or {}).get('prices',{}).get('PSA '+g); a=careful(r[8]['sold'].get(g,[]),en)
            if o and o.get('price') and a: q.append((a/o['price'],a,o,r))
        x=[t[0] for t in q]; n=len(x); print('PSA',g,'n',n,'median ratio',round(median(x),3),'off25',sum(max(i,1/i)>1.25 for i in x),'gross',sum(max(i,1/i)>2 for i in x))
        for t in sorted(q,key=lambda t:-max(t[0],1/t[0])):
            if max(t[0],1/t[0])>1.25: print(f'{t[0]:.2f}',t[3][1],t[3][2],t[3][3],t[1],t[2],'|',t[3][7]['title'],t[3][7]['variety'],t[3][7]['set_name'],t[3][7]['number'],[a for _,a in t[3][8]['sold'][g]])
