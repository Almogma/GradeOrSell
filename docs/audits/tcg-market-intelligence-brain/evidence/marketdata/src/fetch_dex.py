"""TCGdex cards for the sampled Pokemon cards. EN: accepted only when TCGdex names the same TCGplayer product id.
JA: set code + number, later checked by name at Cardmarket."""
import json,time,re,urllib.request,urllib.parse,sys
P='/home/user/audit/lab/marketdata/'
S=json.load(open(P+'sample.json')); cache={}
try: cache=json.load(open(P+'raw/dex.json'))
except FileNotFoundError: pass
def get(path):
    if path in cache: return cache[path]
    q=urllib.request.Request('https://api.tcgdex.net/v2/'+path,headers={'User-Agent':'market-data-check/1.0'})
    try: a=json.load(urllib.request.urlopen(q,timeout=30))
    except urllib.error.HTTPError as e: a=None if e.code==404 else {'error':e.code}
    cache[path]=a; time.sleep(.15); return a
def ids_of(c,shop):
    """Every id of that shop on the card, with the variant it is of."""
    found=[(v.get('thirdParty',{}).get(shop),v.get('type'),v.get('subtype'),tuple(v.get('stamp') or ()),v.get('foil')) for v in c.get('variants_detailed') or []]
    t=(c.get('thirdParty') or {}).get(shop)
    if t: found.append((t,'card',None,(),None))
    return [f for f in found if f[0]]
def number(n): return n.split('/')[0].strip()
res={}
if __name__=='__main__':
    jasets={s['id'].lower():s['id'] for s in get('ja/sets')}
    for r in S:
        if r['market']=='OP-EN': continue
        pid=int(r['external_id'].split(':')[0]); num=number(r['number']); hit=[];n=0
        if r['market']=='PKM-EN':
            word=re.sub(r'[^A-Za-z]+',' ',re.sub(r"\(.*|\[.*| - .*",'',r['name'])).strip().split(' ')
            word=max(word,key=len) if word else ''
            n0=num.lstrip('0')
            for c in get('en/cards?'+urllib.parse.urlencode({'name':word})) or []:
                if not isinstance(c,dict) or 'tcgp' in c.get('image',''): continue
                l=c['localId'].lstrip('0')
                if l.lower() not in (n0.lower(),n0.lower().removeprefix('tg'),re.sub(r'^[A-Za-z]+0*','',n0).lower()): continue
                full=get('en/cards/'+urllib.parse.quote(c['id'])); n+=1
                if full and any(i[0]==pid for i in ids_of(full,'tcgplayer')): hit.append(full['id'])
        else:
            code=(r['set_code'] or r['set_name'].split(':')[0]).strip().lower()
            sid=jasets.get(code) or jasets.get(r['set_name'].split(':')[0].strip().lower())
            if sid and num:
                for loc in dict.fromkeys([num,num.lstrip('0'),num.zfill(3)]):
                    full=get(f'ja/cards/{sid}-{urllib.parse.quote(loc)}')
                    if full and 'id' in full: hit.append(full['id']); break
        res[r['id']]=dict(hits=sorted(set(hit)),seen=n)
    json.dump(cache,open(P+'raw/dex.json','w')); json.dump(res,open(P+'dexmatch.json','w'))
    from collections import Counter
    print(Counter((r['market'],len(res[r['id']]['hits'])) for r in S if r['id'] in res),len(cache),'requests')
    for r in S:
        if r['id'] in res and len(res[r['id']]['hits'])!=1: print(r['market'],r['set_code'],'|',r['set_name'],'|',r['name'],r['number'],res[r['id']])
