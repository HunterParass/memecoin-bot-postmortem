"""Fitting years only (Jan 2005 - Dec 2016; PLAN.md section 5): run the 30 grid points, choose N and the schedule
for each variant, run the random null for the 5 choices, and freeze them. The panel is cut at 2016-12-30 before
anything is computed, so no later price can enter.

Writes train_results.json and frozen.json."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402

FIT_LAST = '2016-12-30'


def years_of(P, trades):
    return (P['dates'][-1] - P['dates'][trades[0][0]]).days / 365.25


def main():
    P = core.prepare(core.load_panel(end=FIT_LAST))
    out = {'span': [str(P['dates'][0].date()), str(P['dates'][-1].date())], 'grid': [], 'chosen': {}}
    idx = None
    for v in core.VARIANTS:
        for kind in core.SCHED[v]:
            for n in core.GRID_N:
                tr, repl = core.strategy_trades(P, v, n, kind)
                t0 = tr[0][0]
                s = core.spy_monthly(P, t0)
                rf = core.rf_monthly(P, t0)
                if idx is None:
                    idx = core.block_index(len(s))
                V, st = core.run(P, tr)
                Vg, _ = core.run(P, tr, cost_mult=0.0)
                r, _ = core.monthly(V, P, t0)
                rg, _ = core.monthly(Vg, P, t0)
                row = {'variant': v, 'schedule': kind, 'n': n, 'first_trade': str(P['dates'][t0].date())}
                row.update(core.summary(r[0], s, rf, V[0], idx))
                row['growth_gap_year_gross'] = float((np.log1p(rg[0]) - np.log1p(s)).mean() * 12)
                yrs = years_of(P, tr)
                row['trades'] = len(tr)
                row['replaced_mean'] = float(np.mean(repl[1:]))
                row['turnover_year'] = float(np.sum(st['turnover'][1:]) / yrs)
                row['cost_year'] = float(np.sum(st['cost']) / yrs)
                out['grid'].append(row)
                print(v, kind, n, round(row['growth_gap_year'], 4), round(row['sharpe'], 3), flush=True)
    for v in core.VARIANTS:
        rows = [r for r in out['grid'] if r['variant'] == v]
        best = max(rows, key=lambda r: r['growth_gap_month'])
        out['chosen'][v] = {'schedule': best['schedule'], 'n': best['n']}
        # The random null on the fitting years for the chosen point (reported, not part of the choice).
        tr, repl = core.strategy_trades(P, v, best['n'], best['schedule'])
        t0 = tr[0][0]
        V, _ = core.run(P, tr)
        r, _ = core.monthly(V, P, t0)
        Vr, _ = core.run(P, core.random_trades(P, tr, repl, paths=1000))
        rr, _ = core.monthly(Vr, P, t0)
        rf = core.rf_monthly(P, t0)
        g = np.log1p(rr).mean(1)
        sh = core.sharpe(rr, rf)
        out['chosen'][v]['fit_random'] = {
            'share_growth': float((g >= np.log1p(r[0]).mean()).mean()),
            'share_sharpe': float((sh >= core.sharpe(r[0], rf)).mean()),
            'median_growth_year': float(np.median(g) * 12), 'median_sharpe': float(np.median(sh)),
            'median_cagr': float(np.median(np.prod(1 + rr, 1) ** (12 / rr.shape[1]) - 1))}
        print(v, out['chosen'][v], flush=True)
    # Ties at the 52-week high on monthly signal days (data check).
    ties = [int((P['elig'][i] & (P['s52'][i] >= 1.0)).sum()) for i in core.schedule(P, 'monthly')]
    out['ties_at_52w_high_monthly'] = {'median': float(np.median(ties)), 'max': int(np.max(ties)),
                                       'share_of_days_over_10': float(np.mean(np.array(ties) > 10)),
                                       'share_of_days_over_20': float(np.mean(np.array(ties) > 20))}
    json.dump(out, open(common.HERE + 'train_results.json', 'w'), indent=1)
    frozen = {'chosen': {v: {'schedule': c['schedule'], 'n': c['n']} for v, c in out['chosen'].items()},
              'rule': 'highest mean monthly log return minus SPY, net of costs, Jan 2005 - Dec 2016',
              'scored_months': ['2017-01', '2026-11'], 'k': 5, 'alpha_each': 0.01, 'seed': common.SEED,
              'random_paths': 1000, 'bootstrap': {'reps': 10000, 'block_months': 3}}
    json.dump(frozen, open(common.HERE + 'frozen.json', 'w'), indent=1)
    print(json.dumps(frozen, indent=1))


if __name__ == '__main__':
    main()
