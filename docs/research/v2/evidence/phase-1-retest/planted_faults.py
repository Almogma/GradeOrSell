import subprocess,shutil
B='src/gradeorsell/modules/intelligence/'
M=[('identity.py','return max(released_on, first_priced_on or released_on)','return released_on'),('identity.py','return _once(_KNOWN.get(_plain(one), "") for one in inside)','return ("DON!! Card",)'),('identity.py','(r"^Jumbo Cards$", "oversized"),',''),('identity.py','"deck_copy"),\n    (r"^Jumbo','"deck_copy") if 0 else ("^$","oversized"),\n    (r"^Jumbo'),('signals.py','and oddity_of(card.name, card.set_name, card.rarity) is None',''),('basket.py','for name in card.characters)','for name in card.characters[:1])'),('identity.py','[Ll][Vv]','LV'),('ranking.py','first.get(product.id, now.date())','first.get(product.id)'),('ranking.py','first_priced_on=first,',''),('history.py','func.min(','func.max(')]
for f,a,b in M:
    p=('src/gradeorsell/modules/pricing/' if f=='history.py' else B)+f; s=open(p).read(); assert s.count(a)==1,(f,a,s.count(a))
    open(p,'w').write(s.replace(a,b))
    try: r=subprocess.run(['.venv/bin/pytest','-q','-x','tests/test_card_identity.py','tests/test_golden_dataset.py','tests/test_market_signals.py','tests/test_market_intelligence.py'],capture_output=True,text=True).stdout.strip().splitlines()[-1]
    finally: open(p,'w').write(s)
    print(f,'|',a[:50],'|',r)
