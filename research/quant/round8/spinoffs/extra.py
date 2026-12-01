"""Descriptive look after the scoring run (no verdict, written after it): what drove the scored T1 result. The best
and worst trades, the result without the top 1-5 winners, the $2,000 accounts without them, and T1 by entry year.
Writes extra.json."""
import collections
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402
import study  # noqa: E402


def main():
    D = study.Data()
    cal = D.cal
    fit = json.load(open(common.HERE + 'fit_results.json'))
    pos = study.build_positions(D, 'scored', 'T1')
    fm = int(np.min([cal.month_of[p['e']] for p in pos]))
    M = fit['T1']['open_positions_mean']
    rows = sorted(pos, key=lambda p: -p['net'])
    out = {'best': [(p['ev']['ticker'], str(cal.dates[p['e']]), round(p['net'], 3), round(p['bench_same'][0], 3),
                     p['full']) for p in rows[:10]],
           'worst': [(p['ev']['ticker'], str(cal.dates[p['e']]), round(p['net'], 3), round(p['bench_same'][0], 3),
                      p['full']) for p in rows[-6:]]}
    full = [p for p in pos if p['full']]
    net = np.sort([p['net'] for p in full])
    spy = np.mean([p['bench_same'][0] for p in full])
    out['trade_mean_without_top'] = {k: {'mean': float(net[:-k].mean()), 'minus_spy': float(net[:-k].mean() - spy)}
                                     for k in (1, 3, 5)}
    tb = np.array([np.prod(1 + D.tbill[cal.month_of == m]) - 1 for m in range(len(cal.months))])
    span = np.arange(fm, len(cal.months))
    acc = {}
    top3 = [r['ev']['ticker'] for r in rows[:3]]
    for name, drop in (('all', []), ('without SNDK', ['SNDK']), ('without top 3', top3)):
        p2 = [p for p in pos if p['ev']['ticker'] not in drop]
        R, B, N = core.monthly_portfolio(cal, [p['pieces'] for p in p2], len(cal.months))
        used = span[N[span] > 0]
        X = R[used] - B[0, used]
        p, pu, m = core.block_boot(X, block=6)
        acc[name] = {'buy_and_hold': study.account_bh(D, p2, M, fm)[0],
                     'monthly_portfolio': 2000 * core.growth(np.where(N[span] > 0, R[span], tb[span])),
                     'excess_SPY_month': m, 'P': p, 'P_uncentred': pu}
    out['accounts_and_excess'] = acc
    by = collections.defaultdict(list)
    for p in full:
        by[str(cal.dates[p['e']])[:4]].append((p['net'], p['bench_same'][0]))
    out['by_entry_year'] = {y: {'n': len(v), 'mean': float(np.mean([a for a, _ in v])),
                                'median': float(np.median([a for a, _ in v])),
                                'spy_mean': float(np.mean([b for _, b in v])),
                                'share_beat_spy': float(np.mean([a > b for a, b in v]))} for y, v in sorted(by.items())}
    json.dump(out, open(common.HERE + 'extra.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
