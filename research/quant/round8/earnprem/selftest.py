"""Synthetic self-test of the scoring code (PLAN.md section 8, item 8), on the fitting years only.

1. Planted premium: in-window stocks get +0.10% a day added to their returns. The code must find it (placebo P small,
   the window-level excess up by about 0.7% for a 7-day window).
2. No premium: a placebo portfolio is scored as if it were the strategy. The code must not find anything (P not
   small), three times.
Writes selftest.json (repo)."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis  # noqa: E402
import common  # noqa: E402
import core  # noqa: E402


def main():
    p = core.load(end=core.FIT_END)
    s0 = int(p['dates'].searchsorted(np.datetime64('2005-01-03')))
    s1 = p['T'] - 1
    rng = np.random.default_rng(common.SEED + 1)
    a, b = core.WINDOWS['[-5,+1]']
    w, use, _, _ = analysis.selection(p, a, b)
    X = core.own_window_matrix(p, a, b)
    H = analysis.hold(p, w, use)
    out = {}
    R2 = p['R'] + 0.001 * H
    base, *_ = analysis.run_test(p, H, 'EW', 'spy', s0, s1, X, rng, n_placebo=200, label='plain')
    plant, *_ = analysis.run_test(p, H, 'EW', 'spy', s0, s1, X, rng, n_placebo=200, R=R2, label='planted')
    out['planted'] = {'placebo_P': plant['placebo']['P'], 'diff_month_change': round(plant['diff_month'] -
                                                                                     base['diff_month'], 4),
                      'expected_change_about': round(0.001 * 21 * (1 - base['idle_share_mean']), 4),
                      'found': plant['placebo']['P'] < 0.01}
    pl = core.Placebo(p, H, X)
    out['no_premium'] = []
    for k in range(3):
        pj, ps, pe = pl.draw(rng)
        Hf = core.runs_of(pj, ps, pe, p)
        r, *_ = analysis.run_test(p, Hf, 'EW', 'spy', s0, s1, X, rng, n_placebo=200, label=f'shuffled {k}')
        out['no_premium'].append({'placebo_P': r['placebo']['P'], 'found': r['placebo']['P'] < 0.01})
    out['passed'] = bool(out['planted']['found'] and not any(x['found'] for x in out['no_premium']))
    json.dump(out, open(common.HERE + 'selftest.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
