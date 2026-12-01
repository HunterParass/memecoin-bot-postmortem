"""Run the study (PLAN.md sections 5-9). Needs prepare.py's panels in R9VOLSPIKE_RAW.

  python -I study.py relation fit [stocks|coins]   the fit-period relation tables  -> relation_fit.json
  python -I study.py fit [stocks|coins]            every grid point on the fit years -> results_fit.json, frozen.json
  python -I study.py score             the frozen tests on the scored years    -> results_scored.json
  python -I study.py relation scored   the same relation tables, scored years  -> relation_scored.json
  python -I study.py diagnose          T1 before costs, and the holding structure's own cost -> diagnostics.json
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import core  # noqa: E402

HERE = Path(os.environ.get('R9VOLSPIKE_OUT') or common.HERE)  # outputs (a test run may redirect them)
PERIODS = {'stocks': {'fit': ('2004-01-01', '2018-12-31'), 'scored': ('2019-01-01', '2026-11-30')},
           'coins': {'fit': ('2018-01-01', '2023-12-31'), 'scored': ('2024-01-01', '2026-11-29')}}
HOLD_WEEKS = {'stocks': [1, 2, 4, 10], 'coins': [1, 2, 4, 7]}
EVENT_HOLDS = [5, 10, 20, 50]
HORIZONS = {'stocks': [5, 10, 20, 50], 'coins': [7, 14, 28, 49]}
N_RANDOM = 1000
TESTS = {  # test -> (market, kind)
    'T1': ('stocks', 'paper_long'), 'T2': ('stocks', 'paper_ls'), 'T3': ('coins', 'paper_long'),
    'T4_stocks': ('stocks', 'up'), 'T4_coins': ('coins', 'up'),
    'T5_stocks': ('stocks', 'down'), 'T5_coins': ('coins', 'down')}
ALPHA = {'T1': 0.01, 'T2': 0.01, 'T3': 0.01, 'T4_stocks': 0.005, 'T4_coins': 0.005, 'T5_stocks': 0.005,
         'T5_coins': 0.005}
_MK = {}


def market(name):
    if name not in _MK:
        _MK[name] = core.Market(name)
    return _MK[name]


def period_bounds(mk, period):
    a, b = PERIODS[mk.name][period]
    d = mk.dates
    first = int(d.searchsorted(pd.Timestamp(a)))
    last = int(d.searchsorted(pd.Timestamp(b), side='right')) - 1
    return first, last


def decisions(mk, period, kind, lag):
    first, last = period_bounds(mk, period)
    days = np.arange(max(first, 70), last + 1)
    days = days[days + lag <= last]
    if kind in ('paper_long', 'paper_ls'):
        days = days[mk.week_end[days]]
    return days, last


# ---------------------------------------------------------------------------------------------------------------
# Cohorts


_CLS = {}


def cls(mk, t, window):
    k = (mk.name, int(t), window)
    if k not in _CLS:
        _CLS[k] = core.classes(mk, t, window)
    return _CLS[k]


def build(mk, kind, dec, lag, window=None, top=None, normal_volume=False):
    """Per decision: picks (long), shorts (T2), null pools by size quintile and the picks' quintile counts."""
    out = {'L': [], 'S': [], 'pools': [], 'qL': [], 'qS': [], 'basket': [], 'S_shock': []}
    for t in dec:
        el = core.tradable(mk, t, lag)
        out['basket'].append(np.where(el)[0])
        q = core.size_quintile(mk, t, el)
        el = el & (q >= 0)  # a name needs a size (for the matched random null) to be picked or drawn
        if kind in ('paper_long', 'paper_ls'):
            high, low, normal, S = cls(mk, t, window)
            enough = mk.name == 'stocks' or (el & normal).sum() >= 10
            L = np.where(el & high & normal)[0] if enough else np.zeros(0, int)
            if top is not None and len(L) > top:
                L = L[np.argsort(-S[L], kind='stable')[:top]]
            Sh = np.where(el & low & normal)[0] if (kind == 'paper_ls' and enough) else np.zeros(0, int)
            pool = el & normal & ~high & ~low
        else:
            z, r = mk.z[t], mk.ratio[t]
            ok = el & np.isfinite(z) & np.isfinite(r)
            mv = (z >= 2) if kind == 'up' else (z <= -2)
            vv = (r < 1.5) if normal_volume else (r >= 2)
            L = np.where(ok & mv & vv)[0]
            Sh = np.zeros(0, int)
            pool = el
        out['L'].append(L)
        out['S'].append(Sh)
        out['pools'].append([np.where(pool & (q == k))[0] for k in range(5)])
        out['qL'].append(np.bincount(q[L], minlength=5)[:5] if len(L) else np.zeros(5, int))
        out['qS'].append(np.bincount(q[Sh], minlength=5)[:5] if len(Sh) else np.zeros(5, int))
    return out


