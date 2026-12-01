"""Signals, pools, the portfolio engine, the random null and the statistics (PLAN.md sections 4-7)."""
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

FIT_END = pd.Timestamp('2021-12-31')
SCORE_START = pd.Timestamp('2022-01-01')
VARIANTS = {'V1': 'equal-weight pool minus the top fifth of issuers', 'V2': 'bottom fifth (biggest shrinkers)',
            'V3': 'the N biggest shrinkers', 'V4': 'long-short: bottom fifth minus top fifth'}
WINDOWS = ('i12', 'i36')
SCHEDS = ('monthly', 'yearly')
GRID_N = (10, 20)
BORROW = 0.005  # a year, on the short leg (V4)
BLOCK = 6
REPS = 10000
PATHS = 1000
CHUNK = 100
ALPHA = 0.05 / 4
POOL_NEED = ('i12', 'i36')  # the pool needs both windows (PLAN.md section 4); ('i12',) only for a context table


# ----------------------------------------------------------------------------------------------------------- data
def load_panel(end=None, path=None, iss_path=None):
    """The price panel and the issuance matrices, cut at `end` (inclusive) so later data can't be touched."""
    z = np.load(path or common.S + 'panel/panel.npz')
    dates = pd.DatetimeIndex(z['dates'])
    k = len(dates) if end is None else int(dates.searchsorted(pd.Timestamp(end), side='right'))
    P = {'dates': dates[:k], 'ticks': z['ticks'], 'ciks': z['ciks'], 'src': z['src']}
    for f in ('px', 'real', 'member', 'med63', 'ydiv', 'spy', 'spy_tr', 'rsp', 'rsp_tr', 'tbill'):
        P[f] = z[f][:k]
    attach_issuance(P, iss_path or common.S + 'issuance/issuance.csv.gz')
    return P


def attach_issuance(P, path):
    """Month-end issuance matrices aligned with the panel: I['i12'][t, j] at month-end rows t (NaN elsewhere)."""
    iss = pd.read_csv(path, dtype={'cik': str}, parse_dates=['date', 'cov_end', 'div_filed'])
    col = {c: j for j, c in enumerate(P['ciks'])}
    iss = iss[iss['cik'].isin(col)]
    row = pd.Series(np.arange(len(P['dates'])), index=P['dates'])
    iss = iss[iss['date'].isin(P['dates'])]
    ti = row[iss['date']].values
    tj = iss['cik'].map(col).values
    T, N = P['px'].shape
    for c in ('i12', 'i36', 'a12', 'a36', 'b12', 'b36', 'div_usd', 'cov_shares'):
        m = np.full((T, N), np.nan)
        m[ti, tj] = iss[c].astype(float).values
        P[c] = m
    ce = np.full((T, N), np.datetime64('NaT'), dtype='datetime64[D]')
    ce[ti, tj] = iss['cov_end'].values.astype('datetime64[D]')
    P['cov_end'] = ce
    src = np.full((T, N), '', dtype='<U1')
    src[ti, tj] = iss['s12'].fillna('').values
    P['s12'] = src
    return P


def prepare(P, splits=None):
    """Daily returns (price only, and with the dividend allowance), the cost table and the month-end rows."""
    px, real = P['px'], P['real']
    T, N = px.shape
    ret = np.full_like(px, np.nan)
    ret[1:] = px[1:] / px[:-1] - 1
    P['ret'] = ret
    cnt = pd.DataFrame(real.astype(np.int16)).rolling(63, min_periods=1).sum().shift(1).fillna(0).values
    P['cnt63'] = cnt
    med = P['med63']
    base = np.where(med >= 5e8, 0.0005, np.where(med >= 1e8, 0.0010, 0.0020)) + 0.0005
    big = np.abs(np.nan_to_num(ret)) > 0.04
    P['cost'] = (base * np.where(big, 2.0, 1.0)).astype(np.float64)
    d = P['dates']
    s = pd.Series(np.arange(len(d)), index=d)
    me = np.sort(s.groupby([d.year, d.month]).last().values)
    P['me'] = me[me < len(d) - 1]
    if splits is not None:
        P['yld'] = div_yield(P, splits)
        yd = np.zeros_like(px)
        k = np.searchsorted(P['me'], np.arange(T), side='left') - 1  # the latest month-end before each day
        ok = k >= 0
        yd[ok] = P['yld'][P['me'][k[ok]]] / 252
        P['ret_div'] = ret + yd
    return P


