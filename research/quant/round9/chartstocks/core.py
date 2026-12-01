"""Trades, the calendar-time portfolio, the random-entry nulls and the statistics (PLAN.md sections 4-9)."""
import numpy as np
from scipy import stats

import patterns as PT

H_GRID = [1, 3, 5, 10]
TESTS = {
    'T1': {'label': 'Head-and-shoulders family', 'pats': ['HS', 'IHS'], 'etf': False},
    'T2': {'label': 'Double tops and bottoms', 'pats': ['DTOP', 'DBOT'], 'etf': False},
    'T3': {'label': 'Triangle and rectangle breakouts', 'pats': ['TTOP', 'TBOT', 'RTOP', 'RBOT'], 'etf': False},
    'T4': {'label': 'All ten pooled (S&P 500)', 'pats': list(PT.NAMES), 'etf': False},
    'T5': {'label': 'All ten on SPY, QQQ, IWM', 'pats': list(PT.NAMES), 'etf': True},
}
FIXED_DIR = {'HS': -1, 'DTOP': -1, 'BTOP': -1, 'IHS': 1, 'DBOT': 1, 'BBOT': 1}
BREAKOUT = {'TTOP', 'TBOT', 'RTOP', 'RBOT'}
BREAKOUT_DAYS = 10
BORROW = 0.005 / 252          # short borrow fee a day
ETF_COST = 0.0002
BLOCK, N_BOOT, N_NULL = 20, 10000, 1000


class Panel:
    """Arrays shared by every function. px: T x N filled closes; real, member: T x N; is_etf: N; tbill: T (daily)."""

    def __init__(self, dates, px, real, member, med63, is_etf, tbill):
        self.dates = np.asarray(dates).astype('datetime64[D]')
        self.px, self.real, self.member = px, real, member
        self.med63, self.is_etf, self.tbill = med63, np.asarray(is_etf, bool), tbill
        self.T, self.N = px.shape
        R = np.zeros_like(px)
        with np.errstate(invalid='ignore', divide='ignore'):
            R[1:] = px[1:] / px[:-1] - 1
        R[~np.isfinite(R)] = 0.0
        self.R = R
        fin = np.isfinite(px)
        self.last = np.where(fin.any(0), self.T - 1 - np.argmax(fin[::-1], 0), -1)
        st = ~self.is_etf
        held = np.zeros_like(member)
        held[1:] = member[:-1] & real[:-1] & fin[1:]
        held[:, ~st] = False
        self.held_ew = held
        n = held.sum(1)
        self.ew = np.where(n > 0, (R * held).sum(1) / np.maximum(n, 1), 0.0)
        etf = self.is_etf
        self.etf_bench = R[:, etf].mean(1) if etf.any() else np.zeros(self.T)
        ent = np.zeros_like(member)
        ent[1:] = member[:-1] & real[1:]
        ent[:, etf] = real[:, etf]
        self.enterable = ent
        self.years = self.dates.astype('datetime64[Y]').astype(int) + 1970

    def idx(self, day):
        return int(np.searchsorted(self.dates, np.datetime64(day)))

    def cost(self, j, t, mult=1.0):
        """Per-side cost of trading column j at the close of day t (arrays)."""
        j, t = np.asarray(j), np.asarray(t)
        med = self.med63[t, j]
        c = np.where(med >= 5e8, 0.0005, np.where(med >= 1e8, 0.0007, 0.0012))
        c = np.where(np.abs(self.R[t, j]) > 0.04, 2 * c, c)
        c = np.where(self.is_etf[j], ETF_COST, c)
        return c * mult


