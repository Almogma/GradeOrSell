import re
from collections import Counter,defaultdict
from pathlib import Path
O=Path('/home/user/GradeOrSell/docs/audits/tcg-market-intelligence-brain')
REG={'MD-01':'P0','TC-01':'P0','TC-02':'P0','GE-03':'P2','AI-02':'P2','SA-02':'P1','UX-01':'P1','MF-18':'P2','MM-18':'P1'}
SAME={'SA-02':'AR-01','UX-01':'AR-01','MM-18':'AR-01','MF-18':'AR-02','AI-08':'PM-11','TC-10':'PM-05','PM-18':'TC-02','SA-04':'AR-08','SA-06':'AR-05','SA-07':'AR-06','UX-09':'SA-03','AI-03':'MF-04','MM-17':'MF-10','MM-13':'MD-03'}
rows=[]
for f in sorted(O.glob('[01]*.md')):
    if f.name[:2] in ('00','12','13','14','15'): continue
    for l in f.read_text().splitlines():
        if re.match(r'\| [A-Z]{2}-\d\d \|',l):
            c=[x.strip() for x in re.split(r'(?<!\\)\|',l)[1:-1]]
            rows.append((c[0],c[1],c[3],c[4],REG.get(c[0],c[5]),f.name))
st=Counter(r[3] for r in rows); fails=[r for r in rows if r[3]=='Fail']; own=[r for r in fails if r[0] not in SAME]
sev=Counter(r[4] for r in own)
print(len(rows),st,sev,len(own))
t=['| Id | What | Seen | Severity | Report |','| --- | --- | --- | --- | --- |']
order={'P0':0,'P1':1,'P2':2,'P3':3,'P4':4,'private':5}
for i,c,a,s,v,f in sorted(own,key=lambda r:(order.get(r[4],9),r[0])):
    also=[k for k,b in SAME.items() if b==i]
    t.append(f"| {i} | {c} | {a} | {v} | [{f[:2]}]({f})"+(f" (also {', '.join(also)})" if also else '')+' |')
Path('/tmp/index.md').write_text('\n'.join(t)+'\n')
