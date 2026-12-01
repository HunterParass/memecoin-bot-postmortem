"""The test (PLAN.md sections 4-8). Usage: analysis.py fit | score

fit   : data cut at 2016-12-30 (nothing later is loaded). Both windows for T1, the window choice, T1-T4, placebos,
        window-level tables, date accuracy, long-short. Writes train_results.json and frozen.json.
score : the full data, the frozen window, T1-T4 on 2017-01-03 .. the last day, once. Writes results.json.
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402

HERE = common.HERE
N_PLACEBO = 1000
TESTS = {'T1': ('all', 'EW', 'spy'), 'T2': ('all', 'VW', 'spy'), 'T3': ('highEV', 'EW', 'spy'),
         'T4': ('all', 'EW', 'tbill')}


def r4(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 4)


def era_of(p, idx):
    y = p['dates_ext'][np.minimum(idx, len(p['dates_ext']) - 1)].year.values
    out = np.full(len(idx), '', object)
    for name, a, b in core.ERAS:
        out[(y >= a) & (y <= b)] = name
    return out


def selection(p, a, b):
    """Windows of one size: all, the traded ones (eligible, not skipped), their EV and the high-EV flag."""
    w = core.forecast_windows(p, a, b)
    use = w['eligible'] & ~w['skipped']
    ev = core.expected_volume(p, w)
    high, ranked = core.high_ev(p, w, use, ev)
    return w, use, high, ranked


def hold(p, w, m):
    return core.runs_of(w['j'][m], w['start'][m], w['end'][m], p)


def build_W(p, H, wt, lo=0):
    """Target weights for days lo..T-1 (rows before lo are not needed for the period being scored)."""
    if wt == 'EW':
        return core.weights(H[lo:])
    rj, rs, re_ = core.runs_from_H(H)
    return core.weights(H[lo:], core.size_matrix(p, rj, rs, re_)[lo:])


def port_from(p, W, lo, idle, cost_mult, R=None):
    """core.portfolio on days lo..T-1, padded back to full length (zeros before lo)."""
    v = dict(p)
    for k in ('Rspy', 'tb', 'cost'):
        v[k] = p[k][lo:]
    v['R'] = (p['R'] if R is None else R)[lo:]
    out = core.portfolio(v, W, idle, cost_mult)
    return {k: np.r_[np.zeros(lo), x] if x.ndim == 1 else x for k, x in out.items()}


def evaluate(p, net, s0, s1):
    """Monthly statistics of one daily net-return series against SPY over days s0..s1."""
    ms = core.monthly(p, net, s0, s1)
    mb = core.monthly(p, p['Rspy'], s0, s1)
    rf = core.monthly(p, p['tb'], s0, s1)
    return ms, mb, rf


def run_test(p, H, wt, idle, s0, s1, X, rng, n_placebo=N_PLACEBO, cost_mult=1.0, R=None, label=''):
    t0 = time.time()
    lo = max(s0 - 1, 0)
    W = build_W(p, H, wt, lo)
    port = port_from(p, W, lo, idle, cost_mult, R)
    net = port['net']
    ms, mb, rf = evaluate(p, net, s0, s1)
    d = p['dates'][s0:s1 + 1]
    yrs = (d[-1] - d[0]).days / 365.25
    sl = slice(s0, s1 + 1)
    out = {'months': len(ms), 'mean_month': r4(ms.mean()), 'spy_mean_month': r4(mb.mean()),
           'diff_month': r4(ms.mean() - mb.mean()), 'sharpe': r4(core.sharpe(ms, rf)),
           'spy_sharpe': r4(core.sharpe(mb, rf)), 'perf': core.perf(net[sl], d),
           'spy_perf': core.perf(p['Rspy'][sl], d),
           'gross_perf': core.perf(port['gross'][sl], d),
           'turnover_a_year': {'entry_exit': r4(port['to_entry_exit'][sl].sum() / yrs),
                               'rebalance': r4(port['to_rebalance'][sl].sum() / yrs),
                               'idle_spy': r4(port['to_idle'][sl].sum() / yrs)},
           'cost_a_year': r4(port['cost'][sl].sum() / yrs),
           'cost_entry_exit_a_year': r4(port['cost_entry_exit'][sl].sum() / yrs),
           'stocks_held': {'mean': r4(port['n'][sl].mean()), 'median': float(np.median(port['n'][sl])),
                           'max': int(port['n'][sl].max()), 'share_days_none': r4((port['n'][sl] == 0).mean()),
                           'share_days_20_plus': r4((port['n'][sl] >= 20).mean())},
           'idle_share_mean': r4(port['idle'][sl].mean())}
    ycol = p['divsrc']  # stocks with a Nasdaq dividend history (Amendment 4)
    Hs = W[s0 - lo:s1 + 1 - lo] > 0
    out['held_stock_days_with_dividend_history'] = r4(Hs[:, ycol].sum() / max(1, Hs.sum()))
    exd = p['exdiv'][sl][:, ycol]

    def exrate(Hh):
        return (exd & Hh[:, ycol]).sum() / max(1, Hh[:, ycol].sum())

    out['exdiv_share_of_held_days'] = r4(exrate(Hs))
    out.update({k: r4(v) if not isinstance(v, list) else [r4(x) for x in v]
                for k, v in core.boot_vs(ms, mb, rf, rng).items()})
    if n_placebo:
        pl = core.Placebo(p, H, X)
        keep = pl.re >= s0 - 1
        pl.rj, pl.rs, pl.re = pl.rj[keep], pl.rs[keep], pl.re[keep]
        pl.cand, pl.cnt, pl.has = pl.cand[keep], pl.cnt[keep], pl.has[keep]
        means, ends, sh, exr, nheld, left = [], [], [], [], [], 0
        for _ in range(n_placebo):
            pj, ps, pe = pl.draw(rng)
            left += pl.clashes_left
            Hp = core.runs_of(pj, ps, pe, p)
            Wp = build_W(p, Hp, wt, lo)
            pn = port_from(p, Wp, lo, idle, cost_mult, R)['net']
            m, _, _ = evaluate(p, pn, s0, s1)
            means.append(m.mean())
            sh.append(core.sharpe(m, rf))
            ends.append(np.prod(1 + pn[sl]))
            if len(exr) < 50:
                exr.append(exrate(Hp[sl]))
                nheld.append(Hp[sl].sum(1).mean())
        means, ends, sh = np.array(means), np.array(ends), np.array(sh)
        end_strat = np.prod(1 + net[sl])
        end_spy = np.prod(1 + p['Rspy'][sl])
        out['placebo'] = {'n': n_placebo, 'mean_month_avg': r4(means.mean()),
                          'mean_month_p5_p95': [r4(np.percentile(means, 5)), r4(np.percentile(means, 95))],
                          'P': r4((1 + (means >= ms.mean()).sum()) / (1 + n_placebo)),
                          'share_sharpe_at_least': r4((sh >= core.sharpe(ms, rf)).mean()),
                          'share_end_at_least_strategy': r4((ends >= end_strat).mean()),
                          'share_end_above_spy': r4((ends > end_spy).mean()),
                          'end_2000_median': round(float(2000 * np.median(ends)), 0),
                          'no_candidate_runs': int((~pl.has).sum()), 'runs': int(len(pl.rj)),
                          'clashes_left_total': int(left), 'stocks_held_mean_first50': r4(np.mean(nheld)),
                          'exdiv_share_of_held_days_first50': r4(np.mean(exr))}
    print(label, 'done in', round(time.time() - t0), 's', flush=True)
    return out, net, ms, mb, rf, port


def window_table(p, w, m, X, rng, eras_wanted, n_draw=20):
    """Per window: the stock's return over its window minus SPY's, before and after a round trip; and the same for
    random members (eligible on the buy day, not in their own window) on the same days. By era of E."""
    T = p['T']
    j, buy, end, start, E = w['j'][m], w['buy'][m], w['end'][m], w['start'][m], w['E'][m]
    ec = np.minimum(np.minimum(end, T - 1), p['last_raw'][j])
    ok = ec > buy
    j, buy, ec, start, E = j[ok], buy[ok], ec[ok], start[ok], E[ok]
    a = p['adj']
    g = a[ec, j] / a[buy, j] - 1
    spy = p['spy'][ec] / p['spy'][buy] - 1
    net = (1 - p['cost'][buy, j]) * (1 + g) * (1 - p['cost'][ec, j]) - 1
    era = era_of(p, E)
    pl = np.full(len(j), np.nan)
    if X is not None:
        CX = np.vstack([np.zeros((1, p['N']), np.int32), np.cumsum(X, axis=0, dtype=np.int32)])
        for c0 in range(0, len(j), 4000):
            sl = slice(c0, c0 + 4000)
            busy = (CX[ec[sl] + 1] - CX[np.maximum(start[sl], 0)]) > 0
            okc = p['elig'][buy[sl]] & ~busy
            okc[np.arange(okc.shape[0]), j[sl]] = False
            for k in range(okc.shape[0]):
                c = np.where(okc[k])[0]
                if len(c) == 0:
                    continue
                d = rng.choice(c, size=n_draw)
                kk = c0 + k
                e2 = np.minimum(ec[kk], p['last_raw'][d])
                gg = a[e2, d] / a[buy[kk], d] - 1
                nn = (1 - p['cost'][buy[kk], d]) * (1 + gg) * (1 - p['cost'][e2, d]) - 1
                sp2 = p['spy'][e2] / p['spy'][buy[kk]] - 1
                pl[kk] = np.nanmean(nn - sp2)
    out = {}
    for name in eras_wanted + ['all']:
        mm = (era == name) if name != 'all' else np.isin(era, eras_wanted)
        if not mm.any():
            continue
        out[name] = {'windows': int(mm.sum()), 'gross_minus_spy': r4(np.nanmean(g[mm] - spy[mm])),
                     'gross_minus_spy_median': r4(np.nanmedian(g[mm] - spy[mm])),
                     'net_minus_spy': r4(np.nanmean(net[mm] - spy[mm])),
                     'share_beat_spy_net': r4(np.nanmean((net[mm] - spy[mm]) > 0)),
                     'round_trip_cost': r4(np.nanmean(p['cost'][buy[mm], j[mm]] + p['cost'][ec[mm], j[mm]])),
                     'placebo_net_minus_spy': r4(np.nanmean(pl[mm])) if X is not None else None,
                     'net_minus_placebo': r4(np.nanmean((net[mm] - spy[mm]) - pl[mm])) if X is not None else None}
    return out


def accuracy(p, w, m, eras_wanted):
    era = era_of(p, w['E'])
    out = {}
    for name in eras_wanted + ['all']:
        mm = m & ((era == name) if name != 'all' else np.isin(era, eras_wanted)) & (w['E'] <= p['T'] - 1 - 20)
        nr = w['near'][mm]
        if not mm.any():
            continue
        out[name] = {'windows': int(mm.sum()), 'announcement_inside_window': r4(w['hit'][mm].mean()),
                     'same_day': r4(np.mean(nr == 0)), 'within_1': r4(np.mean(np.abs(nr) <= 1)),
                     'within_2': r4(np.mean(np.abs(nr) <= 2)), 'within_5': r4(np.mean(np.abs(nr) <= 5)),
                     'none_within_20': r4(np.mean(np.isnan(nr))),
                     'earlier_than_window': r4(np.mean(nr < -w['a'])), 'later_than_window': r4(np.mean(nr > w['b'])),
                     'median_actual_minus_expected': r4(np.nanmedian(nr))}
    return out


def long_short(p, H, s0, s1, eras_wanted):
    """Context: each day, equal-weighted in-window stocks minus all other eligible members (before costs)."""
    R, T = p['R'], p['T']
    el = np.zeros_like(H)
    el[1:] = p['elig'][:-1] & ~np.isnan(p['adj'][1:])
    non = el & ~H
    nA, nN = H.sum(1), non.sum(1)
    A = np.where(nA > 0, (R * H).sum(1) / np.maximum(nA, 1), np.nan)
    B = np.where(nN > 0, (R * non).sum(1) / np.maximum(nN, 1), np.nan)
    ls = A - B
    era = era_of(p, np.arange(T))
    out = {}
    for name in eras_wanted + ['all']:
        mm = ((era == name) if name != 'all' else np.isin(era, eras_wanted)) & ~np.isnan(ls)
        mm[:s0] = False
        mm[s1 + 1:] = False
        x = ls[mm]
        if len(x) == 0:
            continue
        out[name] = {'days': int(len(x)), 'mean_a_day': r4(x.mean()), 'a_year_252': r4(x.mean() * 252),
                     't_stat_days': r4(x.mean() / x.std(ddof=1) * np.sqrt(len(x))),
                     'announcers_a_day': r4(np.nanmean(A[mm])), 'others_a_day': r4(np.nanmean(B[mm]))}
    return out


def main(mode):
    rng_base = np.random.SeedSequence(common.SEED)
    rngs = [np.random.default_rng(s) for s in rng_base.spawn(20)]
    if mode == 'fit':
        p = core.load(end=core.FIT_END)
        s0 = int(p['dates'].searchsorted(np.datetime64('2005-01-03')))
        s1 = p['T'] - 1
        eras = ['2005-2008', '2009-2016']
        res = {'span': [str(p['dates'][s0].date()), str(p['dates'][s1].date())], 'windows': {}}
        sel = {}
        for k, (name, (a, b)) in enumerate(core.WINDOWS.items()):
            w, use, high, ranked = selection(p, a, b)
            X = core.own_window_matrix(p, a, b)
            sel[name] = (w, use, high, ranked, X)
            H = hold(p, w, use)
            r, *_ = run_test(p, H, 'EW', 'spy', s0, s1, X, rngs[k], label=f'fit T1 {name}')
            res['windows'][name] = {'T1': r, 'forecasts': int(len(w['j'])), 'traded': int(use.sum()),
                                    'skipped': int(w['skipped'].sum()),
                                    'not_eligible': int((~w['eligible'] & ~w['skipped']).sum())}
        cand = {n: (v['T1']['diff_month'], v['T1']['sharpe']) for n, v in res['windows'].items()}
        chosen = max(cand, key=lambda n: cand[n])
        res['chosen_window'] = chosen
        a, b = core.WINDOWS[chosen]
        w, use, high, ranked, X = sel[chosen]
        tests = {'T1': res['windows'][chosen]['T1']}
        for k, t in enumerate(['T2', 'T3', 'T4']):
            sub, wt, idle = TESTS[t]
            m = use & high if sub == 'highEV' else use
            r, *_ = run_test(p, hold(p, w, m), wt, idle, s0, s1, X, rngs[5 + k], label=f'fit {t}')
            tests[t] = r
        res['tests'] = tests
        res['highEV'] = {'ranked': int((use & ranked).sum()), 'high': int((use & high).sum())}
        res['window_table'] = {n: window_table(p, v[0], v[1], v[4], rngs[10], eras) for n, v in sel.items()}
        wh = core.forecast_windows(p, a, b, hindsight=True)
        res['window_table_hindsight'] = window_table(p, wh, wh['eligible'], None, rngs[11], eras)
        res['accuracy'] = {n: accuracy(p, v[0], v[1], eras) for n, v in sel.items()}
        res['accuracy_all_forecasts'] = accuracy(p, w, np.ones(len(w['j']), bool), eras)
        res['long_short'] = long_short(p, hold(p, w, use), s0, s1, eras)
        json.dump(res, open(HERE + 'train_results.json', 'w'), indent=1)
        json.dump({'chosen_window': chosen, 'rule': 'higher fitting-years mean monthly net return minus SPY of T1',
                   'fit_values': cand, 'tests': TESTS, 'bar_P': 0.0125}, open(HERE + 'frozen.json', 'w'), indent=1)
        print(json.dumps({n: v['T1'] for n, v in res['windows'].items()}, indent=1))
        print('chosen', chosen)
    else:
        fz = json.load(open(HERE + 'frozen.json'))
        p = core.load()
        s0 = int(p['dates'].searchsorted(np.datetime64(core.SCORE_START)))
        s1 = p['T'] - 1
        a, b = core.WINDOWS[fz['chosen_window']]
        eras_all = [e[0] for e in core.ERAS]
        eras = ['2017-2021', '2022-2026']
        w, use, high, ranked = selection(p, a, b)
        X = core.own_window_matrix(p, a, b)
        res = {'span': [str(p['dates'][s0].date()), str(p['dates'][s1].date())], 'window': fz['chosen_window'],
               'tests': {}, 'stress_costs_x2': {}}
        nets = {}
        for k, (t, (sub, wt, idle)) in enumerate(TESTS.items()):
            m = use & high if sub == 'highEV' else use
            H = hold(p, w, m)
            r, net, ms, mb, rf, port = run_test(p, H, wt, idle, s0, s1, X, rngs[12 + k], label=f'score {t}')
            r['passes'] = bool(r['diff_month'] > 0 and r['P_return'] < 0.0125 and r['sharpe'] > r['spy_sharpe'] and
                               r['P_sharpe'] < 0.0125 and r['placebo']['P'] < 0.0125)
            res['tests'][t] = r
            nets[t] = net
            st, *_ = run_test(p, H, wt, idle, s0, s1, X, rngs[16], n_placebo=0, cost_mult=2.0, label=f'stress {t}')
            res['stress_costs_x2'][t] = {k2: st[k2] for k2 in ('diff_month', 'sharpe', 'perf', 'P_return', 'P_sharpe')}
        # Amendment 4 robustness check: spin-off-like drops set to 0 (headline test, 200 placebos).
        st_t, st_j = core.spinoff_days(p)
        R0 = p['R'].copy()
        R0[st_t, st_j] = 0.0
        rr, *_ = run_test(p, hold(p, w, use), 'EW', 'spy', s0, s1, X, rngs[19], n_placebo=200, R=R0,
                          label='spin-off check')
        res['spinoff_check_T1'] = {'days_set_to_0_all_years': int(len(st_t)),
                                   'days_set_to_0_scored': int((st_t >= s0).sum()),
                                   **{k: rr[k] for k in ('diff_month', 'P_return', 'sharpe', 'P_sharpe', 'perf')},
                                   'placebo_P_200': rr['placebo']['P']}
        import prepare
        ys = prepare.load_yahoo('SPY')
        if ys is not None:
            ay = ys['adj'].reindex(p['dates']).ffill().values
            ry = np.r_[0.0, ay[1:] / ay[:-1] - 1]
            res['spy_total_return_yahoo'] = core.perf(ry[s0:s1 + 1], p['dates'][s0:s1 + 1])
        res['window_table'] = window_table(p, w, use, X, rngs[17], eras_all)
        wh = core.forecast_windows(p, a, b, hindsight=True)
        res['window_table_hindsight'] = window_table(p, wh, wh['eligible'], None, rngs[18], eras_all)
        res['accuracy'] = accuracy(p, w, use, eras_all)
        res['accuracy_all_forecasts'] = accuracy(p, w, np.ones(len(w['j']), bool), eras_all)
        s_fit = int(p['dates'].searchsorted(np.datetime64('2005-01-03')))
        res['long_short'] = long_short(p, hold(p, w, use), s_fit, s1, eras_all)
        res['highEV'] = {'ranked': int((use & ranked).sum()), 'high': int((use & high).sum())}
        d = p['dates'][s0:s1 + 1]
        res['tbill_perf'] = core.perf(p['tb'][s0:s1 + 1], d)
        yr = d.year.values
        res['by_year'] = {str(y): {t: r4(np.prod(1 + nets[t][s0:s1 + 1][yr == y]) - 1) for t in nets} |
                          {'SPY': r4(np.prod(1 + p['Rspy'][s0:s1 + 1][yr == y]) - 1)} for y in np.unique(yr)}
        json.dump(res, open(HERE + 'results.json', 'w'), indent=1)
        print(json.dumps({t: {k: v for k, v in r.items() if k in ('diff_month', 'P_return', 'sharpe', 'spy_sharpe',
                                                                     'P_sharpe', 'placebo', 'perf', 'passes')}
                          for t, r in res['tests'].items()}, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
