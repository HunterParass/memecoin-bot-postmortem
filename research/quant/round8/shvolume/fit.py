"""The fitting years (signals Nov 2009 - Dec 2020; the panel is cut at Dec 31, 2020): the relation by fifth, the grid,
and the frozen choices (PLAN.md sections 5 and 8). Writes train_results.json and frozen.json."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402


def three(tr):
    return [(t, lm, sm) for t, lm, sm, _ in tr]


def evaluate(P, test, cfg, bench, cost_mult=1.0, borrow=core.BORROW):
    """Growth over the benchmark (fitting years) for one grid point; also before costs and the turnover."""
    tr = core.rule_masks(P, test, cfg)
    E, st = core.run(P, three(tr), cost_mult=cost_mult, borrow=borrow)
    E0, _ = core.run(P, three(tr), cost_mult=0.0, borrow=0.0)
    t0 = max(tr[0][0], bench['t_first'])
    r = core.monthly(E, P, t0, tr[0][0])[0][0]
    r0 = core.monthly(E0, P, t0, tr[0][0])[0][0]
    b = bench['ls'] if test in ('T2', 'T3') else bench['ew']
    b = b(t0)
    g = np.log1p(r) - np.log1p(b)
    g0 = np.log1p(r0) - np.log1p(b)
    yrs = len(r) / 12
    rep = np.array(core.replaced(tr))[1:]
    return tr, t0, r, b, {
        'gap_year': float(g.mean() * 12), 'gap_year_before_costs': float(g0.mean() * 12),
        'cagr': float(np.prod(1 + r) ** (1 / yrs) - 1), 'bench_cagr': float(np.prod(1 + b) ** (1 / yrs) - 1),
        'turnover_year': float(np.sum(st['turnover']) / yrs), 'cost_year': float(np.sum(st['cost']) / yrs),
        'rebalances_year': float(len(tr) / yrs), 'names_replaced': [float(x) for x in rep.mean(0)],
        'size': [int(tr[-1][1].sum()), int(0 if tr[-1][2] is None else tr[-1][2].sum())], 'months': int(len(r))}


def main():
    P = core.prepare(core.load_panel(end=core.FIT_END))
    out = {'span': [str(P['dates'][0].date()), str(P['dates'][-1].date())]}

    # 1. the relation by fifth, before costs (PLAN.md section 8, item 1)
    rel = {}
    for sig in ('level', 'jump'):
        for L in (5, 20):
            for kind in ('weekly', 'monthly'):
                X = core.next_period_fifths(P, sig, L, kind)
                lags = 4 if kind == 'weekly' else 2
                sp = X[:, 4] - X[:, 0]
                per_year = 52 if kind == 'weekly' else 12
                rel[f'{sig} L{L} {kind}'] = {
                    'periods': int(len(X)),
                    'fifth_mean_excess': [float(x) for x in X.mean(0)],
                    'fifth_t': [core.newey_west_t(X[:, q], lags) for q in range(5)],
                    'top_minus_bottom': float(sp.mean()), 'top_minus_bottom_t': core.newey_west_t(sp, lags),
                    'top_minus_bottom_year': float(sp.mean() * per_year),
                    'share_periods_top_above_bottom': float((sp > 0).mean())}
                print(sig, L, kind, [round(x * 100, 3) for x in X.mean(0)],
                      't', round(rel[f'{sig} L{L} {kind}']['top_minus_bottom_t'], 2), flush=True)
    out['relation'] = rel

    # 2. the benchmarks
    ix = core.index_masks(P)
    Eb, sb = core.run(P, three(ix))
    rfi = core.rf_index(P)
    bench = {'t_first': ix[0][0],
             'ew': lambda t0: core.monthly(Eb, P, t0, ix[0][0])[0][0],
             'ls': lambda t0: core.bench_monthly(rfi, P, t0)}

    # 3. the grid, and the choice: the highest growth over the benchmark after costs
    runs, frozen = {}, {}
    for test in core.TESTS:
        best = None
        for cfg in core.grid(test):
            _, _, _, _, res = evaluate(P, test, cfg, bench)
            key = test + ' ' + ' '.join(f'{k}={v}' for k, v in cfg.items())
            runs[key] = {'cfg': cfg, **res}
            print(key, 'gap/yr', round(res['gap_year'], 4), 'before costs', round(res['gap_year_before_costs'], 4),
                  'costs/yr', round(res['cost_year'], 4), flush=True)
            if best is None or res['gap_year'] > best[1]['gap_year']:
                best = (cfg, res)
        frozen[test] = best[0]
    out['grid'] = runs

    # 4. the chosen ones on the fitting years, with their bootstrap P and 200 random paths (for the record)
    chosen = {}
    for test, cfg in frozen.items():
        tr, t0, r, b, res = evaluate(P, test, cfg, bench)
        c = core.compare(r, b, core.block_index(len(b)))
        rt = core.random_trades(tr, test, paths=200)
        Er, _ = core.run(P, rt)
        rr = core.monthly(Er, P, t0, tr[0][0])[0]
        gaps = (np.log1p(rr) - np.log1p(b)[None, :]).mean(1)
        c['position_200'] = core.position(c['gap_month'], gaps)
        c['random_median_gap_year'] = float(np.median(gaps) * 12)
        chosen[test] = {'cfg': cfg, **res, **c}
        print('chosen', test, cfg, {k: round(v, 4) for k, v in c.items()}, flush=True)
    out['chosen'] = chosen
    ew_r = bench['ew'](ix[0][0])
    out['ew_index'] = {'cagr': float(np.prod(1 + ew_r) ** (12 / len(ew_r)) - 1),
                       'cost_year': float(np.sum(sb['cost']) / (len(ew_r) / 12))}
    json.dump(out, open(common.HERE + 'train_results.json', 'w'), indent=1)
    json.dump({'frozen': frozen, 'rule': 'highest growth over the benchmark after costs, fitting years',
               'fit_span': out['span']}, open(common.HERE + 'frozen.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
