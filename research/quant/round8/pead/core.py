"""Shared calculations for the PEAD test (PLAN.md sections 3-8). Pure functions on numpy arrays."""
import numpy as np
import pandas as pd

SEED = 20261130
VARIANTS = {'V1': ('top10', 5), 'V2': ('top10', 20), 'V3': ('top10', 60), 'V4': ('top5', 20), 'V5': ('top5', 60)}
ERAS = [('2005-2008', '2005-01-01', '2008-12-31'), ('2009-2016', '2009-01-01', '2016-12-31'),
        ('2017-2021', '2017-01-01', '2021-12-31'), ('2022-2026', '2022-01-01', '2026-12-31')]


def load_panel(path):
    z = np.load(path, allow_pickle=False)
    p = {k: z[k] for k in z.files}
    p['dates'] = pd.DatetimeIndex(p['dates'].astype('datetime64[ns]'))
    p['T'], p['N'] = p['adj'].shape
    return p


# ---------- ranks ----------

def rolling_ranks(key_idx, dates, ear, min_n=400):
    """Rank each EAR against all EARs whose key day fell in the 365 calendar days before its own key day.

    key_idx: trading-day index of day L+1 for each eligible announcement. Returns decile (1-10, 0 = unranked),
    q90 flag, q95 flag and the window size.
    """
    kd = dates[key_idx].values.astype('datetime64[D]')
    order = np.argsort(kd, kind='stable')
    kd_s, ear_s = kd[order], ear[order]
    n = len(ear)
    dec = np.zeros(n, int)
    top10 = np.zeros(n, bool)
    top5 = np.zeros(n, bool)
    nwin = np.zeros(n, int)
    uniq = np.unique(kd_s)
    lo_all = np.searchsorted(kd_s, uniq - np.timedelta64(365, 'D'), side='left')
    hi_all = np.searchsorted(kd_s, uniq, side='left')
    same_lo = hi_all
    same_hi = np.searchsorted(kd_s, uniq, side='right')
    for u in range(len(uniq)):
        lo, hi = lo_all[u], hi_all[u]
        if hi - lo < min_n:
            continue
        w = ear_s[lo:hi]
        qs = np.percentile(w, [10, 20, 30, 40, 50, 60, 70, 80, 90, 95])
        idx = order[same_lo[u]:same_hi[u]]
        e = ear[idx]
        dec[idx] = 1 + (e[:, None] >= qs[None, :9]).sum(1)
        top10[idx] = e >= qs[8]
        top5[idx] = e >= qs[9]
        nwin[idx] = hi - lo
    return dec, top10, top5, nwin


# ---------- trade returns ----------

def side_cost(p, j, t, size, mult=1.0):
    """Per-side cost: by size, plus 0.05% slippage, doubled on a day the stock moved more than 4%."""
    base = np.where(size >= 5e8, 0.0005, np.where(size >= 1e8, 0.0010, 0.0020)) + 0.0005
    a = p['adj']
    prev = a[np.maximum(t - 1, 0), j]
    move = np.abs(a[t, j] / prev - 1)
    big = np.where(np.isnan(move), False, move > 0.04)
    return mult * base * np.where(big, 2.0, 1.0)


def trade(p, j, E, X, mult=1.0):
    """Buy at the close of E, sell at the close of X (or the series' last close if earlier). Vectorized."""
    j, E, X = np.asarray(j), np.asarray(E), np.asarray(X)
    Xe = np.minimum(X, p['last_raw'][j])
    a = p['adj']
    gross = a[Xe, j] / a[E, j] - 1
    size = p['med63'][E, j]
    cE = side_cost(p, j, E, size, mult)
    cX = side_cost(p, j, Xe, size, mult)
    net = (1 - cE) * (1 + gross) * (1 - cX) - 1
    spy = p['spy'][Xe] / p['spy'][E] - 1
    return {'gross': gross, 'net': net, 'spy': spy, 'Xe': Xe, 'cE': cE, 'cX': cX}


def eligible_on(p, t):
    """Members on day t that can be bought: a close that day, 40+ days of volume in the 63 before, a size."""
    return p['member'][t] & ~np.isnan(p['adj'][t]) & (p['vdays'][t] >= 40) & ~np.isnan(p['med63'][t])


def size_thirds(sz):
    q = np.nanpercentile(sz, [100 / 3, 200 / 3])
    return np.where(sz < q[0], 0, np.where(sz < q[1], 1, 2))


def null_same(p, js, Es, Xs, rng, ndraw=20, mult=1.0):
    """Null 2: per trade, the average net return of up to 20 random members of the same industry and size third."""
    out = np.full(len(js), np.nan)
    level = np.zeros(len(js), int)
    cache = {}
    for k, (j, E, X) in enumerate(zip(js, Es, Xs)):
        if E not in cache:
            el = np.where(eligible_on(p, E))[0]
            cache = {E: (el, size_thirds(p['med63'][E, el]))}
        el, thirds = cache[E]
        me = np.searchsorted(el, j)
        my_third = thirds[me] if me < len(el) and el[me] == j else size_thirds(
            np.append(p['med63'][E, el], p['med63'][E, j]))[-1]
        mask = (el != j)
        cand = el[mask & (p['ind'][el] == p['ind'][j]) & (thirds == my_third)]
        if len(cand) < 5:
            level[k] = 1
            cand = el[mask & (p['ind'][el] == p['ind'][j])]
        if len(cand) < 5:
            level[k] = 2
            cand = el[mask]
        draw = rng.choice(cand, size=min(ndraw, len(cand)), replace=False)
        r = trade(p, draw, np.full(len(draw), E), np.full(len(draw), X), mult)['net']
        out[k] = np.nanmean(r)
    return out, level


