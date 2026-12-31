from rk import *; by={r['id']:r for r in R}; N=pickle.load(open('/tmp/new.pkl','rb'))
for g,v in N.items():
    print('\n##',g,'nobody in top tenth:',[(by[k]['name'],by[k]['set'][:25],by[k]['a'],round(s)) for k,s,c,o in v[:len(v)//10] if not c])
    print('odd words ranked:',[(by[k]['name'],by[k]['set'][:25],by[k]['a'],round(s)) for k,s,c,o in v if re.search(r'(?i)set of|metal|oversi|jumbo|lithograph|sealed|error|misprint|sample|cut|no symbol|sticker|topper|damag|playtest|test print|coin|figure|binder',by[k]['name']+' '+by[k]['set'])][:60])
    print('sets with "unnumbered|misc|exclusive":',Counter(by[k]['set'] for k,*_ in v if re.search('(?i)unnumb|southeast|exclusiv',by[k]['set'])))
for n in('Jewelry Bonney (Heroines Battle','Judge Promo Championship'): print(n,[(r['name'],r['first']) for r in R if n in r['name']],'ranked:',any(n in by[k]['name'] for v in N.values() for k,*_ in v))
print(Counter(r['first'][:7] for r in R if r['first'] and r['g']=='one-piece en').most_common(16)); print('no first price',sum(not r['first'] for r in R))
for a in(['Misty','Misty (Full Art)',"Misty's Determination","Misty's Favor","Misty's Tears","Misty's Wrath"],['Mr. 1','Mr.1','Mr.1 (Daz.Bonez)'],['Blaine\'s Charizard','Charizard ex','Dark Charizard','Charizard & Reshiram GX','M Charizard EX','Charizard G LV.X']): print([characters_of(x) for x in a])
