"""The frozen rules on the scored months (Jan 2022 - Nov 2026), run once (PLAN.md section 7). Writes results.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402
import issuance  # noqa: E402


def binance_monthly(sym):
    k = json.load(open(common.S + f'binance/{sym}.json'))
    s = pd.Series([float(x[4]) for x in k], index=pd.to_datetime([x[0] for x in k], unit='ms'))
    return s


def scored(me, P):
    return P['dates'][me] >= core.SCORE_START


def leg(P, trades, t0, ret=None, cost_mult=1.0):
    V, st = core.run(P, trades, cost_mult=cost_mult, ret=ret)
    r, me = core.monthly(V, P, t0)
    return V, r, me, st


def evaluate(P, v, cfg, d0, with_div):
    """One frozen rule, price only (with_div False) or with the dividend allowance (True)."""
    ret = P['ret_div'] if with_div else P['ret']
    spy = P['spy_tr'] if with_div else P['spy']
    sel, short, ew, fifth = core.selections(P, v, cfg['window'], cfg['schedule'], d0, n=cfg['N'])
    t0 = sel[0][0]
    V, r, me, st = leg(P, sel, t0, ret)
    _, e, _, ste = leg(P, ew, t0, ret)
    s = core.series_monthly(spy, P, t0)
    rf = core.rf_monthly(P, t0)
    sc = scored(me, P)
    n = int(sc.sum())
    idx = core.block_index(n)
    out = {'months': n, 'first_scored': str(P['dates'][me[sc][0]].date()), 'last': str(P['dates'][me[-1]].date())}
    yrs = n / 12
    if v == 'V4':
        Vs, sr, _, sts = leg(P, short, t0, ret)
        x = (r[0] - sr[0] - core.BORROW / 12)[sc]
        out['spread'] = core.spread_test(x, idx)
        out['long_cagr'] = float(np.prod(1 + r[0][sc]) ** (1 / yrs) - 1)
        out['short_cagr'] = float(np.prod(1 + sr[0][sc]) ** (1 / yrs) - 1)
        L = core.random_sets(P, sel, [len(c) for _, c in sel])
        Sh = core.random_sets(P, short, [len(c) for _, c in short], exclude=L, seed=common.SEED + 1)
        rl = leg(P, L, t0, ret)[1]
        rs = leg(P, Sh, t0, ret)[1]
        nx = (rl - rs - core.BORROW / 12)[:, sc].mean(1)
        out['null_median_year'] = float(np.median(nx) * 12)
        out['null_position'] = float((nx >= x.mean()).mean())
        out['pass_parts'] = {'spread': out['spread']['mean_year'] > 0 and out['spread']['p'] < core.ALPHA,
                             'null': out['null_position'] < core.ALPHA}
        if not with_div:
            for cm, key in ((0.0, 'before_costs'), (2.0, 'costs_x2')):
                a = leg(P, sel, t0, ret, cm)[1][0]
                b = leg(P, short, t0, ret, cm)[1][0]
                out[key] = {'spread_year': float((a - b - core.BORROW / 12)[sc].mean() * 12)}
            out['cost_year'] = float((np.sum(st['cost']) + np.sum(sts['cost'])) / (len(r[0]) / 12))
            out['by_year'] = by_year(P, me, sc, r[0] - sr[0] - core.BORROW / 12, None)
        return out
    rr, ee, ss = r[0][sc], e[0][sc], s[sc]
    out['vs_ew'] = core.gap_test(rr, ee, idx)
    out['vs_spy'] = core.gap_test(rr, ss, idx)
    # Drawdowns over the scored months: from the close before the first scored month.
    prev = me[np.searchsorted(me, me[sc][0]) - 1] if np.searchsorted(me, me[sc][0]) > 0 else t0
    out['rule'] = core.describe(rr, rf[sc], V[0][prev:])
    out['ew'] = core.describe(ee, rf[sc])
    out['spy'] = core.describe(ss, rf[sc], spy[prev:] / spy[prev])
    # Random null (uncentred position).
    if v == 'V1':
        X = core.random_sets(P, fifth, [len(c) for _, c in fifth])
        R = core.complement(P, X)
    else:
        R = core.random_sets(P, sel, [len(c) for _, c in sel])
    rn = leg(P, R, t0, ret)[1][:, sc]
    g = np.log1p(rn).mean(1)
    out['null_median_year'] = float(np.median(g) * 12)
    out['null_position'] = float((g >= core.growth(rr)).mean())
    out['pass_parts'] = {'ew': out['vs_ew']['gap_year'] > 0 and out['vs_ew']['p'] < core.ALPHA,
                         'spy': out['vs_spy']['gap_year'] > 0 and out['vs_spy']['p'] < core.ALPHA,
                         'null': out['null_position'] < core.ALPHA}
    if not with_div:
        for cm, key in ((0.0, 'before_costs'), (2.0, 'costs_x2')):
            a = leg(P, sel, t0, ret, cm)[1][0][sc]
            b = leg(P, ew, t0, ret, cm)[1][0][sc]
            out[key] = {'gap_ew_year': float((np.log1p(a) - np.log1p(b)).mean() * 12),
                        'gap_spy_year': float((np.log1p(a) - np.log1p(ss)).mean() * 12)}
        out['cost_year'] = float(np.sum(st['cost']) / (len(r[0]) / 12))
        out['ew_cost_year'] = float(np.sum(ste['cost']) / (len(r[0]) / 12))
        out['turnover_year'] = float(np.sum(st['turnover'][1:]) / (len(r[0]) / 12))
        out['avg_holdings'] = float(np.mean([len(c) for _, c in sel]))
        out['names_added_per_rebalance'] = float(np.mean(core.added(sel)[1:]))
        out['rebalances_a_year'] = 12 if cfg['schedule'] == 'monthly' else 1
        out['by_year'] = by_year(P, me, sc, r[0], (e[0], s))
        out['last_picks'] = picks(P, sel[-1]) if v == 'V3' else None
        out['fit_check'] = {'gap_ew_year': float((np.log1p(r[0][~sc]) - np.log1p(e[0][~sc])).mean() * 12),
                            'months': int((~sc).sum())}
    return out


def by_year(P, me, sc, r, bench):
    rows = []
    yrs = P['dates'][me].year
    for y in sorted(set(yrs[sc])):
        m = sc & (yrs == y)
        row = [int(y), int(m.sum()), float(np.prod(1 + r[m]) - 1)]
        if bench is not None:
            row += [float(np.prod(1 + bench[0][m]) - 1), float(np.prod(1 + bench[1][m]) - 1)]
        rows.append(row)
    return rows


def picks(P, trade):
    t, cols = trade
    return {'trade_day': str(P['dates'][t].date()),
            'stocks': [[str(P['ticks'][j]), round(float(P['px'][t, j]), 2), round(float(P['i12'][t - 1, j]), 4),
                        round(float(P['i36'][t - 1, j]), 4)] for j in cols]}


def context(P, d0):
    """No verdict: T-bills, SPY, RSP, the equal weight of all priced members, BTC and SOL over the scored months."""
    t0 = d0 + 1
    me = core.month_ends_from(P, t0)
    sc = scored(me, P)
    rf = core.rf_monthly(P, t0)[sc]
    out = {'tbill_end_2000': float(2000 * np.prod(1 + rf)), 'tbill_cagr': float(np.prod(1 + rf) ** (12 / sc.sum()) - 1)}
    for k in ('spy', 'spy_tr', 'rsp', 'rsp_tr'):
        x = core.series_monthly(P[k], P, t0)[sc]
        out[k] = core.describe(x, rf)
    core.POOL_NEED = ()
    sel = []
    for i in core.decisions(P, 'monthly', d0):
        sel.append((i + 1, core.pool(P, i)))
    r = leg(P, sel, t0)[1][0][sc]
    out['ew_all_priced_members'] = core.describe(r, rf)
    core.POOL_NEED = ('i12', 'i36')
    start = P['dates'][me[sc][0]]
    for sym in ('BTCUSDT', 'SOLUSDT'):
        s = binance_monthly(sym)
        a = s[s.index < start.replace(day=1)].iloc[-1]  # the close of Dec 2021
        b = s[s.index <= pd.Timestamp('2026-11-01')].iloc[-1]  # the Nov 2026 candle's close
        path = s[(s.index >= start.replace(day=1)) & (s.index <= pd.Timestamp('2026-11-01'))]
        v = np.concatenate([[a], path.values])
        out[sym] = {'end_2000': float(2000 * b / a), 'max_dd_monthly': float((v / np.maximum.accumulate(v) - 1).min()),
                    'months': int(len(path))}
    yrs = sc.sum() / 12
    out['SOL_staked_5pct'] = float(out['SOLUSDT']['end_2000'] * 1.05 ** yrs)
    return out


def main():
    splits = issuance.split_list()
    P = core.prepare(core.load_panel(), splits)
    fz = json.load(open(common.HERE + 'frozen.json'))
    d0 = core.start_row(P)
    assert str(P['dates'][d0].date()) == fz['D0']
    res = {'D0': fz['D0'], 'frozen': fz['frozen'], 'rules': {}}
    for v, cfg in fz['frozen'].items():
        res['rules'][v] = {'price_only': evaluate(P, v, cfg, d0, False)}
        print(v, 'price done', flush=True)
        res['rules'][v]['with_dividends'] = evaluate(P, v, cfg, d0, True)
        a, b = res['rules'][v]['price_only']['pass_parts'], res['rules'][v]['with_dividends']['pass_parts']
        res['rules'][v]['passes'] = bool(all(a.values()) and all(b.values()))
        print(v, a, b, flush=True)
    res['context'] = context(P, d0)
    res['div_yield_stats'] = P['yld_stats']
    json.dump(res, open(common.HERE + 'results.json', 'w'), indent=1)
    print(json.dumps({v: r['passes'] for v, r in res['rules'].items()}))


if __name__ == '__main__':
    main()
