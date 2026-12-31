"""Planted faults in single sales and in the valuation, four at a time, each copy with its own database."""
import subprocess,shutil,os,sys,queue
from concurrent.futures import ThreadPoolExecutor
A='/home/user/GradeOrSell/apps/api'; I='modules/intelligence/'; P='modules/pricing/'
S='modules/market_sales/'
M=[
('old sales count',I+'valuation.py','COUNTED = timedelta(days=90)','COUNTED = timedelta(days=100)'),
('newest sale',I+'valuation.py','    if today - newest > RECENT:','    if False:'),
('fewest',I+'valuation.py','FEWEST = 5','FEWEST = 4'),
('one day',I+'valuation.py','MOST_OF_A_DAY = Decimal("0.5")','MOST_OF_A_DAY = Decimal("0.7")'),
('contradicted',I+'valuation.py','is_same = agrees(evidence.price, found.amount)','is_same = True'),
('fault',I+'valuation.py','if evidence.fault not in (None, "unconfirmed", "contradicted", "standing"):','if False:'),
('fault allowed: standing',I+'valuation.py','(None, "unconfirmed", "contradicted", "standing")','(None, "unconfirmed")'),
('kinds mixed',I+'valuation.py','unstated = [sale for sale in evidence.sales if not sale.is_near_mint]','unstated = list(evidence.sales)'),
('future sale',I+'valuation.py','if today - COUNTED <= sale.day <= today]\n    if not counted','if today - COUNTED <= sale.day]\n    if not counted'),
('range',I+'valuation.py','index = min(sure, quarter)','index = quarter'),
('middle: age of the sales',I+'valuation.py','    if found.days > COUNTED.days:','    if False:'),
('middle: day it was read',I+'valuation.py','    if today - found.seen_on > RECENT:','    if False:'),
('high needs two places',I+'valuation.py',' and places > 1',''),
('gather: near mint',I+'evidence.py','is_near_mint=sale.condition == "near_mint"','is_near_mint=True'),
('gather: mixed prints',I+'evidence.py',' or found.mixes_prints',''),
('gather: currency of a median',I+'evidence.py',' or found.currency != CURRENCY',''),
('gather: moved_on',I+'evidence.py','moved_on=moved.get(product.id)','moved_on=None'),
('ranking: second',I+'ranking.py','            second=evidence.second(known[product.id], today),\n',''),
('to_confirm: ranked first',I+'ranking.py','[*ranked, *(item.id for item in dear)]','[*(item.id for item in dear), *ranked]'),
('graded counted as raw',S+'service.py','            MarketSale.grade.is_(None),\n',''),
('held back counted',S+'service.py','            MarketSale.held_back.is_(None),\n',''),
('grade not checked',S+'checking.py','if sale.grading_company or sale.grade is not None:','if False:'),
('language',S+'checking.py',' and speaks',''),
('repeated',S+'checking.py','"repeated" if same in seen else None','None'),
('worn at TCGplayer',S+'checking.py','        return None if sale.condition in (None, "near_mint") else "worn"','        return None'),
('strangers',S+'registry.py','None if settings.is_for_strangers else ',''),
('budget',S+'collect.py','                budget.spend(utcnow())\n',''),
('told to wait',S+'collect.py','                budget.wait(error.seconds)\n','                pass\n'),
('refund, not counted by source',S+'pokeinvest.py',' or sale["status"] != "counted"',''),
('web address',S+'pokeinvest.py',' if url.startswith("https://") else ""',''),
('graded sale: day',"modules/buying/collect.py",'        sold_on=sale.sold_on,\n        price=sale.amount','        sold_on=utcnow().date(),\n        price=sale.amount'),
('R3-01 failed card waits',S+'collect.py','                redis.set(failed, 1, ex=FAILED_AGAIN)\n',''),
('R3-01 count starts again',S+'collect.py','            failures = 0\n            now','            now'),
('R3-02 unknown words',S+'pokeinvest.py','_CONDITIONS.get(condition, "not_understood")','_CONDITIONS.get(condition)'),
('R3-02 edition of the printing',S+'checking.py','return "unclear" if wanted - said else None','return None'),
('R3-02 other copies',S+'checking.py','    if other := _edition(sale.title, printing):\n        return other\n',''),
('R3-03 fault',I+'evidence.py','            fault=price_fault(_Dated(product, moved.get(product.id)), today),\n',''),
('R3-05 few sales',I+'evidence.py','else denied_by(evidence, today)','else None'),
('R3-05 mark of the median',P+'medians.py','            mixes_prints=row.mixes_prints,\n        )\n        for ours','        )\n        for ours'),
('R2-06 first day',P+'sync.py','since[external_id] = (day, said) if is_same else','since[external_id] = (day, said) if entry else'),
('R2-06 three days',P+'sync.py','return waited * 2 > len(prices)','return True'),
('R2-06 forgotten when right',P+'sync.py','            _forget_held(provider, waiting)\n',''),
('R2-01 GIVE_UP',P+'sync.py','            if bad >= GIVE_UP and bad > good:','            if bad >= GIVE_UP:'),
]
T='test_card_identity test_golden_dataset test_market_signals test_price_integrity test_market_intelligence test_plausible test_worker test_pricing test_notifications test_price_updates test_platform'.split()
def tests(f):
    if 'sync.py' in f: return ['test_plausible']
    if 'medians' in f: return ['test_market_sales']
    if 'evidence' in f: return ['test_market_sales','test_valuation','test_market_intelligence']
    if 'market_sales' in f: return ['test_market_sales','test_market_intelligence']
    if 'buying' in f: return ['test_worth_buying']
    return ['test_valuation','test_market_intelligence']
