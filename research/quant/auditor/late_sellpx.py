"""Auditor: the 5-s rule's pool sales priced at what SELLERS got. qlab prices a sale at the last swap's sol/tok, and
during the buyback that swap is mostly a buy, whose reported SOL may include the pool fee while a sale's is net of
it (pool-lp's poolmodel reads both ways). The stress: each pool sale at the nearest sell swap's price (the last sale
at or before the fill time within 5 s, else the first sale after it), qlab's sell cost still charged on top, so the
fee is counted twice where sales are reported net: a pessimistic bound."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import aud_late as A  # noqa: E402

_pools = qlab.pools
SIDE: dict = {}


def pools(mints, c=None):
    p = _pools(mints, c=c)
    for m, g in p.groupby('mint'):
        g = g.sort_values(['ts', 'slot', 'tx_index'])
        SIDE[m] = (g.ts.to_numpy(float), g.px.to_numpy(float), g.is_buy.to_numpy(bool))
    return p


def pool_exit(lab, g, fill, pts, ppx):
    why, t, px = ORIG(lab, g, fill, pts, ppx)
    if px is None:
        return why, t, px
    m = next((k for k, v in SIDE.items() if len(v[0]) == len(pts) and v[0][0] == pts[0] and v[0][-1] == pts[-1]), None)
    ts, sp, buy = SIDE[m]
    s = np.flatnonzero(~buy)
    i = int(np.searchsorted(ts[s], t, 'right')) - 1
    if i >= 0 and t - ts[s[i]] <= 5.0:
        return why, t, float(sp[s[i]])
    j = i + 1
    if j < len(s) and ts[s[j]] <= g + qlab.POOL_AFTER_S:
        return why, t, float(sp[s[j]])
    return why, t, px


class Lab:
    def __getattr__(self, k):
        return pools if k == 'pools' else getattr(qlab, k)


ORIG = A.pool_exit
A.pool_exit = pool_exit
lab = Lab()
rows = [t for d in qlab.days() for t in A.day_trades(lab, d)]
print(qlab.report('5-s rule, pool sales at the nearest sell swap', rows, 68))
for why in ('tp', 'sale302'):
    r = [x for x in rows if x['why'] == why]
    print(f"  {why}: {len(r)} trades, mean {np.mean([x['ret'] for x in r]):+.2f}")