def div_yield(P, splits):
    """Trailing dividend yield at each month-end row (PLAN.md section 4), NaN-free (0 where unknown), capped 15%."""
    T, N = P['px'].shape
    y = np.zeros((T, N))
    dates = P['dates'].values.astype('datetime64[D]')
    px = P['px']
    stats = {'from_10k': 0, 'no_fact': 0, 'no_price': 0, 'capped': 0, 'yahoo': 0}
    for t in P['me']:
        for j in range(N):
            if not P['member'][t, j]:
                continue
            if P['src'][j] == 'Y':
                lo = np.searchsorted(dates, dates[t] - np.timedelta64(365, 'D'), side='right')
                dsum = float(P['ydiv'][lo:t + 1, j].sum())
                if np.isfinite(px[t, j]) and px[t, j] > 0:
                    y[t, j] = dsum / px[t, j]
                    stats['yahoo'] += 1
                continue
            dv, sh, ce = P['div_usd'][t, j], P['cov_shares'][t, j], P['cov_end'][t, j]
            if not (np.isfinite(dv) and np.isfinite(sh) and sh > 0 and not np.isnat(ce)):
                stats['no_fact'] += 1
                continue
            k = int(np.searchsorted(dates, ce, side='right')) - 1
            if k < 0 or not np.isfinite(px[k, j]):
                stats['no_price'] += 1
                continue
            sf = 1.0
            for ex, r in splits.get(P['ciks'][j], []):
                if np.datetime64(ex.date()) > ce:
                    sf *= r
            v = abs(dv) / (sh * px[k, j] * sf)
            if v > 0.15:
                stats['capped'] += 1
                v = 0.15
            y[t, j] = v
            stats['from_10k'] += 1
    P['yld_stats'] = stats
    return y


# -------------------------------------------------------------------------------------------------------- pools
def pool(P, i):
    """Eligible stock columns at decision row i (PLAN.md section 4)."""
    t = i + 1
    ok = P['member'][i] & P['real'][i] & P['real'][t] & (P['cnt63'][i] >= 40)
    for w in POOL_NEED:
        ok = ok & np.isfinite(P[w][i])
    return np.where(ok)[0]


def priced_members(P, i):
    return np.where(P['member'][i] & P['real'][i] & P['real'][i + 1] & (P['cnt63'][i] >= 40))[0]


def start_row(P, need='both', share=0.8):
    """D0: the first June-end at which the pool covers at least 80% of the priced members."""
    for i in P['me']:
        if P['dates'][i].month != 6:
            continue
        pm = priced_members(P, i)
        if not len(pm):
            continue
        if need == 'both':
            n = len(pool(P, i))
        else:
            n = int(np.isfinite(P[need][i, pm]).sum())
        if n >= share * len(pm):
            return int(i)
    return None


def decisions(P, sched, d0):
    rows = P['me'][P['me'] >= d0]
    if sched == 'yearly':
        rows = rows[[P['dates'][i].month == 6 for i in rows]]
    return rows


def ranked(P, i, e, win, rng):
    """Pool columns e sorted from the biggest issuer to the biggest shrinker; exact ties in a seeded random order."""
    x = P[win][i, e]
    order = np.lexsort((rng.random(len(e)), -x))
    return e[order]


def selections(P, variant, win, sched, d0, n=None, seed=common.SEED):
    """[(trade row, cols)] for one variant; V4 returns two lists (long, short). Also the EW pool and names added."""
    rng = np.random.default_rng(seed)
    out, short, ew, fifth = [], [], [], []
    for i in decisions(P, sched, d0):
        e = pool(P, i)
        if len(e) < 25:
            continue
        r = ranked(P, i, e, win, rng)
        m = int(math.ceil(len(e) / 5))
        t = i + 1
        if variant == 'V1':
            out.append((t, np.sort(r[m:])))
        elif variant == 'V2':
            out.append((t, np.sort(r[-m:])))
        elif variant == 'V3':
            out.append((t, np.sort(r[-n:])))
        elif variant == 'V4':
            out.append((t, np.sort(r[-m:])))
            short.append((t, np.sort(r[:m])))
        elif variant.startswith('Q'):  # fifth q (Q1 = top issuers ... Q5 = biggest shrinkers), for the relation table
            q = int(variant[1]) - 1
            b = np.array_split(r, 5)[q]
            out.append((t, np.sort(b)))
        ew.append((t, np.sort(e)))
        fifth.append((t, np.sort(r[:m])))
    return out, short, ew, fifth


