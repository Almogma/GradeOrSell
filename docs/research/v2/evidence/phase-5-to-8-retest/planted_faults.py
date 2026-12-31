"""Planted faults of the reviewer in what is new since the retest of the engines: the shadow portfolios, the monitoring, the lists to buy and the watches."""
import subprocess,shutil,os,sys,queue
from concurrent.futures import ThreadPoolExecutor
A='/home/user/audit/wt5/apps/api'; V='/home/user/GradeOrSell/apps/api'
I='modules/intelligence/';B='modules/buying/';W='modules/watchlist/service.py';N='modules/notifications/service.py'
M=[
# shadow.py
('shadow: random is not random',I+'shadow.py','    luck.shuffle(found)\n',''),
('shadow: heat takes every trend',I+'shadow.py','[one for one in cards if one.heat == "emerging"]','[one for one in cards if one.heat]'),
('shadow: gated grading by the sale gate',I+'shadow.py','(card.is_gradable if self.is_graded else card.is_eligible)','card.is_eligible'),
('shadow: high 80 to 60',I+'shadow.py','HIGH = 80','HIGH = 60'),
('shadow: diversified uses the usual limits',I+'shadow.py','_in_turn, limits=CAREFUL','_in_turn'),
('shadow: dearer 5% to 50%',I+'shadow.py','DEARER = Decimal("1.05")','DEARER = Decimal("1.5")'),
# laboratory.py
('lab: fees miss the card',I+'laboratory.py','fees = one.paid - one.pay','fees = ZERO'),
('lab: benchmark counts cards not money',I+'laboratory.py','            card.net / card.paid,','            card.net,'),
('lab: ahead ignores idle cash',I+'laboratory.py','one.result.net - one.benchmark * one.result.used','one.result.net - one.benchmark'),
('lab: drawdown from the start only',I+'laboratory.py','        height = max(height, worth)\n',''),
('lab: periods too near',I+'laboratory.py','free_from = count + 1, day + timedelta(days=length)','free_from = count + 1, day + timedelta(days=length // 2)'),
('lab: few periods 3 to 1',I+'laboratory.py','FEW_PERIODS = 3','FEW_PERIODS = 1'),
('lab: lost counts at market price',I+'laboratory.py','sum(card.net < card.paid for card in bought)','sum(card.marked < card.paid for card in bought)'),
('lab: grading free in the order',I+'laboratory.py','paid = costs.acquisition(pay) + grading','paid = costs.acquisition(pay)'),
('lab: alike counts one side',I+'laboratory.py','/ len(set(earlier) | set(later))','/ len(set(earlier))'),
# shadow_trading.py
('trade: contradicted price believed',I+'shadow_trading.py','{"stale", "currency", "contradicted"}','{"stale", "currency"}'),
('trade: stale price believed',I+'shadow_trading.py','{"stale", "currency", "contradicted"}','{"currency", "contradicted"}'),
('trade: vanished cards forgotten',I+'shadow_trading.py','marks = {key: Mark(None) for key in ids}','marks: dict[UUID, Mark] = {}'),
('trade: graded mark is the gain',I+'shadow_trading.py','(usual.average + usual.paid)','(usual.average)'),
('trade: result without the first look',I+'shadow_trading.py',' and FIRST_LOOK in looks]',']'),
('trade: margin from the middle of the value',I+'shadow_trading.py','route.resale(value.low) - cost','route.resale(value.amount) - cost'),
('trade: same cards for each strategy seed',I+'shadow_trading.py','f"{made_on}:{name}"','"x"'),
('trade: look up any round',I+'shadow_trading.py','if days >= GRADED_AFTER','if days >= 0'),
('trade: candidates of another shop',I+'shadow_trading.py','.where(PriceProduct.provider == source, MarketSignal.ranked_on == today)','.where(PriceProduct.provider == source)'),
# shadow_report.py
('report: cards shown at once',I+'shadow_report.py','            and today - one.made_on >= timedelta(days=SHOWN_AFTER)\n',''),
('report: missed looks hidden',I+'shadow_report.py','return today > made_on + timedelta(days=days) + LATE','return False'),
('report: deepest is the mildest',I+'shadow_report.py','return max(map(drawdown','return min(map(drawdown'),
('report: old rules counted too',I+'shadow_report.py',', ShadowResult.rules == laboratory.VERSION)',')'),
# monitoring.py, watching.py
('watching: least kept',I+'watching.py','Decimal("0.3"), Decimal("0.75")','Decimal("0.03"), Decimal("0.75")'),
('watching: least ranked',I+'watching.py','Decimal("0.3"), Decimal("0.75")','Decimal("0.3"), Decimal("0.1")'),
('watching: failing is good',I+'watching.py','return "failing" if has_failed else "late"','return "late"'),
('watching: late is never',I+'watching.py','last_success is None or now - last_success > late_after','last_success is None'),
('ranking: high too few compared',I+'watching.py','FEWEST_HIGH = 20','FEWEST_HIGH = 2'),
('monitor: fault check looks at nothing',I+'monitoring.py','signals.where(PriceProduct.fault.is_not(None))','signals.where(PriceProduct.fault == "none")'),
('monitor: count check',I+'monitoring.py','.where(counted.c.ranked != counted.c.signals)','.where(counted.c.ranked < 0)'),
('monitor: oldest ranking shown',I+'monitoring.py','order_by(MarketRanking.ranked_on)','order_by(MarketRanking.ranked_on.desc())'),
('monitor: suspicious cheapest first',I+'monitoring.py','(-(card.product.amount or 0), card','((card.product.amount or 0), card'),
('monitor: future prices',I+'monitoring.py','PriceProduct.seen_at > tomorrow','PriceProduct.seen_at > now + timedelta(days=9999)'),
('monitor: prices late after 20 days',I+'monitoring.py','("prices", PRICES_JOB, has_prices, 2 * day)','("prices", PRICES_JOB, has_prices, 20 * day)'),
('monitor: shadow late after 20 days',I+'monitoring.py','("shadow", shadow_trading.JOB, has_prices, 2 * day)','("shadow", shadow_trading.JOB, has_prices, 20 * day)'),
# buying
('ready: price itself 10% cheaper',B+'ready.py','offered.price > ten.value * (1 - LEAST_SAVING) or ',''),
('ready: a fifth to a half',B+'ready.py','LOWEST = Decimal("0.2")','LOWEST = Decimal("0.5")'),
('ready: below raw',B+'ready.py','max(ten.value * TOO_CHEAP, known.raw)','ten.value * TOO_CHEAP'),
('ready: falling said never',B+'ready.py','len(before) >= 3 and','len(before) >= 30 and'),
('rules: least seen 75 to 30',B+'rules.py','LEAST_SEEN = Decimal(75)','LEAST_SEEN = Decimal(30)'),
('rules: ahead 1.25 to 2',B+'rules.py','AHEAD = Decimal("1.25")','AHEAD = Decimal("2")'),
('facts: this month counts as before',B+'facts.py','month.month < this_month and month.sales','month.sales'),
('buying: cheapest offer ignored',B+'service.py','max(product.amount, product.low or product.amount)','product.amount'),
('buying: fault of the price ignored',B+'service.py','is_price_sound=product.is_sound','is_price_sound=True'),
# watchlist and alerts
('watch: 70% to 30%',W,'MOST_SALES = Decimal("0.7")','MOST_SALES = Decimal("0.3")'),
('watch: old sales sure',W,'is_sure=found.is_sure and is_new','is_sure=found.is_sure'),
('watch: fault ignored',W,'is_sure=is_new and product.is_sound','is_sure=is_new'),
('watch: silent source ignored',W,'is_sure=is_new and product.is_sound','is_sure=product.is_sound'),
('watch: ten not converted',W,'amount=found.middle * rate','amount=found.middle'),
('alerts: target by the value',N,'product.amount if direction == "below" else product.value','product.value'),
]
def tests(f):
    if '/intelligence/' in f: return ['test_shadow','test_shadow_trading','test_monitoring','test_market_lists','test_engine_lists','test_market_intelligence']
    if '/buying/' in f: return ['test_ready','test_worth_buying','test_buy_alerts','test_watchlist','test_engine_lists']
    return ['test_watchlist','test_notifications','test_buy_alerts','test_plans']
