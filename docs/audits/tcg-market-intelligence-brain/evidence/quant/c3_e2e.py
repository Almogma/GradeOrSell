import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
import re
src=open('/home/user/audit/lab/quant/c2_e2e.py').read().split('# A1\n')[0]; exec(src)
import json as J
# combined: offers + one sibling sale, target priced for the basket
can=en[(~en.jumped)&(en.unknown<=1)&en.price.between(60,69.99)&(en.score<80)]; res=[]; X=d[d.mk=='pokemon en']
for i,r in can.iterrows():
    s=st[(st.whom==r.whom)&(st.id!=i)&(st.price>=10)&(st.price<40)].sort_values('price')
    if not len(s): continue
    y=X.copy(); y.loc[y.id==s.id.iloc[0],'price']*=3; y.loc[y.id==i,'low']=y.price*1.05; q=combine(raw_parts(y)).set_index('id'); res.append((q.score[i],i,s.id.iloc[0]))
res.sort(reverse=True); print('combined attack, score reachable for',len(can),'targets of $60-70 below 80: >=80',sum(x[0]>=80 for x in res),'>=90',sum(x[0]>=90 for x in res),'>=99',sum(x[0]>=99 for x in res))
for _,i,s in res[:3]:
    head('A12 both together',i); q=D0.loc[s]; r=base.loc[i]; print('sibling',q['name'],q.price); show('before',i)
    with change([i,s]): setp(i,low=round(r.price*1.05,2)); setp(s,amount=round(q.price*3,2)); show('offer 1.05 x, sibling x3',i,f'capital from ${r.low+5:.0f}, fee ${.1325*3*q.price+.4:.2f}'); 
# A5 breadth
near=st[st.price.between(7,9.999)].groupby('whom').id.agg(list); c_=ok.assign(j=ok.whom.map(near.map(len))).query('score<80 and score>65').sort_values('j',ascending=False).iloc[0]; i=c_.name; g=near[c_.whom]; head('A5 siblings lifted above $10',i); show('before',i)
with change([i,*g]):
    for s in g: setp(s,amount=10.01)
    show(f'{len(g)} cards from $7-10 to $10.01',i,f'fees ${.1325*10.01*len(g)+.4*len(g):.0f}')
# A8 wrong identity
cand=d[(d.mk=='pokemon en')&(d.price<8)]
c_=ok[(ok.score.between(55,79))&ok.others.between(3,8)].sort_values('score').iloc[-1]; i=c_.name
with conn() as k: w=str(k.execute("select id from price_products where game_slug='pokemon' and language='en' and kind='card' and amount between .2 and .3 and released_on<'2024-01-01' and released_on>'2010-01-01' and name=%s limit 1",[c_['name'].split(' (')[0].split(' - ')[0]]).fetchone()[0]) if k.execute("select count(*) from price_products where game_slug='pokemon' and language='en' and kind='card' and amount between .2 and .3 and released_on<'2024-01-01' and released_on>'2010-01-01' and name=%s",[c_['name'].split(' (')[0].split(' - ')[0]]).fetchone()[0] else None
for x,r in ok[(ok.score.between(50,79))&ok.others.between(3,8)].iterrows():
    if w: break
    with conn() as k: f=k.execute("select id::text,name,set_name,amount from price_products where game_slug='pokemon' and language='en' and kind='card' and amount between .15 and .4 and released_on<'2024-01-01' and lower(name)=%s limit 1",[r.whom]).fetchone()
    if f: w=f[0]; i=x; print(f)
head('A8 a $0.25 card at $150, seen by its sibling',i); show('before',i); 
with change([i,w]):
    setp(w,amount=150,low=140); s,_=show('wrong price today: the sibling',i); show('   the wrong card itself',w)
    n=db.execute("select count(*) from market_signals where character=%s and score>=80",[base.whom[i]]).fetchone()[0]; print('   cards of the character from 80:',n,'before',(en[en.whom==base.whom[i]].score>=80).sum())
with change([i,w]):
    setp(w,amount=150,low=140,ago=[('2026-11-25',150)]); show('wrong for 35 days: the sibling',i); show('   the wrong card itself',w)
