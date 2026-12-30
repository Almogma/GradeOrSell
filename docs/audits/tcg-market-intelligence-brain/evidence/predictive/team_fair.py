"""The team's own code, with two changes: the jump filter for every pick, and equal values of `breadth` in random order."""
import sys; sys.path.insert(0, '/home/user/GradeOrSell/scripts/research'); sys.dont_write_bytecode = True
from pathlib import Path
import numpy as np, pandas as pd, backtest as b
from panel import Panel, signals
if __name__ == '__main__':
    p = Panel(Path('/home/user/audit/data')); rows = b.with_others(p, b.with_outcomes(p, signals(p))); g = np.random.default_rng(5)
    mixed = rows.iloc[g.permutation(len(rows))]; picks = ('random', 'momentum_4', 'momentum_13', 'breadth', 'asked_for', 'score'); out = {}
    for h in (13, 26, 52):
        for lab, r, pk in (('as published', rows, picks), ('ties mixed', mixed, ('breadth',)), ('no jumped', rows[~rows.jumped], picks), ('no jumped, ties mixed', mixed[~mixed.jumped], ('breadth',))):
            net = b.left(r[f'sold{h}'])/b.landed(r.paid, tax=False)-1; t = b.top_ten(r, net, pk, h)
            for (m, half, s), v in t.iterrows(): out[h, s, lab, m, half] = f'{v["net"]:+.2f}/{v["more"]:+.2f}'
    print('net/more\n', pd.Series(out).unstack([3, 4]).to_string())
