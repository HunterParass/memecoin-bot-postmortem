"""Step 5: the single scoring run (PLAN.md sections 3-8). Writes results.json.

Usage: nice -n 10 python -I score.py
Reads scratch panel.npz, bad_days.json (data rule) and yahoo/; the repo's events.csv.gz.
"""
import bisect
import csv
import datetime as dt
import gzip
import json
import os
import sys
import warnings

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

S = common.SCRATCH
SCORE_FROM = '2017-01-03'
DRYRUN = os.environ.get('DIVCAP_DRYRUN') == '1'
OUT = (S + 'dryrun_results.json') if DRYRUN else (common.HERE + 'results.json')
N_BOOT = 10000
TAXES = (0.15, 0.30)
ERAS = [('2017-2019', '2017-01-01', '2019-12-31'), ('2020-2022', '2020-01-01', '2022-12-31'),
        ('2023-Nov 2026', '2023-01-01', '2026-12-31'), ('T+1 era (since May 28, 2024)', '2024-05-28', '2026-12-31')]
YBINS = [('below 0.25%', 0, 0.0025), ('0.25-0.5%', 0.0025, 0.005), ('0.5-1%', 0.005, 0.01), ('1-2%', 0.01, 0.02),
         ('2% or more', 0.02, 1.0)]


# ---------------------------------------------------------------- arithmetic (tested in selftest.py)
def gross_return(buy, sell, div):
    return (sell + div) / buy - 1.0


def base_cost(size):
    return 0.0003 if size >= 500e6 else (0.0005 if size >= 100e6 else 0.0010)


def side_cost(size, move, mult=1.0):
    """Per-side cost: size tier + 0.02% slippage, all doubled on a day the total return was beyond +-4%."""
    c = base_cost(size) + 0.0002
    return mult * c * (2.0 if abs(move) > 0.04 else 1.0)


def block_idx(n_months, n_boot=N_BOOT, seed=common.SEED, block=3):
    rng = np.random.default_rng(seed)
    nb = -(-n_months // block)
    starts = rng.integers(0, max(1, n_months - block + 1), size=(n_boot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(n_boot, -1)[:, :n_months]
    return np.minimum(idx, n_months - 1)


def block_p(x, months, n_boot=N_BOOT, ci=False):
    """Share of month-block bootstrap means <= 0 (trades grouped by entry month index 0..M-1)."""
    x = np.asarray(x, float)
    months = np.asarray(months)
    M = int(months.max()) + 1
    s = np.bincount(months, weights=x, minlength=M)
    c = np.bincount(months, minlength=M).astype(float)
    idx = block_idx(M, n_boot)
    num, den = s[idx].sum(1), c[idx].sum(1)
    means = np.where(den > 0, num / np.maximum(den, 1), 0.0)
    p = float(np.mean(means <= 0))
    if ci:
        return p, [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]
    return p


def ratio_ci(num, den, months, n_boot=N_BOOT):
    months = np.asarray(months)
    M = int(months.max()) + 1
    a = np.bincount(months, weights=num, minlength=M)
    b = np.bincount(months, weights=den, minlength=M)
    idx = block_idx(M, n_boot)
    r = a[idx].sum(1) / b[idx].sum(1)
    return [float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))]


def sharpe(r, tb):
    e = np.asarray(r) - np.asarray(tb)
    return float(e.mean() / e.std(ddof=1) * np.sqrt(12)) if e.std(ddof=1) > 0 else float('nan')


def paired_p(rs, rb, tb, n_boot=N_BOOT):
    """P for mean(rs - rb) > 0 and for Sharpe(rs) - Sharpe(rb) > 0, month-block bootstrap of paired months."""
    rs, rb, tb = map(np.asarray, (rs, rb, tb))
    idx = block_idx(len(rs), n_boot)
    d = (rs - rb)[idx].mean(1)
    es, eb = (rs - tb)[idx], (rb - tb)[idx]
    sh = es.mean(1) / es.std(1, ddof=1) - eb.mean(1) / eb.std(1, ddof=1)
    return float(np.mean(d <= 0)), float(np.mean(sh <= 0))


def money(daily, start_value=2000.0):
    v = start_value * np.cumprod(1 + np.asarray(daily))
    peak = np.maximum.accumulate(np.concatenate([[start_value], v]))[1:]
    return v, float((v / peak - 1).min())


def monthly(days, daily):
    keys = [d[:7] for d in days]
    out, cur, acc = [], None, 1.0
    for k, r in zip(keys, daily):
        if k != cur:
            if cur is not None:
                out.append((cur, acc - 1))
            cur, acc = k, 1.0
        acc *= 1 + r
    out.append((cur, acc - 1))
    return out


# ---------------------------------------------------------------- data
class Panel:
    def __init__(self):
        z = np.load(S + 'panel.npz')
        self.days = [str(d) for d in z['days']]
        self.di = {d: i for i, d in enumerate(self.days)}
        self.syms = [str(s) for s in z['syms']]
        self.si = {s: k for k, s in enumerate(self.syms)}
        for k in ('O', 'C', 'V', 'A', 'MEM', 'spy_close', 'spy_open', 'spy_div', 'spy_tr', 'tb', 'tb_rate'):
            setattr(self, k, z[k])
        self.n = len(self.days)
        if DRYRUN:  # synthetic prices with the real calendar, events and gaps: tests the code, reads no outcome
            rng = np.random.default_rng(1)
            walk = 50 * np.exp(np.cumsum(rng.normal(0, 0.015, self.C.shape), axis=1))
            self.C = np.where(np.isfinite(self.C), walk, np.nan)
            self.O = np.where(np.isfinite(self.O), walk * (1 + rng.normal(0, 0.003, self.C.shape)), np.nan)
            self.spy_close = 300 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, self.n)))
            self.spy_open = self.spy_close * (1 + rng.normal(0, 0.002, self.n))
            self.spy_tr = np.concatenate([[np.nan], (self.spy_close[1:] + self.spy_div[1:]) / self.spy_close[:-1] - 1])
        self.spy_tr = np.nan_to_num(self.spy_tr)
        self.spy_cum = np.concatenate([[1.0], np.cumprod(1 + self.spy_tr[1:])])
        self.bad = np.zeros_like(self.C, dtype=bool)
        if os.path.exists(S + 'bad_days.json'):
            for s, ds in json.load(open(S + 'bad_days.json')).items():
                for d in ds:
                    if s in self.si and d in self.di:
                        self.bad[self.si[s], self.di[d]] = True
        self.badcum = np.concatenate([np.zeros((len(self.syms), 1)), np.cumsum(self.bad, axis=1)], axis=1)
        self.events = {}
        with gzip.open(common.HERE + 'events.csv.gz', 'rt') as f:
            for r in csv.DictReader(f):
                self.events.setdefault(r['symbol'], []).append(r)
        # dividends in price units per stock-day (only where the split factor is known)
        self.D = np.zeros_like(self.C)
        self.exday = np.zeros_like(self.C, dtype=bool)
        for s, evs in self.events.items():
            if s not in self.si:
                continue
            k = self.si[s]
            for e in evs:
                i = self.di.get(e['ex_date'])
                if i is None:
                    continue
                self.exday[k, i] = True
                if np.isfinite(self.A[k, i]):
                    self.D[k, i] += float(e['amount']) / self.A[k, i]
        prev = np.concatenate([np.full((len(self.syms), 1), np.nan), self.C[:, :-1]], axis=1)
        self.TR = (self.C + self.D) / prev - 1
        dv = self.C * self.V
        dv = np.where(np.isfinite(dv) & (dv > 0), dv, np.nan)
        self.size = np.full_like(self.C, np.nan)
        for k in range(len(self.syms)):
            win = np.lib.stride_tricks.sliding_window_view(dv[k], 63)[:-1]  # days i-63..i-1 for i = 63..n-1
            cnt = np.isfinite(win).sum(axis=1)
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                med = np.nanmedian(win, axis=1)
            self.size[k, 63:] = np.where(cnt >= 40, med, np.nan)
        self.exc = np.concatenate([np.zeros((len(self.syms), 1)), np.cumsum(self.exday, axis=1)], axis=1)

    def spy(self, i0, i1):
        """SPY total return from the close of day i0 to the close of day i1."""
        return self.spy_cum[i1] / self.spy_cum[i0] - 1

    def clean_bad(self, k, i0, i1):
        """No data-rule bad day in (i0, i1]."""
        return self.badcum[k, i1 + 1] - self.badcum[k, i0 + 1] == 0