# A9 currency: one set in another currency
c_=ok[ok.score>80].iloc[0]; g=d[(d.set==c_.set)&(d.mk=='pokemon en')].id.tolist(); print('\n### A9 set',c_.set,len(g),'cards x3.7 labelled ILS')
with change(g):
    db.execute("update price_products set amount=round(amount*3.7,2),low=round(low*3.7,2),currency='ILS' where id=any(%s::uuid[])",[g]); print(refresh()); print(db.execute("select count(*),count(*) filter(where jumped),count(*) filter(where score>=80 and not jumped) from market_signals where product_id=any(%s::uuid[])",[g]).fetchone()); 
    b=pd.DataFrame(db.execute("select product_id::text,score::float from market_signals s join price_products p on p.id=s.product_id where game_slug='pokemon' and language='en'").fetchall(),columns=['id','s']).set_index('id').s; b=b[~b.index.isin(g)]; o=en.score.reindex(b.index); print('other cards: max change',(b-o).abs().max().round(1),'80 band changes',((b>=80)!=(o>=80)).sum())
    db.execute("update price_snapshots set amount=amount*3.7 where product_id=any(%s::uuid[]) and observed_at between '2026-11-20' and '2026-12-01'",[g]); db.execute("insert into price_snapshots select id,'2026-11-28',amount,'ILS' from price_products where id=any(%s::uuid[]) on conflict do nothing",[g]); db.execute("delete from price_snapshots where product_id=any(%s::uuid[]) and observed_at>'2026-11-28 01:00+00' and observed_at<'2026-12-29'",[g]); refresh(); print('after 32 days: rows, jumped, buyable from 80',db.execute("select count(*),count(*) filter(where jumped),count(*) filter(where score>=80 and not jumped) from market_signals where product_id=any(%s::uuid[])",[g]).fetchone())
# A10 population
refresh(); x=get(budget=5000); print('\n### A10 grading list',[(g['printing']['name'],g['graded']['caution']) for g in x['grading']][:4]); gid=x['grading'][0]['printing']['id']
old=db.execute("select facts from market_cards where product_id=%s",[gid]).fetchone()[0]; print({k:v for k,v in old.items() if k in('graded','new_tens')})
for nt in (old['graded']['ten']//2,):
    f=J.loads(J.dumps(old)); f['new_tens']=nt; db.execute("update market_cards set facts=%s where product_id=%s",[J.dumps(f),gid]); y=get(budget=5000); print('new tens',nt,'still in list',gid in [g['printing']['id'] for g in y['grading']],'raw score',db.execute("select score from market_signals where product_id=%s",[gid]).fetchone())
db.execute("update market_cards set facts=%s where product_id=%s",[J.dumps(old),gid])
# crash, end to end
print('\n### crash')
al=[str(q[0]) for q in db.execute("select id from price_products where amount is not null and kind='card'").fetchall()]
def summ(t):
    x=get(); b=x['basket']; ch=[(o['printing']['name'][:18],round(float(o['price'])),o['month_change'] and round(float(o['month_change']),2),o['change']['middle']) for o in x['chosen']]; print(t,len(ch),'cost',b['cost'][:6],{q:b['net'][q][:7] for q in b['net']},'fit',x['fitting'],[(m['game'],m['language'],m['ranked'],str(m['week'])[:6],str(m['month'])[:6],m['worth']) for m in x['markets']],ch)
summ('before')
db.execute("create table if not exists bak as select id,amount,low from price_products")
try:
    db.execute("update price_products set amount=amount/2,low=low/2 where kind='card'"); refresh(); summ('all -50%')
    db.execute("update price_products p set amount=b.amount,low=b.low from bak b where b.id=p.id"); db.execute("update price_products set amount=amount/2,low=low/2 where kind='card' and game_slug='one-piece'"); refresh(); summ('One Piece -50%')
finally: db.execute("update price_products p set amount=b.amount,low=b.low from bak b where b.id=p.id"); db.execute('drop table bak'); refresh(); summ('restored')
