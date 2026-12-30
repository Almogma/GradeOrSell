"""Second pass: links that the hand check proved wrong are replaced or dropped; PriceCharting copies from 2026-11-15 on added.
Writes the CSV. pc = (price, date of the stored copy, highest of the six newest raw sales, page)."""
import csv
from compare import *
import compare
PC={'86441:Holofoil':(156.20,'2026-12-22',239.87,'pokemon-aquapolis/kingdra-h14'),'90325:Holofoil':(64.85,'2026-12-28',120,'pokemon-xy/venusaur-ex-141'),
'84484:Reverse Holofoil':(89.27,'2026-12-26',172.96,'pokemon-skyridge/crobat-reverse-holo-6'),'86125:Holofoil':(38.22,'2026-12-15',74.99,'pokemon-promo/ho-oh-hgss01'),
'84766:Normal':(78.51,'2026-12-12',157.05,'pokemon-emerald/deoxys-2'),'83906:Reverse Holofoil':(205,'2026-12-05',325,'pokemon-emerald/blaziken-reverse-holo-1'),
'83908:Holofoil':(27.70,'2026-12-28',39,'pokemon-power-keepers/blaziken-5'),'88510:Holofoil':(14.20,'2026-12-15',29,'pokemon-mysterious-treasures/raichu-15'),
'89314:Reverse Holofoil':(109.02,'2026-12-21',399.99,'pokemon-unseen-forces/slowking-reverse-holo-14'),'83649:Holofoil':(30,'2026-12-26',45,'pokemon-majestic-dawn/articuno-1'),
'90540:Normal':(32.81,'2026-12-19',59.98,'pokemon-skyridge/weedle-114'),'89931:Reverse Holofoil':(89.50,'2026-11-15',145,'pokemon-aquapolis/togepi-reverse-holo-114'),
'87917:Holofoil':(10.29,'2026-12-18',27.99,'pokemon-platinum/palkia-g-12'),'563318:Holofoil':(56.98,'2026-11-21',69.76,'pokemon-promo/tatsugiri-prerelease-staff-118'),
'670140:Holofoil':(110.88,'2026-12-05',225,'pokemon-japanese-start-deck-100-battle-collection/mega-feraligatr-ex-763'),
'106524:Unlimited Holofoil':(17.15,'2026-12-28',19.99,'pokemon-fossil/hypno-8'),'88860:Unlimited Holofoil':(44.61,'2026-12-16',56,'pokemon-gym-challenge/sabrina-20'),
'88902:Holofoil':(39.34,'2026-12-19',75,'pokemon-delta-species/salamence-14'),'118871:Holofoil':(29.84,'2026-12-25',38.99,'pokemon-promo/ash-greninja-ex-xy133'),
'86914:Holofoil':(28.35,'2026-12-20',50,'pokemon-promo/lugia-ex-bw83')}
DROP={'84785:Holofoil':'hand check: TCGdex links another Dewgong','107282:Holofoil':'hand check: TCGdex links another Mewtwo EX','514044:Foil':"hand check: OnePrice's median contradicts its own December sales"}
REPLACE={'86441:Holofoil','90325:Holofoil'}
stale={}
import pandas as pd
t=pd.read_parquet(P+'raw/stale.parquet').set_index('id'); 
for r in S:
    k=r['external_id']; pc=PC.get(k); r['pc']=pc; r['weeks']=int(t.loc[r['id'],'weeks']); r['first']=r.get('cls'); r['first_ratio']=r.get('ratio')
    if k in DROP: r['x']=None; r['why']=DROP[k]
    elif pc and (k in REPLACE or not r['x']): r['x']=dict(ref=pc[0],native=pc[0],cur='USD',src='PriceCharting',id='',cmname='',url='https://www.pricecharting.com/game/'+pc[3],raw=dict(copy=pc[1],highest_of_six=pc[2])); r['why']='ok'
    r['cls']=None
    if r['x']: r['ratio']=float(r['amount'])/r['x']['ref']; q=max(r['ratio'],1/r['ratio']); r['cls']='agree' if q<=1.25 else 'mismatch' if q<=2 else 'gross'
def line(name,rs):
    n=len(rs)
    if not n: print('|',name,'| 0 |'); return
    c=Counter(r['cls'] for r in rs); a,b=wilson(n-c['agree'],n); g1,g2=wilson(c['gross'],n)
    print(f"| {name} | {n} | {c['agree']} | {c['mismatch']} | {c['gross']} | {(n-c['agree'])/n:.0%} ({a:.0%}-{b:.0%}) | {c['gross']/n:.0%} ({g1:.0%}-{g2:.0%}) | {median(r['ratio'] for r in rs):.2f} |")
