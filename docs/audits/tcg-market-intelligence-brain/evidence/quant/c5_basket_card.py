"""The guards and the gaps on a card that IS in the default basket, so that leaving it is visible."""
import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from e2e import *
refresh(); x=get(); o=next(o for o in x['chosen'] if o['printing']['name']=='Ampharos GX'); i=o['printing']['id']; p,l=float(o['price']),float(o['lowest_offer'])
def show(t):
    refresh(); s,x=state([i]); s=s[i]; print(f"{t:44s} score {s['score']} jumped {s['jumped']} list {s['list']} basket {s['basket']}",'month',s['seen'] and s['seen']['month_change'])
show('as it is')
for t,f in {
 'x1.24 today':lambda:setp(i,amount=round(p*1.24,2),low=round(l*1.24,2)),
 'rose x1.6, 20 days ago':lambda:setp(i,ago=[('2026-10-10',p/1.6),('2026-12-10',p)]),
 'rose x1.6, 32 days ago':lambda:setp(i,ago=[('2026-09-01',p/1.6),('2026-11-28',p)]),
 'rose x3, 32 days ago':lambda:setp(i,ago=[('2026-09-01',p/3),('2026-11-28',p)]),
 'raw sales at 0.6 of the price':lambda:db.execute("update price_products set sold=%s where id=%s",[p*.6,i]),
 'lowest offer $0.01':lambda:setp(i,low=.01),
 'no offer':lambda:db.execute("update price_products set low=null where id=%s",[i]),
 'offer at 1.11 x':lambda:setp(i,low=round(p*1.11,2)),
 'not seen for 90 days':lambda:db.execute("update price_products set seen_at='2026-10-01' where id=%s",[i]),
 'labelled JPY':lambda:db.execute("update price_products set currency='JPY' where id=%s",[i])}.items():
    with change([i]): f(); show(t)
show('restored')
