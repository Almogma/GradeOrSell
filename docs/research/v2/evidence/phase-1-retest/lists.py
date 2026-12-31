from load import *; from gradeorsell.modules.intelligence.species import SPECIES
S=set(SPECIES)|{'Nidoran'}; X=[r for r in R if r['a']>=10]; print(len(R),len(X))
print('\n## OP names'); c=Counter(n for r in X if r['g']=='one-piece en' for n in shown_on(r['name'],ty(r))); print(' | '.join(f'{k} {v}' for k,v in sorted(c.items())))
print('\n## OP nobody'); print(' | '.join(sorted({r['name'] for r in X if r['g']=='one-piece en' and not shown_on(r['name'],ty(r))}))[:7000])
print('\n## PKM non-species, nonempty'); c=Counter((n) for r in X if r['g']!='one-piece en' for n in shown_on(r['name'],ty(r)) if n not in S); print(' | '.join(f'{k} {v}' for k,v in sorted(c.items()))[:9000])
print('\n## species on non-Pokémon types'); print(' | '.join(sorted({f"{r['name']} [{ty(r)}]->{shown_on(r['name'],ty(r))}" for r in X if r['g']!='one-piece en' and re.search('Trainer|Supporter|Stadium|Item|Tool|Energy',ty(r)) and shown_on(r['name'],ty(r)) and set(shown_on(r['name'],ty(r)))&S}))[:3000])