free=queue.Queue()
for n in range(1,5):
    d=f'/tmp/mc{n}'; shutil.rmtree(d,ignore_errors=True)
    os.makedirs(d+'/apps'); shutil.copytree(A,d+'/apps/api',ignore=shutil.ignore_patterns('.venv','.*cache','__pycache__'),symlinks=True)
    for x in os.listdir('/home/user/audit/wt5'):
        if x not in('apps','.git'): os.symlink('/home/user/audit/wt5/'+x,d+'/'+x)
    free.put(n)
def run(m):
    i,(w,f,a,b)=m; n=free.get(); d=f'/tmp/mc{n}/apps/api'; p=f'{d}/src/gradeorsell/{f}'
    e=dict({k:v for k,v in os.environ.items() if k not in ('GOS_DATABASE_URL','GOS_MIGRATION_DATABASE_URL','GOS_REDIS_URL')},PYTHONPATH=d+'/src',GOS_TEST_OWNER_URL=f'postgresql+psycopg://gos_owner:owner@localhost:5432/gos_test_{n}',GOS_TEST_APP_URL=f'postgresql+psycopg://gradeorsell_app:app@localhost:5432/gos_test_{n}',GOS_TEST_REDIS_URL=f'redis://localhost:6379/{10+n}',PYTHONDONTWRITEBYTECODE='1')
    s=open(p).read() if f else ''
    try:
        if f:
            if s.count(a)!=1: return i,w,f'PATTERN {s.count(a)}: {a[:50]}'
            open(p,'w').write(s.replace(a,b))
        r=subprocess.run([V+'/.venv/bin/pytest','-q','-x','-p','no:cacheprovider']+[f'tests/{t}.py' for t in tests(f)],cwd=d,env=e,capture_output=True,text=True).stdout.strip().splitlines()
        bad=[l for l in r if l.startswith(('FAILED','ERROR'))]
        return i,w,(('noticed: ' if bad[0].startswith('FAILED') else 'BROKEN ')+bad[0][:110] if bad else 'SURVIVED '+(r[-1] if r else '?'))+'  | '+b[:40].strip().replace('\n',' ')
    finally:
        if f: open(p,'w').write(s)
        free.put(n)
a=int(sys.argv[1])
L=[(-1,('none','','',''))] if a<0 else [(i,m) for i,m in enumerate(M) if str(i) in sys.argv[1:]]
with ThreadPoolExecutor(4) as x:
    for r in x.map(run,L): print(*r,flush=True)
