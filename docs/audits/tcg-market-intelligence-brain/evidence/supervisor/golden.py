"""Makes golden.json: real cards with their source, and what an independent calculation expects of them.

Nothing here imports the application. Inputs are weekly price files and the lab's copy of public graded
sales; expected values come from ../grading/oracle.py (Fractions) and from the written rules.
"""
import json,sys,csv,subprocess
from datetime import date,timedelta
from fractions import Fraction as F
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).parents[1]/'grading'))
import oracle
D=Path('/home/user/audit/data'); DAY=date(2026,12,29)
days=sorted((D/'days').glob('*.parquet'))
hist=pd.concat([pd.read_parquet(f).assign(day=f.stem) for f in days])
cat={}
for c in (3,68,85):
    L=json.load(open(D/'lists'/f'{c}.json')); g={x['groupId']:x for x in L['groups']}
    for p in L['products']:
        e={i['name']:i['value'] for i in p.get('extendedData',[])}
        cat[p['productId']]=dict(name=p['name'],set=g[p['groupId']]['name'],listed_release=g[p['groupId']]['publishedOn'][:10],rarity=e.get('Rarity',''),number=e.get('Number',''),market={3:'pokemon-en',68:'one-piece-en',85:'pokemon-ja'}[c],url=p['url'].split('?')[0])
samp={(int(r['tcgplayer_product']),r['finish']):r for r in csv.DictReader(open('/home/user/audit/out/golden/market_sample.csv')) if r['kind']=='raw'}
def find(name,**k):
    r=[p for p,c in cat.items() if name in c['name'] and all(v in c[a] for a,v in k.items())]; assert r,name; return r[0]
now=hist[hist.day==str(DAY)].set_index(['pid','fin'])
old=hist[hist.day==str(DAY-timedelta(91))].set_index(['pid','fin']).mkt
mon=hist[hist.day==str(DAY-timedelta(28))].set_index(['pid','fin']).mkt
chg=(now.mkt/old).dropna(); big=now[(now.mkt>40)&(now.mkt<250)&(now.low>0)&(now.low<=now.mkt*1.1)]
aged=lambda p: DAY-date.fromisoformat(cat[p]['listed_release'])>=timedelta(365) if p in cat else False
def pick(ix): return next(k for k in ix if k[0] in cat and cat[k[0]]['rarity'] and aged(k[0]))
cards=[('low value',(656022,'Foil')),('high value',(454514,'Foil')),('high value, thin',(641620,'Foil')),('trades often, sources agree',(527014,'Foil')),
 ('does not trade: price unchanged for 23 weeks',(89341,'Reverse Holofoil')),('older card, sources agree',(86441,'Holofoil')),('price far above sales',(86914,'Holofoil')),
 ('sources disagree',(451833,'Holofoil')),('sudden step in a thin market, possibly manipulated',(86881,'Reverse Holofoil')),
 ('promo younger than a year with an old date',(681614,'Foil')),('character only in the brackets',(find('DON!! Card (Magellan)',set='PRB01'),None)),
 ('copy of a tournament deck',(find('Jirachi - 2005 (Michael Gonzalez)'),None))]
g=chg[chg.index.isin(big.index)].sort_values()
cards+=[('falling fast',pick(g.index)),('rising fast',pick(reversed(list(g.index))))]
new=[k for k in big.index if k[0] in cat and cat[k[0]]['rarity'] and timedelta(60)<DAY-date.fromisoformat(cat[k[0]]['listed_release'])<timedelta(200)]
cards.append(('newly released',max(new,key=lambda k:now.mkt[k])))
nohist=[k for k in big.index if k not in old.index and k[0] in cat and aged(k[0]) and cat[k[0]]['market']=='pokemon-ja' and cat[k[0]]['rarity']]
cards.append(('too few past prices',nohist[0]))
edge=[k for k in now.index if k[0] in cat and cat[k[0]]['rarity'] and aged(k[0]) and k in old.index and k in mon.index]
cards.append(('import tax decided by the postage',next(k for k in edge if 71<now.mkt[k]<74 and 0<now.low[k]<=now.mkt[k])))
cards.append(('no offer near the price',next(k for k in edge if 40<now.mkt[k]<60 and 1.2<now.low[k]/now.mkt[k]<1.4)))
cards.append(('set reprinted in July 2026',max((k for k in edge if 'Destined Rivals' in cat[k[0]]['set'] and 25<now.mkt[k]<200 and 0<now.low[k]<=now.mkt[k]*1.1),key=lambda k:-now.mkt[k]/old[k])))
f=lambda v: None if v is None or pd.isna(v) else f'{float(v):.2f}'
# What the auditor asks of the ranking beyond its own rules. Each names the finding it comes from.
LEFT_OUT={'does not trade: price unchanged for 23 weeks':'MD-04','price far above sales':'MD-01','copy of a tournament deck':'TC-07','rising fast':'TC-07',
 'promo younger than a year with an old date':'TC-02','falling fast':'TC-02','sudden step in a thin market, possibly manipulated':'MD-01'}