def stock_events(P):
    """Every stock ex-date with its eligibility (PLAN.md section 3); one dict per event."""
    out = []
    counts = {}

    def drop(why):
        counts[why] = counts.get(why, 0) + 1

    for s, evs in P.events.items():
        if s not in P.si or evs[0]['kind'] != 'stock':
            continue
        k = P.si[s]
        for e in evs:
            drop('all')
            iE = P.di.get(e['ex_date'])
            if iE is None:
                drop('ex-date not a trading day or outside the data')
                continue
            iC = iE - 1
            if iC < 1 or iE >= P.n:
                drop('outside the data')
                continue
            if not P.MEM[k, iC]:
                drop('not an S&P 500 member on the cum day')
                continue
            if not (np.isfinite(P.C[k, iC - 1]) and np.isfinite(P.C[k, iC]) and np.isfinite(P.C[k, iE])):
                drop('missing close on C-1, C or E')
                continue
            if not e['declared'] or e['declared'] >= P.days[iC]:
                drop('not declared before the cum day')
                continue
            w = P.A[k, max(0, iE - 20):iE + 21]
            if not np.all(np.isfinite(w)) or np.ptp(w) > 0:
                drop('split factor unknown or changing within 20 days')
                continue
            if not np.isfinite(P.size[k, iC]):
                drop('fewer than 40 volume days before C')
                continue
            D = float(e['amount']) / P.A[k, iE]
            y = D / P.C[k, iC - 1]
            if not (0 < y <= 0.20):
                drop('yield above 20%')
                continue
            drop('eligible')
            out.append({'sym': s, 'k': k, 'iC': iC, 'iE': iE, 'D': D, 'y': y, 'ex': e['ex_date'],
                        'declared': e['declared'], 'size': float(P.size[k, iC])})
    return out, counts


