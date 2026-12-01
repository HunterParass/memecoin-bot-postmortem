"""The rule engine and the lead-lag statistics (PLAN.md sections 3-6). Works one calendar month at a time.

A month is a dict:
  n        minutes in the month
  btc      BTC log close, carried forward (float64, n)
  syms     altcoin base assets (A), e.g. "ETH" for ETHUSDT
  lc       altcoin log close, carried forward (float32, n x A; NaN before the first trade)
  lo       altcoin log open (float32, n x A; NaN where the minute has no trade)
  tr       the minute has a trade (bool, n x A)
  slip     slippage tier a side for each altcoin (fraction, A)
  fund     optional cumulative funding (n x A; perps): settlements strictly inside the hold are charged
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, raw_dir

FEES = {"spot": {"gross": 0.0, "low": 0.00075, "base": 0.0010, "stress": 0.0010},
        "perp": {"gross": 0.0, "low": 0.00045, "base": 0.0005, "stress": 0.0005}}
SLIP_MULT = {"gross": 0.0, "low": 0.5, "base": 1.0, "stress": 2.0}
FOLLOW = 0.5  # "has not moved yet": moved less than half as much as BTC in BTC's direction


def slip_tier(avg_daily_qv):
    if avg_daily_qv >= 100e6:
        return 0.0002
    if avg_daily_qv >= 20e6:
        return 0.0005
    return 0.0010


def half_of(month):
    return f"{month[:4]}-01-01" if int(month[5:]) <= 6 else f"{month[:4]}-07-01"


_UNI = {}


def universe_rows(month):
    if not _UNI:
        _UNI.update(json.loads((HERE / "universe.json").read_text())["dates"])
    return _UNI[half_of(month)]


def ffill(a):
    """Carry the last finite value forward along axis 0."""
    a = a.copy()
    if a.ndim == 1:
        idx = np.where(np.isfinite(a), np.arange(len(a)), 0)
        np.maximum.accumulate(idx, out=idx)
        out = a[idx]
        out[~np.isfinite(a[idx])] = np.nan
        return out
    idx = np.where(np.isfinite(a), np.arange(a.shape[0])[:, None], 0)
    np.maximum.accumulate(idx, axis=0, out=idx)
    out = np.take_along_axis(a, idx, axis=0)
    return out


def load_month(month, kind="spot", only=None):
    """Load BTC and the month's universe altcoins (those with data). kind 'spot' or 'perp'."""
    base = raw_dir(f"min1_{kind}")
    z = np.load(base / "BTCUSDT" / f"{month}.npz")
    btc = np.log(ffill(z["close"]))
    rows = [r for r in universe_rows(month) if (base / (r["base"] + "USDT") / f"{month}.npz").exists()]
    if only is not None:
        rows = [r for r in rows if r["base"] in only]
    n = len(btc)
    A = len(rows)
    lc = np.full((n, A), np.nan, dtype="float32")
    lo = np.full((n, A), np.nan, dtype="float32")
    tr = np.zeros((n, A), dtype=bool)
    for j, r in enumerate(rows):
        a = np.load(base / (r["base"] + "USDT") / f"{month}.npz")
        c, o, q = a["close"], a["open"], a["qv"]
        t = np.isfinite(c) & (q > 0)
        tr[:, j] = t
        cc = np.where(t, c, np.nan)
        lc[:, j] = np.log(ffill(cc))
        lo[:, j] = np.where(t, np.log(np.where(t, o, 1.0)), np.nan)
    m = {"month": month, "n": n, "btc": btc, "syms": [r["base"] for r in rows], "lc": lc, "lo": lo, "tr": tr,
         "slip": np.array([slip_tier(r["avg_daily_qv_usd"]) for r in rows]), "fund": None}
    if kind == "perp":
        m["fund"] = load_funding(month, m["syms"], n)
    return m


