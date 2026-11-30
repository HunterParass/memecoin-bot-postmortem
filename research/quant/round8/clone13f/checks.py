"""Sanity checks of the machinery (written to checks.json): run after prepare.py, before reading results.

1. A "basket" that is only SPY, rebuilt each quarter, must track SPY bought once, minus the costs charged.
2. One stock held alone must track that stock (no survivorship switch while it trades).
3. The random null with every eligible S&P 500 member each quarter should land near RSP (equal-weight S&P 500).
4. 13f.info against a known figure: Berkshire's Apple shares on Sep 30, 2023 were 915,560,382 (worth about $171 each).
"""
import datetime as dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402
import common  # noqa: E402
import score as sc  # noqa: E402


def main():
    out = {}
    ws = sc.cal_index(dt.date(2015, 12, 31))
    fis = [sc.cal_index(build.fday(q)) for q in build.quarter_ends(dt.date(2015, 12, 31), dt.date(2026, 9, 30))]
    # 1
    forms = [(fi, [('SPY', sc.SPY, 1.0)]) for fi in fis]
    val, info = sc.simulate(forms)
    bh = sc.V[:, sc.SPY] / sc.V[fis[0], sc.SPY]
    ratio = val[sc.END_I] / bh[sc.END_I]
    out['spy_only_basket_vs_spy'] = {'ratio_end': float(ratio), 'expected': float(1 - sum(info['costs'])),
                                     'max_abs_daily_gap': float(np.nanmax(np.abs(val[fis[0]:] / bh[fis[0]:] - ratio)))}
    # 2
    j = sc.COL['AAPL']
    forms = [(fi, [('AAPL', j, 1.0)]) for fi in fis]
    val, info = sc.simulate(forms)
    a = sc.V[:, j] / sc.V[fis[0], j]
    out['aapl_only_vs_aapl'] = {'ratio_end': float(val[sc.END_I] / a[sc.END_I]),
                                'expected': float(1 - sum(info['costs'])), 'died': info['died']}
    # 3
    comp = sorted({sc.COL[t] for _, t in sc.META['company']})
    n_all = [int(np.sum(sc.MEMB[fi, comp] & ~np.isnan(sc.V[fi, comp]))) for fi in fis]
    rnd = sc.random_null([ws] + fis, [min(n_all)] * (len(fis) + 1), ws, n_paths=20)
    rsp = sc.stats(sc.buy_hold('RSP', ws), ws)
    out['all_members_vs_rsp'] = {'eligible_per_quarter_min_max': [min(n_all), max(n_all)],
                                 'random_all_cagr_median': float(np.median(rnd)), 'rsp_cagr': rsp['cagr']}
    # 4
    f = [f for f in common.originals(1067983) if f['reportDate'] == '2023-09-30'][0]
    p = [p for p in common.positions(f['accessionNumber']) if p['ticker'] == 'AAPL'][0]
    out['berkshire_aapl_2023q3'] = {'shares': p['shares'], 'implied_price': p['class_value'] * 1000 / p['shares'],
                                    'yahoo_actual_close': float(sc.ACT[sc.cal_index(dt.date(2023, 9, 29)), j])}
    json.dump(out, open(common.HERE + 'checks.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
