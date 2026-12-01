"""The scored years, run once for the 5 frozen choices (PLAN.md sections 5-8): trades from Jan 4, 2021 (the trade after
the Dec 31, 2020 signal) to Nov 30, 2026. Writes results.json."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402

PATHS, CHUNK = 1000, 250


def three(tr):
    return [(t, lm, sm) for t, lm, sm, _ in tr]


def cagr(r):
    return float(np.prod(1 + r) ** (12 / len(r)) - 1)


def by_year(r, b, me, P):
    yrs = P['dates'][me].year
    out = {}
    for y in sorted(set(yrs)):
        m = yrs == y
        out[int(y)] = [float(np.prod(1 + r[m]) - 1), float(np.prod(1 + b[m]) - 1)]
    return out


def main():
    P = core.prepare(core.load_panel())
    frozen = json.load(open(common.HERE + 'frozen.json'))['frozen']
    first = core.SCORE_FIRST_SIGNAL
    ix = core.index_masks(P, first=first)
    t0 = ix[0][0]
    Eb, sb = core.run(P, three(ix))
    rfi = core.rf_index(P)
    b_ew, me = core.monthly(Eb, P, t0)
    b_ew = b_ew[0]
    b_rf = core.bench_monthly(rfi, P, t0)
    spy_m = core.bench_monthly(P['spy'], P, t0)
    yrs = len(b_ew) / 12
    out = {'span': [str(P['dates'][t0].date()), str(P['dates'][me[-1]].date())], 'months': int(len(b_ew)),
           'ew_index': {'cagr': cagr(b_ew), 'end_2000': float(2000 * np.prod(1 + b_ew)),
                        'max_dd': core.max_dd(Eb[0, t0:]), 'cost_year': float(np.sum(sb['cost']) / yrs),
                        'sharpe': core.sharpe(b_ew, b_rf), 'stocks': int(ix[-1][1].sum())},
           'spy': {'cagr': cagr(spy_m), 'end_2000': float(2000 * np.prod(1 + spy_m)),
                   'max_dd': core.max_dd(P['spy'][t0:]), 'sharpe': core.sharpe(spy_m, b_rf)},
           'tbills': {'cagr': cagr(b_rf), 'end_2000': float(2000 * np.prod(1 + b_rf))},
           'tests': {}}
    print('EW index', out['ew_index'], 'SPY', out['spy'], 'T-bills', out['tbills'], flush=True)
    for test, cfg in frozen.items():
        ls = test in ('T2', 'T3')
        tr = core.rule_masks(P, test, cfg, first=first)
        t1 = tr[0][0]
        tc = max(t0, t1)  # the same day on the real calendar (Jan 4, 2021); kept general for the smoke test
        if ls:
            b = core.bench_monthly(rfi, P, tc)
        else:
            b = core.monthly(Eb, P, tc, t0)[0][0]
        E, st = core.run(P, three(tr))
        E0, _ = core.run(P, three(tr), cost_mult=0.0, borrow=0.0)
        E2, _ = core.run(P, three(tr), cost_mult=2.0, borrow=0.03)
        r = core.monthly(E, P, tc, t1)[0][0]
        r0 = core.monthly(E0, P, tc, t1)[0][0]
        r2 = core.monthly(E2, P, tc, t1)[0][0]
        c = core.compare(r, b, core.block_index(len(b)))
        c['first_trade'] = str(P['dates'][t1].date())
        gaps = []
        for k in range(PATHS // CHUNK):
            rt = core.random_trades(tr, test, paths=CHUNK, seed=common.SEED + 1000 * k)
            Er, _ = core.run(P, rt)
            rr = core.monthly(Er, P, tc, t1)[0]
            gaps.append((np.log1p(rr) - np.log1p(b)[None, :]).mean(1))
        gaps = np.concatenate(gaps)
        c['position'] = core.position(c['gap_month'], gaps)
        c['random_median_gap_year'] = float(np.median(gaps) * 12)
        c['random_p5_p95_gap_year'] = [float(np.quantile(gaps, 0.05) * 12), float(np.quantile(gaps, 0.95) * 12)]
        c['passes'] = bool(c['gap_month'] > 0 and c['p_centred'] < 0.01 and c['position'] < 0.01)
        rep = np.array(core.replaced(tr))[1:]
        g0 = np.log1p(r0) - np.log1p(b)
        g2 = np.log1p(r2) - np.log1p(b)
        last = tr[-1]
        hold = [str(P['ticks'][j]) for j in np.where(last[1])[0]] if test in ('T4', 'T5') else None
        px_last = [float(P['px'][-1][j]) for j in np.where(last[1])[0]] if test in ('T4', 'T5') else None
        c.update({'cfg': cfg, 'cagr': cagr(r), 'end_2000': float(2000 * np.prod(1 + r)),
                  'bench_cagr': cagr(b), 'bench_end_2000': float(2000 * np.prod(1 + b)),
                  'gap_year_before_costs': float(g0.mean() * 12), 'gap_year_stress': float(g2.mean() * 12),
                  'gap_year_vs_spy': float((np.log1p(r) - np.log1p(spy_m[-len(r):])).mean() * 12),
                  'sharpe': core.sharpe(r, b_rf[-len(r):]), 'max_dd': core.max_dd(E[0, t1:]),
                  'turnover_year': float(np.sum(st['turnover']) / yrs), 'cost_year': float(np.sum(st['cost']) / yrs),
                  'rebalances_year': float(len(tr) / yrs), 'names_replaced': [float(x) for x in rep.mean(0)],
                  'size_last': [int(last[1].sum()), int(0 if last[2] is None else last[2].sum())],
                  'by_year': by_year(r, b, me[-len(r):], P), 'last_signal_day': str(P['dates'][last[0] - 1].date()),
                  'last_holdings': hold, 'last_prices': px_last})
        out['tests'][test] = c
        print(test, cfg, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in c.items()
                          if k not in ('by_year', 'last_holdings', 'last_prices')}, flush=True)

    # Context (after scoring, no verdict): the relation by fifth on the scored years, before costs
    rel = {}
    for sig in ('level', 'jump'):
        for L in (5, 20):
            for kind in ('weekly', 'monthly'):
                X = core.next_period_fifths(P, sig, L, kind, first=first)
                lags = 4 if kind == 'weekly' else 2
                sp = X[:, 4] - X[:, 0]
                rel[f'{sig} L{L} {kind}'] = {
                    'periods': int(len(X)), 'fifth_mean_excess': [float(x) for x in X.mean(0)],
                    'top_minus_bottom': float(sp.mean()), 'top_minus_bottom_t': core.newey_west_t(sp, lags),
                    'share_periods_top_above_bottom': float((sp > 0).mean())}
    out['relation_scored'] = rel
    json.dump(out, open(common.HERE + 'results.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
