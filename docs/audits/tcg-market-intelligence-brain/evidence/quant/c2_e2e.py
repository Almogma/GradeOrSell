import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from e2e import *; from common import *
d=pd.read_pickle('/home/user/audit/lab/quant/market.pkl'); base=score(d).set_index('id'); en=base[base.mk=='pokemon en']
D0=d.set_index('id')
def show(tag,i,cost=''):
    refresh(); s,x=state([i]); s=s[i]; k={q:round(v) for q,v in (s['parts'] or {}).items()}
    b=x['basket']; print(f"{tag:58s} score {s['score']} jumped {s['jumped']} {k} list {s['list']} basket {s['basket']} n={len(x['chosen'])} | seen {s['seen'] and {q:(str(v)[:7] if not isinstance(v,list) else v) for q,v in s['seen'].items()}} {cost}",flush=True); return s,x
def head(t,i): c_=base.loc[i]; print(f"\n### {t}: {c_['name']} | {c_['set']} ${c_.price} low ${c_.low} score {c_.score:.1f} parts {[round(c_[p]) for p in P]} breadth {c_.breadth_n} others {c_.others}")
ok=en[(~en.jumped)&(en.unknown==0)&en.price.between(58,69.9)]
st=d[(d.mk=='pokemon en')&((TODAY-d.rel).dt.days>=60)]
# A1
c_=ok[(ok.score<70)&(ok.low<.8*ok.price)].assign(m=lambda t:t.mean_-t.offers/4).sort_values('m',ascending=False).iloc[0]; i=c_.name; head('A1 buy out the cheapest offers',i); show('before',i)
with change([i]):
    for f in(.9,.99,1.09): setp(i,low=round(c_.price*f,2)); show(f'low = {f} x price',i)
# A2/A3
sib=st.groupby('whom'); can=ok[(ok.score.between(50,79))&(ok.others.between(3,6))]
res=[]
for i,r in can.iterrows():
    s=st[(st.whom==r.whom)&(st.id!=i)&(st.price>=10)&(st.price<30)].sort_values('price')
    if len(s): 
        y=d[d.mk=='pokemon en'].copy(); y.loc[y.id==s.id.iloc[0],'price']*=3; q=combine(raw_parts(y)).set_index('id'); res.append((q.score[i],i,s.id.iloc[0]))
res.sort(reverse=True); _,i,s=res[0]; head('A2 one sale of a sibling',i); q=D0.loc[s]; print('sibling',q['name'],q['set'],q.price,'low',q.low); show('before',i)
with change([i,s]):
    for k in(1.5,2,3,5): setp(s,amount=round(q.price*k,2)); show(f'sibling x{k}',i,f'fee ${.1325*q.price*k+.4:.2f}')
i=can.sort_values('score',ascending=False).index[3]; i=[x for x in can.index if base.others[x]<=5][0]; best=None
for x in can.index:
    g=st[(st.whom==can.whom[x])&(st.id!=x)]; 
    y=d[d.mk=='pokemon en'].copy(); y.loc[y.id.isin(g.id),'price']*=1.24; v=combine(raw_parts(y)).set_index('id').score[x]
    if best is None or v>best[0]: best=(v,x,list(g.id))
_,i,g=best; head('A3 all siblings +24%',i); show('before',i); tot=D0.price[g].sum()
with change([i,*g]):
    for s in g: setp(s,amount=round(D0.price[s]*1.24,2))
    show(f'{len(g)} siblings x1.24',i,f'fees ${.1325*1.24*tot+.4*len(g):.0f}')
    n=db.execute("select count(*) from market_signals where jumped and product_id=any(%s::uuid[])",[g]).fetchone()[0]; print('   siblings marked as jumped:',n)
# A4 own pump, today / 35 days ago
i=ok[ok.score>97].index[0]; r=base.loc[i]; head('A4 own price pumped',i); show('before',i)
for t,ago in(('24% today',None),):
    with change([i]): setp(i,amount=round(r.price*1.24,2),low=round(r.price*1.24*r.low/r.price,2)); show('x1.24 today, offers follow',i)
with change([i]): setp(i,ago=[('2026-10-10',round(r.price/1.6,2)),('2026-12-10',float(r.price))]); show('rose x1.6 20 days ago',i)
with change([i]): setp(i,ago=[('2026-09-01',round(r.price/1.6,2)),('2026-11-28',float(r.price))]); show('rose x1.6 32 days ago',i)
with change([i]): setp(i,ago=[('2026-09-01',round(r.price/3,2)),('2026-11-28',float(r.price))]); show('rose x3 32 days ago',i)
# A6 sabotage
head('A6 junk listing',i)
with change([i]): setp(i,low=.01); show('low = $0.01',i)
with change([i]): db.execute("update price_products set low=null where id=%s",[i]); show('no offer',i)
with change([i]): db.execute("update price_products set seen_at='2026-10-01' where id=%s",[i]); show('A7 this card not seen for 90 days',i)
with change([i]): db.execute("update price_products set currency='JPY' where id=%s",[i]); show('A9 its price is in yen by its label',i)
with change([i]): db.execute("update price_products set sold=%s where id=%s",[r.price*.6,i]); show('raw sales 40% below the price',i)
with change([i]): setp(i,amount=round(r.price*.6,2),low=round(r.low*.6,2)); show('A11 reprint: price and offers -40%',i)
with change([i]): setp(i,amount=round(r.price*.6,2),low=round(r.low*.6,2),ago=[('2026-11-20',round(r.price*.6,2))]); show('   the same, 40 days ago',i)
