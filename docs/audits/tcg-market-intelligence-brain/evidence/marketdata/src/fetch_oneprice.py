"""All ranked One Piece cards at OnePrice: completed-sale medians by TCGplayer product id. 15 requests."""
import json,time,urllib.request
from sample import R
ids=sorted({r['external_id'].split(':')[0] for r in R if r['market']=='OP-EN'},key=int)
out={}; calls=0
for i in range(0,len(ids),50):
    q=urllib.request.Request('https://oneprice.io/api/cards?ids='+','.join(ids[i:i+50]),headers={'User-Agent':'market-data-check/1.0'})
    a=urllib.request.urlopen(q,timeout=30); calls+=1
    for c in json.load(a)['cards']: out[str(c['id'])]=c
    time.sleep(1.5)
json.dump(out,open('/home/user/audit/lab/marketdata/raw/oneprice.json','w'))
print(len(ids),'asked',len(out),'known',calls,'calls',a.headers.get('X-Calls-Used'), sum(bool(c['prices'].get('ungraded')) for c in out.values()),'raw')
