from rk import *
q=lambda d:dict(l.split('|') for l in subprocess.run(['psql','postgresql://gos_owner:owner@localhost/gos_lab','-Atc',f"select distinct on (product_id) product_id,amount from price_snapshots where observed_at::date<=date '2026-12-29'-{d} and amount>0 order by product_id,observed_at desc"],capture_output=True,text=True).stdout.splitlines())
m,qq=q(30),q(91)
for r in R: r['m'],r['q']=m.get(r['id']),qq.get(r['id'])
pickle.dump(R,open('/tmp/v2p1.pkl','wb'))
o=run(R); by={r['id']:r for r in R}
pickle.dump({g:[(s.key,s.score,s.characters,s.others) for s in v] for g,v in o.items()},open('/tmp/new.pkl','wb'))
from gradeorsell.modules.intelligence.species import SPECIES; S={x.casefold() for x in SPECIES}|{'nidoran'}
for g,v in o.items():
    n=len(v); top=v[:n//10]
    f=lambda s:date.fromisoformat(by[s.key]['first'] or '2026-12-29')
    print(g,'ranked',n,'first price <1y',sum((T-f(s)).days<365 for s in v),'nobody',sum(not s.characters for s in v),'top tenth nobody',sum(not s.characters for s in top),len(top),'odd sets',sum(bool(re.search('World Champ|Jumbo|WCS',by[s.key]['set'])) for s in v))
    print('  top 20:',[(by[s.key]['name'][:45],float(by[s.key]['a']),round(s.score),s.characters[:1],s.others) for s in v[:20]])
    if g!='one-piece en':
        x=[s for s in v if s.characters and s.characters[0] not in S]; print('  ranked non-species characters',len(x),'in top tenth',sum(s in top for s in x),[by[s.key]['name'] for s in x if s.score>=80][:40])
c=Counter(w for r in R if r['a']>=20 for w in re.findall(r'[\(\[]([^()\[\]]+)[\)\]]',r['name']) if not w.isdigit())
print('\nwords',[(w,n) for w,n in c.most_common(400) if re.search(r'(?i)error|miss|cut|print|sample|proof|test|metal|staff|sign|auto|seal|set|pack|box|copy|replica|damag|back|blank|over|large|big|display|stamp|no ',w)][:150])
print('\nsets',sorted({r['set'] for r in R if r['a']>=20 and re.search(r'(?i)jumbo|champ|misc|deck|product|sample|code|oversi|kit|exclusive|error|blister|trophy|league|prize|topps|sticker|vending|unnumbered',r['set'])}))
