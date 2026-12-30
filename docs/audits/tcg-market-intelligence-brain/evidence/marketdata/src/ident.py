"""Every stored link product -> Assetra entry: language, number, name words, entry used twice."""
import re,unicodedata
from collections import Counter
from load import con
def w(t): return {x for x in re.sub(r'[^a-z0-9]+',' ',unicodedata.normalize('NFKD',t).encode('ascii','ignore').decode().lower()).split() if len(x)>1}
def num(n): 
    m=re.findall(r'\d+',n.split('/')[0].split('-')[-1]); return str(int(m[-1])) if m else ''
with con() as c: q=c.execute("select p.external_id,p.name,p.number,p.set_name,p.rarity,p.finish,p.language,p.game_slug,m.entry,m.facts is not null from market_cards m join price_products p on p.id=m.product_id").fetchall()
print(len(q),'links; language differs',sum(r[6]!=r[8]['language'] for r in q),'; entry used twice',sum(v>1 for v in Counter(r[8]['external_id'] for r in q).values()))
b=[r for r in q if num(r[2])!=num(r[8]['number'])]; print('number differs',len(b)); [print('  ',r[1],r[2],r[3],'->',r[8]['title'],r[8]['number'],r[8]['set_name']) for r in b[:12]]
b=[r for r in q if not w(re.sub(r'\(.*?\)','',r[1]))&w(r[8]['title'])]; print('no common name word',len(b)); [print('  ',r[1],r[2],r[3],'->',r[8]['title'],r[8]['number'],r[8]['set_name']) for r in b[:15]]
b=[r for r in q if r[7]=='one-piece' and bool(re.search(r'\((?!\d|OP|EB|PRB|ST)',r[1]))!=bool(r[8]['variety'])]; print('OP: version on one side only',len(b)); [print('  ',r[1],r[2],r[3],'->',r[8]['title'],r[8]['variety'],r[8]['set_name'],r[9]) for r in b[:25]]
