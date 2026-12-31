"""Planted faults in the engines, the gates and the page, four at a time, each copy with its own database."""
import subprocess,shutil,os,sys,queue
from concurrent.futures import ThreadPoolExecutor
A='/home/user/audit/wt231/apps/api'; V='/home/user/GradeOrSell/apps/api'; I='modules/intelligence/'; P='modules/pricing/'
S='modules/market_sales/'
M=[
('gate: sold limit',I+'gates.py','MANY_SOLD, SOME_SOLD = 13, 3','MANY_SOLD, SOME_SOLD = 13, 2'),
('gate: middle place',I+'gates.py','HIGH_PLACE, MIDDLE = 80, 50','HIGH_PLACE, MIDDLE = 80, 20'),
('gate: many sold',I+'gates.py','MANY_SOLD, SOME_SOLD = 13, 3','MANY_SOLD, SOME_SOLD = 5, 3'),
('gate: cheap offer is serious',I+'gates.py',', "cheap_offer"',''),
('gate: fell is serious',I+'gates.py','{"jumped", "fell", ','{"jumped", '),
('gate: one day is serious',I+'gates.py','"fell", "one_day", "contr','"fell", "contr'),
('grading keeps the other gates',I+'gates.py','{**verdict.closed, "confidence": caution}','{"confidence": caution}'),
('status: identity is rejected',I+'gates.py','    if "identity" in verdict.closed:\n        return "rejected"\n',''),
('status: contradicted',I+'gates.py','    if "contradicted" in reasons:\n        return "rejected"\n',''),
('status: risk',I+'gates.py','    if "risk" in verdict.closed:\n        return "suspicious"\n',''),
('confidence of an opportunity: data',I+'gates.py','        _of_data(card),\n        "low" if','        "low" if'),
('score: grading',I+'gates.py','"depends": "medium"','"depends": "high"'),
('score: second source',I+'gates.py','return "high" if card.second_source else "medium"','return "high"'),
('validated needs valuation',I+'registry.py','for name in ("valuation", engine)','for name in (engine,)'),
('assess: fell',I+'assessment.py','(card.fell, "fell")','(False, "fell")'),
('assess: one day',I+'assessment.py','(value.refusal == "one_day", "one_day")','(False, "one_day")'),
('assess: cheap offer',I+'assessment.py','(offer is not None and offer.is_too_cheap, "cheap_offer")','(False, "cheap_offer")'),
('assess: contradicted',I+'assessment.py','(value.refusal == "contradicted", "contradicted")','(False, "contradicted")'),
('assess: flood',I+'assessment.py','(pick is not None and pick.offer.caution == "flood", "tens_flood")','(False, "tens_flood")'),
('assess: mixed prints',I+'assessment.py','(product.sold_mixes_prints, "mixed_prints")','(False, "mixed_prints")'),
('assess: fault to the value',I+'assessment.py','valuation(replace(evidence, fault=fault), today)','valuation(evidence, today)'),
('assess: graded sales counted',I+'assessment.py','(graded or 0) + (raw or 0)','(raw or 0)'),
('assess: oddity',I+'assessment.py','oddity=oddity_of(product.name, product.set_name, product.rarity)','oddity=None'),
('assess: number',I+'assessment.py','has_number=bool(product.number)','has_number=True'),
('assess: graded advice ignores caution',I+'assessment.py','return for_grading(self.verdict, self.pick.offer.caution if self.pick else None)','return self.verdict'),
('assess: which engine for grading',I+'assessment.py','is_validated=is_validated("grading")','is_validated=is_validated("undervalued")'),
('assess: which engine for resale',I+'assessment.py','is_validated=is_validated("undervalued")','is_validated=is_validated("grading")'),
('assess: old tens count',I+'assessment.py','if today - sale.day <= RECENT_SALES)',')'),
('assess: few tens',I+'assessment.py','if len(amounts) >= FEWEST','if len(amounts) >= 1'),
('assess: fee',I+'assessment.py','fee=costs.grading - buyer.usual.others.grading','fee=costs.grading'),
('assess: postage in grading',I+'assessment.py','costs=route.costs,','costs=costs,'),
('range: small parcel',I+'grading_range.py','PARCEL, SMALL_PARCEL = 20, 5','PARCEL, SMALL_PARCEL = 20, 10'),
('range: ten falls',I+'grading_range.py','middle * (ONE - FALL)','middle * (ONE - FALL / 2)'),
('range: tax on return',I+'grading_range.py','question.costs.grading * question.terms.tax_rate','question.fee * question.terms.tax_rate / 2'),
('range: nine is raw',I+'grading_range.py','replace(card, nine=None)','card'),
('range: careful chance',I+'grading_range.py','"careful": _result(question, careful,','"careful": _result(question, usual,'),
('range: hopeful',I+'grading_range.py','return "depends" if self.hopeful.average > 0','return "depends" if self.usual.average > 0'),
('range: high end',I+'grading_range.py','max(high, middle)','middle'),
('range: worst',I+'grading_range.py','worst=min(refused, offer.if_lower)','worst=offer.if_lower'),
('range: own spread',I+'grading_range.py','TENTH = Decimal("1.28")','TENTH = Decimal("0.3")'),
('range: limit',I+'grading_range.py','limit=card.graded.shares[0]','limit=ONE'),
('range: upcharge without a grade',I+'grading_range.py','average=offer.profit * (ONE - rejected)','average=offer.profit'),
('deal: too cheap',I+'undervalued.py','asked < value.amount * TOO_CHEAP','asked < value.low * TOO_CHEAP'),
('deal: usual gap',I+'undervalued.py','usual_gap=route.resale(value.amount) - cost','usual_gap=route.resale(value.high) - cost'),
('explore: pays',I+'service.py','card.deal.pays and card.verdict.is_eligible','card.deal and card.verdict.is_eligible'),
('explore: graded only when it pays',I+'service.py','card.grading.verdict == "pays"','card.grading.verdict != "loses"'),
('explore: graded gates',I+'service.py','and card.grading_verdict.is_eligible','and card.verdict.is_eligible'),
('explore: graded cost',I+'service.py','card.grading.usual.paid, card','card.grading.usual.ten, card'),
('explore: validated empty',I+'service.py','    if asked.mode == "validated" and not (is_validated("undervalued") or is_validated("grading")):\n        chosen = {}\n',''),
('list: order by margin',I+'service.py','key=lambda one: (-one[0].margin, one[1].product.id)','key=lambda one: (one[0].margin, one[1].product.id)'),
('list: grading order',I+'service.py','(-one[0].careful.rate, one[1].product.id)','(-one[0].hopeful.rate, one[1].product.id)'),
('page: movers of doubtful',I+'service.py','        ("falling", False),\n','        ("falling", False),\n        ("doubtful", True),\n'),
('page: market filter',I+'service.py','query = query.where(PriceProduct.language == asked.language)\n    return session','pass\n    return session'),
('evidence: held back shown as counted',I+'service.py','sales=[sale for sale in sales if sale.held_back is None]','sales=list(sales)'),
('evidence: other source',I+'service.py','        or product.provider != near_mint_source(settings)\n',''),
('evidence: pause',I+'api.py','row = row.model_copy(update={"deal": None, "grading": None})','row = row.model_copy(update={"deal": None})'),
('api: status of grading',I+'api.py','status=card.for_grading','status=card.for_resale'),
('api: gates of grading',I+'api.py','closed=_closed(card.grading_verdict)','closed=_closed(card.verdict)'),
('api: low as amount',I+'api.py','low=value.low * rate','low=value.amount * rate'),
('api: rate of the cost',I+'api.py','cost=deal.cost * rate','cost=deal.cost'),
('heat: doubtful',I+'heat.py','if not Decimal(1) / TIMES <= 1 + card.month <= TIMES:','if False:'),
('heat: odd cards',I+'ranking.py','            or oddity_of(card.name, card.set_name, card.rarity)\n',''),
('heat: old prices',I+'ranking.py','            or price_fault(card, today)\n',''),
('heat: week for month',I+'ranking.py','"month_ago": before.get(MONTH)','"month_ago": before.get(WEEK)'),
('basket: small budgets',I+'budget.py','budget if budget <= SMALL else','budget if budget <= 500 else'),
('basket: most cards',I+'budget.py','most_cards: int = 25','most_cards: int = 100'),
('trade: tax',I+'trading.py','return self.terms.landed(price)','return price + self.terms.shipping'),
]
T='test_card_identity test_golden_dataset test_market_signals test_price_integrity test_market_intelligence test_plausible test_worker test_pricing test_notifications test_price_updates test_platform'.split()
def tests(f):
    return ['test_engines','test_valuation','test_market_lists','test_market_intelligence','test_shadow_trading','test_market_signals','test_golden_dataset','test_card_identity','test_shadow']
free=queue.Queue()
for n in range(1,5):
    d=f'/tmp/mc{n}'; shutil.rmtree(d,ignore_errors=True)
    os.makedirs(d+'/apps'); shutil.copytree(A,d+'/apps/api',ignore=shutil.ignore_patterns('.venv','.*cache','__pycache__'),symlinks=True)
    for x in os.listdir('/home/user/audit/wt231'):
        if x not in('apps','.git'): os.symlink('/home/user/audit/wt231/'+x,d+'/'+x)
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
