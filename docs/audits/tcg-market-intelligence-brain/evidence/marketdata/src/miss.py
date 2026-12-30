from compare import *
for r in S:
    if not r['x']: print(r['market'],r['part'][:3],'REC' if r['rec'] else '',r['name'],'|',r['set_name'],r['number'],r['finish'],r['amount'],r['low'],'|',r['why'],r['external_id'])