def signals(P, det, test, H, e_lo, end):
    """The trades a test takes: arrays (j, e, x, s, pat). Entries in [e_lo, end]; exits truncated at end."""
    cfg = TESTS[test]
    want = np.isin(det['pat'], [PT.NAMES.index(p) for p in cfg['pats']])
    want &= P.is_etf[det['col']] == cfg['etf']
    rows = []
    px, real = P.px, P.real
    for i in np.where(want)[0]:
        j, D, k = int(det['col'][i]), int(det['D'][i]), int(det['pat'][i])
        name = PT.NAMES[k]
        if name in BREAKOUT:
            up, lo = det['up'][i], det['lo'][i]
            s = 0
            for b in range(D, min(D + BREAKOUT_DAYS, end) + 1):
                if not real[b, j]:
                    continue
                if px[b, j] > up:
                    s = 1
                elif px[b, j] < lo:
                    s = -1
                if s:
                    break
            if not s:
                continue
            e = b + 1
        else:
            s, e = FIXED_DIR[name], D + 1
        if e < e_lo or e > end or not real[e, j]:
            continue
        x = min(e + H, end, int(P.last[j]))
        if x <= e:
            continue
        rows.append((j, e, x, s, k))
    if not rows:
        return {k: np.zeros(0, int) for k in 'jexsp'}
    a = np.array(sorted(rows, key=lambda r: (r[0], r[1], r[4])))
    keep = np.zeros(len(a), bool)
    last_exit = {}
    for n, (j, e, x, s, k) in enumerate(a):
        if e > last_exit.get(j, -1):
            keep[n] = True
            last_exit[j] = x
    a = a[keep]
    return {'j': a[:, 0], 'e': a[:, 1], 'x': a[:, 2], 's': a[:, 3], 'p': a[:, 4]}


def portfolio(P, tr, e_lo, end, cost_mult=1.0, detail=False):
    """Daily returns of the calendar-time portfolio over days e_lo+1 .. end (equal weight across open trades)."""
    n = end - e_lo
    j, e, x, s = tr['j'], tr['e'], tr['x'], tr['s']
    if len(j) == 0:
        r = P.tbill[e_lo + 1:end + 1].copy()
        return (r, {'open': np.zeros(n), 'cost': np.zeros(n)}) if detail else r
    ln = x - e
    tot = int(ln.sum())
    first = np.cumsum(ln) - ln
    off = np.arange(tot) - np.repeat(first, ln)
    tt = np.repeat(e, ln) + 1 + off
    jj = np.repeat(j, ln)
    ss = np.repeat(s, ln)
    val = ss * P.R[tt, jj] - (ss < 0) * BORROW
    ce = P.cost(j, e, cost_mult)
    cx = P.cost(j, x, cost_mult)
    cst = np.zeros(tot)
    cst[first] += ce
    cst[first + ln - 1] += cx
    val = val - cst
    k = tt - (e_lo + 1)
    sums = np.bincount(k, weights=val, minlength=n)
    cnt = np.bincount(k, minlength=n)
    r = np.where(cnt > 0, sums / np.maximum(cnt, 1), P.tbill[e_lo + 1:end + 1])
    if detail:
        cday = np.bincount(k, weights=cst, minlength=n) / np.maximum(cnt, 1)
        return r, {'open': cnt, 'cost': cday}
    return r


def trade_returns(P, tr, cost_mult=1.0):
    """Net return of each trade (compounded price move in the trade's direction, minus costs and borrow)."""
    j, e, x, s = tr['j'], tr['e'], tr['x'], tr['s']
    g = P.px[x, j] / P.px[e, j] - 1
    net = s * g - P.cost(j, e, cost_mult) - P.cost(j, x, cost_mult) - (s < 0) * BORROW * (x - e)
    return net


def logmean(r):
    return float(np.mean(np.log1p(r)))


def summary(r, tb, bench=None):
    """Growth, $2,000, Sharpe (vs T-bills), worst drawdown of a daily return series."""
    lg = np.log1p(r)
    eq = np.exp(np.cumsum(lg))
    dd = float((eq / np.maximum.accumulate(eq) - 1).min())
    ex = r - tb
    out = {'growth_a_year': float(np.exp(lg.mean() * 252) - 1), 'usd_2000_became': float(2000 * eq[-1]),
           'sharpe': float(ex.mean() / ex.std() * np.sqrt(252)) if ex.std() > 0 else 0.0, 'worst_drawdown': dd,
           'days': int(len(r))}
    if bench is not None:
        out['gap_log_a_year'] = float((lg - np.log1p(bench)).mean() * 252)
    return out