free=queue.Queue()
for n in range(1,5):
    d=f'/tmp/mc{n}'; shutil.rmtree(d,ignore_errors=True)
    os.makedirs(d+'/apps'); shutil.copytree(A,d+'/apps/api',ignore=shutil.ignore_patterns('.venv','.*cache','__pycache__'),symlinks=True)
    for x in os.listdir('/home/user/GradeOrSell'):
        if x not in('apps','.git'): os.symlink('/home/user/GradeOrSell/'+x,d+'/'+x)
    free.put(n)
def run(m):
    i,(w,f,a,b)=m; n=free.get(); d=f'/tmp/mc{n}/apps/api'; p=f'{d}/src/gradeorsell/{f}'
    e=dict(os.environ,PYTHONPATH=d+'/src',GOS_TEST_OWNER_URL=f'postgresql+psycopg://gos_owner:owner@localhost:5432/gos_test_{n}',GOS_TEST_APP_URL=f'postgresql+psycopg://gradeorsell_app:app@localhost:5432/gos_test_{n}',GOS_TEST_REDIS_URL=f'redis://localhost:6379/{10+n}',PYTHONDONTWRITEBYTECODE='1')
    s=open(p).read() if f else ''
    try:
        if f:
            if s.count(a)!=1: return i,w,f'PATTERN {s.count(a)}: {a[:50]}'
            open(p,'w').write(s.replace(a,b))
        r=subprocess.run([A+'/.venv/bin/pytest','-q','-x','-p','no:cacheprovider']+[f'tests/{t}.py' for t in tests(f)],cwd=d,env=e,capture_output=True,text=True).stdout.strip().splitlines()
        bad=[l for l in r if l.startswith(('FAILED','ERROR'))]
        return i,w,(('noticed: ' if bad[0].startswith('FAILED') else 'BROKEN ')+bad[0][:110] if bad else 'SURVIVED '+(r[-1] if r else '?'))+'  | '+b[:40].strip().replace('\n',' ')
    finally:
        if f: open(p,'w').write(s)
        free.put(n)
a=int(sys.argv[1])
L=[(-1,('none','','',''))] if a<0 else [(i,m) for i,m in enumerate(M) if str(i) in sys.argv[1:]]
with ThreadPoolExecutor(4) as x:
    for r in x.map(run,L): print(*r,flush=True)