def bench_kind(mk, kind):
    if kind == 'paper_ls':
        return 'cash'
    return 'fund' if mk.name == 'stocks' else 'basket'


def run_rule(mk, kind, dec, coh, K, end, lag, cost_mult=1.0, track=False, L=None, S=None, cache=None):
    start = int(dec[0]) + lag
    return core.run(mk, dec, coh['L'] if L is None else L, K, start, end, bench_kind(mk, kind),
                    shorts=(coh['S'] if S is None else S) if kind == 'paper_ls' else None,
                    baskets=coh['basket'], lag=lag, cost_mult=cost_mult, track=track, cache=cache)


def run_bench(mk, kind, dec, coh, K, end, lag, cost_mult=1.0, cache=None):
    start = int(dec[0]) + lag
    if kind == 'paper_ls':
        return np.ones(end - start + 1)
    if mk.name == 'stocks':
        return mk.fund[start:end + 1] / mk.fund[start]
    empty = [np.zeros(0, int)] * len(dec)
    return core.run(mk, dec, empty, K, start, end, 'basket', baskets=coh['basket'], lag=lag, cost_mult=cost_mult,
                    cache=cache)


# ---------------------------------------------------------------------------------------------------------------
# Statistics


_TB = {}


def tbill_weekly(dates):
    if 'r' not in _TB:
        z = np.load(common.RAW / 'panel' / 'tbill.npz')
        _TB['r'] = pd.Series(z['rate'], index=pd.DatetimeIndex(z['dates'].astype('datetime64[ns]')))
    s = _TB['r']
    y = s.reindex(s.index.union(dates)).ffill().reindex(dates).values / 100
    days = np.diff(dates.values).astype('timedelta64[D]').astype(float)
    return (1 + y[:-1]) ** (days / 365) - 1


def stats(mk, V, B, start, pts, track=None):
    d = mk.dates[pts]
    yrs = (d[-1] - d[0]).days / 365.25
    lv, lb = np.log(V[pts - start]), np.log(B[pts - start])
    wv, wb = np.diff(lv), np.diff(lb)
    x = wv - wb
    tb = tbill_weekly(d)
    rv = np.exp(wv) - 1
    peak = np.maximum.accumulate(V[pts - start])
    out = {
        'weeks': int(len(x)), 'years': round(yrs, 2),
        'growth_per_year': round(float(np.exp((lv[-1] - lv[0]) / yrs) - 1), 4),
        'bench_growth_per_year': round(float(np.exp((lb[-1] - lb[0]) / yrs) - 1), 4),
        'excess_log_per_year': round(float(x.mean() * len(x) / yrs), 4),
        'mean_weekly_excess_log': float(x.mean()),
        'worst_fall': round(float((V[pts - start] / peak - 1).min()), 4),
        'sharpe': round(float((rv - tb).mean() / (rv - tb).std() * np.sqrt(52)), 3) if rv.std() > 0 else None,
        'usd_2000_end': round(float(2000 * V[pts[-1] - start] / V[0]), 0),
        'bench_usd_2000_end': round(float(2000 * B[pts[-1] - start] / B[0]), 0),
        'weeks_beating_bench': round(float((x > 0).mean()), 3),
    }
    if track is not None:
        out['traded_per_year'] = round(float(track['traded'] / np.mean(V) / yrs), 2)
        out['cost_per_year'] = round(float(track['cost'] / np.mean(V) / yrs), 4)
    return out, x


