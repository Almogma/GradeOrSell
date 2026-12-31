import subprocess,os
R='/home/user/audit/wt5/'
M=[('scripts/research/backtest.py','sale = sale.fillna(0)','pass','unsold forgotten'),
('scripts/research/backtest.py','cards = cards.sort_values([by, "random"], ascending=False)','cards = cards.sort_values([by, "score"], ascending=False)','ties by the score'),
('scripts/research/backtest.py','rows[~rows.jumped].groupby(["day", "market"])','rows.groupby(["day", "market"])','jumped too'),
('scripts/research/backtest.py','f"raw{weeks}"] = at(panel, panel.raw, rows, 1 + weeks)','f"raw{weeks}"] = at(panel, panel.raw, rows, weeks)','sold a week early'),
('scripts/research/backtest.py','FIXED, SHIPPING, TAX, TAX_FROM = 0.1325, 0.40, 5.0, 0.18, 75.0','FIXED, SHIPPING, TAX, TAX_FROM = 0.1325, 0.40, 5.0, 0.0, 75.0','no tax'),
('scripts/research/panel.py','low=panel.low.iloc[index],','low=panel.low.iloc[min(index + 1, len(panel.days) - 1)],','offer of next week'),
('apps/api/src/gradeorsell/modules/intelligence/signals.py','NEAR = ','NEAR = 1 * ','control, no change')]
e=dict(os.environ,PYTHONPATH='src')
for f,a,b,n in M:
    p=R+f; s=open(p).read(); c=s.count(a)
    if c!=1: print('PATTERN',c,n); continue
    open(p,'w').write(s.replace(a,b))
    r=subprocess.run(['.venv/bin/python','-m','pytest','-qx','-p','no:cacheprovider','--noconftest','tests/test_backtest.py','tests/test_formula_document.py'],env=e,capture_output=True,text=True).stdout.splitlines()
    print(n,'|',[l[:110] for l in r if l.startswith(('FAILED','ERROR'))] or r[-1:]); open(p,'w').write(s)
