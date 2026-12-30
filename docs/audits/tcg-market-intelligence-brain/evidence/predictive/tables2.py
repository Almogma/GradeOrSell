import re
T='/home/user/audit/lab/predictive/'; P=open(T+'portfolio.txt').read(); O=open(T+'outlook.txt').read()
print('## 4. The score under other assumptions, net / more / all eligible\n')
b=P[P.index('== T4'):P.index('== T5')].splitlines()[3:]
print('| Assumption | 13w PKM en | 13w OP en | 13w PKM ja | 26w PKM en | 26w OP en | 26w PKM ja | 52w PKM en | 52w OP en | 52w PKM ja |\n'+'| --- '*10+'|')
f=lambda s:'/'.join(re.sub(r'([+-])0\.',r'\1.',x) for x in s.split('/'))
for l in b:
    v=l.split()
    if len(v)==13: print('| '+v[0].replace('_',' ')+' | '+' | '.join(f(x) for x in v[4:])+' |')
print('\n## 5. Published 80% range by quarter of the signal, score 80 and more\n\nInside / below the "worst tenth" / median change (median shown).\n')
q={}; k=None
for l in O[O.index('== O2'):O.index('== O3')].splitlines():
    m=re.match(r'(13|26|52) (PKM en|OP en|PKM ja) ',l)
    if m: k=m[1]+'w '+m[2]; continue
    v=l.split()
    if k and len(v)==13 and (v[0][:2]=='20' or v[0]=='all'): q[v[0],k]=f'{float(v[9]):.0%} / {float(v[8]):.0%} / {float(v[11]):+.2f} ({float(v[12]):+.2f})'
for ks in (['13w PKM en','13w OP en','13w PKM ja'],['26w PKM en','26w OP en','26w PKM ja'],['52w PKM en','52w OP en','52w PKM ja']):
    print('| Quarter | '+' | '.join(ks)+' |\n'+'| --- '*4+'|')
    for a in sorted({a for a,_ in q}):
        r=[q.get((a,c),'-') for c in ks]
        if any(x!='-' for x in r): print(f'| {a} | '+' | '.join(r)+' |')
    print()
