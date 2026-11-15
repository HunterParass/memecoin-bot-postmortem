"""Auditor: the 5-s clock rule's buy-fill stress (the late-curve agent's harshest one on the trade-stream version,
which falls to -1.71% there): the buy filled at the HIGHEST curve price from the look's last visible second to the
fill (ts in [look - 1, look + 2]), and the same with every sale at the worst swap in its 2 s too."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import aud_late as A  # noqa: E402

_fill = qlab.fill_curve


def worst_buy(ts, px, dec, g):
    p = _fill(ts, px, dec, g)
    if p is None:
        return None
    w = (ts >= dec - 1.0) & (ts <= dec + 2.0)
    return float(max(p, px[w].max())) if w.any() else p


class Lab:
    """qlab with the buy's fill replaced (only the entry calls fill_curve with the look itself)."""
    def __getattr__(self, k):
        return getattr(qlab, k)


lab = Lab()
orig_entry = A.entry


def entry(lab_, r, ts, px):
    e = orig_entry(qlab, r, ts, px)
    if e is None or e[1] is None:
        return e
    return e[0], worst_buy(ts, px, e[0], None if A._nan(r.g) else float(r.g))


# first: how many of the rule's own fills would our 0.07 SOL complete (under ~0.069 SOL of curve left: a fill at
# 0.9988 G or more on the constant-product curve, 115 virtual SOL at the end), and how those trades do
import json  # noqa: E402
import pandas as pd  # noqa: E402

fr = []
for d in qlab.days():
    for t in A.day_trades(qlab, d):
        fr.append(t)
z = pd.DataFrame(fr)
fills = {}
for d in qlab.days():
    co = qlab.day_coins(d)
    u = A.universe(co[co['day'] == d])
    cv = qlab.curve(d, list(set(z[z.day == d].mint)))
    for m, g in cv.groupby('mint'):
        r = u[u.mint == m].iloc[0]
        e = orig_entry(qlab, r, g.ts.to_numpy(float), g.px.to_numpy(float))
        fills[(m, d)] = e[1] / qlab.G if e and e[1] else np.nan
z['fill_x'] = [fills.get((m, d), np.nan) for m, d in zip(z.mint, z.day)]
own = z.fill_x >= 0.9988
print(f"fills our own 0.07 SOL would complete: {own.sum()} of {len(z)} ({own.mean():.0%}), mean {z[own].ret.mean():+.2f}; "
      f"the rest {z[~own].ret.mean():+.2f}")
print(qlab.report('5-s rule without the fills our own buy would complete', z[~own][['day', 'ret', 'mint']].to_dict('records'), 68))

A.entry = entry
rows = [t for d in qlab.days() for t in A.day_trades(qlab, d)]
print(qlab.report('5-s rule, buy at the highest curve price in [look-1, look+2]', rows, 68))
rows = [t for d in qlab.days() for t in A.day_trades(qlab, d, conservative=True)]
print(qlab.report('  the same, CONSERVATIVE', rows, 68))