def added(trades):
    """Names added at each trade (the first trade counts every name)."""
    res, prev = [], None
    for _, c in trades:
        res.append(len(c) if prev is None else len(np.setdiff1d(c, prev)))
        prev = c
    return res


# ------------------------------------------------------------------------------------------------------- nulls
def random_sets(P, trades, size_of, paths=PATHS, seed=common.SEED, exclude=None):
    """Random sets with the given sizes and names added at each trade (turnover-matched), drawn from the pool.

    trades: [(t, cols)] of the set being imitated; size_of: sizes per trade. exclude: optional list (per trade) of
    (paths, k) arrays the random set must avoid (V4's short leg avoids its long leg). Returns [(t, (paths, n))]."""
    rng = np.random.default_rng(seed)
    rep = added(trades)
    out, H = [], None
    for k, (t, _) in enumerate(trades):
        n = size_of[k]
        pl = pool(P, t - 1)
        inpool = np.zeros(P['px'].shape[1], bool)
        inpool[pl] = True
        newH = np.empty((paths, n), dtype=np.int64)
        for p in range(paths):
            avoid = None if exclude is None else exclude[k][1][p]
            cand_mask = inpool.copy()
            if avoid is not None:
                cand_mask[avoid] = False
            if H is None:
                keep = np.empty(0, np.int64)
                a = n
            else:
                h = H[p]
                keep = h[cand_mask[h]]
                a = min(max(rep[k], n - len(keep)), n)
                r = len(keep) + a - n
                if r > 0:
                    keep = np.delete(keep, rng.choice(len(keep), r, replace=False))
                elif r < 0:
                    a -= r
            cm = cand_mask.copy()
            cm[keep] = False
            if H is not None:
                cm[H[p]] = False  # newly added names are ones it does not hold
            cand = np.flatnonzero(cm)
            if len(cand) < a:
                cm = cand_mask.copy()
                cm[keep] = False
                cand = np.flatnonzero(cm)
            add = rng.choice(cand, a, replace=False)
            newH[p] = np.sort(np.concatenate([keep, add]))
        H = newH
        out.append((t, H))
    return out


def complement(P, sets):
    """V1's null: the pool minus each path's random excluded set."""
    out = []
    for t, H in sets:
        pl = pool(P, t - 1)
        out.append((t, np.array([np.setdiff1d(pl, h) for h in H])))  # same size: H is drawn from the pool
    return out


# ------------------------------------------------------------------------------------------------------- engine
def run(P, trades, cost_mult=1.0, ret=None):
    """Equal weights at each trade-day close, drift in between, costs on the traded amounts (PLAN.md section 4).

    trades: [(t, cols)] with cols (n,) or (paths, n). Returns V (paths, T) and per-trade stats averaged over paths.
    Paths are run in chunks to keep memory low."""
    first = np.atleast_2d(trades[0][1])
    npaths = first.shape[0]
    if npaths > CHUNK:
        Vs, st = [], {'turnover': np.zeros(len(trades)), 'cost': np.zeros(len(trades))}
        for a in range(0, npaths, CHUNK):
            sub = [(t, np.atleast_2d(c)[a:a + CHUNK]) for t, c in trades]
            V, s = run(P, sub, cost_mult, ret)
            Vs.append(V)
            w = V.shape[0] / npaths
            st['turnover'] += np.array(s['turnover']) * w
            st['cost'] += np.array(s['cost']) * w
        return np.vstack(Vs), {k: list(v) for k, v in st.items()}
    ret = P['ret'] if ret is None else ret
    C = P['cost'] * cost_mult
    T = ret.shape[0]
    V = np.full((npaths, T), np.nan)
    turn, costs = [], []
    hold, val, dead = None, None, None
    v_now = np.ones(npaths)
    for k, (t, cols) in enumerate(trades):
        cols = np.atleast_2d(cols)
        if cols.shape[0] != npaths:
            cols = np.repeat(cols, npaths, 0)
        n = cols.shape[1]
        if hold is None:
            cost = (C[t][cols] / n).sum(1)
            tr = np.ones(npaths)
        else:
            cur = np.where(dead, 0.0, val)  # positions still trading; dead ones are cash at their last close
            cash = np.where(dead, val, 0.0).sum(1)
            eq = hold[:, :, None] == cols[:, None, :]
            target = (v_now / n)[:, None]
            cur_new = (cur[:, :, None] * eq).sum(1)
            sold = cur * ~eq.any(2)
            d_new = np.abs(target - cur_new)
            c_old = np.take_along_axis(np.broadcast_to(C[t], (npaths, C.shape[1])), hold, 1)
            c_new = np.take_along_axis(np.broadcast_to(C[t], (npaths, C.shape[1])), cols, 1)
            cost_amt = (sold * c_old).sum(1) + (d_new * c_new).sum(1)
            cost = cost_amt / v_now
            tr = ((sold.sum(1) + d_new.sum(1) + cash) / 2) / v_now
        v_now = v_now * (1 - cost)
        V[:, t] = v_now
        turn.append(float(tr.mean()))
        costs.append(float(cost.mean()))
        hold = cols
        t_end = trades[k + 1][0] if k + 1 < len(trades) else T - 1
        if t_end <= t:
            val = np.repeat((v_now / n)[:, None], n, 1)
            dead = np.zeros_like(val, bool)
            continue
        R = ret[t + 1:t_end + 1][:, cols]  # (days, paths, n)
        dd = np.maximum.accumulate(np.isnan(R), axis=0)
        g = np.cumprod(np.where(dd, 1.0, 1.0 + np.nan_to_num(R)), axis=0)
        pv = (v_now / n)[None, :, None] * g
        V[:, t + 1:t_end + 1] = pv.sum(2).T
        val, dead = pv[-1], dd[-1]
        v_now = V[:, t_end].copy()
    return V, {'turnover': turn, 'cost': costs}


