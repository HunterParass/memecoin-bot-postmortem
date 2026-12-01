"""The fitting years (entries Jan 2, 2004 - Dec 31, 2018): choose each test's holding period, freeze it (PLAN.md 6).

Writes train_results.json (all 20 runs, plus the fitting years' distribution tests and average paths for the record)
and frozen.json. Nothing after Dec 31, 2018 is used: exits and breakout searches stop at that close.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
sys.path.insert(0, HERE)
import common  # noqa: E402
import core  # noqa: E402


def load():
    common.need_scratch()
    z = np.load(common.S + 'panel/panel.npz')
    P = core.Panel(z['dates'], z['px'], z['real'], z['member'], z['med63'], z['is_etf'], z['tbill'])
    P.ticks = z['ticks']
    d = np.load(common.S + 'panel/detections.npz')
    det = {k: d[k] for k in ['col', 'D', 'pat', 'up', 'lo']}
    return P, det


def fit_range(P):
    d0 = P.idx('2004-01-02')
    end = int(np.searchsorted(P.dates, np.datetime64('2018-12-31'), side='right')) - 1
    return d0, end


def main():
    P, det = load()
    d0, end = fit_range(P)
    runs, frozen = [], {}
    for t in core.TESTS:
        best = None
        for H in core.H_GRID:
            o, tr, r = core.evaluate(P, det, t, H, d0, end, seed=common.SEED, n_paths=200, n_boot=2000, extras=False)
            o['label'] = core.TESTS[t]['label']
            runs.append(o)
            print(t, H, o['trades'], round(o['strategy']['growth_a_year'], 4),
                  round(o['benchmark']['growth_a_year'], 4),
                  round(o['mean_daily_log_excess'] * 252, 4), round(o['null_same_stock_share_at_least_as_good'], 3),
                  flush=True)
            if best is None or o['mean_daily_log_excess'] > best[1]:
                best = (H, o['mean_daily_log_excess'])
        frozen[t] = {'H': best[0], 'label': core.TESTS[t]['label'], 'pats': core.TESTS[t]['pats'],
                     'etf': core.TESTS[t]['etf']}
    pd_end = end
    ks = core.ks_table(P, det, d0, pd_end)
    paths = core.paths(P, det, d0, pd_end, seed=common.SEED)
    out = {'period': [str(P.dates[d0]), str(P.dates[end])], 'runs': runs, 'ks_fit': ks, 'paths_fit': paths,
           'note': 'positions from 200 random paths and P from 2,000 bootstrap draws (fitting years only)'}
    json.dump(out, open(HERE + 'train_results.json', 'w'), indent=1)
    json.dump({'frozen': frozen, 'scored_entries_from': '2019-01-02', 'scored_to': '2026-11-30'},
              open(HERE + 'frozen.json', 'w'), indent=1)
    print(json.dumps(frozen, indent=1))


if __name__ == '__main__':
    main()
