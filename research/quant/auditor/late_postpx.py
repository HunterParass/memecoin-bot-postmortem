"""Auditor: the 5-s rule's pool sales on the pool's price AFTER each swap, not the swap's average (skipped-coins'
finding: qlab's pool px is sol/tok, the swap's average; on a constant-product pool the price after a swap is the
average x (SOL reserve after) / (SOL reserve before)). The SOL reserve is rebuilt from an opening reserve (85 SOL,
and 70 / 100 as stresses) plus each buy's SOL less each sale's. The TP triggers and fills on these prices too."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import aud_late as A  # noqa: E402

_pools = qlab.pools
X0 = [85.0]


def pools(mints, c=None):
    """qlab.pools with px replaced by the price after each swap."""
    p = _pools(mints, c=c).sort_values(['mint', 'ts', 'slot', 'tx_index']).reset_index(drop=True)
    if not len(p):
        return p
    d = np.where(p['is_buy'].to_numpy(bool), p['sol'].to_numpy(float), -p['sol'].to_numpy(float))
    first = ~p['mint'].duplicated().to_numpy()
    grp = np.cumsum(first) - 1
    cs = np.cumsum(d)
    start = cs[first] - d[first]
    after = X0[0] + cs - start[grp]
    before = after - d
    ratio = np.where((before > 1.0) & (after > 1.0), after / before, 1.0)
    p['px'] = p['px'].to_numpy(float) * ratio
    return p


class Lab:
    def __getattr__(self, k):
        return pools if k == 'pools' else getattr(qlab, k)


lab = Lab()
for x0 in (85.0, 70.0, 100.0):
    X0[0] = x0
    rows = [t for d in qlab.days() for t in A.day_trades(lab, d)]
    print(qlab.report(f'5-s rule, pool prices after each swap (opening reserve {x0:g} SOL)', rows, 68), flush=True)
    for why in ('tp', 'sale302'):
        r = [x['ret'] for x in rows if x['why'] == why]
        print(f"  {why}: {len(r)} trades, mean {np.mean(r):+.2f}", flush=True)
