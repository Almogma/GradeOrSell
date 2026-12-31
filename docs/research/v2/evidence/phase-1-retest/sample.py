from load import *
J={(c['name'],c['set']) for c in json.load(open('/home/user/GradeOrSell/docs/research/v2/evidence/identities.json'))['cards']}
random.seed(904417)
for g in('one-piece en','pokemon en','pokemon ja'):
    x=[r for r in R if r['g']==g and r['a']>=20 and (r['name'],r['set']) not in J]
    print('\n##',g,len(x)); 
    for i,r in enumerate(random.sample(x,70)): print(i,'|',r['name'],'|',r['set'][:40],'|',r['rar'],'|',ty(r),'=>',', '.join(shown_on(r['name'],ty(r))) or '-',oddity_of(r['name'],r['set'],r['rar'] or '') or '')
