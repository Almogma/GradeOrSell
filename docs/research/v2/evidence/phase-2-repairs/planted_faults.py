"""Planted faults against the repairs of phase 2, four at a time, each copy with its own database."""
import subprocess,shutil,os,sys,queue
from concurrent.futures import ThreadPoolExecutor
A='/home/user/GradeOrSell/apps/api'; I='modules/intelligence/'; P='modules/pricing/'
M=[ # finding, file, old, new
('R1-01 TC-02',I+'ranking.py','first_priced_on=first,','' ),
('R1-01 TC-02',I+'ranking.py','first.get(product.id, today)','first.get(product.id)'),
('R1-02 TC-04',I+'basket.py','for name in card.characters)','for name in card.characters[:1])'),
('MD-01',I+'integrity.py','OLDER_THAN = 2017','OLDER_THAN = 2016'),
('MD-01',I+'integrity.py','card.released_on is None or card.released_on.year < OLDER_THAN','False'),
('MD-03',I+'ranking.py','second=None if product.sold_mixes_prints else product.sold,',''),
('MD-03',I+'ranking.py','None if product.sold_mixes_prints else product.sold','product.sold'),
('MD-03',I+'integrity.py','AGREES = Decimal("0.25")','AGREES = Decimal("0.5")'),
('MD-04',I+'ranking.py','moved_on=moved.get(product.id),','moved_on=today,'),
('MD-04',I+'integrity.py','STANDS = timedelta(weeks=8)','STANDS = timedelta(weeks=12)'),
('MD-04',P+'history.py','(other.observed_at IS NULL OR same.observed_at > other.observed_at)','true'),
('AR-01',I+'ranking.py','priced_on=product.seen_at.date(),','priced_on=date(2999, 1, 1),'),
('AR-01',I+'integrity.py','FRESH = timedelta(days=3)','FRESH = timedelta(days=6)'),
('AR-10',I+'integrity.py','card.month_ago is None','False'),
('AR-12?',I+'ranking.py','currency=product.currency or "",',''),
('AR-04',P+'sync.py','        _check_whole(provider.key, part, markets, started)','        pass'),
('AR-05',"worker/app.py",'        match_everything.delay()\n        rank_the_market.delay()','        match_everything.delay()'),
('AR-05',"worker/app.py",'{now:%Y-%m-%d}:{newest}','{now:%Y-%m-%d}'),
('AR-06',I+'ranking.py','            PriceProduct.game_slug == market[0],\n            PriceProduct.language == market[1],\n        )\n    )\n    if','            True,\n        )\n    )\n    if'),
('AR-07',P+'history.py','most_attempts=MOST_ATTEMPTS',''),
('AR-07',P+'history.py','            failure, ran = error, False','            raise'),
('AR-08',I+'ranking.py','    session.execute(delete(MarketSignal))\n    if source is None:\n','    if source is None:\n'),
('race',I+'ranking.py','    session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:job, 0))"), {"job": JOB})\n',''),
('R2-01','modules/marketplaces/plausible.py','MANY_TIMES = Decimal(3)','MANY_TIMES = Decimal(2)'),
('AR-16','modules/marketplaces/plausible.py','MANY_TIMES = Decimal(3)','MANY_TIMES = Decimal(5)'),
('R2-01',P+'sync.py','utcnow() - seen >= HELD_FOR','False'),
('R2-01',P+'sync.py','utcnow() - seen >= HELD_FOR','True'),
('R2-01',P+'sync.py','    if held and bad >= good + compared.had:','    if False:'),
('R2-01',P+'sync.py','            if bad >= GIVE_UP and bad > good:','            if bad >= GIVE_UP:'),
('R2-01',P+'sync.py','            held.append((fault, waiting))','            raise ImplausibleAnswerError(fault)'),
('R2-05','worker/app.py','            forget_runs(session, ranking.JOB, "")','            pass'),
('MF-09',I+'signals.py','card.month_ago or card.price, card.quarter_ago or card.price))','card.quarter_ago or card.price))'),
('AR-17?','modules/marketplaces/plausible.py','self.relabelled >= ENOUGH and','False and'),
('MF-06',I+'signals.py','witnesses = [card for card in settled if not card.jumped]','witnesses = settled'),
('MF-06',I+'signals.py','len(others), median(others) if others','len(others), fmean(others) if others'),
('MF-10',I+'signals.py','        and price_fault(card, today) is None\n',''),
('MF-10?',I+'signals.py','FEWEST_PEERS = 4','FEWEST_PEERS = 2'),
('MF-10?',I+'signals.py','FEWEST_OTHERS = 5','FEWEST_OTHERS = 3'),
('MM-01',I+'ranking.py','weekly_lows=lows.get(product.id, ()),','weekly_lows=(product.low,) * 4 if product.low else (),'),
('MM-01',P+'history.py','insert(PriceOffer).on_conflict_do_nothing()','insert(PriceOffer).on_conflict_do_update(index_elements=["product_id", "week"], set_={"low": insert(PriceOffer).excluded.low})'),
('MM-01',I+'signals.py','median_low(lows)','max(lows)'),
('MM-08',I+'signals.py','low < price * TOO_CHEAP','False'),
('MM-07',I+'signals.py','log(min(low, price) / price)','log(low / price)'),
('MM-04',I+'signals.py','min(card.price, card.month_ago) / card.quarter_ago','card.price / card.quarter_ago'),
('MM-04',I+'signals.py','min(card.price, card.quarter_ago or card.price) >= COMPARED','card.price >= COMPARED'),
('MM-11',I+'signals.py','log(max(card.price, card.quarter_ago or card.price))','log(card.price)'),
('MM-10?',I+'signals.py','FALL, LONG_FALL = Decimal("0.3")','FALL, LONG_FALL = Decimal("0.6")'),
('MM-10?',I+'service.py',' or signal.facts.get("fell")',''),
('MF-03?',I+'signals.py','round(value, 9)','value'),
('SA-08','../../migrations/versions/0049_market_integrity.py','BEFORE UPDATE OR DELETE','BEFORE UPDATE'),
('SA-08','../../migrations/versions/0049_market_integrity.py','BEFORE UPDATE OR DELETE','BEFORE DELETE'),
('AR-11','modules/notifications/service.py','if system.last_run_failed(session, RANKING_JOB):','if False:'),
('AR-03','modules/notifications/service.py','in pricing.silent_markets(session, provider, now).items()','in {}'),
('AR-14?','modules/price_updates/rules.py','last > now + _SLACK or ',''),
('AR-14',"worker/app.py",'@heartbeat_sent.connect\n',''),
('AR-12','modules/marketplaces/tcgcsv.py','WEEKLY_FOR = timedelta(weeks=14)','WEEKLY_FOR = timedelta(weeks=12)'),
('MM-04',I+'signals.py','JUMP, LONG_JUMP = Decimal("0.25"), Decimal("0.5")','JUMP, LONG_JUMP = Decimal("0.25"), Decimal("9")'),
('TC-05',I+'signals.py','for key, price in self._prices.get(self._kind(card), {}).items()\n            if key != card.key','for key, price in self._prices.get(self._kind(card), {}).items()'),
]
T='test_card_identity test_golden_dataset test_market_signals test_price_integrity test_market_intelligence test_plausible test_worker test_pricing test_notifications test_price_updates test_platform'.split()
def tests(f):
    if 'notifications' in f: return ['test_notifications']
    if 'price_updates' in f: return ['test_price_updates']
    if 'worker' in f: return ['test_worker','test_market_intelligence']
    if 'tcgcsv' in f: return ['test_marketplaces']
    if 'plausible' in f or 'sync.py' in f: return ['test_plausible','test_marketplaces']
    if 'history' in f: return ['test_price_integrity','test_market_intelligence','test_pricing']
    if 'migrations' in f: return ['test_market_intelligence']
    if 'worker' in f: pass
    if any(x in f for x in('signals','integrity','basket')): return ['test_market_signals','test_price_integrity','test_golden_dataset','test_market_intelligence']
    return ['test_market_intelligence','test_price_integrity']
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
