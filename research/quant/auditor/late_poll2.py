"""Auditor: the candidate on the scanner's 5-s clock (late_poll.py), the same stresses as the original: unpriced
graduates at -100%, failed buys charged, halves, the best days, the next-swap TP fill, 3 s and 5 s fills."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import late_curve as L  # noqa: E402
import late_poll as LP  # noqa: E402

FEE = qlab.costs()['extra_sell_pct']
E = LP.entries_poll()
P = L.pool_paths(L.entries())
need = sorted(set(E.loc[E.fill.notna() & E.g.notna() & E.cx_why.isna(), 'mint']) - set(P))
if need:
    pl = qlab.pools(need)
    for m, g in pl.groupby('mint'):
        g = g.sort_values(['ts', 'slot', 'tx_index'])
        P[m] = (g.ts.to_numpy(float), g.px.to_numpy(float), g.sol.to_numpy(float), g.is_buy.to_numpy(bool))
day_E = E[[int(((x + 2) % 86400) // 3600) >= 6 for x in E.dec]]
held = day_E[day_E.fill.notna() & day_E.cx_why.isna() & day_E.g.notna()]
unpriced = [r.mint for r in held.itertuples()
            if r.mint not in P or qlab.price_at(P[r.mint][0], P[r.mint][1], r.g + 308.0) is None]
failed = day_E[day_E.fill.isna()].groupby('day').size()
up = held[held.mint.isin(unpriced)][['mint', 'day']].assign(ret=-100.0)
for tp in (1.7,):
    for mode in ('orig', 'second', 'lat3', 'lat5', 'low2'):
        z = pd.DataFrame(L.run(E, P, tp, False, mode)[0])
        print(qlab.report(f'5-s look tp{tp} day, fill {mode}', z.to_dict('records'), 67))
    z = pd.DataFrame(L.run(E, P, tp, False)[0])
    n = z.groupby('day').size()
    per = failed.reindex(n.index).fillna(0) * FEE / n
    cons = pd.concat([z[['mint', 'day', 'ret']], up])
    cons = cons.assign(ret=cons.ret - cons.day.map(per).fillna(0))
    print(qlab.report(f'5-s look tp{tp} day, CONSERVATIVE ({len(unpriced)} unpriced at -100%, {int(failed.sum())} failed buys charged)',
                      cons.to_dict('records'), 67))
    wk = sorted({qlab.week_of(d) for d in z.day})
    cut = wk[len(wk) // 2]
    for part, sel in (('earlier', z.day.map(qlab.week_of) < cut), ('later', z.day.map(qlab.week_of) >= cut)):
        print(qlab.report(f'  {part} half', z[sel].to_dict('records'), 67))
    by = z.groupby('day').ret.agg(['size', 'sum']).sort_values('sum', ascending=False)
    print(f"  best 3 days carry {by['sum'].head(3).sum() / 100:+.1f} of {by['sum'].sum() / 100:+.1f} stakes; without the best "
          f"3: {(by['sum'].sum() - by['sum'].head(3).sum()) / (by['size'].sum() - by['size'].head(3).sum()):+.2f}%")
    print('  exits:', z.groupby('why').ret.agg(['size', 'mean']).round(1).to_dict())
    f = E[E.fill.notna()]
    print(f"  fill / G: median {np.median(f.fill / qlab.G):.3f}; seconds from the first 0.99 look to g: median "
          f"{np.nanmedian(f.g - f.dec):.0f}")