CHARACTER={'character only in the brackets':('magellan','TC-01')}
out=[]
for kind,(pid,fin) in cards:
    if fin is None: fin=[k[1] for k in now.index if k[0]==pid][0]
    h=hist[(hist.pid==pid)&(hist.fin==fin)&hist.mkt.notna()].sort_values('day'); n=now.loc[(pid,fin)]; c=cat[pid]
    first=h.day.iloc[0]; price,low=F(f(n.mkt)),F(f(n.low))
    listed_age=(DAY-date.fromisoformat(c['listed_release'])).days
    # A card is as young as its first price when the archive is older than that price.
    known_young=first>str(DAY-timedelta(365)); age_ok=listed_age>=365 and not known_young
    m,q=mon.get((pid,fin)),old.get((pid,fin)); order=price+5; cost=order*F(118,100) if order>75 else order
    s=samp.get((pid,fin))
    out.append(dict(kind=kind,product=pid,finish=fin,**c,first_price_on=first,price=f(n.mkt),lowest_offer=f(n.low),month_ago=f(m),quarter_ago=f(q),
      prices=[[a,f(b)] for a,b in zip(h.day[-14:],h.mkt[-14:])],
      outside=dict(source=s['source'],value_usd=s['source_value_usd'],read_on=s['source_date'],url=s['url'],verdict=s['class']) if s and s['source_value_usd'] else None,
      must_be_left_out=LEFT_OUT.get(kind),character=CHARACTER.get(kind),
      expected=dict(may_be_ranked=bool(listed_age>=365 and 20<=price<=2000 and 0<low<=price*F(11,10)),jumped=bool(m is not None and not pd.isna(m) and price>F(f(m))*F(125,100)),
        cost=str(round(float(cost),6)),left_after_sale=str(round(float(price*F(8675,10000)-F(4,10)),6)))))
# graded: public sales kept in the lab, prices of the day
q="""select p.external_id,p.name,p.set_name,p.number,p.amount,m.facts,m.entry->>'url' from market_cards m join price_products p on p.id=m.product_id where m.facts is not null and (m.facts->'graded'->>'total')::int>=30 order by p.amount desc"""
rows=[l.split('\t') for l in subprocess.run(['psql','postgresql://gos_owner:owner@localhost/gos_lab','-AtF','\t','-c',q],capture_output=True,text=True,check=True).stdout.splitlines()]
from statistics import median
graded=[]
def price_of(sales,enough):
    s=sorted(((date.fromisoformat(a),F(b)) for a,b in sales),reverse=True); rec=[v for d,v in s if (date(2026,12,30)-d).days<=90]
    r=len(rec)>=enough; u=rec if r else [v for _,v in s]
    if len(u)<3: return None,False
    mid=median(u); return min(mid,median(u[:5])), r and median(abs(v-mid) for v in u)<=mid*WIDE
WIDE=F(1,4) # a rule of docs/BUYING.md
want=[r for r in rows if any(n in r[1] for n in ('Drampa','Gengar ex','Magikarp','Gear Two','Aipom'))][:5]+rows[:2]+rows[len(rows)//2:len(rows)//2+3]+rows[-2:]
for ext,name,st,num,amount,facts,url in {r[0]:r for r in want}.values():
    fa=json.loads(facts); t,ts=price_of(fa['sold']['10'],5); n,ns=price_of(fa['sold']['9'],3); raw=F(amount); G=fa['graded']
    e=oracle.enp(raw,t,n,ns,G['ten'],G['nine'],G['total'],F(6,10),F('8.2'),F('0.1325'),F('0.4'),F(5),F('0.18'),F(75),False)
    if e is None: continue
    graded.append(dict(external_id=ext,name=name,set=st,number=num,raw=str(float(raw)),sold=fa['sold'],graded=dict(ten=G['ten'],nine=G['nine'],total=G['total']),source=url,read_on='2026-12-30',
      expected={k:(None if e[k] is None else round(float(e[k]),6)) for k in ('p10','p9','paid','profit','if_ten','if_nine','if_low','needed')}))
meta=dict(as_of=str(DAY),made_by='evidence/supervisor/golden.py',sources={'prices':'TCGplayer market price and lowest offer, by https://tcgcsv.com','graded':'Sales by https://assetra.co','outside':'Cardmarket, OnePrice (https://oneprice.io) and PriceCharting, see market_sample.csv'},
 assumptions={'shipping':'5','tax_rate':'0.18','tax_from':'75','selling_rate':'0.1325','selling_fixed':'0.40','sending_and_return':'8.20','share_of_psa_rate':'0.6','psa_membership':False})
json.dump(dict(about=meta,raw=out,graded=graded),open('/home/user/audit/out/golden/golden.json','w'),indent=1,ensure_ascii=False)
for o in out: print(o['kind'],'|',o['name'],o['price'],o['lowest_offer'],o['month_ago'],o['quarter_ago'],o['first_price_on'],o['listed_release'],o['expected'])
for g in graded: print(g['name'],g['raw'],g['expected'])