def names_held(dec, coh, K, lag, start, end):
    """Average number of names held across all sub-accounts on a day (idle sub-accounts count 0)."""
    a = np.asarray(dec) + lag
    cnt = np.zeros(end - start + 2)
    sizes = [len(x) + (len(s) if s is not None else 0) for x, s in zip(coh['L'], coh['S'])]
    for i in range(len(a)):
        e = a[i + K] if i + K < len(a) else end + 1
        cnt[a[i] - start] += sizes[i]
        cnt[e - start] -= sizes[i]
    held = np.cumsum(cnt)[:-1]
    active = [s for s in sizes if s > 0]
    return round(float(held.mean()), 1), round(float(np.mean(active)), 1) if active else 0.0, \
        round(float(np.mean([s > 0 for s in sizes])), 3)


def evaluate(test, period, window, K, lag=None, cost_mult=1.0, top=None, normal_volume=False):
    mname, kind = TESTS[test]
    mk = market(mname)
    lag = core.LAG[mname] if lag is None else lag
    dec, end = decisions(mk, period, kind, lag)
    coh = build(mk, kind, dec, lag, window, top=top, normal_volume=normal_volume)
    cache = {}
    V, tr = run_rule(mk, kind, dec, coh, K, end, lag, cost_mult, track=True, cache=cache)
    B = run_bench(mk, kind, dec, coh, K, end, lag, cost_mult, cache=cache)
    start = int(dec[0]) + lag
    pts = core.weekly_points(mk, start, end)
    st, x = stats(mk, V, B, start, pts, tr)
    st['names_held_avg'], st['cohort_size_when_active'], st['share_of_decisions_active'] = names_held(
        dec, coh, K, lag, start, end)
    return st, x, (mk, kind, dec, coh, K, end, lag, V, B, start, pts, cache)


# ---------------------------------------------------------------------------------------------------------------
# Fit


def grid(test):
    mname, kind = TESTS[test]
    if kind in ('paper_long', 'paper_ls'):
        return [(w, k) for w in ('day', 'week') for k in HOLD_WEEKS[mname]]
    return [(None, h) for h in EVENT_HOLDS]


def cmd_fit(markets=('stocks', 'coins')):
    res = load_json('results_fit.json')
    frozen = load_json('frozen.json')
    for test in [t for t in TESTS if TESTS[t][0] in markets]:
        rows = []
        for w, K in grid(test):
            t0 = time.time()
            st, x, _ = evaluate(test, 'fit', w, K)
            st.update({'window': w, 'hold': K})
            rows.append(st)
            print(test, w, K, round(st['excess_log_per_year'], 4), f'{time.time() - t0:.0f}s', flush=True)
        best = max(rows, key=lambda r: r['mean_weekly_excess_log'])
        frozen[test] = {'window': best['window'], 'hold': best['hold']}
        res[test] = rows
    (HERE / 'results_fit.json').write_text(json.dumps(res, indent=1) + '\n')
    (HERE / 'frozen.json').write_text(json.dumps(frozen, indent=1) + '\n')
    print(json.dumps(frozen))


# ---------------------------------------------------------------------------------------------------------------
# Score


def random_paths(ctx, n, seed, keep_series=0):
    mk, kind, dec, coh, K, end, lag, V, B, start, pts, cache = ctx
    rng = np.random.default_rng(seed)
    lb = np.log(B[pts - start])
    g, series = [], []
    for p in range(n):
        L, S = [], []
        for i in range(len(dec)):
            if len(coh['L'][i]) == 0 or (kind == 'paper_ls' and len(coh['S'][i]) == 0):
                L.append(np.zeros(0, int))
                S.append(np.zeros(0, int))
                continue
            if kind == 'paper_ls':
                both = core.draw_like(rng, coh['qL'][i] + coh['qS'][i], coh['pools'][i])
                perm = rng.permutation(len(both))
                nl = len(coh['L'][i])
                L.append(both[perm[:nl]])
                S.append(both[perm[nl:]])
            else:
                L.append(core.draw_like(rng, coh['qL'][i], coh['pools'][i]))
                S.append(np.zeros(0, int))
        Vr = run_rule(mk, kind, dec, coh, K, end, lag, L=L, S=S, cache=cache)
        lv = np.log(Vr[pts - start])
        g.append(float((lv[-1] - lv[0]) - (lb[-1] - lb[0])))
        if p < keep_series:
            series.append(np.diff(lv) - np.diff(lb))
    return np.array(g), series


