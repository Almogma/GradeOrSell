import re
p='/home/user/audit/out/16_TCG_SPECIFICS.md'; t=open(p).read()
for a,b in ((' (162 EN cards have such a number)',' (162 EN cards have a version that starts with a number)'),
 ('Old deck card; price hardly traded','Old deck card'),('They cannot be played or graded like a normal card.','They are oversized and cannot be played.'),
 ('hold 4.5% of EN and 11.7% of JA cards. \n','hold 4.5% of EN and 11.7% of JA cards.\n'),
 ('In EN and JA some of the 52 and 84','Of the 52 EN and 84 JA'),('cards without an old\n  price are old cards that were listed late','cards without an old\n  price some are old cards that were listed late'),
 ('The score beat its market on nearly all of my nine signal days','The score beat its market on most of my nine signal days')):
    assert a in t,a; t=t.replace(a,b)
t=re.sub(r'\n\n(?=(?:### |- ))',r'\n',t); t=re.sub(r'(\n#{2,3} [^\n]+)\n\n',r'\1\n',t)
t=re.sub(r'^(?!- |  |#|\||\d+\.)(.*)$',r'\1',t,flags=re.M)
# indent continuation of the wrapped judgement bullets
out=[];inb=False
for l in t.split('\n'):
    if l.startswith('- **Suitable') or l.startswith('- **Doubtful') or l.startswith('- **Unsuitable'): inb=True
    elif l=='' or l.startswith(('#','- ')): inb=False
    elif inb: l='  '+l
    out.append(l)
t='\n'.join(out); open(p,'w').write(t); print(len(t.splitlines()))
print([i+1 for i,l in enumerate(t.splitlines()) if len(l)>120 and 'http' not in l and not l.startswith('|')])