def trade(P, ev, hold_after_ex, cost_mult=1.0):
    """Buy at the close of C, sell at the close of E + hold_after_ex. None if the exit is missing or a bad day."""
    k, iC = ev['k'], ev['iC']
    iX = ev['iE'] + hold_after_ex
    if iX >= P.n or not np.isfinite(P.C[k, iX]) or not P.clean_bad(k, iC, iX):
        return None
    g = gross_return(P.C[k, iC], P.C[k, iX], ev['D'])
    c_in = side_cost(ev['size'], np.nan_to_num(P.TR[k, iC]), cost_mult)
    c_out = side_cost(ev['size'], np.nan_to_num(P.TR[k, iX]), cost_mult)
    spy = P.spy(iC, iX)
    return {'gross': g, 'cost': c_in + c_out, 'net': g - c_in - c_out, 'spy': spy, 'iX': iX,
            'div_y': ev['D'] / P.C[k, iC]}


def null_draws(P, ev, H, rng, cost_mult=1.0):
    """20 random entries for the same stock within +-250 days, same hold H, no ex-date within 3 days of the window."""
    k, iC = ev['k'], ev['iC']
    lo, hi = max(64, iC - 250), min(P.n - 1 - H, iC + 250)
    cand = np.arange(lo, hi + 1)
    if len(cand) == 0:
        return None
    a = np.clip(cand - 3, 0, P.n)
    b = np.clip(cand + H + 4, 0, P.n)
    ok = (P.exc[k, b] - P.exc[k, a]) == 0
    ok &= np.isfinite(P.C[k, cand]) & np.isfinite(P.C[k, cand + H]) & np.isfinite(P.size[k, cand])
    ok &= (P.badcum[k, cand + H + 1] - P.badcum[k, cand + 1]) == 0
    cand = cand[ok]
    if len(cand) == 0:
        return None
    pick = rng.choice(cand, size=min(20, len(cand)), replace=False)
    g = P.C[k, pick + H] / P.C[k, pick] - 1
    cost = np.array([side_cost(P.size[k, e], np.nan_to_num(P.TR[k, e]), cost_mult) +
                     side_cost(P.size[k, e], np.nan_to_num(P.TR[k, e + H]), cost_mult) for e in pick])
    spy = P.spy_cum[pick + H] / P.spy_cum[pick] - 1
    net = g - cost
    return {'net': float(net.mean()), 'gross': float(g.mean()), 'madj': float((net - spy).mean()),
            'madj_gross': float((g - spy).mean()), 'n': len(pick)}


def summarize_trades(rows, months_of, label, extra=None):
    """Trade-level summary; rows have net, gross, spy, null (or None), div_y, month."""
    net = np.array([r['net'] for r in rows])
    gross = np.array([r['gross'] for r in rows])
    spy = np.array([r['spy'] for r in rows])
    mo = np.array([months_of[r['month']] for r in rows])
    out = {'label': label, 'trades': len(rows), 'mean_gross': float(gross.mean()), 'mean_net': float(net.mean()),
           'median_net': float(np.median(net)), 'win_share': float(np.mean(net > 0)),
           'mean_cost': float(np.mean(gross - net)), 'mean_div_yield': float(np.mean([r['div_y'] for r in rows])),
           'mean_excess_spy': float(np.mean(net - spy)), 'mean_spy_same_days': float(spy.mean())}
    out['p_net'], out['ci_net'] = block_p(net, mo, ci=True)
    out['p_excess_spy'] = block_p(net - spy, mo)
    has = np.array([r['null'] is not None for r in rows])
    if has.any():
        x = np.array([r['net'] - r['spy'] - r['null']['madj'] for r in rows if r['null'] is not None])
        xg = np.array([r['gross'] - r['spy'] - r['null']['madj_gross'] for r in rows if r['null'] is not None])
        out['trades_with_null'] = int(has.sum())
        out['mean_vs_null'] = float(x.mean())
        out['mean_vs_null_gross'] = float(xg.mean())
        out['null_mean_net'] = float(np.mean([r['null']['net'] for r in rows if r['null'] is not None]))
        out['p_vs_null'], out['ci_vs_null'] = block_p(x, mo[has], ci=True)
    for t in TAXES:
        nt = net - t * np.array([r['div_y'] for r in rows])
        out[f'mean_net_tax{int(t * 100)}'] = float(nt.mean())
        out[f'p_net_tax{int(t * 100)}'] = block_p(nt, mo)
    if extra:
        out.update(extra)
    return out


def sleeves(P, rows, H, i_start, tax=0.0):
    """$2,000 illustration (PLAN.md section 8.3): H equal sleeves, a free sleeve buys all trades entered that close."""
    by_entry = {}
    for r in rows:
        by_entry.setdefault(r['iC'], []).append(r)
    val = [2000.0 / H] * H
    busy = [None] * H  # (entry value after costs, trades, exit day)
    daily_total = []
    n_tr = 0
    prev_total = 2000.0
    for t in range(i_start + 1, P.n):
        for j in range(H):
            if busy[j] is None:
                val[j] *= 1 + P.tb[t]
        for j in range(H):
            if busy[j] is not None and busy[j][2] == t:
                v0, trs, _ = busy[j]
                val[j] = v0 * np.mean([1 + r['net'] - tax * r['div_y'] for r in trs])
                busy[j] = None
        todays = by_entry.get(t, [])
        if todays:
            for j in range(H):
                if busy[j] is None:
                    busy[j] = (val[j], todays, todays[0]['iX'])
                    n_tr += len(todays)
                    break
        # mark to market (busy sleeves at their trades' closes, entry cost already paid)
        total = 0.0
        for j in range(H):
            if busy[j] is None:
                total += val[j]
            else:
                v0, trs, _ = busy[j]
                m = []
                for r in trs:
                    c = P.C[r['k'], t] if np.isfinite(P.C[r['k'], t]) else P.C[r['k'], r['iC']]
                    d = r['D'] if t >= r['iE'] else 0.0
                    m.append((c + d) / P.C[r['k'], r['iC']] - r['cin'])
                total += v0 * float(np.mean(m))
        daily_total.append(total / prev_total - 1)
        prev_total = total
    return np.array(daily_total), n_tr