def block_boot(diff, seed, n_boot=N_BOOT, block=BLOCK):
    """Moving-block bootstrap of the mean of a daily series. Returns (P share <= 0, null-centred P)."""
    diff = np.asarray(diff, float)
    n = len(diff)
    nb = int(np.ceil(n / block))
    cs = np.concatenate([[0.0], np.cumsum(diff)])
    bsum = cs[block:] - cs[:-block]
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, len(bsum), size=(n_boot, nb))
    means = bsum[starts].sum(1) / (nb * block)
    m = diff.mean()
    return float((means <= 0).mean()), float(((means - m) >= m).mean())


def _pools(keys, mask_rows):
    """Concatenated pools of candidate indices for each key; returns (start, length, flat)."""
    flat, start, length, cache = [], [], [], {}
    pos = 0
    for k in keys:
        if k not in cache:
            c = mask_rows(k)
            cache[k] = (pos, len(c))
            flat.append(c)
            pos += len(c)
        s, ln = cache[k]
        start.append(s)
        length.append(ln)
    return np.array(start), np.array(length), (np.concatenate(flat) if flat else np.zeros(0, int))


def null_same_stock(P, tr, H, e_lo, end, n_paths=N_NULL, seed=0, cost_mult=1.0):
    """Random-entry null (the bar): same stock, direction, holding; random enterable day of the same calendar year."""
    j, e = tr['j'], tr['e']
    if len(j) == 0:
        return np.zeros(n_paths)
    yrs = P.years[e]
    keys = list(zip(j.tolist(), yrs.tolist()))

    def rows(k):
        jj, y = k
        t = np.where(P.enterable[:, jj] & (P.years == y))[0]
        t = t[(t >= e_lo) & (t <= end) & (np.minimum(t + H, np.minimum(end, P.last[jj])) > t)]
        return t
    st, ln, flat = _pools(keys, rows)
    ok = ln > 0
    rng = np.random.default_rng(seed)
    out = np.zeros(n_paths)
    for p in range(n_paths):
        u = rng.random(len(j))
        en = flat[st[ok] + (u[ok] * ln[ok]).astype(int)]
        jj = j[ok]
        xx = np.minimum(en + H, np.minimum(end, P.last[jj]))
        r = portfolio(P, {'j': jj, 'e': en, 'x': xx, 's': tr['s'][ok]}, e_lo, end, cost_mult)
        out[p] = logmean(r)
    return out


def null_same_day(P, tr, H, e_lo, end, etf, n_paths=N_NULL, seed=0):
    """Context null: same entry day, direction, holding; a random enterable member (or ETF) that day."""
    e = tr['e']
    if len(e) == 0:
        return np.zeros(n_paths)
    cols = np.where(P.is_etf == etf)[0]

    def rows(t):
        c = cols[P.enterable[t, cols]]
        return c[np.minimum(t + H, np.minimum(end, P.last[c])) > t]
    st, ln, flat = _pools(e.tolist(), rows)
    ok = ln > 0
    rng = np.random.default_rng(seed)
    out = np.zeros(n_paths)
    for p in range(n_paths):
        u = rng.random(len(e))
        jj = flat[st[ok] + (u[ok] * ln[ok]).astype(int)]
        en = e[ok]
        xx = np.minimum(en + H, np.minimum(end, P.last[jj]))
        r = portfolio(P, {'j': jj, 'e': en, 'x': xx, 's': tr['s'][ok]}, e_lo, end)
        out[p] = logmean(r)
    return out


def bench_for(P, test):
    return P.etf_bench if TESTS[test]['etf'] else P.ew


