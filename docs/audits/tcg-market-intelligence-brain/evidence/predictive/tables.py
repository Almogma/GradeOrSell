"""Markdown tables of report 11 from the text output of portfolio.py and outlook_check.py."""
import re
P = open('/home/user/audit/lab/predictive/portfolio.txt').read(); O = open('/home/user/audit/lab/predictive/outlook.txt').read()
d = {}; h = None
for l in P[P.index('== T2'):P.index('== T3')].splitlines():
    m = re.match(r'-- (\d+) weeks', l)
    if m: h = int(m[1]); continue
    v = l.split()
    if h and v and v[0] in ('PKM', 'OP'): d[h, v[0]+' '+v[1], v[2]] = v[3:]
MK = ['PKM en', 'OP en', 'PKM ja']; S = ['score', 'breadth', 'breadth_tie_score', 'asked_for', 'offers', 'comparables', 'character', 'mom4', 'mom13', 'random']
print('| Weeks | Pick | '+' | '.join(MK)+' |\n| --- | --- | --- | --- | --- |')
for h in (1, 4, 13, 26, 52):
    for s in S: print(f'| {h} | {s} | '+' | '.join(f'{float(d[h, m, s][0]):+.2f} / {float(d[h, m, s][2]):+.3f}' for m in MK)+' |')
    print(f'| {h} | all eligible | '+' | '.join(f'{float(d[h, m, "score"][1]):+.2f}' for m in MK)+' |')
print('\n| Weeks | Market | Net | 90% of net | More | 90% of more | Winners | Entry weeks | Periods |\n'+'| --- '*9+'|')
for h in (1, 4, 13, 26, 52):
    for m in MK: v = d[h, m, 'score']; print(f'| {h} | {m} | {float(v[0]):+.3f} | {v[7]} | {float(v[2]):+.3f} | {v[5]} | {float(v[3]):.0%} | {v[4]} | {v[-1]} |')
print('\n| Weeks | Market | Method | n weeks | MAE | RMSE | MdAPE | sMAPE | Direction | Rank corr | Cover | Below q10/q50/q90 | Calib. |\n'+'| --- '*13+'|')
h = m = None
for l in O[O.index('== O4'):O.index('MAE over that')].splitlines()[3:]:
    x = re.match(r'\s*(\d+ )?\s*(PKM en|OP en|PKM ja)?\s*(no change|moving average|momentum|market index|random card|app band, walk-forward|app band, published)\s+(.*)', l)
    if not x: continue
    h, m = x[1] or h, x[2] or m; v = x[4].split()
    f = lambda a: a if a == '-' or '/' in a else f'{float(a):.2f}' if abs(float(a)) >= .1 else f'{float(a):.3f}'
    if len(v) >= 11: print(f"| {h.strip()} | {m} | {x[3].replace('app band, ', '')} | "+' | '.join([v[0]]+[f(a) for a in v[1:7]]+[f(v[8]), v[9], f(v[10])])+' |')