def v4_rotation(P, evs, i_start, cost_mult=1.0, tax=0.0):
    """V4: hold the 5 eligible stocks with the nearest upcoming ex-date; daily equal weights."""
    upcoming = sorted(evs, key=lambda e: e['iE'])
    ie_list = [e['iE'] for e in upcoming]
    held = []
    daily = []
    trades = 0
    missing = 0
    for t in range(i_start, P.n):
        # return over (t-1, t] of yesterday's holdings
        if t > i_start:
            rs = []
            for k in held:
                r = P.TR[k, t]
                if not np.isfinite(r):
                    missing += 1
                    r = 0.0
                rs.append(r - tax * P.D[k, t] / P.C[k, t - 1] if np.isfinite(P.C[k, t - 1]) else r)
            day_r = float(np.mean(rs)) if rs else P.tb[t]
        else:
            day_r = 0.0
        # today's target at the close
        cands = []
        for e in upcoming[bisect.bisect_right(ie_list, t):]:
            if e['iE'] > t + 30:
                break
            k = e['k']
            if not P.MEM[k, t] or e['declared'] >= P.days[t] or not np.isfinite(P.C[k, t - 1]) \
                    or not np.isfinite(P.C[k, t]) or not P.clean_bad(k, t, e['iE']):
                continue
            cands.append((e['iE'], -e['D'] / P.C[k, t - 1], e['sym'], k))
        cands.sort()
        target = []
        for c in cands:
            if c[3] not in target:
                target.append(c[3])
            if len(target) == 5:
                break
        cost = 0.0
        for k in set(target) - set(held):
            cost += 0.2 * side_cost(np.nan_to_num(P.size[k, t], nan=0.0), np.nan_to_num(P.TR[k, t]), cost_mult)
            trades += 1
        for k in set(held) - set(target):
            cost += 0.2 * side_cost(np.nan_to_num(P.size[k, t], nan=0.0), np.nan_to_num(P.TR[k, t]), cost_mult)
        daily.append(day_r - cost)
        held = target
    return np.array(daily), trades, missing


def etf_series(P, sym, cost_mult=1.0, tax=0.0):
    """V5 for one ETF: capture (buy C close, sell E close, T-bills otherwise) and hold, daily from SCORE start."""
    k = P.si[sym]
    evs = []
    for e in P.events.get(sym, []):
        iE = P.di.get(e['ex_date'])
        if iE is None or iE < 2:
            continue
        iC = iE - 1
        w = P.A[k, max(0, iE - 20):iE + 21]
        if not np.all(np.isfinite(w)) or np.ptp(w) > 0 or not np.isfinite(P.C[k, iC]) or not np.isfinite(P.C[k, iE]):
            continue
        evs.append((iC, iE, float(e['amount']) / P.A[k, iE]))
    cap = P.tb.copy()
    trades = []
    for iC, iE, D in evs:
        size = np.nan_to_num(P.size[k, iC], nan=0.0)
        g = gross_return(P.C[k, iC], P.C[k, iE], D)
        c = side_cost(size, np.nan_to_num(P.TR[k, iC]), cost_mult) + side_cost(size, np.nan_to_num(P.TR[k, iE]),
                                                                              cost_mult)
        cap[iE] = g - c - tax * D / P.C[k, iC]
        trades.append({'iC': iC, 'iE': iE, 'gross': g, 'net': g - c, 'spy': P.spy(iC, iE), 'D': D,
                       'div_y': D / P.C[k, iC], 'drop': (P.C[k, iC] - P.C[k, iE]) / D,
                       'drop_madj': (P.C[k, iC] * (1 + P.spy_tr[iE]) - P.C[k, iE]) / D})
    hold = np.nan_to_num((P.C[k] + P.D[k] * (1 - tax)) / np.concatenate([[np.nan], P.C[k, :-1]]) - 1)
    return cap, hold, trades


def drop_stats(rows, months_of):
    """Dividend-weighted drop ratios (sum of drops / sum of dividends, each over the cum close), raw and adjusted."""
    if not rows:
        return {'events': 0}
    y = np.array([r['yC'] for r in rows])
    out = {'events': len(rows)}
    mo = np.array([months_of[r['month']] for r in rows])
    for key in ('raw', 'madj', 'open', 'open_madj'):
        num = np.array([r['drop_' + key] for r in rows])
        out[key] = float(num.sum() / y.sum())
        out[key + '_ci'] = ratio_ci(num, y, mo) if len(set(mo)) > 3 else None
        out[key + '_median'] = float(np.median(num / y))
    out['gap_madj'] = out['madj'] - 1
    out['mean_yield'] = float(y.mean())
    return out


