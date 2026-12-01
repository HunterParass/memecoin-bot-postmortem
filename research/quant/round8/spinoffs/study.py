"""Load everything once and run the variants for one period (PLAN.md sections 4-9).

Used by fit.py (period 'fit') and score.py (period 'scored'). Reads matched.csv, pool.csv, the raw prices in the
scratch folder and the EDGAR records (for 8-K item 2.01 dates)."""
import csv
import datetime as dt
import glob
import json

import numpy as np

import common
import core

VARIANTS = {  # name: (entry offset from day 1, hold in trading days, small only)
    'T1': (19, 252, False),
    'T2': (0, 252, False),
    'T3': (19, 504, False),
    'T4': (19, 252, True),
    'C6': (19, 126, False),  # context: 6-month hold, no verdict
}
BENCH = ('SPY', 'IWM', 'IJH')
NNEAR = 20


def plus(d, n):
    return (dt.date.fromisoformat(d) + dt.timedelta(days=n)).isoformat()


class Data:
    def __init__(self, cost_mult=1.0):
        self.cal = cal = core.Calendar()
        self.cost_mult = cost_mult
        self.bench = {}
        for b in BENCH + ('CSD',):
            s = core.on_calendar(cal, b)
            self.bench[b], _ = core.fix_series(s['close'], s['vol'])
        self.tbill = self._tbill()
        self.events = self._events()
        self.pool = self._pool()

    # --- T-bills: 13-week coupon-equivalent rate, accrued by calendar days ---
    def _tbill(self):
        rates = {}
        for p in sorted(glob.glob(common.S + 'treasury/*.csv')):
            for r in csv.DictReader(open(p)):
                v = r.get('13 WEEKS COUPON EQUIVALENT') or r.get('13 WEEKS BANK DISCOUNT')
                if v and v.strip() not in ('', 'N/A'):
                    m, d, y = r['Date'].split('/')
                    rates[f'{y}-{m}-{d}'] = float(v)
        keys = sorted(rates)
        out = np.zeros(self.cal.n)
        j = 0
        for i in range(1, self.cal.n):
            d = self.cal.dates[i]
            while j + 1 < len(keys) and keys[j + 1] < d:
                j += 1
            days = (dt.date.fromisoformat(d) - dt.date.fromisoformat(self.cal.dates[i - 1])).days
            out[i] = rates[keys[j]] / 100 * days / 365
        return out

    def _events(self):
        cal = self.cal
        spy = self.bench['SPY']
        ev = []
        for r in csv.DictReader(open(common.HERE + 'matched.csv')):
            if not r['ticker']:
                continue
            s = core.on_calendar(cal, r['ticker'])
            c, fixes = core.fix_series(s['close'], s['vol'])
            d1 = cal.idx.get(r['day1'])
            if d1 is None or np.isnan(c[d1]):
                continue
            ok = np.nonzero(~np.isnan(c))[0]
            last = int(ok[-1])
            # own distributions: a >20% fall, >20 points below SPY, with an 8-K item 2.01 within 3 trading days;
            # the filer's own separation 8-K (within 30 trading days of day 1) does not count (Amendment 4)
            d201 = [x for x in self._items_201(r['cik']) if x > cal.dates[min(d1 + 30, cal.n - 1)]]
            own = []
            for t in range(d1 + 1, last + 1):
                if np.isnan(c[t]) or np.isnan(c[t - 1]):
                    continue
                rt = c[t] / c[t - 1] - 1
                if rt < -0.2 and rt - (spy[t] / spy[t - 1] - 1) < -0.2:
                    lo, hi = cal.dates[max(t - 3, 0)], cal.dates[min(t + 3, cal.n - 1)]
                    if any(lo <= x <= hi for x in d201):
                        c[t:] *= c[t - 1] / c[t]
                        own.append(str(cal.dates[t]))
            dv = core.dollar_vol(c, s['vol'])
            ev.append({'cik': r['cik'], 'name': r['name'], 'ticker': r['ticker'], 'period': r['period'],
                       'd1': d1, 'last': last, 'close': c, 'open': s['open'], 'dv': dv,
                       'end_state': r['end_state'], 'end_date': r['end_date'], 'fixes': fixes, 'own': own,
                       'size20': core.median_dv(dv, d1 + 19, start=d1) if d1 + 19 <= last else np.nan})
        # T4's trailing-median size cut (PLAN.md section 4)
        for e in ev:
            if np.isnan(e['size20']):
                e['small'] = None
                continue
            D = cal.dates[e['d1'] + 19]
            lo = plus(D, -1095)
            prior = [o['size20'] for o in ev if not np.isnan(o['size20']) and lo <= cal.dates[o['d1'] + 19] < D]
            e['small'] = (e['size20'] < np.median(prior)) if len(prior) >= 10 else None
        return ev

    def _items_201(self, cik):
        rec = json.load(open(common.raw('subs', cik + '.json')))
        return [r[0] for r in rec['filings'] if r[1].startswith('8-K') and '2.01' in (r[2] or '')]

    def _pool(self):
        cal = self.cal
        out = []
        for r in csv.DictReader(open(common.HERE + 'pool.csv')):
            s = core.on_calendar(cal, r['symbol'])
            if s is None:
                continue
            c, fixes = core.fix_series(s['close'], s['vol'])
            ok = np.nonzero(~np.isnan(c))[0]
            if len(ok) < 300:
                continue
            dv = core.dollar_vol(c, s['vol'])
            out.append({'sym': r['symbol'], 'close': c, 'dv': dv, 'size20': core.rolling_median_dv(dv),
                        'first': int(ok[0]), 'last': int(ok[-1]), 'fixes': fixes})
        return out


