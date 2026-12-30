from compare import *
sib=defaultdict(list)
for p in CN.values(): sib[p['idExpansion'],p['name']].append(p['idProduct'])
for r in S:
    if not r['x'] or r['market']=='OP-EN': continue
    i=r['x']['id']; s=sib[CN[i]['idExpansion'],CN[i]['name']]; full=dex['/'.join(r['x']['url'].split('/')[-3:])]
    tp=[(v['type'],v.get('subtype'),v.get('stamp'),v.get('foil'),v.get('thirdParty')) for v in full.get('variants_detailed') or []]
    print(f"{r['ratio']:.2f}",r['market'],r['name'],r['number'],r['finish'],r['amount'],'| base',[CM[i].get(k) for k in('avg7','avg30','trend')],'holo',[CM[i].get(k+'-holo') for k in('avg7','avg30','trend')],'| sib',[(j,CM.get(j,{}).get('avg30'),CM.get(j,{}).get('trend')) for j in s if j!=i], '|',tp if len(tp)>1 or r['cls']=='gross' else '')
