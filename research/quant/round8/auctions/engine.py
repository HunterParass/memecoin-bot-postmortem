"""Rules, nulls and tests for the auction-cycle study (PLAN.md sections 5-8)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

SETS = {'A1': [10], 'A2': [20, 30], 'A3': [2, 3, 5, 7, 10, 20, 30], 'A4': [10], 'A5': [2, 3, 5, 7, 10, 20, 30]}
FUND = {'A1': 'IEF', 'A2': 'TLT', 'A3': 'IEF', 'A4': 'IEF', 'A5': 'IEF'}
GRID = {'A1': [dict(e=e, N=n) for e in (-1, 0) for n in (1, 3, 5)],
        'A2': [dict(e=e, N=n) for e in (-1, 0) for n in (1, 3, 5)],
        'A3': [dict(e=e, N=n) for e in (-1, 0) for n in (1, 3, 5)],
        'A4': [dict(M=m) for m in (1, 3, 5)],
        'A5': [dict(h=h) for h in (5, 10)]}
DEFAULT = {'A1': dict(e=0, N=5), 'A2': dict(e=0, N=5), 'A3': dict(e=0, N=5), 'A4': dict(M=5), 'A5': dict(h=5)}
NAMES = {'A1': 'IEF after 10-year auctions', 'A2': 'TLT after 20/30-year auctions',
         'A3': 'IEF after any coupon auction', 'A4': 'IEF, out before 10-year auctions',
         'A5': 'IEF by net auction supply'}


# ---------------------------------------------------------------- data

def panel():
    """Daily panel on the funds' trading days: total returns of IEF, TLT, SPY and the idle-money return.

    Also returns the calendar extended with the business days of Dec 2026 (NYSE holiday Dec 25), so that scheduled
    auctions after the data end get trading-day positions (A5 looks up to 10 days ahead)."""
    r = pd.DataFrame({t: common.total_returns(t) for t in ['IEF', 'TLT']})
    r['SPY'] = common.total_returns('SPY').reindex(r.index)
    r = r.dropna(subset=['IEF', 'TLT'])
    days = pd.DatetimeIndex([r.index[0] - pd.Timedelta(days=1)]).append(r.index)
    r['BILL'] = common.bill_returns(days).to_numpy()
    extra = pd.bdate_range('2026-12-01', '2026-12-31')
    cal = r.index.append(extra[extra != pd.Timestamp('2026-12-25')])
    return r, cal


def auction_positions(cal, auctions):
    """Trading-day position of each auction (the next trading day if its date isn't one) and of its announcement."""
    a = auctions[auctions.auction_date >= cal[0]].copy()   # auctions before the first fund return don't count
    a['idx'] = cal.searchsorted(a.auction_date)
    a['moved'] = ~a.auction_date.isin(cal)
    ann = a.announce_date.fillna(a.auction_date)
    a['ann_idx'] = cal.searchsorted(ann)
    return a


# ---------------------------------------------------------------- rules

def position(test, prm, a, n):
    """0/1 position for each of the first n calendar days (PLAN.md section 5). a: auction_positions() output."""
    ev = a[a.term.isin(SETS[test])]
    idx = ev.idx.to_numpy()
    if test in ('A1', 'A2', 'A3'):
        p = np.zeros(n)
        for i in idx:
            lo = i + prm['e'] + 1
            p[max(lo, 0):max(min(lo + prm['N'], n), 0)] = 1
        return p
    if test == 'A4':
        p = np.ones(n)
        for i in idx:
            p[max(i - prm['M'] + 1, 0):max(min(i + 1, n), 0)] = 0
        return p
    return supply_position(ev, prm['h'], n)


def supply_position(ev, h, n):
    """A5: in the fund on day t iff dollars auctioned on days t-h..t-1 >= dollars to come on days t..t+h-1, where an
    amount to come is the announced one if announced by day t-1, else the last same-term auction's amount."""
    idx = ev.idx.to_numpy()
    amt = ev.amount.to_numpy(dtype=float)
    ann = ev.ann_idx.to_numpy()
    term = ev.term.to_numpy()
    by_term = {k: (idx[term == k], amt[term == k]) for k in np.unique(term)}
    p = np.ones(n)
    for t in range(n):
        past = np.nansum(amt[(idx >= t - h) & (idx <= t - 1)])
        nxt = 0.0
        for j in np.nonzero((idx >= t) & (idx <= t + h - 1))[0]:
            if ann[j] <= t - 1 and np.isfinite(amt[j]):
                nxt += amt[j]
            else:
                ti, ta = by_term[term[j]]
                k = np.searchsorted(ti, t - 1, side='right') - 1   # last same-term auction on or before day t-1
                while k >= 0 and not np.isfinite(ta[k]):
                    k -= 1
                nxt += ta[k] if k >= 0 else 0.0
        p[t] = 1.0 if past >= nxt else 0.0
    return p


# ---------------------------------------------------------------- returns and stats

def net_returns(p, rf, rb, cost):
    """Daily net returns of a 0/1 position array p (p[t] applies to day t); a switch costs `cost` on its first day."""
    p = np.asarray(p, dtype=float)
    sw = np.abs(np.diff(np.concatenate([p[:1], p])))
    return p * rf + (1 - p) * rb - cost * sw


def growth(r):
    """Log growth per year of daily simple returns (252 trading days a year)."""
    r = np.asarray(r)
    return float(np.log1p(r).sum() * 252 / len(r))


def years(days):
    days = pd.DatetimeIndex(days)
    return (days[-1] - days[0]).days / 365.25 + 1 / 252


def cagr(r, days):
    return float(np.exp(np.log1p(np.asarray(r)).sum() / years(days)) - 1)


def max_drawdown(r):
    w = np.cumprod(1 + np.asarray(r))
    return float((w / np.maximum.accumulate(w) - 1).min())


def sharpe(r, rb):
    x = np.asarray(r) - np.asarray(rb)
    return float(x.mean() / x.std(ddof=1) * np.sqrt(252)) if x.std() > 0 else float('nan')


def block_boot_p(d, block, draws, rng, batch=1000):
    """One-sided P that mean(d) <= 0: circular block bootstrap of d centred on 0; P = share of draws whose mean is at
    least the observed mean (PLAN.md section 7)."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    obs = d.mean()
    x = d - obs
    nb = int(np.ceil(n / block))
    hits = 0
    for b0 in range(0, draws, batch):
        b = min(batch, draws - b0)
        starts = rng.integers(0, n, size=(b, nb))
        ix = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(b, -1)[:, :n] % n
        hits += int((x[ix].mean(axis=1) >= obs).sum())
    return (hits + 1) / (draws + 1)


def month_slices(days):
    m = pd.DatetimeIndex(days).to_period('M')
    cuts = np.nonzero(np.r_[True, m[1:] != m[:-1], True])[0]
    return [(int(cuts[i]), int(cuts[i + 1])) for i in range(len(cuts) - 1)]


def anchors(q, kind, shift):
    """Days a pattern's windows are anchored to: for post-auction windows the implied auction day (first held day
    minus e+1); for step-out windows the last day out (the auction day)."""
    q = np.asarray(q)
    if kind == 'post':
        st = np.nonzero((q[1:] == 1) & (q[:-1] == 0))[0] + 1
        if q[0] == 1:
            st = np.r_[0, st]
        return st.astype(int) - shift
    en = np.nonzero((q[:-1] == 0) & (q[1:] == 1))[0]
    if q[-1] == 0:
        en = np.r_[en, len(q) - 1]
    return en.astype(int)


def random_paths(p, rf, rb, cost, days, aux_days, kind, shift, draws, rng, batch=500, exact=True):
    """Random-timing null: each month's in/out pattern rotated by a random number of trading days.

    exact=True (the bar, Amendment 7): any rotation 0..L-1 (the full group of within-month rotations, so the test is
    exact when timing doesn't matter). exact=False (PLAN.md section 8 as first written; context only): rotations of
    3..L-3 days and, for the auction rules, only those whose rotated windows anchor on no auction day of the rule's
    set (else any of them); the self-test showed this version gives P < 0.01 in 1.5-6.5% of no-effect histories.

    Each random path is charged the rule's own trading costs (Amendment 6): rotating month by month breaks runs that
    cross a month's end, which adds switches that have nothing to do with timing.

    Returns (total log return of each random path, share of months with no allowed offset)."""
    p = np.asarray(p, dtype=float)
    sl = month_slices(days)
    aux = np.zeros(len(p), dtype=bool)
    aux_days = np.asarray(aux_days)
    aux[aux_days[(aux_days >= 0) & (aux_days < len(p))]] = True
    pats = []
    fallback = 0
    for a, b in sl:
        L = b - a
        offs = list(range(L)) if exact else (list(range(3, L - 2)) if L >= 6 else [0])
        mats = np.array([np.roll(p[a:b], o) for o in offs])
        if kind in ('post', 'out') and not exact:
            ok = []
            for k in range(len(offs)):
                an = anchors(mats[k], kind, shift)
                an = an[(an >= 0) & (an < L)] + a
                ok.append(not aux[an].any())
            ok = np.array(ok)
            if ok.any():
                mats = mats[ok]
            else:
                fallback += 1
        pats.append(mats)
    gross = p * rf + (1 - p) * rb
    drag = float(np.log1p(net_returns(p, rf, rb, cost)).sum() - np.log1p(gross).sum())
    out = np.empty(draws)
    for b0 in range(0, draws, batch):
        b = min(batch, draws - b0)
        q = np.empty((b, len(p)))
        for (a, e), mats in zip(sl, pats):
            q[:, a:e] = mats[rng.integers(0, len(mats), size=b)]
        r = q * rf[None, :] + (1 - q) * rb[None, :]
        out[b0:b0 + b] = np.log1p(r).sum(axis=1) + drag
    return out, fallback / len(sl)


def evaluate(test, prm, a, r, cal, lo, hi, cost, draws, seed, with_null=True, p_all=None):
    """All numbers for one rule on days lo..hi (inclusive dates): the three bar tests and descriptive stats."""
    if p_all is None:
        p_all = position(test, prm, a, len(cal))
    p_all = p_all[:len(r)]
    sel = (r.index >= pd.Timestamp(lo)) & (r.index <= pd.Timestamp(hi))
    days = r.index[sel]
    f = FUND[test]
    rf, rb = r[f].to_numpy()[sel], r['BILL'].to_numpy()[sel]
    p = p_all[sel]
    R = net_returns(p, rf, rb, cost)
    out = dict(test=test, prm=prm, fund=f, cost=cost, start=str(days[0].date()), end=str(days[-1].date()),
               days=int(len(days)), share_in=float(p.mean()),
               switches_per_year=float(np.abs(np.diff(p)).sum() / years(days)),
               growth=growth(R), cagr=cagr(R, days), cagr_fund=cagr(rf, days), cagr_bill=cagr(rb, days),
               end_2000=float(2000 * np.prod(1 + R)), end_2000_fund=float(2000 * np.prod(1 + rf)),
               end_2000_bill=float(2000 * np.prod(1 + rb)), mdd=max_drawdown(R), mdd_fund=max_drawdown(rf),
               sharpe=sharpe(R, rb), sharpe_fund=sharpe(rf, rb))
    d_f, d_b = R - rf, R - rb
    out['gap_fund_per_year'] = float(d_f.mean() * 252)
    out['gap_bill_per_year'] = float(d_b.mean() * 252)
    yr = pd.Series(np.log1p(R), index=days).groupby(days.year).sum()
    yf = pd.Series(np.log1p(rf), index=days).groupby(days.year).sum()
    yb = pd.Series(np.log1p(rb), index=days).groupby(days.year).sum()
    out['yearly'] = {int(y): dict(rule=float(np.expm1(yr[y])), fund=float(np.expm1(yf[y])),
                                  bill=float(np.expm1(yb[y]))) for y in yr.index}
    if not with_null:
        return out
    rng = np.random.default_rng(seed)
    out['p_fund'] = block_boot_p(d_f, 21, draws, rng)
    out['p_bill'] = block_boot_p(d_b, 21, draws, rng)
    mo = pd.Series(d_f, index=days).groupby(days.to_period('M')).sum().to_numpy()
    out['p_fund_monthly'] = block_boot_p(mo, 3, draws, rng)
    kind = 'post' if test in ('A1', 'A2', 'A3') else ('out' if test == 'A4' else 'none')
    shift = prm.get('e', 0) + 1
    ev = a[a.term.isin(SETS[test])].idx.to_numpy()
    first = int(np.nonzero(sel)[0][0])
    obs = float(np.log1p(R).sum())
    rnd, _ = random_paths(p, rf, rb, cost, days, ev - first, kind, shift, draws, rng, exact=True)
    out['p_random'] = float(((rnd >= obs).sum() + 1) / (draws + 1))
    out['random_median_cagr'] = float(np.exp(np.median(rnd) / years(days)) - 1)
    rnd2, fb = random_paths(p, rf, rb, cost, days, ev - first, kind, shift, draws, rng, exact=False)
    out['p_random_nonauction'] = float(((rnd2 >= obs).sum() + 1) / (draws + 1))
    out['random_nonauction_median_cagr'] = float(np.exp(np.median(rnd2) / years(days)) - 1)
    out['random_fallback_months'] = fb
    out['passes'] = bool(out['p_fund'] < 0.01 and out['p_bill'] < 0.01 and out['p_random'] < 0.01
                         and out['gap_fund_per_year'] > 0 and out['gap_bill_per_year'] > 0)
    return out


def event_path(a, terms, x, lo, hi, k=5):
    """Average of x (a daily Series on the trading days) on event days -k..+k around auctions of `terms` held in
    lo..hi, with its standard error, in bp."""
    idx = a[a.term.isin(terms) & (a.auction_date >= pd.Timestamp(lo)) & (a.auction_date <= pd.Timestamp(hi))].idx
    v = x.to_numpy()
    rows = {}
    for j in range(-k, k + 1):
        w = np.array([v[i + j] for i in idx if 0 <= i + j < len(v)])
        w = w[np.isfinite(w)]   # days outside the period are NaN
        rows[j] = dict(mean_bp=float(w.mean() * 1e4), se_bp=float(w.std(ddof=1) / np.sqrt(len(w)) * 1e4),
                       n=int(len(w)))
    return rows


def yield_path(a, terms, y, lo, hi, k=5):
    """Average Y(k) - Y(0) in bp for one par-yield series y (on the bond market's own days), like the paper's
    Table II."""
    ev = a[a.term.isin(terms) & (a.auction_date >= pd.Timestamp(lo)) & (a.auction_date <= pd.Timestamp(hi))]
    y = y.dropna()
    pos = y.index.searchsorted(ev.auction_date)
    v = y.to_numpy()
    rows = {}
    for j in range(-k, k + 1):
        w = np.array([(v[i + j] - v[i]) * 100 for i, dt in zip(pos, ev.auction_date)
                      if 0 <= i + j < len(v) and i < len(v) and y.index[i] == dt])
        rows[j] = dict(mean_bp=float(w.mean()), se_bp=float(w.std(ddof=1) / np.sqrt(len(w))) if j else 0.0,
                       n=int(len(w)))
    return rows
