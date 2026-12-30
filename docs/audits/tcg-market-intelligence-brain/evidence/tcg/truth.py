from common import *
from collections import Counter
ok=pd.read_pickle('/tmp/tc_ok.pkl'); f=pd.read_pickle('/tmp/tc_f.pkl')
c=cards(); pk=c[c.hp!='']; 
W=lambda s:re.findall(r"[^\s&/]+",s)
names=Counter()
for n in pk.name:
    names[character_of(n)]+=1
bad={'dark','light','shining','team','ex','gx','v','m','g','gl','fb','c','lv.x','star','prime','legend','break','unown'}-{'unown'}
species=set()
for n in sorted(names,key=lambda s:(len(s.split()),s)):
    w=n.split()
    if len(w)==1 and "'s" not in n and '&' not in n and n not in bad: species.add(n)
one=set(species)
for n in sorted(names,key=lambda s:(len(s.split()),s)):
    w=n.split()
    if len(w)>1 and "'s" not in n and '&' not in n and len(w)<=3 and not (set(w)&one) and not any(' '.join(w[i:j]) in species for i in range(len(w)) for j in range(i+1,len(w)+1)) and names[n]>=2: species.add(n)
json.dump(sorted(species),open('/tmp/tc_species.json','w'))
print(len(species),[s for s in species if ' ' in s])
def who(name):
    n=re.sub(r"\([^()]*\)|\[[^\]]*\]","",name); n=re.sub(r"\s-\s*\S*\d\S*","",n).casefold()
    w=[x.strip(',') for x in W(n)]; found=[];i=0
    while i<len(w):
        for k in (3,2,1):
            t=' '.join(w[i:i+k])
            if len(w)-i>=k and t in species: found.append(t); i+=k-1; break
        i+=1
    return tuple(dict.fromkeys(found))
for m in (3,85):
    x=ok[ok['cat']==m].copy(); x['isp']=x.hp!=''; p=x[x.isp].copy(); p['who']=p.name.map(who)
    print('\n==',m,len(x),'pokemon cards',len(p),'trainer/energy',len(x)-len(p), x[~x.isp].ct.value_counts().to_dict())
    p['k']=[('none' if not w else 'multi' if len(w)>1 else 'ok' if w[0]==ch else 'split') for w,ch in zip(p.who,p.ch)]
    print(p.k.value_counts().to_dict(), (p.k.value_counts()/len(x)).round(3).to_dict())
    s=p[p.k=='split']; 
    def why(n):
        if re.search(r"Lv\.X",n): return 'Lv.X'
        if "'s" in n or "\u2019s" in n: return 'owner'
        return 'other'
    print(s.name.map(why).value_counts().to_dict()); print(s[s.name.map(why)=='other'].ch.value_counts().head(60).to_dict())
    print('none',p[p.k=='none'].name.head(20).tolist())
    # names per species in ranked and size of loss
    for sp in ['charizard','pikachu','mewtwo','umbreon','gengar','rayquaza','lugia','mew','eevee']:
        q=p[p.who.map(lambda w:sp in w)]; print(sp,len(q),q.ch.value_counts().to_dict())
    # breadth true vs used
    g=f[(f['cat']==m)&(f.mkt>=10)&(f.hp!='')&(pd.to_datetime(f.rel)<=pd.Timestamp('2026-10-30'))].copy(); g['who']=g.name.map(who)
    tr=Counter(w for ws in g.who for w in ws); us=Counter(g.ch)
    p['true']=[max([tr[w] for w in ws] or [0]) for ws in p.who]; p['used']=p.ch.map(us)
    print('split cards median breadth used/true',p[p.k=='split'][['used','true']].median().to_dict(), 'multi',p[p.k=='multi'][['used','true']].median().to_dict(),'ok',p[p.k=='ok'][['used','true']].median().to_dict())
    p.to_pickle(f'/tmp/tc_p{m}.pkl')