def evaluate(P, det, test, H, e_lo, end, seed, n_paths=N_NULL, n_boot=N_BOOT, extras=True):
    """Everything the bar and the report need for one test, one holding period, one period."""
    tr = signals(P, det, test, H, e_lo, end)
    r, d = portfolio(P, tr, e_lo, end, detail=True)
    tb = P.tbill[e_lo + 1:end + 1]
    bench = bench_for(P, test)[e_lo + 1:end + 1]
    spy = P.R[e_lo + 1:end + 1, list(P.is_etf).index(True)] if P.is_etf.any() else bench
    diff = np.log1p(r) - np.log1p(bench)
    p_a, p_a_c = block_boot(diff, seed, n_boot)
    nulls = null_same_stock(P, tr, H, e_lo, end, n_paths, seed + 1)
    lm = logmean(r)
    out = {'test': test, 'H': H, 'trades': int(len(tr['j'])), 'years': len(r) / 252,
           'trades_a_year': len(tr['j']) / (len(r) / 252), 'strategy': summary(r, tb, bench),
           'benchmark': summary(bench, tb), 'mean_daily_log_excess': float(diff.mean()),
           'P_beats_holding': p_a, 'P_beats_holding_centred': p_a_c,
           'null_same_stock_median_growth': float(np.exp(np.median(nulls) * 252) - 1),
           'null_same_stock_share_at_least_as_good': float((nulls >= lm).mean()),
           'avg_open_positions': float(d['open'].mean()), 'days_with_no_trade': float((d['open'] == 0).mean()),
           'cost_a_year': float(d['cost'].sum() / (len(r) / 252)),
           'long_share': float((tr['s'] > 0).mean()) if len(tr['s']) else 0.0}
    out['passes'] = bool(diff.mean() > 0 and p_a < 0.01 and out['null_same_stock_share_at_least_as_good'] < 0.01)
    if not extras:
        return out, tr, r
    net = trade_returns(P, tr)
    out['hit_rate'] = float((net > 0).mean()) if len(net) else 0.0
    out['avg_net_per_trade'] = float(net.mean()) if len(net) else 0.0
    out['avg_gross_per_trade'] = float(trade_returns(P, tr, 0.0).mean()) if len(net) else 0.0
    out['vs_spy'] = dict(zip(['P', 'P_centred'], block_boot(np.log1p(r) - np.log1p(spy), seed + 2, n_boot)))
    out['vs_spy']['gap_log_a_year'] = float((np.log1p(r) - np.log1p(spy)).mean() * 252)
    # mean daily portfolio return above zero and above T-bills (P from the same bootstrap)
    out['P_mean_above_tbill'] = block_boot(np.log1p(r) - np.log1p(tb), seed + 3, n_boot)[0]
    for lab, m in [('costs_x2', 2.0), ('zero_cost', 0.0)]:
        rr = portfolio(P, tr, e_lo, end, cost_mult=m)
        out[lab] = summary(rr, tb, bench)
    for lab, sgn in [('long_side', 1), ('short_side', -1)]:
        sel = tr['s'] == sgn
        sub = {k: v[sel] for k, v in tr.items()}
        rr = portfolio(P, sub, e_lo, end)
        out[lab] = summary(rr, tb, bench)
        out[lab]['trades'] = int(sel.sum())
        out[lab]['avg_net_per_trade'] = float(net[sel].mean()) if sel.any() else 0.0
    nb = null_same_day(P, tr, H, e_lo, end, TESTS[test]['etf'], n_paths, seed + 4)
    out['context_null_same_day_median_growth'] = float(np.exp(np.median(nb) * 252) - 1)
    out['context_null_same_day_share_at_least_as_good'] = float((nb >= lm).mean())
    return out, tr, r