def load_funding(month, syms, n):
    """Cumulative funding (n x A): fcum[t, j] = sum of symbol j's settlement rates at minutes <= t. A settlement at
    time T is put on the minute that ends at T (index (T - month start) / 1 min - 1)."""
    import pandas as pd
    ms0 = int(pd.Timestamp(month + "-01").value // 10**6)
    f = np.zeros((n, len(syms)))
    d = raw_dir("funding")
    for j, s in enumerate(syms):
        p = d / f"{s}USDT-{month}.npz"
        if not p.exists():
            continue
        z = np.load(p)
        i = (z["t"] - ms0) // 60000 - 1
        ok = (i >= 0) & (i < n)
        np.add.at(f[:, j], i[ok], z["rate"][ok])
    return np.cumsum(f, axis=0)


def signals(btc, N, X, step=1):
    """Minutes t at which |ln BTC(t) - ln BTC(t - N)| >= X (t = N-1 + k*step... for 5-minute bars, step=5)."""
    R = np.full(len(btc), np.nan)
    R[N:] = btc[N:] - btc[:-N]
    t = np.arange(len(btc))
    ok = np.isfinite(R) & (np.abs(R) >= X - 1e-12) & (t >= N)
    if step > 1:
        ok &= (t % step) == step - 1
    return np.nonzero(ok)[0], R


def run_rule(m, X, M, K, N=1, step=1, sides="long", delay=0, kind="spot", scen="base", alt_ok=None, btc=None,
             with_detail=False):
    """Run the rule on one month. Returns a list of trades: (entry minute, net log return of the account,
    gross mean simple return, n altcoins, side, [alt indexes])."""
    btc = m["btc"] if btc is None else btc
    lc, lo, tr, n = m["lc"], m["lo"], m["tr"], m["n"]
    cost_side = FEES[kind][scen] + SLIP_MULT[scen] * m["slip"]
    sig, R = signals(btc, N, X, step)
    out = []
    busy_until = -1
    last_ok = n - M - 3
    for t in sig:
        if t <= busy_until or t > last_ok:
            continue
        s = 1.0 if R[t] > 0 else -1.0
        if sides == "long" and s < 0:
            continue
        Ri = lc[t] - lc[t - N]
        cand = tr[t] & np.isfinite(Ri) & (s * Ri <= FOLLOW * abs(R[t]))
        if alt_ok is not None:
            cand &= alt_ok
        idx = np.nonzero(cand)[0]
        if len(idx) == 0:
            continue
        idx = idx[np.argsort(s * Ri[idx], kind="stable")][:K]
        te = t + 1
        idx = idx[tr[te, idx]]
        if len(idx) == 0:
            continue
        if delay == 0:
            pe = lo[te, idx].astype("float64")
            tx = t + M
        else:
            pe = lc[te, idx].astype("float64")
            tx = t + 1 + M
        px = lc[tx, idx].astype("float64")
        g = s * np.expm1(px - pe)
        net = g - 2 * cost_side[idx]
        if m.get("fund") is not None:
            net -= s * (m["fund"][tx - 1, idx] - m["fund"][te - 1, idx])  # settlements strictly inside the hold
        busy_until = tx
        acct = float(np.log1p(net.mean()))
        out.append((int(te), acct, float(g.mean()), len(idx), int(s), idx.tolist() if with_detail else None))
    return out


def daily(trades_by_month, days_by_month):
    """Daily net log P&L over all days of the given months (days without a trade = 0)."""
    vals = []
    for month, nd in days_by_month:
        d = np.zeros(nd)
        for tr in trades_by_month.get(month, []):
            d[tr[0] // 1440] += tr[1]
        vals.append(d)
    return np.concatenate(vals) if vals else np.zeros(0)


def block_boot(x, block=7, draws=20000, seed=0):
    """Circular moving-block bootstrap of the mean. Returns (centred P, uncentred position)."""
    rng = np.random.default_rng(seed)
    n = len(x)
    nb = int(np.ceil(n / block))
    xx = np.concatenate([x, x[:block]])
    obs = x.mean()
    means = np.empty(draws)
    for i in range(0, draws, 1000):
        k = min(1000, draws - i)
        starts = rng.integers(0, n, size=(k, nb))
        idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(k, -1)[:, :n]
        means[i:i + k] = xx[idx].mean(axis=1)
    p_centred = (1 + np.sum(means - obs >= obs)) / (draws + 1)
    p_uncentred = (1 + np.sum(means <= 0)) / (draws + 1)
    return float(p_centred), float(p_uncentred)


# ---------- lead-lag statistics (sufficient statistics, accumulated over months) ----------
LAGS_X = list(range(-5, 11))  # cross-correlation lags (minutes); k > 0: BTC leads
NL = 10                       # distributed-lag regression: b_0..b_10
LAGS_X5 = list(range(-3, 7))  # 5-minute bars
NL5 = 6


def lag_stats_month(btc, lc, step=1):
    """Per altcoin sufficient statistics for one month at a resolution of `step` minutes (dict of arrays over
    altcoins). Regression design: 1, rb(t), rb(t-1), ..., rb(t-nl), r_alt(t-1). Cross-correlation sums for each lag
    k (k > 0: BTC leads): n, sum a, sum b, sum a^2, sum b^2, sum ab with a = rb(t), b = r_alt(t+k)."""
    if step > 1:
        n = (len(btc) // step) * step
        btc = btc[step - 1:n:step]
        lc = lc[step - 1:n:step]
    rb = np.diff(btc)
    ra = np.diff(lc.astype("float64"), axis=0)
    lags = LAGS_X if step == 1 else LAGS_X5
    nl = NL if step == 1 else NL5
    A = ra.shape[1]
    T = len(rb)
    res = {"n": np.zeros(A), "xx": np.zeros((A, nl + 3, nl + 3)), "xy": np.zeros((A, nl + 3)), "yy": np.zeros(A),
           "cc": np.zeros((A, len(lags), 6))}
    pad = max(nl + 1, max(abs(k) for k in lags))
    tt0 = np.arange(pad, T - pad)
    for j in range(A):
        y = ra[:, j]
        good = np.isfinite(y[tt0]) & np.isfinite(y[tt0 - 1])
        for k in range(0, nl + 1):
            good &= np.isfinite(rb[tt0 - k])
        tt = tt0[good]
        if len(tt) < 200:
            continue
        Xd = np.column_stack([np.ones(len(tt))] + [rb[tt - k] for k in range(nl + 1)] + [y[tt - 1]])
        res["n"][j] = len(tt)
        res["xx"][j] = Xd.T @ Xd
        res["xy"][j] = Xd.T @ y[tt]
        res["yy"][j] = y[tt] @ y[tt]
        for i, k in enumerate(lags):
            b = y[tt + k]
            a = rb[tt]
            ok = np.isfinite(b)
            a, b = a[ok], b[ok]
            res["cc"][j, i] = [len(a), a.sum(), b.sum(), a @ a, b @ b, a @ b]
    return res


def event_stats_month(btc, lc, tr, thr=0.005, horizons=(1, 2, 5, 10, 30)):
    """After a BTC minute with |return| >= thr: altcoin returns in BTC's direction over the next h minutes (from the
    close of the signal minute), for all altcoins traded in that minute and for those that moved < half as much.
    Returns per altcoin sums and counts: shape (A, 2 groups, len(horizons), 2 [sum, count])."""
    rb = np.full(len(btc), np.nan)
    rb[1:] = np.diff(btc)
    A = lc.shape[1]
    out = np.zeros((A, 2, len(horizons), 2))
    H = max(horizons)
    ev = np.nonzero(np.isfinite(rb) & (np.abs(rb) >= thr))[0]
    ev = ev[(ev >= 1) & (ev < len(btc) - H)]
    for t in ev:
        s = np.sign(rb[t])
        ri = (lc[t] - lc[t - 1]).astype("float64")
        okt = tr[t] & np.isfinite(ri)
        lag = okt & (s * ri <= FOLLOW * abs(rb[t]))
        for hi, h in enumerate(horizons):
            fwd = s * (lc[t + h] - lc[t]).astype("float64")
            f = np.isfinite(fwd)
            for g, msk in enumerate((okt & f, lag & f)):
                out[msk, g, hi, 0] += fwd[msk]
                out[msk, g, hi, 1] += 1
    return out


# ---------- nulls (PLAN.md section 6) ----------
def null_random_times(months, trades, M, delay, kind, scen, draws=10000, seed=0):
    """N1: each trade moved to a random minute of the same UTC day (where all its altcoins trade and the hold stays
    inside the day), same altcoins, side, hold and costs. trades: [(month, entry minute, [alt idx], side)].
    Returns the draws' total net log P&L."""
    rng = np.random.default_rng(seed)
    totals = np.zeros(draws)
    for month, te, idx, s in trades:
        m = months[month]
        idx = np.asarray(idx)
        d0 = (te // 1440) * 1440
        hi = min(d0 + 1440, m["n"]) - M - delay  # exit minute te' - 1 + M + delay stays inside the day
        cand = np.arange(max(d0, 1), hi)
        cand = cand[m["tr"][cand][:, idx].all(axis=1)]
        if len(cand) == 0:
            continue
        tx = cand - 1 + M + delay
        pe = (m["lo"] if delay == 0 else m["lc"])[cand][:, idx].astype("float64")
        px = m["lc"][tx][:, idx].astype("float64")
        c = FEES[kind][scen] + SLIP_MULT[scen] * m["slip"][idx]
        net = s * np.expm1(px - pe) - 2 * c
        if m.get("fund") is not None:
            net -= s * (m["fund"][tx - 1][:, idx] - m["fund"][cand - 1][:, idx])
        v = np.log1p(net.mean(axis=1))
        totals += v[rng.integers(0, len(v), size=draws)]
    return totals


def shifted_btc(btc, rng):
    """BTC's minute returns shifted in time by a random 1 day to (month length - 1 day), wrapping around."""
    rb = np.nan_to_num(np.diff(btc))
    o = int(rng.integers(1440, len(rb) - 1440))
    return np.concatenate([[btc[0]], btc[0] + np.cumsum(np.roll(rb, o))])


def null_shuffled_btc(months, rule_kw, draws=1000, seed=0, alt_ok_fn=None):
    """N2: the whole rule rerun with BTC's returns shifted in time within each month. Returns the draws' totals."""
    rng = np.random.default_rng(seed)
    totals = np.zeros(draws)
    for i in range(draws):
        tot = 0.0
        for m in months.values():
            ao = alt_ok_fn(m) if alt_ok_fn else None
            tr = run_rule(m, btc=shifted_btc(m["btc"], rng), alt_ok=ao, **rule_kw)
            tot += sum(x[1] for x in tr)
        totals[i] = tot
    return totals