def selftest(series, n_boot=2000):
    """False alarms of the centred bootstrap on pairs of random paths (true mean difference 0)."""
    ps = []
    for k in range(0, len(series) - 1, 2):
        x = series[k] - series[k + 1]
        ps.append(core.boot_p(x, 4, n_boot, seed=common.SEED + k)[0])
    ps = np.array(ps)
    return {'pairs': int(len(ps)), 'share_P_below_0.01': round(float((ps < 0.01).mean()), 3),
            'share_P_below_0.05': round(float((ps < 0.05).mean()), 3)}


def compare_other(mk, start, end):
    """Growth of the owner's other options between the trade start and the end (price only for SPY)."""
    d0, d1 = mk.dates[start], mk.dates[end]
    yrs = (d1 - d0).days / 365.25
    out = {'from': str(d0.date()), 'to': str(d1.date()), 'years': round(yrs, 2)}
    s = market('stocks')
    i0, i1 = s.dates.searchsorted(d0), min(s.dates.searchsorted(d1, side='right') - 1, s.T - 1)
    out['SPY_price'] = round(float(s.spy[i1] / s.spy[i0]), 4)
    c = market('coins')
    for sym in ('BTCUSDT', 'SOLUSDT'):
        j = c.names.index(sym)
        k0, k1 = c.dates.searchsorted(d0), c.dates.searchsorted(d1, side='right') - 1
        px = pd.Series(c.px[:, j]).ffill().values
        out[sym] = round(float(px[k1] / px[k0]), 4) if np.isfinite(px[k0]) else None  # SOL: from Aug 2020
    out['SOL_staked_5pct'] = round(out['SOLUSDT'] * 1.05 ** yrs, 4) if out['SOLUSDT'] else None
    wk = pd.date_range(d0, d1, freq='7D')
    out['T_bills'] = round(float(np.prod(1 + tbill_weekly(wk.append(pd.DatetimeIndex([d1])).unique()))), 4)
    out['usd_2000'] = {k: (round(2000 * v) if v is not None else None) for k, v in out.items() if k in
                       ('SPY_price', 'BTCUSDT', 'SOLUSDT', 'SOL_staked_5pct', 'T_bills')}
    return out