def slots(P, tr, e_lo, end, K, start_usd, n_orders=200, seed=0):
    """A small account: K equal slots; a signal is taken only if a slot is free (same-day signals in random order).

    Returns the final values over n_orders random orders and the trades taken per year (median)."""
    order = np.argsort(tr['e'], kind='stable')
    e_all = tr['e'][order]
    by_day = {}
    for n, t in enumerate(e_all):
        by_day.setdefault(int(t), []).append(order[n])
    rng = np.random.default_rng(seed)
    finals, taken = [], []
    tb = P.tbill
    for _ in range(n_orders):
        val = np.full(K, start_usd / K)
        sj = np.full(K, -1)
        ss = np.zeros(K)
        sx = np.full(K, -1)
        ntak = 0
        for t in range(e_lo + 1, end + 1):
            busy = sj >= 0
            if busy.any():
                b = np.where(busy)[0]
                val[b] *= 1 + ss[b] * P.R[t, sj[b]] - (ss[b] < 0) * BORROW
            if (~busy).any():
                val[~busy] *= 1 + tb[t]
            for b in np.where(busy & (sx == t))[0]:
                val[b] *= 1 - P.cost(sj[b], t)
                sj[b] = -1
            todo = by_day.get(t)
            if todo:
                free = list(np.where(sj < 0)[0])
                for i in rng.permutation(todo):
                    if not free:
                        break
                    b = free.pop()
                    sj[b], ss[b], sx[b] = tr['j'][i], tr['s'][i], tr['x'][i]
                    val[b] *= 1 - P.cost(sj[b], t)
                    ntak += 1
        finals.append(val.sum())
        taken.append(ntak)
    yrs = (end - e_lo) / 252
    return {'median': float(np.median(finals)), 'p5': float(np.percentile(finals, 5)),
            'p95': float(np.percentile(finals, 95)), 'trades_a_year': float(np.median(taken) / yrs),
            'orders_a_year': float(2 * np.median(taken) / yrs)}


# ---------- the paper's distribution test and the average paths ----------

def normalized_returns(P, d_lo, d_hi):
    """Per stock (not ETFs): daily log returns on member days in [d_lo, d_hi] (real closes both days), normalized by
    the stock's own mean and standard deviation over those days. Returns (z matrix with NaN elsewhere, mean, sd)."""
    T = P.T
    lr = np.full(P.px.shape, np.nan)
    with np.errstate(invalid='ignore', divide='ignore'):
        lr[1:] = np.log(P.px[1:] / P.px[:-1])
    ok = np.zeros_like(P.real)
    ok[1:] = P.real[1:] & P.real[:-1] & P.member[1:]
    rows = np.zeros(T, bool)
    rows[d_lo:d_hi + 1] = True
    ok &= rows[:, None]
    ok[:, P.is_etf] = False
    x = np.where(ok, lr, np.nan)
    few = np.sum(ok, 0) < 60          # stocks with under 60 member days in the period are left out
    m = np.full(P.N, np.nan)
    s = np.full(P.N, np.nan)
    m[~few] = np.nanmean(x[:, ~few], 0)
    s[~few] = np.nanstd(x[:, ~few], 0)
    z = (x - m) / s
    return z, lr, m, s


def ks_table(P, det, d_lo, d_hi):
    """LMW's test per pattern: the normalized log return from the close of D+1 to D+2 vs all normalized returns."""
    z, lr, m, s = normalized_returns(P, d_lo, d_hi)
    unc = z[np.isfinite(z)]
    dec = np.quantile(unc, np.linspace(0.1, 0.9, 9))
    out = {}
    st = ~P.is_etf[det['col']]
    inper = (det['D'] >= d_lo) & (det['D'] + 2 <= d_hi)
    for k, name in enumerate(PT.NAMES):
        sel = (det['pat'] == k) & st & inper
        j, D = det['col'][sel], det['D'][sel]
        okr = P.real[D + 1, j] & P.real[D + 2, j]
        j, D = j[okr], D[okr]
        c = (lr[D + 2, j] - m[j]) / s[j]
        c = c[np.isfinite(c)]
        out[name] = _ks_row(c, unc, dec)
    # ETFs pooled: normalized by each ETF's own mean and sd over the period
    etf_cols = np.where(P.is_etf)[0]
    zE, cE = [], []
    for jc in etf_cols:
        x = lr[d_lo + 1:d_hi + 1, jc]
        x = x[np.isfinite(x)]
        mu, sd = x.mean(), x.std()
        zE.append((x - mu) / sd)
        sel = (det['col'] == jc) & (det['D'] >= d_lo) & (det['D'] + 2 <= d_hi)
        D = det['D'][sel]
        cE.append((lr[D + 2, jc] - mu) / sd)
    if etf_cols.size:
        uE = np.concatenate(zE)
        out['ETFs pooled'] = _ks_row(np.concatenate(cE), uE, np.quantile(uE, np.linspace(0.1, 0.9, 9)))
    return out