def drop_rows(P, evs):
    rows = []
    for e in evs:
        k, iC, iE = e['k'], e['iC'], e['iE']
        if not P.clean_bad(k, iC, iE) or not np.isfinite(P.O[k, iE]):
            continue
        c = P.C[k, iC]
        spy_open = (P.spy_open[iE] + P.spy_div[iE]) / P.spy_close[iC]
        rows.append({'ex': e['ex'], 'month': e['ex'][:7], 'yC': e['D'] / c, 'y': e['y'],
                     'drop_raw': (c - P.C[k, iE]) / c, 'drop_madj': (c * (1 + P.spy_tr[iE]) - P.C[k, iE]) / c,
                     'drop_open': (c - P.O[k, iE]) / c, 'drop_open_madj': (c * spy_open - P.O[k, iE]) / c})
    return rows


# ---------------------------------------------------------------- Yahoo sample (context, no verdict)
def yahoo_series(path):
    d = json.load(open(path))['chart']['result'][0]
    ts = d['timestamp']
    q = d['indicators']['quote'][0]
    days = [(dt.datetime.fromtimestamp(t, dt.timezone.utc) - dt.timedelta(hours=5)).date().isoformat() for t in ts]
    divs = {}
    for v in ((d.get('events') or {}).get('dividends') or {}).values():
        day = (dt.datetime.fromtimestamp(v['date'], dt.timezone.utc) - dt.timedelta(hours=5)).date().isoformat()
        divs[day] = divs.get(day, 0.0) + v['amount']
    splits = []
    for v in ((d.get('events') or {}).get('splits') or {}).values():
        day = (dt.datetime.fromtimestamp(v['date'], dt.timezone.utc) - dt.timedelta(hours=5)).date().isoformat()
        splits.append((day, v['numerator'] / v['denominator']))
    f = lambda a: np.array([np.nan if x is None else x for x in a], float)  # noqa: E731
    return days, f(q['open']), f(q['close']), f(q['volume']), divs, sorted(splits)


def yahoo_sample(P, months_all):
    out = {'nyse': {}, 'etfs': {}}
    sample = json.load(open(common.HERE + 'yahoo_sample.json'))['nyse_sample']
    sd, so, sc, _, sdiv, _ = yahoo_series(S + 'yahoo/SPY.json')
    sidx = {d: i for i, d in enumerate(sd)}
    spy_tr = np.full(len(sd), 0.0)
    for i in range(1, len(sd)):
        spy_tr[i] = (sc[i] + sdiv.get(sd[i], 0.0)) / sc[i - 1] - 1
    spy_cum = np.cumprod(1 + spy_tr)
    rows_all, trades = [], {'V1': [], 'V2': []}
    for sym in sample:
        p = S + f'yahoo/{sym}.json'
        if not os.path.exists(p):
            continue
        days, o, c, v, divs, _ = yahoo_series(p)
        di = {d: i for i, d in enumerate(days)}
        dv = c * v
        for e, D in divs.items():
            iE = di.get(e)
            if iE is None or iE < 64 or e < '2001-02-01':
                continue
            iC = iE - 1
            if not (np.isfinite(c[iC - 1]) and np.isfinite(c[iC]) and np.isfinite(c[iE]) and np.isfinite(o[iE])):
                continue
            w = dv[iC - 63:iC]
            w = w[np.isfinite(w) & (w > 0)]
            y = D / c[iC - 1]
            if len(w) < 40 or not (0 < y <= 0.2) or days[iC] not in sidx or e not in sidx:
                continue
            size = float(np.median(w))
            j0, j1 = sidx[days[iC]], sidx[e]
            m = spy_tr[j1]
            sopen = (so[j1] + sdiv.get(e, 0.0)) / sc[j0]
            rows_all.append({'ex': e, 'month': e[:7], 'yC': D / c[iC], 'y': y, 'drop_raw': (c[iC] - c[iE]) / c[iC],
                             'drop_madj': (c[iC] * (1 + m) - c[iE]) / c[iC],
                             'drop_open': (c[iC] - o[iE]) / c[iC], 'drop_open_madj': (c[iC] * sopen - o[iE]) / c[iC]})
            if SCORE_FROM <= days[iC] and e <= '2026-11-27':
                g = gross_return(c[iC], c[iE], D)
                cost = side_cost(size, (c[iC] / c[iC - 1] - 1)) + side_cost(size, g)
                row = {'net': g - cost, 'gross': g, 'spy': spy_cum[j1] / spy_cum[j0] - 1, 'null': None,
                       'div_y': D / c[iC], 'month': days[iC][:7]}
                trades['V1'].append(row)
                if y > 0.01:
                    trades['V2'].append(row)
    months_y = {m: i for i, m in enumerate(sorted({r['month'] for r in rows_all}))}
    for name, a, b in [('2001-2008', '2001-02-01', '2008-12-31'), ('2009-2016', '2009-01-01', '2016-12-31'),
                       ('2017-Nov 2026', '2017-01-01', '2026-12-31')]:
        rr = [r for r in rows_all if a <= r['ex'] <= b]
        out['nyse'][name] = drop_stats(rr, months_y)
    for name, lo, hi in YBINS:
        rr = [r for r in rows_all if r['ex'] >= '2017-01-01' and lo <= r['y'] < hi]
        out['nyse']['2017-2026 yield ' + name] = drop_stats(rr, months_y)
    for vname, rows in trades.items():
        if rows:
            out['nyse'][vname + ' 2017-2026'] = summarize_trades(rows, months_all, vname + ' NYSE sample')
    out['nyse']['symbols'] = [s for s in sample if os.path.exists(S + f'yahoo/{s}.json')]
    # income ETFs from Yahoo: capture vs hold, months from Jan 2017 (or launch)
    for sym in common.YAHOO_ETFS:
        p = S + f'yahoo/{sym}.json'
        if not os.path.exists(p):
            continue
        days, o, c, v, divs, _ = yahoo_series(p)
        di = {d: i for i, d in enumerate(days)}
        i0 = next((i for i, d in enumerate(days) if d >= '2016-12-30' and np.isfinite(c[i])), None)
        if i0 is None:
            continue
        dv = c * v
        tb_map = {d: P.tb[i] for i, d in enumerate(P.days)}
        cap = np.array([tb_map.get(days[i], 0.0) for i in range(len(days))])
        hold = np.zeros(len(days))
        hold[1:] = (c[1:] + np.array([divs.get(d, 0.0) for d in days[1:]])) / c[:-1] - 1
        drops, nets = [], []
        for e, D in divs.items():
            iE = di.get(e)
            if iE is None or iE <= i0 + 1 or not np.isfinite(c[iE]) or not np.isfinite(c[iE - 1]):
                continue
            iC = iE - 1
            w = dv[max(0, iC - 63):iC]
            w = w[np.isfinite(w) & (w > 0)]
            size = float(np.median(w)) if len(w) else 0.0
            g = gross_return(c[iC], c[iE], D)
            cost = side_cost(size, c[iC] / c[iC - 1] - 1) + side_cost(size, g)
            cap[iE] = g - cost
            nets.append(g - cost)
            drops.append(((c[iC] - c[iE]) / D))
        sel = [i for i in range(i0 + 1, len(days)) if days[i] <= '2026-11-27']
        dd = [days[i] for i in sel]
        cm = monthly(dd, np.nan_to_num(cap[sel]))
        hm = monthly(dd, np.nan_to_num(hold[sel]))
        vc, _ = money(np.nan_to_num(cap[sel]))
        vh, _ = money(np.nan_to_num(hold[sel]))
        out['etfs'][sym] = {'from': dd[0], 'captures': len(nets), 'mean_net_capture': float(np.mean(nets)),
                            'median_drop_ratio': float(np.median(drops)),
                            'capture_2000': float(vc[-1]), 'hold_2000': float(vh[-1]), 'months': len(cm),
                            'capture_month_mean': float(np.mean([x for _, x in cm])),
                            'hold_month_mean': float(np.mean([x for _, x in hm]))}
    return out