def cmd_score():
    frozen = json.loads((HERE / 'frozen.json').read_text())
    res = {}
    for test in TESTS:
        t0 = time.time()
        w, K = frozen[test]['window'], frozen[test]['hold']
        st, x, ctx = evaluate(test, 'scored', w, K)
        mk, kind, dec, coh, _, end, lag, V, B, start, pts, cache = ctx
        p_c, p_pct = core.boot_p(x, 4)
        rule_g = float(np.log(V[pts[-1] - start] / V[0]) - np.log(B[pts[-1] - start] / B[0]))
        g, series = random_paths(ctx, N_RANDOM, common.SEED + len(test), keep_series=400 if test in (
            'T1', 'T5_stocks') else 0)
        pos = float(((g >= rule_g).sum() + 1) / (len(g) + 1))
        a = ALPHA[test]
        st.update({
            'window': w, 'hold': K, 'alpha': a, 'boot_p_centred': p_c, 'boot_p_percentile': p_pct,
            'boot_p_centred_blocks': {b: core.boot_p(x, b)[0] for b in (2, 8, 13)},
            'rule_log_growth_minus_bench': round(rule_g, 4),
            'random_null': {'paths': int(len(g)), 'median_log_growth_minus_bench': round(float(np.median(g)), 4),
                            'p05': round(float(np.quantile(g, 0.05)), 4), 'p95': round(float(np.quantile(g, 0.95)),
                                                                                         4),
                            'uncentred_position': round(pos, 4)},
        })
        st['passes'] = bool(x.mean() > 0 and p_c < a and pos < a)
        if series:
            st['selftest'] = selftest(series)
        # Context, no verdict.
        ctxs = {}
        s2, x2, _ = evaluate(test, 'scored', w, K, cost_mult=2.0)
        ctxs['costs_doubled'] = {'excess_log_per_year': s2['excess_log_per_year'],
                                 'boot_p_centred': core.boot_p(x2, 4)[0]}
        other_lag = 0 if mk.name == 'stocks' else 1
        s3, x3, _ = evaluate(test, 'scored', w, K, lag=other_lag)
        ctxs['lag_' + str(other_lag)] = {'excess_log_per_year': s3['excess_log_per_year'],
                                         'boot_p_centred': core.boot_p(x3, 4)[0]}
        if test == 'T1':
            s4, x4, _ = evaluate(test, 'scored', w, K, top=5)
            ctxs['practical_top5'] = dict(s4, boot_p_centred=core.boot_p(x4, 4)[0])
        if kind in ('up', 'down'):
            s5, x5, _ = evaluate(test, 'scored', w, K, normal_volume=True)
            ctxs['same_move_normal_volume'] = {'excess_log_per_year': s5['excess_log_per_year'],
                                               'growth_per_year': s5['growth_per_year'],
                                               'cohort_size_when_active': s5['cohort_size_when_active'],
                                               'share_of_decisions_active': s5['share_of_decisions_active'],
                                               'boot_p_centred': core.boot_p(x5, 4)[0]}
        # Against holding SPY (stocks) or BTC (coins), long-only rules only.
        if kind != 'paper_ls':
            if mk.name == 'stocks':
                ref = mk.spy[start:end + 1] / mk.spy[start]
            else:
                ref = pd.Series(mk.px[start:end + 1, mk.names.index('BTCUSDT')]).ffill().values
                ref = ref / ref[0]
            sx, xx = stats(mk, V, ref, start, pts)
            ctxs['vs_' + ('SPY' if mk.name == 'stocks' else 'BTC')] = {
                'excess_log_per_year': sx['excess_log_per_year'], 'ref_growth_per_year': sx['bench_growth_per_year'],
                'boot_p_centred': core.boot_p(xx, 4)[0]}
        st['context'] = ctxs
        st['others_same_dates'] = compare_other(mk, start, end)
        res[test] = st
        print(test, w, K, st['excess_log_per_year'], round(p_c, 4), round(pos, 4), st['passes'],
              f'{time.time() - t0:.0f}s', flush=True)
        (HERE / 'results_scored.json').write_text(json.dumps(res, indent=1, default=float) + '\n')


# ---------------------------------------------------------------------------------------------------------------
# Relation tables (descriptive)


def fwd_excess(mk, a, h, elig_rows):
    """Forward log return from the close of day a over h days, minus the mean over the eligible names."""
    f = mk.lpx_frozen[a + h] - mk.lpx_frozen[a]
    f = np.where(elig_rows, f, np.nan)
    with np.errstate(invalid='ignore'):
        m = np.nanmean(f, axis=-1, keepdims=True) if f.ndim > 1 else np.nanmean(f)
    return f - m


def load_json(name):
    p = HERE / name
    return json.loads(p.read_text()) if p.exists() else {}