def build_positions(D, period, var):
    """Positions for one variant and period: dicts with e, x, cin, cout (None = marked), pieces."""
    cal = D.cal
    off, hold, small = VARIANTS[var]
    benches = [D.bench[b] for b in BENCH]
    pos = []
    for ev in D.events:
        if ev['period'] != period:
            continue
        if small and not ev['small']:
            continue
        e = ev['d1'] + off
        if e > ev['last'] or np.isnan(ev['close'][e]):
            continue
        c = ev['close'].copy()
        planned = e + hold
        full = planned <= cal.n - 1
        if planned <= ev['last']:
            x, sold = planned, True
        elif ev['last'] < cal.n - 1:  # series ended inside the hold: sold at the last close
            x, sold = ev['last'], True
            ed = ev['end_date']
            if ev['end_state'] in ('bankrupt', 'other delisting') and ed:
                k = cal.first_on_or_after(ed)
                if k is not None and k - x <= 10:
                    c[x] *= 0.7
        else:
            x, sold = cal.n - 1, False
        cin = core.side_cost(c, ev['dv'], e, first=ev['d1'], mult=D.cost_mult, start=ev['d1'])
        cout = core.side_cost(c, ev['dv'], x, first=ev['d1'], mult=D.cost_mult, start=ev['d1']) if sold else None
        pcs = core.position_months(cal, c, e, x, cin, cout, benches)
        if not pcs:
            continue
        net = c[x] / c[e] * (1 - cin) * (1 - (cout or 0)) - 1
        pos.append({'ev': ev, 'c': c, 'e': e, 'x': x, 'sold': sold, 'full': full, 'cin': cin,
                    'cout': cout, 'pieces': pcs, 'net': net, 'size': core.median_dv(ev['dv'], e, start=ev['d1']),
                    'bench_same': [b[x] / b[e] - 1 for b in benches]})
    return pos


def null_pieces(D, p):
    """The NNEAR pool stocks nearest in log size on the entry day; their month pieces over the same days."""
    cal = D.cal
    e, x = p['e'], p['x']
    cands = []
    for q in D.pool:
        if q['first'] > e - 252 or q['last'] < e or np.isnan(q['close'][e]):
            continue
        s = q['size20'][e]
        if np.isnan(s) or s <= 0:
            continue
        cands.append((abs(np.log(s) - np.log(p['size'])), q))
    cands.sort(key=lambda t: t[0])
    out = []
    for _, q in cands[:NNEAR]:
        c = q['close']
        xx = min(x, q['last'])
        cin = core.side_cost(c, q['dv'], e, mult=D.cost_mult, m=q['size20'][e])
        cout = core.side_cost(c, q['dv'], xx, mult=D.cost_mult, m=q['size20'][xx]) if p['sold'] or xx < x else None
        pcs = core.position_months(cal, c, e, xx, cin, cout, [])
        out.append({m: r for m, r, _ in pcs})
    return out


