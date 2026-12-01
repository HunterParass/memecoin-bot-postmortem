"""Events, races, trades, portfolios and the block bootstrap for the round-number study (definitions: PLAN.md).

Everything works on closes except the touch (the bar's high or low). "Next bar at or after i whose value crosses a
threshold" questions are answered with sparse tables (range min/max, binary lifting), vectorised over many levels or
events at once, so 200 placebo grids stay cheap.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

DAY = np.timedelta64(1, "D")
FIVE = np.timedelta64(5, "m")


# ---------------------------------------------------------------- sparse tables


def build(x, kind):
    """Range-min (kind 'min') or range-max table: tabs[j][i] = min/max of x[i : i + 2**j] (clipped at the end).
    NaN never satisfies a query (it is +inf in a min table, -inf in a max table)."""
    pad = np.inf if kind == "min" else -np.inf
    f = np.minimum if kind == "min" else np.maximum
    x = np.where(np.isfinite(x), x, pad).astype(np.float32)
    n = len(x)
    levels = max(1, int(np.ceil(np.log2(n + 1))))
    tabs = [x]
    for j in range(1, levels):
        prev, s = tabs[-1], 1 << (j - 1)
        nxt = prev.copy()
        if s < n:
            nxt[:-s] = f(prev[:-s], prev[s:])
        tabs.append(nxt)
    return tabs


def next_le(tabs, start, thr):
    """First index >= start whose value is <= thr (min table); >= n when there is none."""
    n = len(tabs[0])
    pos = np.array(start, dtype=np.int64, copy=True)
    thr = np.asarray(thr, dtype=np.float64)
    for j in range(len(tabs) - 1, -1, -1):
        ok = pos < n
        if not ok.any():
            break
        v = tabs[j][np.minimum(pos, n - 1)]
        pos = pos + ((ok & (v > thr)).astype(np.int64) << j)
    return pos


def next_ge(tabs, start, thr):
    """First index >= start whose value is >= thr (max table); >= n when there is none."""
    n = len(tabs[0])
    pos = np.array(start, dtype=np.int64, copy=True)
    thr = np.asarray(thr, dtype=np.float64)
    for j in range(len(tabs) - 1, -1, -1):
        ok = pos < n
        if not ok.any():
            break
        v = tabs[j][np.minimum(pos, n - 1)]
        pos = pos + ((ok & (v < thr)).astype(np.int64) << j)
    return pos


# ---------------------------------------------------------------- assets


class Asset:
    def __init__(self, name, t, o, h, lo, c, sig, crypto=None, end=None):
        if end is not None:
            k = int(np.searchsorted(t, end))
            t, o, h, lo, c, sig = t[:k], o[:k], h[:k], lo[:k], c[:k], sig[:k]
        self.name = name
        self.crypto = common.is_crypto(name) if crypto is None else crypto
        self.t, self.o, self.h, self.lo, self.c, self.sig = t, o, h, lo, c, sig
        self.n = len(t)
        self.day = t.astype("datetime64[D]")
        self.lr = np.r_[0.0, np.diff(np.log(c))]
        if self.crypto:
            self.hz = np.searchsorted(t, t + 3 * DAY, side="right") - 1
        else:
            self.hz = np.minimum(np.arange(self.n) + 10, self.n - 1)
        self.cmin = build(c, "min")
        self.cmax = build(c, "max")
        first_sig = int(np.flatnonzero(np.isfinite(sig))[0])
        start = first_sig
        if name in ("BTC", "ETH"):
            start = max(start, int(np.searchsorted(t, common.EVENTS_FROM)))
        self.first_event = start

    def idx_at(self, when):
        return int(np.searchsorted(self.t, when))

    def later(self, i, bars=None, minutes=None):
        """Index of the last bar at or before t[i] + minutes (crypto) or i + bars (ETFs); -1 if past the data."""
        if minutes is not None:
            j = np.searchsorted(self.t, self.t[i] + np.timedelta64(minutes, "m"), side="right") - 1
            beyond = self.t[-1] < self.t[i] + np.timedelta64(minutes, "m")
        else:
            j = i + bars
            beyond = j > self.n - 1
        return np.where(beyond, -1, np.minimum(j, self.n - 1))


def load(name, end=None):
    z = np.load(os.path.join(common.scratch(), "prepared", f"{name}.npz"))
    return Asset(name, z["t"], z["o"], z["h"], z["lo"], z["c"], z["sig"], end=end)


# ---------------------------------------------------------------- level grids


def grid_levels(A, spacing, offset):
    lo = np.nanmin(A.lo) * 0.8
    hi = np.nanmax(A.h) * 1.25
    k0 = max(0, int(np.floor(lo / spacing - offset)))
    k1 = int(np.ceil(hi / spacing - offset)) + 1
    lev = (np.arange(k0, k1) + offset) * spacing
    return lev[lev > 0]


def _alternate(levels, arm, hit, n):
    """Arm, then the first hit strictly after arming, then re-arm strictly after the hit, ... for every level at
    once. Returns (level index, hit bar) pairs."""
    pos = np.zeros(len(levels), dtype=np.int64)
    idx = np.arange(len(levels))
    out_l, out_b = [], []
    while idx.size:
        a = arm(pos[idx], levels[idx])
        live = a < n
        idx, a = idx[live], a[live]
        if not idx.size:
            break
        b = hit(a + 1, levels[idx])
        live = b < n
        idx, b = idx[live], b[live]
        out_l.append(idx)
        out_b.append(b)
        pos[idx] = b + 1
    if not out_l:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    li, bi = np.concatenate(out_l), np.concatenate(out_b)
    o = np.lexsort((li, bi))
    return li[o], bi[o]


def level_events(A, kappa, grids, want=("touch", "cross")):
    """grids: {name: (spacing, offset)}. Returns {name: {"touch": dict, "cross": dict}} with arrays
    lev, bar, dir (+1 = from below, -1 = from above), events before A.first_event dropped."""
    X = kappa * A.sig
    out = {g: {} for g in grids}
    levels = {g: grid_levels(A, s, f) for g, (s, f) in grids.items()}
    for d in (1, -1):
        if d == 1:
            Y = build(A.c / (1 - X), "min")       # armed: close <= L(1 - X)
            arm = lambda s, L: next_le(Y, s, L)    # noqa: E731
        else:
            Y = build(A.c / (1 + X), "max")       # armed: close >= L(1 + X)
            arm = lambda s, L: next_ge(Y, s, L)    # noqa: E731
        for kind in want:
            if kind == "touch":
                if d == 1:
                    Z = build(A.h / (1 - X / 10), "max")      # high reaches L(1 - X/10)
                    hit = lambda s, L: next_ge(Z, s, L)        # noqa: E731
                else:
                    Z = build(A.lo / (1 + X / 10), "min")     # low reaches L(1 + X/10)
                    hit = lambda s, L: next_le(Z, s, L)        # noqa: E731
            else:
                if d == 1:
                    Z = build(A.c / (1 + X / 10), "max")      # close at or above L(1 + X/10)
                    hit = lambda s, L: next_ge(Z, s, L)        # noqa: E731
                else:
                    Z = build(A.c / (1 - X / 10), "min")      # close at or below L(1 - X/10)
                    hit = lambda s, L: next_le(Z, s, L)        # noqa: E731
            for g in grids:
                li, bi = _alternate(levels[g], arm, hit, A.n)
                keep = bi >= A.first_event
                rec = out[g].setdefault(kind, {"lev": [], "bar": [], "dir": []})
                rec["lev"].append(levels[g][li[keep]])
                rec["bar"].append(bi[keep])
                rec["dir"].append(np.full(int(keep.sum()), d, dtype=np.int8))
            del Z
        del Y
    for g in out:
        for kind in out[g]:
            r = out[g][kind]
            lev, bar, dr = np.concatenate(r["lev"]), np.concatenate(r["bar"]), np.concatenate(r["dir"])
            o = np.argsort(bar, kind="stable")
            out[g][kind] = {"lev": lev[o], "bar": bar[o], "dir": dr[o]}
    return out


def ath_events(A, kappa, mults, g):
    """Upward crosses of ATH x (1 - m g) (ATH = highest earlier high). {m: bar array}."""
    X = kappa * A.sig
    prev = np.r_[np.nan, np.maximum.accumulate(A.h)[:-1]]
    out = {}
    with np.errstate(invalid="ignore"):
        for m in mults:
            lev = prev * (1 - m * g)
            arm = np.flatnonzero(A.c <= lev * (1 - X))
            hit = np.flatnonzero(A.c >= lev * (1 + X / 10))
            bars, pos = [], 0
            while True:
                i = np.searchsorted(arm, pos)
                if i >= len(arm):
                    break
                j = np.searchsorted(hit, arm[i] + 1)
                if j >= len(hit):
                    break
                bars.append(hit[j])
                pos = hit[j] + 1
            b = np.array(bars, dtype=np.int64)
            out[m] = b[b >= A.first_event]
    return out


# ---------------------------------------------------------------- races and speed


def races(A, kappa, ev):
    """Bounce (1) / cross (0) / unresolved (-1) for touches ev = {lev, bar, dir}."""
    lev, u, d = ev["lev"], ev["bar"], ev["dir"]
    X = kappa * A.sig[u]
    up_i = next_ge(A.cmax, u, lev * (1 + X))
    dn_i = next_le(A.cmin, u, lev * (1 - X))
    end = A.hz[u]
    if A.crypto:
        censored = A.t[-1] < A.t[u] + 3 * DAY
    else:
        censored = u + 10 > A.n - 1
    bounce_i = np.where(d == 1, dn_i, up_i)
    cross_i = np.where(d == 1, up_i, dn_i)
    first = np.minimum(bounce_i, cross_i)
    res = np.where(bounce_i < cross_i, 1, 0)
    res = np.where(first <= end, res, -1)
    res = np.where((first > end) & censored, -2, res)  # -2: the data ended first (fit truncation)
    return res.astype(np.int8)


def speeds(A, ev, horizon):
    """Continuation after crosses, in standard deviations of a move of that length (daily sigma x sqrt(h/day)).
    horizon: minutes (crypto) or trading days (ETFs). NaN when the data ends first."""
    v, d = ev["bar"], ev["dir"]
    if A.crypto:
        j = A.later(v, minutes=horizon)
        scale = A.sig[v] * np.sqrt(horizon / 1440.0)
    else:
        j = A.later(v, bars=horizon)
        scale = A.sig[v] * np.sqrt(horizon)
    ok = j >= 0
    out = np.full(len(v), np.nan)
    out[ok] = d[ok] * (np.log(A.c[j[ok]]) - np.log(A.c[v[ok]])) / scale[ok]
    return out


# ---------------------------------------------------------------- trades and portfolios


def trades(A, kappa, entries, lo_bar=0, hi_bar=None):
    """Long trades at the close of each entry bar in [lo_bar, hi_bar); exit at +X / -X / time limit (closes);
    signals while in a trade are skipped. Returns (entry bars, exit bars, raw signal count)."""
    hi_bar = A.n if hi_bar is None else hi_bar
    e = np.sort(entries[(entries >= lo_bar) & (entries < hi_bar)])
    if not len(e):
        return e, e, 0
    X = kappa * A.sig[e]
    tp = next_ge(A.cmax, e + 1, A.c[e] * (1 + X))
    sl = next_le(A.cmin, e + 1, A.c[e] * (1 - X))
    x = np.minimum(np.minimum(tp, sl), A.hz[e])
    x = np.minimum(x, A.n - 1)
    keep, last = [], -1
    for i in range(len(e)):
        if e[i] > last and e[i] < A.n - 1:
            keep.append(i)
            last = x[i]
    keep = np.array(keep, dtype=np.int64)
    return e[keep], x[keep], len(e)


def sleeve_daily(A, e, x, cost, days, rf):
    """Daily simple returns of one sleeve on calendar days `days`: in the asset during trades, T-bills otherwise."""
    nd = len(days)
    di = (A.day - days[0]).astype(np.int64)
    m = np.zeros(A.n + 1)
    np.add.at(m, e + 1, 1.0)
    np.add.at(m, x + 1, -1.0)
    mask = np.cumsum(m)[: A.n] > 0.5            # bars (e, x]: the position earns these bars' moves
    sel = (di >= 0) & (di < nd)
    logret = np.bincount(di[sel], weights=(mask * A.lr)[sel], minlength=nd)
    clog = np.zeros(nd)
    for b in (e, x):
        dd = di[b]
        ok = (dd >= 0) & (dd < nd)
        np.add.at(clog, dd[ok], np.log(1 - cost))
    if A.crypto:
        nb = np.bincount(di[sel], minlength=nd)
        frac = np.bincount(di[sel], weights=mask[sel].astype(float), minlength=nd) / np.maximum(nb, 1)
    else:
        k = np.searchsorted(A.day, days)              # the trading day whose bar covers calendar day d
        frac = np.where(k < A.n, mask[np.minimum(k, A.n - 1)].astype(float), 0.0)
    return np.exp(logret + clog) * (1 + rf * (1 - frac)) - 1


def portfolio(sleeves):
    return np.mean(np.vstack(sleeves), axis=0)


def perf(r, rf):
    ex = r - rf
    eq = np.cumprod(1 + r)
    yrs = len(r) / 365.0
    dd = eq / np.maximum.accumulate(eq) - 1
    return {"total": float(eq[-1] - 1), "cagr": float(eq[-1] ** (1 / yrs) - 1),
            "sharpe": float(ex.mean() / ex.std(ddof=1) * np.sqrt(365)) if ex.std() > 0 else 0.0,
            "max_dd": float(dd.min()), "mean_excess_day": float(ex.mean())}


# ---------------------------------------------------------------- bootstrap


def boot_starts(n_days, n_boot=common.N_BOOT, block=common.BLOCK_DAYS, seed=common.SEED_BOOT):
    rng = np.random.default_rng(seed)
    nb = max(1, int(round(n_days / block)))
    return rng.integers(0, n_days, size=(n_boot, nb))


def boot_sum(x, starts, block=common.BLOCK_DAYS):
    """Circular moving-block resampled sums of a daily series x (n_days,) for each row of starts."""
    xx = np.r_[x, x[:block]]
    cs = np.r_[0.0, np.cumsum(xx)]
    n = len(x)
    bs = cs[np.arange(n) + block] - cs[np.arange(n)]
    return bs[starts].sum(axis=1)


def boot_days(starts, block=common.BLOCK_DAYS):
    return starts.shape[1] * block


def pvals(stat, boot):
    boot = np.asarray(boot, float)
    boot = boot[np.isfinite(boot)]
    p = float(np.mean(boot - stat >= stat))
    unc = float(np.mean(boot <= 0))
    se = float(boot.std(ddof=1))
    return {"stat": float(stat), "p_centred": p, "uncentred_share_le0": unc, "se": se,
            "z": float(stat / se) if se > 0 else 0.0}