# --------------------------------------------------------------------------------------------------------- stats
def month_ends_from(P, t0):
    d = P['dates']
    s = pd.Series(np.arange(len(d)), index=d)
    me = s.groupby([d.year, d.month]).last().values
    return np.sort(me[me > t0])


def monthly(V, P, t0):
    """Monthly returns from value series (paths, T); the first month starts at 1.0 at the first trade-day close,
    before that trade's cost (so the first buy's cost counts)."""
    me = month_ends_from(P, t0)
    Vb = V[:, np.concatenate([[t0], me[:-1]])].copy()
    Vb[:, 0] = 1.0
    return V[:, me] / Vb - 1, me


def series_monthly(x, P, t0):
    me = month_ends_from(P, t0)
    return x[me] / x[np.concatenate([[t0], me[:-1]])] - 1


def rf_monthly(P, t0):
    me = month_ends_from(P, t0)
    return P['tbill'][np.concatenate([[t0], me[:-1]])] / 100 / 12


def sharpe(r, rf):
    x = r - rf
    return x.mean(-1) / x.std(-1, ddof=1) * math.sqrt(12)


def block_index(n, reps=REPS, block=BLOCK, seed=common.SEED):
    rng = np.random.default_rng(seed)
    nb = -(-n // block)
    st = rng.integers(0, n - block + 1, size=(reps, nb))
    return (st[:, :, None] + np.arange(block)).reshape(reps, -1)[:, :n]


def max_dd(v):
    v = v[np.isfinite(v)]
    return float((v / np.maximum.accumulate(v) - 1).min())


def gap_test(r, b, idx):
    """Mean monthly log gap of r over b, a year, with the percentile and null-centred block-bootstrap P."""
    g = np.log1p(r) - np.log1p(b)
    gap = g.mean()
    bm = g[idx].mean(1)
    return {'gap_year': float(gap * 12), 'p': float((bm <= 0).mean()), 'p_centred': float(((bm - gap) >= gap).mean()),
            'months_ahead': float((r > b).mean())}


def spread_test(x, idx):
    m = x.mean()
    bm = x[idx].mean(1)
    return {'mean_year': float(m * 12), 'p': float((bm <= 0).mean()), 'p_centred': float(((bm - m) >= m).mean()),
            'months_positive': float((x > 0).mean())}


def growth(r):
    return float(np.log1p(r).mean())


def describe(r, rf, Vd=None):
    yrs = len(r) / 12
    out = {'cagr': float(np.prod(1 + r) ** (1 / yrs) - 1), 'end_2000': float(2000 * np.prod(1 + r)),
           'sharpe': float(sharpe(r, rf)), 'vol': float(r.std(ddof=1) * math.sqrt(12)), 'n_months': int(len(r))}
    if Vd is not None:
        out['max_dd'] = max_dd(Vd)
    return out