def null_matrix(D, pos):
    """Per position: (its months, candidates x months matrix of null net returns)."""
    out = []
    for p in pos:
        np_ = null_pieces(D, p)
        if not np_:
            out.append(None)
            continue
        ms = [m for m, _, _ in p['pieces']]
        # a candidate missing a month (its series ended) gets 0 that month
        R = np.nan_to_num(np.array([[d.get(m, np.nan) for m in ms] for d in np_]))
        out.append((ms, R))
    return out


def null_draws(D, mats, months_used, reps=1000, seed=common.SEED, plant=0.0, pick=None):
    """Mean monthly net return of `reps` portfolios drawing one candidate per position at random (or the
    candidates in `pick`, one row per rep), with `plant` added to every piece (self-test only)."""
    rng = np.random.default_rng(seed)
    nm = len(D.cal.months)
    S = np.zeros((reps, nm))
    N = np.zeros(nm)
    for j, mt in enumerate(mats):
        if mt is None:
            continue
        ms, R = mt
        k = rng.integers(0, len(R), size=reps) if pick is None else pick[:, j] % len(R)
        S[:, ms] += R[k, :] + plant
        N[ms] += 1
    with np.errstate(invalid='ignore', divide='ignore'):
        P = S / N
    return P[:, months_used].mean(axis=1), P


def run_null(D, pos, months_used, reps=1000, seed=common.SEED):
    return null_draws(D, null_matrix(D, pos), months_used, reps=reps, seed=seed)


def summarize(D, period, var, null=True, blocks=(6, 3, 12)):
    cal = D.cal
    pos = build_positions(D, period, var)
    res = {'variant': var, 'period': period, 'positions': len(pos)}
    if not pos:
        return res, pos
    nm = len(cal.months)
    R, B, N = core.monthly_portfolio(cal, [p['pieces'] for p in pos], nm)
    first_m = min(cal.month_of[p['e']] for p in pos)
    last_m = nm - 1 if period == 'scored' else max(cal.month_of[p['x']] for p in pos)
    span = np.arange(first_m, last_m + 1)
    used = span[N[span] > 0]
    res['months'] = int(len(span))
    res['months_with_positions'] = int(len(used))
    res['first_month'] = str(cal.months[first_m])
    res['last_month'] = str(cal.months[last_m])
    res['open_positions_mean'] = float(N[span].mean())
    res['open_positions_max'] = int(N[span].max())
    res['mean_month'] = float(np.mean(R[used]))
    for j, b in enumerate(BENCH):
        X = R[used] - B[j, used]
        res[f'bench_mean_month_{b}'] = float(np.mean(B[j, used]))
        for bl in blocks:
            p, pu, obs = core.block_boot(X, block=bl)
            res[f'excess_{b}_b{bl}'] = {'mean': obs, 'P': p, 'P_uncentred': pu, 'P_bar': max(p, pu)}
        res[f'excess_{b}'] = res[f'excess_{b}_b6']
    # per trade (full holds only)
    full = [p for p in pos if p['full']]
    res['trades_full'] = len(full)
    if full:
        net = np.array([p['net'] for p in full])
        spy = np.array([p['bench_same'][0] for p in full])
        iwm = np.array([p['bench_same'][1] for p in full])
        res['trade_mean'] = float(net.mean())
        res['trade_median'] = float(np.median(net))
        res['trade_spy_mean'] = float(spy.mean())
        res['trade_iwm_mean'] = float(iwm.mean())
        res['trade_share_beat_spy'] = float(np.mean(net > spy))
        res['trade_share_up'] = float(np.mean(net > 0))
        res['trade_worst'] = float(net.min())
        res['trade_best'] = float(net.max())
        res['cost_round_trip_mean'] = float(np.mean([p['cin'] + (p['cout'] or 0) for p in full]))
    years = max((cal.month_of[max(p['e'] for p in pos)] - first_m + 1) / 12, 1 / 12)
    res['entries_per_year'] = len(pos) / years
    # monthly portfolio growth (T-bills in empty months) and drawdown
    tb_m = np.array([np.prod(1 + D.tbill[cal.month_of == m]) - 1 for m in range(nm)])
    path = np.where(N[span] > 0, R[span], tb_m[span])
    res['growth_monthly_portfolio'] = core.growth(path)
    res['max_drawdown'] = core.max_drawdown(path)
    for j, b in enumerate(BENCH):
        res[f'growth_{b}_same_months'] = core.growth(np.where(N[span] > 0, B[j, span], tb_m[span]))
    if null:
        nmeans, _ = run_null(D, pos, used)
        obs = res['mean_month']
        res['null'] = {'mean_of_null_means': float(nmeans.mean()), 'P_uncentred': float((1 + np.sum(nmeans >= obs))
                                                                                       / (1 + len(nmeans))),
                       'share_null_above_spy': float(np.mean(nmeans >= np.mean(B[0, used]))),
                       'reps': int(len(nmeans))}
    res['passes'] = bool(res['excess_SPY']['mean'] > 0 and res['excess_SPY']['P_bar'] < 0.01
                         and res['excess_IWM']['mean'] > 0 and res['excess_IWM']['P_bar'] < 0.01
                         and null and res['null']['P_uncentred'] < 0.01)
    res['_R'] = R
    res['_N'] = N
    res['_span'] = span
    return res, pos


