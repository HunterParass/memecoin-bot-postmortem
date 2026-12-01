"""Self-test on synthetic returns (PLAN.md section 10): real calendar and real auction dates, made-up fund returns.

Scenarios (each a number of synthetic histories, fitted on 2003-2018 and scored on 2019-2026 like the real run):
- null: no auction effect and no bond premium (fund mean = T-bill): each P should be below 0.01 about 1% of the time;
- paper: the paper's shape around 10-year (IEF) and 20/30-year (TLT) auctions, about 12 bp over the 5 days after for
  IEF (and -12 bp over the 5 days before), twice that for TLT;
- twice: double the paper's size.
Writes selftest.json. Uses no real return."""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import engine as E  # noqa: E402

DRAWS = 1000


def synthetic(r, a, rng, size):
    """IEF ~ N(bill, 0.40%), TLT ~ N(bill, 0.90%) a day, plus `size` x the planted auction shape."""
    n = len(r)
    bill = np.full(n, 0.00006)
    ief = bill + rng.normal(0, 0.0040, n)
    tlt = bill + rng.normal(0, 0.0090, n)
    for terms, x, per_day in [([10], ief, 0.00024), ([20, 30], tlt, 0.00048)]:
        for i in a[a.term.isin(terms)].idx:
            for k in range(-4, 6):
                if 0 <= i + k < n:
                    x[i + k] += size * per_day * (-1 if k <= 0 else 1)
    out = r.copy()
    out['IEF'], out['TLT'], out['BILL'] = ief, tlt, bill
    return out


def run_one(r, a, cal, pos, seed):
    res = {}
    for t in E.GRID:
        best = None
        for prm in E.GRID[t]:
            g = E.evaluate(t, prm, a, r, cal, *common.FIT, common.COST, 0, 0, with_null=False,
                           p_all=pos[(t, str(prm))])['growth']
            if best is None or g > best[0] + 1e-4:
                best = (g, prm)
        o = E.evaluate(t, best[1], a, r, cal, *common.SCORE, common.COST, DRAWS, seed,
                       p_all=pos[(t, str(best[1]))])
        res[t] = {k: o[k] for k in ['p_fund', 'p_bill', 'p_random', 'passes', 'gap_fund_per_year',
                                    'gap_bill_per_year', 'p_random_nonauction']}
        res[t]['prm'] = best[1]
    return res


def main():
    t0 = time.time()
    r, cal = E.panel()
    a = E.auction_positions(cal, common.load_auctions())
    pos = {(t, str(prm)): E.position(t, prm, a, len(cal)) for t in E.GRID for prm in E.GRID[t]}
    print('positions built', round(time.time() - t0), 's', flush=True)
    out = {}
    for scen, size, reps in [('null', 0.0, 200), ('paper', 1.0, 100), ('twice', 2.0, 100)]:
        rng = np.random.default_rng(common.SEED + int(size * 10))
        runs = []
        for k in range(reps):
            rs = synthetic(r, a, rng, size)
            runs.append(run_one(rs, a, cal, pos, common.SEED + k))
        summ = {}
        for t in E.GRID:
            summ[t] = {f'share_{q}_below_0.01': float(np.mean([x[t][q] < 0.01 for x in runs]))
                       for q in ['p_fund', 'p_bill', 'p_random', 'p_random_nonauction']}
            summ[t]['share_passing'] = float(np.mean([x[t]['passes'] for x in runs]))
            summ[t]['median_p_random'] = float(np.median([x[t]['p_random'] for x in runs]))
            summ[t]['chosen'] = [str(x[t]['prm']) for x in runs]
        out[scen] = dict(size=size, histories=reps, tests=summ)
        print(scen, json.dumps({t: {k: v for k, v in s.items() if k != 'chosen'} for t, s in summ.items()}),
              round(time.time() - t0), 's', flush=True)
    with open(common.HERE + 'selftest.json', 'w') as f:
        json.dump(out, f, indent=1)


if __name__ == '__main__':
    main()
