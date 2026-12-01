"""Uncentred position of the money results (added after the scored run, context only, not part of the bar): for each
rule, 500 times, every signal's stock is swapped for a random stock from the same pool as null 2 (same industry and
size third, same entry and exit days, same costs), and the two money paths (all open positions in equal weights;
$2,000 in 10 slots) are rerun. Reports the share of random paths that ended at least as high as the real one.
Writes portfolio_check.json (repo)."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis  # noqa: E402
import common  # noqa: E402
import core  # noqa: E402

R = 500


def paths(p, j, E, H, prio, s0, s1):
    Xp = np.minimum(E + H, s1)
    r = core.trade(p, j, E, Xp)
    Xe = np.where(E + H > s1, s1 + 1, r['Xe'])
    tr = {'j': j, 'E': E, 'Xe': Xe, 'cE': r['cE'], 'cX': r['cX'], 'prio': prio}
    rets, _ = core.daily_portfolio(p, tr, s0, s1)
    vals, _, _, _ = core.slot_account(p, tr, s0, s1)
    return 2000 * np.prod(1 + rets), vals[-1] / vals[0] * 2000


def main():
    p, ev = analysis.setup(common.S + 'panel/panel.npz', common.HERE + 'events.csv')
    X = json.load(open(common.HERE + 'frozen.json'))['X_percent_of_market_value']
    cal = p['dates']
    s0 = int(cal.searchsorted(pd.Timestamp('2015-01-02')))
    s1 = p['T'] - 1
    rng = np.random.default_rng(core.SEED + 2)
    out = {}
    for v in ('V1', 'V2', 'V3', 'V4', 'V5'):
        sel = core.select(ev, v, X)
        sel = sel[cal[sel['E'].values] >= pd.Timestamp('2015-01-01')]
        H = core.HOLD[v]
        j, E = sel['j'].values, sel['E'].values
        prio = np.where(sel['type'].values == 'S', 0.0, 1.0 + 1.0 / (1.0 + sel['size_pct'].fillna(-0.5).values))
        real = paths(p, j, E, H, prio, s0, s1)
        cache = {}
        pools = [core.pool_for(p, jj, ee, cache)[0] for jj, ee in zip(j, E)]
        ew, sa = [], []
        for _ in range(R):
            jr = np.array([pl[rng.integers(len(pl))] for pl in pools])
            a, b = paths(p, jr, E, H, prio, s0, s1)
            ew.append(a)
            sa.append(b)
        ew, sa = np.array(ew), np.array(sa)
        out[v] = {'equal_weight_end': round(real[0], 0), 'random_equal_weight_median': round(float(np.median(ew)), 0),
                  'share_random_equal_weight_at_least_as_high': round(float((ew >= real[0]).mean()), 3),
                  'slots_end': round(real[1], 0), 'random_slots_median': round(float(np.median(sa)), 0),
                  'share_random_slots_at_least_as_high': round(float((sa >= real[1]).mean()), 3)}
        print(v, out[v], flush=True)
    json.dump(out, open(common.HERE + 'portfolio_check.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