def path_table(D, period):
    """Average path from the day-1 close (PLAN.md section 9.2)."""
    out = {}
    ev = [e for e in D.events if e['period'] == period]
    for k in (20, 63, 126, 252, 504):
        r, s, w = [], [], []
        for e in ev:
            t = e['d1'] + (k - 1 if k == 20 else k)
            if t > e['last'] or t >= D.cal.n or np.isnan(e['close'][t]):
                continue
            g = e['close'][t] / e['close'][e['d1']] - 1
            r.append(g)
            s.append(D.bench['SPY'][t] / D.bench['SPY'][e['d1']] - 1)
            w.append(D.bench['IWM'][t] / D.bench['IWM'][e['d1']] - 1)
        r, s, w = map(np.array, (r, s, w))
        if len(r):
            out[f'day{k}'] = {'n': int(len(r)), 'mean': float(r.mean()), 'median': float(np.median(r)),
                              'spy_mean': float(s.mean()), 'minus_spy_mean': float((r - s).mean()),
                              'minus_spy_median': float(np.median(r - s)), 'share_ahead_spy': float(np.mean(r > s)),
                              'minus_iwm_mean': float((r - w).mean()), 'share_ahead_iwm': float(np.mean(r > w))}
    oc = []
    for e in ev:
        o = e['open'][e['d1']]
        if o and not np.isnan(o) and o > 0:
            oc.append(e['close'][e['d1']] / o - 1)
    if oc:
        out['day1_open_to_close'] = {'n': len(oc), 'mean': float(np.mean(oc)), 'median': float(np.median(oc)),
                                     'share_up': float(np.mean(np.array(oc) > 0))}
    return out


def account_bh(D, pos, M, start_m, end_m=None, amount=2000.0):
    """Buy-and-hold account: each new position gets value/M (or the cash left); cash earns T-bills."""
    cal = D.cal
    start = cal.month_end[start_m - 1] if start_m > 0 else 0
    pos = sorted(pos, key=lambda p: p['e'])
    cash, held, k = amount, [], 0
    n_open = []
    for t in range(start + 1, cal.n):
        cash *= 1 + D.tbill[t]
        # exits at today's close
        keep = []
        for h in held:
            if h['x'] == t and h['sold']:
                cash += h['amt'] * core_last(h['c'], t, h['e']) / h['c'][h['e']] * (1 - h['cout'])
            else:
                keep.append(h)
        held = keep
        while k < len(pos) and pos[k]['e'] < t:
            k += 1
        while k < len(pos) and pos[k]['e'] == t:
            p = pos[k]
            val = cash + sum(h['amt'] * core_last(h['c'], t, h['e']) / h['c'][h['e']] for h in held)
            amt = min(val / M, cash)
            if amt > 0:
                cash -= amt
                held.append({'amt': amt * (1 - p['cin']), 'e': p['e'], 'x': p['x'], 'sold': p['sold'],
                             'cout': p['cout'] or 0, 'c': p['c']})
            k += 1
        n_open.append(len(held))
    final = cash + sum(h['amt'] * core_last(h['c'], cal.n - 1, h['e']) / h['c'][h['e']] for h in held)
    return float(final), float(np.mean(n_open)), int(np.max(n_open))


def core_last(c, t, lo):
    i = core.last_valid(c, t, lo)
    return c[i]
