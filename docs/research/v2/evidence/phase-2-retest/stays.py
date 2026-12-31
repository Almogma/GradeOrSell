"""How long the refusal lasts: each later week beside the last accepted one."""
import json,pandas as pd,numpy as np
M=pd.read_pickle('/tmp/mat.pkl')
for c,n,base in((3,'ME05: Pitch Black','2026-07-14'),(3,'ME: 30th Celebration','2026-09-15'),(68,'EB03: Extra Booster One Piece Heroines Edition','2026-02-17')):
    j=json.load(open(f'/home/user/audit/data/lists/{c}.json')); G=next(x['groupId'] for x in j['groups'] if x['name']==n); P={i['productId'] for i in j['products'] if i['groupId']==G}
    d=M[M.index.get_level_values(0).isin(P)]; o=d[base]; out=[]
    for w in [x for x in d.columns if x>base]:
        r=(d[w]/o).dropna(); out.append((w,len(r),round(float((r<=.5).mean()),2)))
    print(n,base,'weeks after',len(out),'refused',sum(x[1]>=20 and x[2]>.5 for x in out),out[:3],out[-1])