def null_days(p, js, Es, H, ann_days, rng, ndraw=20, mult=1.0):
    """Null 3: per trade, the average excess over SPY of the same stock entered on 20 random other days."""
    T = p['T']
    out = np.full(len(js), np.nan)
    for k, (j, E) in enumerate(zip(js, Es)):
        lo = max(E - 250, p['first_raw'][j] + 1)
        hi = min(E + 250, min(T - 1, p['last_raw'][j]) - H)
        if hi <= lo:
            continue
        c = np.arange(lo, hi + 1)
        bad = np.zeros(len(c), bool)
        for L in ann_days.get(j, ()):
            bad |= (c >= L) & (c <= L + 7)
        c = c[~bad & p['raw_has'][c, j] & ~np.isnan(p['med63'][c, j])]
        if len(c) == 0:
            continue
        d = rng.choice(c, size=min(ndraw, len(c)), replace=False)
        r = trade(p, np.full(len(d), j), d, d + H, mult)
        out[k] = np.nanmean(r['net'] - r['spy'])
    return out


# ---------- bootstrap over months ----------

def boot_p(month_of_trade, x, month_lo, month_hi, rng, B=10000, block=3):
    """P = share of moving-block resamples of calendar months whose mean (over trades) is 0 or below.

    month_of_trade: integer months (year*12+month-1); months from month_lo to month_hi inclusive are resampled,
    months without trades included. Returns (mean, P, 5th and 95th percentile of the resampled means).
    """
    ok = ~np.isnan(x)
    m = month_of_trade[ok] - month_lo
    x = x[ok]
    M = month_hi - month_lo + 1
    if len(x) == 0:
        return np.nan, np.nan, np.nan, np.nan
    S = np.bincount(m, weights=x, minlength=M)
    C = np.bincount(m, minlength=M).astype(float)
    nb = int(np.ceil(M / block))
    starts = rng.integers(0, M - block + 1, size=(B, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(B, -1)[:, :M]
    s, c = S[idx].sum(1), C[idx].sum(1)
    stat = np.where(c > 0, s / np.maximum(c, 1), 0.0)
    return float(x.mean()), float((stat <= 0).mean()), float(np.percentile(stat, 5)), float(np.percentile(stat, 95))


# ---------- portfolios ----------

def daily_portfolio(p, tr, s0, s1):
    """Equal weights across all open positions each day from day s0 to s1; idle money in T-bills.

    tr: dict of arrays j, E, X (planned exit), Xe (actual exit, may be beyond s1 = still open), cE, cX.
    Returns daily returns (index s0+1..s1) and the number of positions open each day.
    """
    a = p['adj']
    T = p['T']
    sr = np.zeros(T)
    cnt = np.zeros(T)
    for j, E, Xe, cE, cX in zip(tr['j'], tr['E'], tr['Xe'], tr['cE'], tr['cX']):
        last = min(Xe, s1)
        if last <= E:
            continue
        r = a[E + 1:last + 1, j] / a[E:last, j]
        r = np.where(np.isnan(r), 1.0, r)
        r[0] *= (1 - cE)
        if Xe <= s1:
            r[-1] *= (1 - cX)
        sr[E + 1:last + 1] += r - 1
        cnt[E + 1:last + 1] += 1
    tb = np.r_[0, p['irx'][:-1]] / 100 / 252
    ret = np.where(cnt > 0, sr / np.maximum(cnt, 1), tb)
    return ret[s0 + 1:s1 + 1], cnt[s0 + 1:s1 + 1]


def slot_account(p, tr, s0, s1, slots=10, start=2000.0):
    """$2,000 in 10 slots: each signal takes a tenth of the account's value if a slot is free (largest EAR first)."""
    a = p['adj']
    tb = np.r_[0, p['irx'][:-1]] / 100 / 252
    order = np.lexsort((-tr['ear'], tr['E']))
    by_day = {}
    for k in order:
        by_day.setdefault(int(tr['E'][k]), []).append(k)
    cash, pos = start, {}
    values = []
    taken = skipped = 0
    for t in range(s0, s1 + 1):
        if t > s0:
            cash *= 1 + tb[t]
            for k in pos:
                j = tr['j'][k]
                r = a[t, j] / a[t - 1, j]
                if not np.isnan(r):
                    pos[k] *= r
        for k in [k for k in pos if tr['Xe'][k] == t]:
            cash += pos.pop(k) * (1 - tr['cX'][k])
        for k in by_day.get(t, []):
            if len(pos) >= slots:
                skipped += 1
                continue
            amt = min((cash + sum(pos.values())) / slots, cash)
            cash -= amt
            pos[k] = amt * (1 - tr['cE'][k])
            taken += 1
        values.append(cash + sum(pos.values()))
    return np.array(values), taken, skipped


def perf(rets, dates):
    w = np.cumprod(1 + rets)
    years = (dates[-1] - dates[0]).days / 365.25
    dd = w / np.maximum.accumulate(np.r_[1.0, w])[1:] - 1
    return {'end_2000': round(2000 * w[-1], 0), 'cagr': round(w[-1] ** (1 / years) - 1, 4),
            'max_dd': round(dd.min(), 4), 'years': round(years, 2)}


def perf_values(v, dates):
    years = (dates[-1] - dates[0]).days / 365.25
    dd = v / np.maximum.accumulate(v) - 1
    return {'end_2000': round(v[-1] / v[0] * 2000, 0), 'cagr': round((v[-1] / v[0]) ** (1 / years) - 1, 4),
            'max_dd': round(dd.min(), 4), 'years': round(years, 2)}
