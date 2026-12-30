import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from e2e import *; import time
t=time.time(); print(refresh(),time.time()-t)
for w in('13','26','52'):
  for risk in('conservative','balanced','aggressive'):
    d=get(weeks=w,risk=risk); print(w,risk,'chosen',len(d['chosen']),[(o['printing']['name'][:22],o['printing']['language'],round(float(o['score'])),round(float(o['price']))) for o in d['chosen']],'fit',d['fitting'],d['basket']['net'])
d=get(); print([(o['printing']['name'][:20],o['printing']['language'],o['score'],round(float(o['price']))) for o in d['opportunities']]); print(d['markets']); print('grading',[(g['printing']['name'],g['graded']['caution'],g['graded']['average'][:6]) for g in d['grading']])
