"""After the scored run (no verdict): subgroup ranges resampled within each subgroup's own months, an independent
re-computation of V1's $2,000 path, the break-even cost and practical numbers. Writes extra.json.

Usage: nice -n 10 python -I extra.py
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score  # noqa: E402


def main():
    P = score.Panel()
    i_score = P.di[score.SCORE_FROM]
    i_start = i_score - 1
    evs, _ = score.stock_events(P)
    for e in evs:
        e['month'] = P.days[e['iC']][:7]
    sc = [e for e in evs if e['iC'] >= i_score]
    rows = score.drop_rows(P, sc)
    out = {'drop_ranges_within_subgroup': {}}
    groups = [('all scored', lambda r: True)]
    groups += [(n, (lambda a, b: lambda r: a <= r['ex'] <= b)(a, b)) for n, a, b in score.ERAS]
    groups += [('yield ' + n, (lambda lo, hi: lambda r: lo <= r['y'] < hi)(lo, hi)) for n, lo, hi in score.YBINS]
    for name, f in groups:
        rr = [r for r in rows if f(r)]
        _, mo = np.unique([r['month'] for r in rr], return_inverse=True)
        y = np.array([r['yC'] for r in rr])
        d = {}
        for key in ('madj', 'raw', 'open_madj'):
            num = np.array([r['drop_' + key] for r in rr])
            d[key] = float(num.sum() / y.sum())
            d[key + '_ci'] = score.ratio_ci(num, y, mo)
        d['months'] = int(mo.max() + 1)
        d['events'] = len(rr)
        out['drop_ranges_within_subgroup'][name] = d

    # V1 again, the simple way: each day, all money in the trades bought at the previous close, else T-bills
    v1 = {}
    for e in sc:
        t = score.trade(P, e, 0)
        if t is not None:
            v1.setdefault(e['iE'], []).append(t['net'])
    val = 2000.0
    for t in range(i_start + 1, P.n):
        val *= 1 + (np.mean(v1[t]) if t in v1 else P.tb[t])
    out['v1_money_recheck'] = val
    out['v1_days_with_trades'] = len(v1)
    out['v1_trades_per_trading_day_with_trades'] = float(np.mean([len(v) for v in v1.values()]))

    r = json.load(open(score.common.HERE + 'results.json'))
    v = r['variants']['V1']
    out['v1_break_even_cost_per_side'] = v['mean_gross'] / 2
    out['v1_gap_value_per_trade'] = (1 - r['drop_gap']['all scored']['madj']) * v['mean_div_yield']
    out['dollars_on_2000'] = {k: {'gross': 2000 * r['variants'][k]['mean_gross'], 'cost': 2000 * r['variants'][k][
        'mean_cost'], 'net': 2000 * r['variants'][k]['mean_net'], 'dividend': 2000 * r['variants'][k][
        'mean_div_yield']} for k in ('V1', 'V2', 'V3')}
    json.dump(out, open(score.common.HERE + 'extra.json', 'w'), indent=1, default=float)
    print(json.dumps(out, indent=1, default=float))


if __name__ == '__main__':
    main()
