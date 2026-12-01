"""Self-test on the fit layout (PLAN.md section 9.8), using random pool stocks only (no spin-off return is read):

(a) planted: the "strategy" holds one random size-matched pool stock per T1 position plus 1% a month; the code must
    pass it against the random null and show a positive excess against SPY and IWM.
(b) no edge: 100 runs where the "strategy" is itself a random null draw; the share passing each part of the bar at
    0.01 (expected near 1% for the null part).
Writes selftest.json."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402
import study  # noqa: E402


def one(D, mats, used, B, seed, plant):
    obs_all, P = study.null_draws(D, mats, used, reps=1, seed=seed, plant=plant)
    R = P[0]
    nmeans, _ = study.null_draws(D, mats, used, reps=1000, seed=seed + 7919)
    obs = float(obs_all[0])
    pn = float((1 + np.sum(nmeans >= obs)) / 1001)
    out = {'mean_month': obs, 'P_null': pn}
    for j, b in enumerate(('SPY', 'IWM')):
        p, pu, m = core.block_boot(R[used] - B[j, used], block=6, reps=2000, seed=seed)
        out[f'excess_{b}'] = m
        out[f'P_{b}'] = max(p, pu)
    out['passes'] = bool(pn < 0.01 and out['excess_SPY'] > 0 and out['P_SPY'] < 0.01 and out['excess_IWM'] > 0
                         and out['P_IWM'] < 0.01)
    return out


def main():
    D = study.Data()
    pos = study.build_positions(D, 'fit', 'T1')
    R, B, N = core.monthly_portfolio(D.cal, [p['pieces'] for p in pos], len(D.cal.months))
    used = np.nonzero(N > 0)[0]
    mats = study.null_matrix(D, pos)
    res = {'positions': len(pos), 'months': int(len(used))}
    res['planted_1pct'] = one(D, mats, used, B, common.SEED, 0.01)
    runs = [one(D, mats, used, B, common.SEED + 101 * i, 0.0) for i in range(100)]
    res['no_edge_runs'] = len(runs)
    res['no_edge_share_P_null_below_0.01'] = float(np.mean([r['P_null'] < 0.01 for r in runs]))
    res['no_edge_share_P_null_below_0.05'] = float(np.mean([r['P_null'] < 0.05 for r in runs]))
    res['no_edge_mean_P_null'] = float(np.mean([r['P_null'] for r in runs]))
    res['no_edge_share_beat_SPY_at_0.01'] = float(np.mean([r['P_SPY'] < 0.01 and r['excess_SPY'] > 0 for r in runs]))
    res['no_edge_share_beat_IWM_at_0.01'] = float(np.mean([r['P_IWM'] < 0.01 and r['excess_IWM'] > 0 for r in runs]))
    res['no_edge_share_full_pass'] = float(np.mean([r['passes'] for r in runs]))
    res['no_edge_mean_excess_SPY'] = float(np.mean([r['excess_SPY'] for r in runs]))
    json.dump(res, open(common.HERE + 'selftest.json', 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