# ---------------------------------------------------------------- main
def main():
    P = Panel()
    i_score = P.di[SCORE_FROM]
    i_start = i_score - 1  # the close of Dec 30, 2016
    res = {'span': [P.days[0], P.days[-1]], 'score_from': SCORE_FROM}
    evs, counts = stock_events(P)
    res['event_counts'] = counts
    for e in evs:
        e['month'] = P.days[e['iC']][:7]
    months_sc = sorted({P.days[i][:7] for i in range(i_score, P.n)})
    months_of = {m: i for i, m in enumerate(months_sc)}
    sc = [e for e in evs if e['iC'] >= i_score]
    fit = [e for e in evs if e['iC'] < i_score]
    res['eligible_events'] = {'scored': len(sc), 'dec_2016': len(fit), 'companies': len({e['sym'] for e in sc})}

    # ---- drop gap
    rows = drop_rows(P, sc)
    dg = {'all scored': drop_stats(rows, months_of)}
    for name, a, b in ERAS:
        dg[name] = drop_stats([r for r in rows if a <= r['ex'] <= b], months_of)
    for name, lo, hi in YBINS:
        dg['yield ' + name] = drop_stats([r for r in rows if lo <= r['y'] < hi], months_of)
    res['drop_gap'] = dg

    # ---- V1-V3
    rng = np.random.default_rng(common.SEED)
    nulls = {}
    for H in (1, 6):
        for e in evs:
            nulls[(H, e['sym'], e['iC'])] = null_draws(P, e, H, rng)
    variants = {'V1': (lambda e: True, 0, 1), 'V2': (lambda e: e['y'] > 0.01, 0, 1), 'V3': (lambda e: True, 5, 6)}
    res['variants'] = {}
    res['by_year'] = {}
    res['stress'] = {}
    res['money'] = {}
    spy_daily = P.spy_tr[i_start + 1:]
    tb_daily = P.tb[i_start + 1:]
    days_sc = P.days[i_start + 1:]
    spy_m = monthly(days_sc, spy_daily)
    tb_m = monthly(days_sc, tb_daily)
    for name, (cond, hx, H) in variants.items():
        for period, pool in (('scored', sc), ('dec_2016', fit)):
            rows_v = []
            for e in pool:
                if not cond(e):
                    continue
                t = trade(P, e, hx)
                if t is None:
                    continue
                t.update({'null': nulls.get((H, e['sym'], e['iC'])), 'month': e['month'], 'iC': e['iC'],
                          'iE': e['iE'], 'k': e['k'], 'D': e['D'], 'sym': e['sym'], 'size': e['size']})
                t['cin'] = side_cost(e['size'], np.nan_to_num(P.TR[e['k'], e['iC']]))
                rows_v.append(t)
            if not rows_v:
                continue
            if period == 'dec_2016':
                res['variants'][name + ' Dec 2016'] = {'trades': len(rows_v),
                                                       'mean_net': float(np.mean([r['net'] for r in rows_v])),
                                                       'mean_gross': float(np.mean([r['gross'] for r in rows_v]))}
                continue
            yrs = sorted({P.days[r['iC']][:4] for r in rows_v})
            s = summarize_trades(rows_v, months_of, name, {'trades_per_year': len(rows_v) / (len(months_sc) / 12),
                                                          'companies': len({r['sym'] for r in rows_v})})
            s['passes'] = bool(s['mean_net'] > 0 and s['p_net'] < 0.01 and s.get('mean_vs_null', -1) > 0
                               and s.get('p_vs_null', 1) < 0.01)
            res['variants'][name] = s
            res['by_year'][name] = {y: {'trades': sum(1 for r in rows_v if P.days[r['iC']][:4] == y),
                                        'mean_net': float(np.mean([r['net'] for r in rows_v
                                                                   if P.days[r['iC']][:4] == y])),
                                        'mean_gross': float(np.mean([r['gross'] for r in rows_v
                                                                     if P.days[r['iC']][:4] == y]))} for y in yrs}
            # by yield size (context)
            res['variants'][name]['by_yield'] = {}
            for bn, lo, hi in YBINS:
                rr = [r for r in rows_v if lo <= r['div_y'] < hi]
                if rr:
                    res['variants'][name]['by_yield'][bn] = {'trades': len(rr),
                                                             'mean_gross': float(np.mean([r['gross'] for r in rr])),
                                                             'mean_net': float(np.mean([r['net'] for r in rr]))}
            # stress: costs doubled
            rows2 = [trade(P, r, hx, cost_mult=2.0)['net'] for r in rows_v]
            res['stress'][name] = {'mean_net_costs_doubled': float(np.mean(rows2)),
                                   'mean_gross_zero_cost': s['mean_gross']}
            # money
            for tax in (0.0,) + TAXES:
                daily, n_tr = sleeves(P, rows_v, H, i_start, tax=tax)
                v, mdd = money(daily)
                mm = monthly(days_sc, daily)
                res['money'][f'{name} tax{int(tax * 100)}'] = {
                    'final': float(v[-1]), 'cagr': float((v[-1] / 2000) ** (252 / len(daily)) - 1),
                    'sharpe': sharpe([x for _, x in mm], [x for _, x in tb_m]), 'max_drawdown': mdd,
                    'trades': n_tr, 'trades_per_year': n_tr / (len(daily) / 252)}

    # ---- context: V1 but selling at the ex-date's open (no verdict)
    ro = []
    for e in sc:
        k, iC, iE = e['k'], e['iC'], e['iE']
        if not np.isfinite(P.O[k, iE]) or not P.clean_bad(k, iC, iE):
            continue
        g = gross_return(P.C[k, iC], P.O[k, iE], e['D'])
        c = side_cost(e['size'], np.nan_to_num(P.TR[k, iC])) + side_cost(e['size'], g)
        ro.append((g, g - c, months_of[e['month']]))
    ro = np.array(ro)
    res['V1_sell_at_open'] = {'trades': len(ro), 'mean_gross': float(ro[:, 0].mean()),
                              'mean_net': float(ro[:, 1].mean()),
                              'p_net': block_p(ro[:, 1], ro[:, 2].astype(int))}

    # ---- SPY and T-bills
    for tax in (0.0,) + TAXES:
        sd = np.nan_to_num((P.spy_close[i_start + 1:] + (1 - tax) * P.spy_div[i_start + 1:]) /
                           P.spy_close[i_start:-1] - 1)
        v, mdd = money(sd)
        mm = monthly(days_sc, sd)
        res['money'][f'SPY tax{int(tax * 100)}'] = {'final': float(v[-1]),
                                                   'cagr': float((v[-1] / 2000) ** (252 / len(sd)) - 1),
                                                   'sharpe': sharpe([x for _, x in mm], [x for _, x in tb_m]),
                                                   'max_drawdown': mdd}
    v, mdd = money(tb_daily)
    res['money']['T-bills'] = {'final': float(v[-1]), 'cagr': float((v[-1] / 2000) ** (252 / len(tb_daily)) - 1),
                               'max_drawdown': mdd}

    # ---- V4
    res['V4'] = {}
    for label, cm, tax in (('base', 1.0, 0.0), ('costs doubled', 2.0, 0.0), ('zero cost', 0.0, 0.0),
                           ('tax15', 1.0, 0.15), ('tax30', 1.0, 0.30)):
        d4, n4, miss = v4_rotation(P, evs, i_start, cost_mult=cm, tax=tax)
        first = d4[0]  # the cost of the first buys at the close of Dec 30, 2016
        d4 = d4[1:].copy()
        d4[0] = (1 + first) * (1 + d4[0]) - 1
        v, mdd = money(d4)
        m4 = monthly(days_sc, d4)
        rs = np.array([x for _, x in m4])
        rb = np.array([x for _, x in spy_m])
        tbm = np.array([x for _, x in tb_m])
        out = {'final': float(v[-1]), 'cagr': float((v[-1] / 2000) ** (252 / len(d4)) - 1),
               'sharpe': sharpe(rs, tbm), 'sharpe_spy': sharpe(rb, tbm), 'max_drawdown': mdd,
               'mean_month': float(rs.mean()), 'mean_month_spy': float(rb.mean()), 'buys': n4,
               'buys_per_year': n4 / (len(d4) / 252), 'missing_price_days': miss}
        if label == 'base':
            out['p_return'], out['p_sharpe'] = paired_p(rs, rb, tbm)
            out['passes'] = bool(rs.mean() > rb.mean() and out['sharpe'] > out['sharpe_spy'] and
                                 out['p_return'] < 0.01 and out['p_sharpe'] < 0.01)
            out['by_year'] = {}
            for y in sorted({m[:4] for m, _ in m4}):
                ys = np.prod([1 + x for m, x in m4 if m[:4] == y]) - 1
                yb = np.prod([1 + x for m, x in spy_m if m[:4] == y]) - 1
                out['by_year'][y] = {'v4': float(ys), 'spy': float(yb)}
        res['V4'][label] = out

    # ---- V5
    res['V5'] = {'per_etf': {}}
    etfs = [s for s in common.ETFS_V5 if s in P.si]
    for label, cm, tax in (('base', 1.0, 0.0), ('costs doubled', 2.0, 0.0), ('tax15', 1.0, 0.15),
                           ('tax30', 1.0, 0.30)):
        caps, holds = [], []
        for sym in etfs:
            cap, hold, trs = etf_series(P, sym, cost_mult=cm, tax=tax)
            c_m = monthly(days_sc, cap[i_start + 1:])
            h_m = monthly(days_sc, hold[i_start + 1:])
            caps.append([x for _, x in c_m])
            holds.append([x for _, x in h_m])
            if label == 'base':
                tsc = [t for t in trs if t['iC'] >= i_score]
                vc, mc = money(cap[i_start + 1:])
                vh, mh = money(hold[i_start + 1:])
                res['V5']['per_etf'][sym] = {
                    'captures': len(tsc), 'mean_gross': float(np.mean([t['gross'] for t in tsc])),
                    'mean_net': float(np.mean([t['net'] for t in tsc])),
                    'mean_div_yield': float(np.mean([t['div_y'] for t in tsc])),
                    'drop_ratio': float(np.sum([t['drop'] * t['div_y'] for t in tsc]) /
                                        np.sum([t['div_y'] for t in tsc])),
                    'drop_ratio_madj': float(np.sum([t['drop_madj'] * t['div_y'] for t in tsc]) /
                                             np.sum([t['div_y'] for t in tsc])),
                    'capture_2000': float(vc[-1]), 'hold_2000': float(vh[-1]),
                    'capture_maxdd': mc, 'hold_maxdd': mh}
        rc = np.mean(np.array(caps), axis=0)
        rh = np.mean(np.array(holds), axis=0)
        rb = np.array([x for _, x in spy_m])
        tbm = np.array([x for _, x in tb_m])
        vc = 2000 * np.cumprod(1 + rc)
        vh = 2000 * np.cumprod(1 + rh)
        out = {'capture_final': float(vc[-1]), 'hold_final': float(vh[-1]),
               'capture_cagr': float((vc[-1] / 2000) ** (12 / len(rc)) - 1),
               'hold_cagr': float((vh[-1] / 2000) ** (12 / len(rh)) - 1),
               'sharpe_capture': sharpe(rc, tbm), 'sharpe_hold': sharpe(rh, tbm), 'sharpe_spy': sharpe(rb, tbm),
               'mean_month_capture': float(rc.mean()), 'mean_month_hold': float(rh.mean()),
               'mean_month_spy': float(rb.mean()),
               'maxdd_capture': float((vc / np.maximum.accumulate(np.concatenate([[2000], vc]))[1:] - 1).min()),
               'maxdd_hold': float((vh / np.maximum.accumulate(np.concatenate([[2000], vh]))[1:] - 1).min())}
        if label == 'base':
            out['p_return_vs_hold'], out['p_sharpe_vs_hold'] = paired_p(rc, rh, tbm)
            out['p_return_vs_spy'], out['p_sharpe_vs_spy'] = paired_p(rc, rb, tbm)
            out['passes'] = bool(rc.mean() > rh.mean() and rc.mean() > rb.mean() and
                                 out['sharpe_capture'] > out['sharpe_hold'] and out['sharpe_capture'] > out[
                                     'sharpe_spy'] and max(out['p_return_vs_hold'], out['p_sharpe_vs_hold'],
                                                           out['p_return_vs_spy'], out['p_sharpe_vs_spy']) < 0.01)
        res['V5'][label] = out
    res['V5']['etfs'] = etfs

    # the Yahoo sample (context, no verdict) is computed by context.py once its slow downloads finish
    res['k'] = 5
    res['alpha'] = 0.01
    res['passed'] = [v for v in ('V1', 'V2', 'V3') if res['variants'].get(v, {}).get('passes')] + \
        (['V4'] if res['V4']['base'].get('passes') else []) + (['V5'] if res['V5']['base'].get('passes') else [])
    json.dump(res, open(OUT, 'w'), indent=1, default=float)
    print('passed:', res['passed'])


if __name__ == '__main__':
    main()