def cmd_relation(period, markets=('stocks', 'coins')):
    out = load_json(f'relation_{period}.json')
    import warnings
    warnings.simplefilter('ignore', RuntimeWarning)
    for mname in markets:
        mk = market(mname)
        lag = core.LAG[mname]
        H = HORIZONS[mname]
        nb = 10 if mname == 'stocks' else 5
        dec, end = decisions(mk, period, 'paper_long', lag)
        tabs = {}
        for window in ('day', 'week'):
            acc = {g: {h: [[] for _ in range(nb)] for h in H} for g in ('all', 'normal_return')}
            pac = {h: {c: [] for c in ('high', 'normal', 'low')} for h in H}
            top_beats = {h: [] for h in H}
            for t in dec:
                a = t + lag
                el = core.tradable(mk, t, lag)
                high, low, normal, S = cls(mk, t, window)
                el = el & np.isfinite(S)
                for h in H:
                    if a + h > end:
                        continue
                    fx = fwd_excess(mk, a, h, el)
                    for g, m in (('all', el), ('normal_return', el & normal)):
                        idx = np.where(m & np.isfinite(fx))[0]
                        if len(idx) < 3 * nb:
                            continue
                        b = (S[idx].argsort().argsort() * nb) // len(idx)
                        means = [fx[idx[b == k]].mean() for k in range(nb)]
                        for k in range(nb):
                            acc[g][h][k].append(means[k])
                        if g == 'normal_return':
                            top_beats[h].append(means[-1] > means[0])
                    for c, m in (('high', el & normal & high), ('normal', el & normal & ~high & ~low),
                                 ('low', el & normal & low)):
                        v = fx[m & np.isfinite(fx)]
                        if len(v):
                            pac[h][c].append(v.mean())
            tabs[window] = {
                'buckets_by_shock': {g: {str(h): [round(float(np.mean(acc[g][h][k])) * 100, 3) if acc[g][h][k]
                                                  else None for k in range(nb)] for h in H} for g in acc},
                'decisions': {str(h): len(acc['all'][h][0]) for h in H},
                'share_top_beats_bottom_normal_return': {str(h): round(float(np.mean(top_beats[h])), 3)
                                                         if top_beats[h] else None for h in H},
                'paper_classes_normal_return': {str(h): {c: [round(float(np.mean(v)) * 100, 3) if v else None,
                                                             len(v)] for c, v in pac[h].items()} for h in H},
            }
        # Beginner's events: the day's move by the volume ratio.
        first, last = period_bounds(mk, period)
        days = np.arange(max(first, 70), last + 1 - lag)
        zb = [(-np.inf, -2), (-2, -1), (-1, 1), (1, 2), (2, np.inf)]
        rb = [(0, 1), (1, 2), (2, np.inf)]
        ev = {}
        for h in H:
            ok_days = days[days + lag + h <= last]
            el = np.array([core.tradable(mk, t, lag) for t in ok_days])
            z, r = mk.z[ok_days], mk.ratio[ok_days]
            el &= np.isfinite(z) & np.isfinite(r)
            f = mk.lpx_frozen[ok_days + lag + h] - mk.lpx_frozen[ok_days + lag]
            f = np.where(el, f, np.nan)
            fx = f - np.nanmean(f, axis=1, keepdims=True)
            tab = {}
            for zl, zh in zb:
                for rl, rh in rb:
                    m = el & (z >= zl) & (z < zh) & (r >= rl) & (r < rh) & np.isfinite(fx)
                    v = fx[m]
                    tab[f'z[{zl},{zh}) ratio[{rl},{rh})'] = [round(float(v.mean()) * 100, 3) if len(v) else None,
                                                             int(len(v))]
            ev[str(h)] = tab
        tabs['events_move_by_volume'] = ev
        out[mname] = tabs
        print(mname, 'done', flush=True)
    (HERE / f'relation_{period}.json').write_text(json.dumps(out, indent=1) + '\n')


def cmd_diagnose():
    """Context for T1 (no verdict): before-cost results and the cost of the holding structure itself, both periods.
    Each line: log growth per year minus the stock index fund."""
    frozen = json.loads((HERE / 'frozen.json').read_text())
    w, K = frozen['T1']['window'], frozen['T1']['hold']
    mk = market('stocks')
    out = {'window': w, 'hold_weeks': K}
    for period in ('fit', 'scored'):
        dec, end = decisions(mk, period, 'paper_long', 1)
        coh = build(mk, 'paper_long', dec, 1, w)
        start = int(dec[0]) + 1
        yrs = (mk.dates[end] - mk.dates[start]).days / 365.25
        F = mk.fund[start:end + 1] / mk.fund[start]
        pool = [np.concatenate(p) for p in coh['pools']]
        rows = {}
        for label, L, cm in (('all eligible names, same holding structure, no costs', coh['basket'], 0.0),
                             ('all eligible names, same holding structure, with costs', coh['basket'], 1.0),
                             ('all normal-volume normal-return names, no costs', pool, 0.0),
                             ('T1 picks, no costs', coh['L'], 0.0),
                             ('T1 picks, with costs', coh['L'], 1.0)):
            V = core.run(mk, dec, L, K, start, end, 'fund', baskets=coh['basket'], lag=1, cost_mult=cm)
            rows[label] = round(float((np.log(V[-1]) - np.log(F[-1])) / yrs), 4)
        out[period] = rows
    (HERE / 'diagnostics.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'relation':
        cmd_relation(sys.argv[2], *([sys.argv[3:]] if len(sys.argv) > 3 else []))
    elif cmd == 'fit':
        cmd_fit(*([sys.argv[2:]] if len(sys.argv) > 2 else []))
    elif cmd == 'score':
        cmd_score()
    elif cmd == 'diagnose':
        cmd_diagnose()