def _ks_row(c, unc, dec):
    if len(c) < 5:
        return {'n': int(len(c))}
    ks = stats.ks_2samp(c, unc, method='asymp')
    cnt = np.bincount(np.searchsorted(dec, c), minlength=10)
    n = len(c)
    Q = float(((cnt - 0.1 * n) ** 2 / (0.1 * n)).sum())
    return {'n': int(n), 'mean': float(c.mean()), 'sd': float(c.std()), 'ks_stat': float(ks.statistic),
            'ks_gamma': float(ks.statistic * np.sqrt(n * len(unc) / (n + len(unc)))), 'ks_p': float(ks.pvalue),
            'Q': Q, 'Q_p': float(stats.chi2.sf(Q, 9)), 'decile_shares': (cnt / n).round(4).tolist()}


def paths(P, det, d_lo, d_hi, horizons=(1, 3, 5, 10), n_boot=1000, seed=0):
    """Average cumulative return after each pattern (from the close of D+1), raw and minus the equal-weight index,
    plus the waiting day D -> D+1, against the same averages over all member stock-days; 95% ranges by month."""
    lp = np.log(P.px)
    lew = np.concatenate([[0.0], np.cumsum(np.log1p(P.ew[1:]))])
    hmax = max(horizons)
    mon = P.dates.astype('datetime64[M]').astype(int)
    out = {}
    rng = np.random.default_rng(seed)

    def stat(j, D):
        res = {}
        ok = np.isfinite(lp[D, j]) & np.isfinite(lp[D + 1, j]) & np.isfinite(lp[D + 1 + hmax, j])
        j, D = j[ok], D[ok]
        res['n'] = int(len(j))
        cols = {'wait_day': (np.exp(lp[D + 1, j] - lp[D, j]) - 1,
                             np.exp(lp[D + 1, j] - lp[D, j] - (lew[D + 1] - lew[D])) - 1)}
        for h in horizons:
            raw = np.exp(lp[D + 1 + h, j] - lp[D + 1, j]) - 1
            adj = np.exp(lp[D + 1 + h, j] - lp[D + 1, j] - (lew[D + 1 + h] - lew[D + 1])) - 1
            cols[f'{h}d'] = (raw, adj)
        mo = mon[D]
        um, inv = np.unique(mo, return_inverse=True)
        cnt = np.bincount(inv, minlength=len(um))
        picks = rng.integers(0, len(um), size=(n_boot, len(um))) if len(um) else None
        for key, (raw, adj) in cols.items():
            for lab, v in [('raw', raw), ('vs_index', adj)]:
                mean = float(v.mean()) if len(v) else float('nan')
                if picks is not None and len(v) > 1:
                    sm = np.bincount(inv, weights=v, minlength=len(um))
                    bs = sm[picks].sum(1) / cnt[picks].sum(1)
                    lo_, hi_ = np.percentile(bs, [2.5, 97.5])
                else:
                    lo_, hi_ = float('nan'), float('nan')
                res[f'{key}_{lab}'] = [mean, float(lo_), float(hi_)]
        return res

    st = ~P.is_etf[det['col']]
    inper = (det['D'] >= d_lo) & (det['D'] + 1 + hmax <= d_hi)
    for k, name in enumerate(PT.NAMES):
        sel = (det['pat'] == k) & st & inper
        out[name] = stat(det['col'][sel], det['D'][sel])
    # random days: every member stock-day in the period (a 1-in-5 systematic sample of days to save memory)
    D_all, j_all = np.where(P.member & P.real & ~P.is_etf[None, :])
    keep = (D_all >= d_lo) & (D_all + 1 + hmax <= d_hi) & (D_all % 5 == 0)
    out['random days'] = stat(j_all[keep], D_all[keep])
    return out
