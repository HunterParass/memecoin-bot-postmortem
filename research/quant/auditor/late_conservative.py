"""Auditor: strat-pool's tp1.7 day finalist, the lines the lead asked for. From their own trades (their pickle, which
has the agent-timed sale) and from my rebuild: (a) as reported; (b) the 3 late-pool trades removed; (c) every
graduate held into g with no pool price by g+308 counted at -100%; (d) every failed buy attempt (the curve completed
before the fill) charged one transaction, 0.15% of a stake, on its day; (c)+(d) the conservative line."""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import late_curve as L  # noqa: E402

SP = Path('/home/user/ClaudeBot/.claude/worktrees/agent-a075bc3d6a87c17fb/research/quant/strat-pool/cache/ClaudeBot-data')
FEE = qlab.costs()['extra_sell_pct']


def night(ts):
    return int((ts % 86400) // 3600) in range(0, 6)


E = L.entries()
P = L.pool_paths(E)
day_E = E[[not night(x + 2) for x in E.dec]]
held = day_E[day_E.fill.notna() & day_E.cx_why.isna() & day_E.g.notna()]
unpriced = [r.mint for r in held.itertuples()
            if r.mint not in P or qlab.price_at(P[r.mint][0], P[r.mint][1], r.g + 308.0) is None]
failed = day_E[day_E.fill.isna()].groupby('day').size()
th = pd.DataFrame(pickle.loads((SP / 'trades_A8_eoc_0.99_curve-drop0.20_tp1.7_agent294.pkl').read_bytes()))
mine = pd.DataFrame(L.run(E, P, 1.7, False)[0])
up = held[held.mint.isin(unpriced)][['mint', 'day']].assign(ret=-100.0)


def with_fee(z):
    n = z.groupby('day').size()
    per = (failed.reindex(n.index).fillna(0) * FEE / n)
    return z.assign(ret=z.ret - z.day.map(per))


for name, base in (('theirs', th[['mint', 'day', 'ret']]), ('mine', mine[['mint', 'day', 'ret']])):
    b = base[~base.mint.isin(unpriced)]
    lines = {'as reported': base, 'late-pool trades removed': b,
             'unpriced graduates at -100%': pd.concat([b, up]),
             'failed buys charged': with_fee(b),
             'CONSERVATIVE (unpriced -100%, failed buys charged)': with_fee(pd.concat([b, up]))}
    for k, z in lines.items():
        print(qlab.report(f'{name}, {k}', z.to_dict('records'), 67))
print(f'unpriced graduates {len(unpriced)}; failed day attempts {int(failed.sum())} at {FEE}% each')