ok=[r for r in S if r['x']]; st=[r for r in ok if r['part']=='stratum']
if __name__=='__main__':
    print(len(S),len(ok),Counter(r['x']['src'] for r in ok),Counter(r['market'] for r in ok))
    line('All',ok); line('Strata only',st); line('Recommended',[r for r in ok if r['rec']])
    for m in('PKM-EN','OP-EN','PKM-JA'):
        line(m,[r for r in st if r['market']==m])
        for b in('20-50','50-100','100-250','250-2000'): line(m+' '+b,[r for r in st if r['market']==m and r['band']==b])
    e=[r for r in ok if r['market']!='OP-EN']; line('Pokemon released to 2016',[r for r in e if r['era'] in('1996-2003','2004-2010','2011-2016')]); line('Pokemon from 2017',[r for r in e if r['era'] not in('1996-2003','2004-2010','2011-2016')])
    line('PKM-EN from 2017',[r for r in e if r['market']=='PKM-EN' and r['era'] not in('1996-2003','2004-2010','2011-2016')])
    print('recommended in sample',sum(r['rec'] for r in S)); 
    print('PC current',len(PC)); hi=[r for r in S if r['pc'] and float(r['amount'])>r['pc'][2]]; print('above ALL six newest US raw sales',len(hi),[(r['name'],r['rec'],float(r['amount']),r['pc'][2]) for r in hi]); 
    print('PC ratio median',median(float(r['amount'])/r['pc'][0] for r in S if r['pc']))
    print('gross now',len([r for r in ok if r['cls']=='gross'])); 
    for r in sorted((r for r in ok if r['cls']=='gross'),key=lambda r:-r['ratio']): print('  ',r['market'],'REC' if r['rec'] else '',r['name'],r['number'],r['finish'],float(r['amount']),float(r['low']),round(r['x']['ref'],1),round(r['ratio'],1),'PC',r['pc'] and r['pc'][:3],'weeks',r['weeks'])
    print('rec verified'); 
    for r in ok:
        if r['rec']: print('  ',r['cls'],r['market'],r['name'],float(r['amount']),float(r['low']),round(r['x']['ref'],1),r['x']['src'],round(r['ratio'],2),r['pc'] and r['pc'][:3],r['weeks'])
    with open('/home/user/audit/out/golden/market_sample.csv','w',newline='') as f:
        w=csv.writer(f); w.writerow('kind,part,market,band,era,recommended,tcgplayer_product,finish,name,number,set,rarity,score,our_price_usd,lowest_offer_usd,our_price_date,weeks_unchanged,source,source_value,source_currency,source_value_usd,source_date,ratio,class,first_pass_class,second_source_usd,second_source_date,note,url'.split(','))
        for r in S:
            x=r['x'] or {}; pc=r['pc'] if r['pc'] and x.get('src')!='PriceCharting' else None
            w.writerow(['raw',r['part'],r['market'],r['band'],r['era'],int(r['rec']),r['external_id'].split(':')[0],r['finish'],r['name'],r['number'],r['set_name'],r['rarity'],r['score'],float(r['amount']),float(r['low']),'2026-12-29',r['weeks'],x.get('src',''),x.get('native',''),x.get('cur',''),x and round(x['ref'],2) or '',(r['pc'][1] if x.get('src')=='PriceCharting' else '2026-12-30') if x else '',x and round(r['ratio'],3) or '',r['cls'] or 'unverified',r['first'] or '',pc[0] if pc else '',pc[1] if pc else '','' if x else r['why'],x.get('url','')])
        from graded_op import rows,careful,op
        pk={'184/162':('Drampa',350,45,'temporal-forces/drampa-184','2026-12-21'),'233/182':('Maushold',331.83,26,'paradox-rift/maushold-ex-233','2026-12-24'),'208/191':('Alolan Dugtrio',100.99,23.5,'surging-sparks/alolan-dugtrio-208','2026-12-25'),'163/132':('Mega Latias',48.56,14.45,'mega-evolution/mega-latias-ex-163','2026-12-28'),'160/132':('Mega Lucario',72,22.22,'mega-evolution/mega-lucario-ex-160','2026-12-28'),'178/132':('Mega Gardevoir',238.75,120,'mega-evolution/mega-gardevoir-ex-178','2026-12-28')}
        cnt=Counter(); ps=[]
        for q in rows:
            for g,en in(('10',5),('9',3)):
                a=careful(q[8]['sold'].get(g,[]),en); v=src=url=day=None
                if not a: continue
                if q[4]=='one-piece':
                    o=op.get(q[0].split(':')[0]); y=(o or {}).get('prices',{}).get('PSA '+g)
                    if y and y.get('price'): v,src,url,day=y['price'],'OnePrice','https://oneprice.io'+o['url'],'2026-12-30'
                elif q[5]=='en' and q[2] in pk and q[1].startswith(pk[q[2]][0]): z=pk[q[2]]; v,src,url,day=(z[1] if g=='10' else z[2]),'PriceCharting','https://www.pricecharting.com/game/pokemon-'+z[3],z[4]
                if v:
                    s=max(a/v,v/a); c='agree' if s<=1.25 else 'mismatch' if s<=2 else 'gross'; cnt[q[4],g,c]+=1
                    if q[4]!='one-piece': ps.append((q[1],g,a,v,round(a/v,2)))
                    w.writerow([f'PSA {g}','graded',('OP-' if q[4]=='one-piece' else 'PKM-')+q[5].upper(),'','','',q[0].split(':')[0],q[0].split(':')[1],q[1],q[2],q[3],'','',round(a,2),'','2026-12-30','',src,v,'USD',v,day,round(a/v,3),c,'','','','our price: careful_price over Assetra sales',url])
        print(cnt); print(ps)
