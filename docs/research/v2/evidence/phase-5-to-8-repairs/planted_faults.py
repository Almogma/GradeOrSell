import subprocess,os
from concurrent.futures import ThreadPoolExecutor
import shutil
R='/home/user/GradeOrSell/'; B='src/gradeorsell/modules/'
M=[('busy counts from nothing',B+'buying/rules.py','BUSY = 360','BUSY = 0'),('busy never',B+'buying/rules.py','BUSY = 360','BUSY = 36000'),
('quarter not passed',B+'buying/facts.py','enough=enough, quarter=quarter)','enough=enough)'),
('the nine by the tens',B+'buying/facts.py','self.sold.get(grade, ()), self.quarter.get(grade, 0)','self.sold.get(grade, ()), self.quarter.get("10", 0)'),
('no past is sure',B+'buying/rules.py','is_held = sales >= ENOUGH_BEFORE and price.value','is_held = sales < ENOUGH_BEFORE or price.value'),
('as low as another is fine',B+'buying/ready.py','sale.amount <= offered.price','sale.amount < offered.price'),
('this month is a past',B+'buying/facts.py','month.month < this_month and month.sales','month.sales'),
('off center passes',B+'buying/titles.py','|oc|','|')]
def go(a):
    n,ms=a; d=f'/tmp/k{n}'; shutil.rmtree(d,ignore_errors=True); os.makedirs(d+'/apps'); shutil.copytree(R+'apps/api',d+'/apps/api',symlinks=True,ignore=shutil.ignore_patterns('.venv','.*cache','__pycache__'))
    for x in os.listdir(R):
        if x not in('apps','.git'): os.symlink(R+x,d+'/'+x)
    e=dict(os.environ,PYTHONPATH=d+'/apps/api/src',GOS_TEST_OWNER_URL=f'postgresql+psycopg://gos_owner:owner@localhost:5432/gos_test_{n}',GOS_TEST_APP_URL=f'postgresql+psycopg://gradeorsell_app:app@localhost:5432/gos_test_{n}',GOS_TEST_REDIS_URL=f'redis://localhost:6379/{10+n}')
    for w,f,x,y in ms:
        p=f'{d}/apps/api/{f}'; s=open(p).read(); assert s.count(x)==1,w; open(p,'w').write(s.replace(x,y))
        r=subprocess.run([R+'apps/api/.venv/bin/python','-m','pytest','-qx','-p','no:cacheprovider']+[f'tests/test_{t}.py' for t in 'ready worth_buying watchlist buy_alerts engine_lists market_lists'.split()],cwd=d+'/apps/api',env=e,capture_output=True,text=True).stdout.splitlines()
        print(w,'|',([l[:120] for l in r if l.startswith('FAILED')] or ['SURVIVED '+r[-1]])[0],flush=True); open(p,'w').write(s)
with ThreadPoolExecutor(4) as x: list(x.map(go,[(i+1,M[i::4]) for i in range(4)]))
