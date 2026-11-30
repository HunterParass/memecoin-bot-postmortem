"""The registered test (PLAN.md): copy insiders' open-market purchases after the Form 4 filing, against SPY and a
same-sector, same-size random null.

Usage: python -I analyze.py --panel panel.npz --meta meta.csv --filings filings_ok.csv.gz --screener screener.json
           --out results.json --monthly monthly_A.csv [--start 2017-01-01 for the Nasdaq check]

Adapted from round 5's politicians study (research/quant/round5/politicians/analyze.py): the same follower, costs,
portfolio, null and block bootstrap, with a column-chunked portfolio so a 23-year panel of ~10,000 stocks fits in
under 2 GB. Everything follows PLAN.md; constants are the plan's.
"""
import argparse
import csv
import gzip
import json
import warnings

import numpy as np
import pandas as pd

H = [21, 63, 126, 252]
HN = {21: "1m", 63: "3m", 126: "6m", 252: "12m"}
COST = 0.001  # a side
COST_STRESS_SMALL = 0.005  # a side, on the two smallest size fifths (stress check only)
START = "2004-01-01"  # signals from filings on or after this date (earlier filings are history only)
CUT = "2019-01-01"  # fitting years: filings before; scored once: filings from
N_NULL = 20
N_BOOT = 10000
BLOCK = 3
SEED = 20261130
LIQ_FLOOR = 1e6  # median daily dollar volume over the 63 trading days before a buy
REPEAT_DAYS = 30  # a company the variant bought in the previous 30 calendar days is not bought again
DROP_LAG = -0.10  # F2: lagged SPY by 10 points or more over the 63 trading days before the buy
STRATS = ["A", "C", "E", "L", "O", "F1", "F2", "F3", "F4"]
NAMES = {"A": "A all purchases", "C": "C cluster (3+)", "E": "E CEO/CFO", "L": "L large ($100k+)",
         "O": "O opportunistic", "F1": "F1 small companies", "F2": "F2 after a drop", "F3": "F3 big stake (+20%)",
         "F4": "F4 first in a year"}
K = len(STRATS) * len(H)
BAR = 0.05 / K
PUB = [("2004-2011", "2004-01-01", "2012-01-01"), ("2012-2018", "2012-01-01", "2019-01-01"),
       ("2019-2026", "2019-01-01", "2100-01-01")]
CHUNK = 512


def yahoo_symbol(t):
    return t.strip().upper().replace(".", "-").replace("/", "-")


def day_idx(days, s):
    return int(np.searchsorted(days, np.datetime64(s, "D").astype(np.int64)))


class Data:
    def __init__(self, panel, screener, meta):
        z = np.load(panel)
        self.days = z["days"].astype(np.int64)
        self.syms = [str(s) for s in z["symbols"]]
        self.j_of = {s: j for j, s in enumerate(self.syms)}
        kind = {r["symbol"]: r["type"] for r in csv.DictReader(open(meta))}
        self.equity = np.array([kind.get(s, "") == "EQUITY" for s in self.syms])
        px = z["open"]  # float32, T x J
        T, J = px.shape
        self.T, self.J = T, J
        # a one-day move of more than 10x either way is a bad stitch of two records: drop the earlier part
        self.stitch_cut = []
        for j in range(J):
            col = px[:, j]
            f = np.where(np.isfinite(col))[0]
            if len(f) < 2:
                continue
            ratio = col[f[1:]].astype(np.float64) / col[f[:-1]]
            bad = np.where((ratio > 10) | (ratio < 0.1))[0]
            if len(bad):
                col[: f[bad[-1] + 1]] = np.nan
                self.stitch_cut.append(self.syms[j])
        fin = np.isfinite(px)
        has = fin.any(0)
        self.first = np.where(has, fin.argmax(0), T)
        self.last = np.where(has, T - 1 - fin[::-1].argmax(0), -1)
        del fin
        for c0 in range(0, J, CHUNK):  # carry the last open over gaps inside a series' life
            blk = pd.DataFrame(px[:, c0:c0 + CHUNK]).ffill().to_numpy(dtype=np.float32, copy=True)
            tt = np.arange(T)[:, None]
            blk[(tt < self.first[None, c0:c0 + CHUNK]) | (tt > self.last[None, c0:c0 + CHUNK])] = np.nan
            px[:, c0:c0 + CHUNK] = blk
        self.px = px
        self.spy = self.j_of["SPY"]
        # size: the median daily dollar volume over the 63 trading days before; liquid = $1M or more
        dv = z["dvol"]
        size = np.full((T, J), np.nan, dtype=np.float32)
        for c0 in range(0, J, CHUNK):
            b = pd.DataFrame(dv[:, c0:c0 + CHUNK].astype(np.float64))
            b[b <= 0] = np.nan
            size[:, c0:c0 + CHUNK] = b.rolling(63, min_periods=20).median().shift(1).to_numpy(dtype=np.float32)
        del dv
        size[~np.isfinite(px)] = np.nan
        self.liquid = np.nan_to_num(size, nan=0.0) >= LIQ_FLOOR
        # size fifths, ranked each day among liquid stocks (funds excluded)
        self.q = np.full((T, J), -1, dtype=np.int8)
        okcol = self.equity.copy()
        okcol[self.spy] = False
        for t in range(T):
            m = self.liquid[t] & okcol
            n = int(m.sum())
            if n == 0:
                continue
            v = size[t, m]
            r = np.empty(n)
            r[np.argsort(v, kind="stable")] = np.arange(1, n + 1)
            self.q[t, m] = np.clip(np.ceil(r / n * 5) - 1, 0, 4).astype(np.int8)
        del size
        sec = {}
        for r in json.load(open(screener))["data"]["rows"]:
            sec[yahoo_symbol(r["symbol"])] = r.get("sector") or "Unknown"
        names = sorted(set(sec.get(s, "Unknown") for s in self.syms))
        self.sector_names = names
        self.sec = np.array([names.index(sec.get(s, "Unknown")) for s in self.syms], dtype=np.int16)
        self.dates = self.days.astype("datetime64[D]")
        self.month = self.dates.astype("datetime64[M]")
        self.cut_idx = day_idx(self.days, CUT)
        s = self.px[:, self.spy].astype(np.float64)
        self.spy_r = s[1:] / s[:-1] - 1

    def p(self, t, j):
        return self.px[t, j].astype(np.float64)


def event_excess(d, j, e, h, cost, end_idx):
    """Net excess over SPY of buying at open e and selling at open e+h (a series that ends early: sold at its last
    open, the money in SPY until e+h). NaN when not complete by end_idx or no price at entry."""
    j = np.asarray(j)
    e = np.asarray(e)
    cost = np.broadcast_to(np.asarray(cost, dtype=float), j.shape)
    xp = e + h
    ok = (xp <= end_idx) & (e >= d.first[j]) & (e <= d.last[j]) & (xp < d.T)
    xp_c = np.minimum(xp, d.T - 1)
    x = np.minimum(xp_c, d.last[j])
    e_c = np.clip(e, 0, d.T - 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        stock = d.p(x, j) / d.p(e_c, j) * (1 - cost) ** 2 * (d.p(xp_c, d.spy) / d.p(x, d.spy))
        bench = d.p(xp_c, d.spy) / d.p(e_c, d.spy)
    out = stock - bench
    out[~ok] = np.nan
    return out


def portfolio(d, js, es, h, ws, cost, t0, t1, count=False):
    """The follower's real portfolio over intervals [t0, t1): equal dollars (ws) at each buy, held at buy-and-hold
    value, sold at open min(e+h, the series' last open, t1). Days with nothing open: SPY. Returns (R, has_pos, start,
    open positions a day)."""
    js = np.asarray(js)
    es = np.asarray(es)
    ws = np.asarray(ws, dtype=float)
    cost = np.broadcast_to(np.asarray(cost, dtype=float), js.shape)
    xs = np.minimum(np.minimum(es + h, d.last[js]), t1)
    keep = (xs > es) & (es >= t0) & (es >= d.first[js])
    js, es, xs, ws, cost = js[keep], es[keep], xs[keep], ws[keep], cost[keep]
    T = d.T
    inv = ws / d.p(es, js)
    start = np.zeros(T - 1)
    endv = np.zeros(T - 1)
    cols = np.unique(js)
    for c0 in range(0, len(cols), CHUNK):
        cc = cols[c0:c0 + CHUNK]
        m = np.isin(js, cc)
        lj = np.searchsorted(cc, js[m])
        nc = len(cc)
        D = np.bincount(es[m] * nc + lj, weights=inv[m], minlength=(T + 1) * nc)
        D -= np.bincount(xs[m] * nc + lj, weights=inv[m], minlength=(T + 1) * nc)
        D = D.reshape(T + 1, nc)
        np.cumsum(D, axis=0, out=D)
        oc = np.nan_to_num(d.px[:, cc].astype(np.float64))
        start += np.einsum("tj,tj->t", oc[:-1], D[: T - 1])
        endv += np.einsum("tj,tj->t", oc[1:], D[: T - 1])
        del D, oc
    entry_cost = np.bincount(es, weights=ws * cost, minlength=T)[: T - 1]
    exit_val = ws * d.p(xs, js) / d.p(es, js)
    exit_cost = np.bincount(xs - 1, weights=exit_val * cost, minlength=T)[: T - 1]
    has = start > 1e-12
    R = d.spy_r.copy()
    R[has] = (endv[has] - entry_cost[has] - exit_cost[has]) / start[has] - 1
    sl = slice(t0, t1)
    npos = None
    if count:
        c = np.bincount(es, minlength=T + 1)[: T] - np.bincount(xs, minlength=T + 1)[: T]
        npos = np.cumsum(c)[: T - 1][sl]
    return R[sl], has[sl], start[sl], npos


def to_months(d, R, t0):
    m = d.month[t0:t0 + len(R)]
    keys, inv = np.unique(m, return_inverse=True)
    out = np.expm1(np.bincount(inv, weights=np.log1p(R), minlength=len(keys)))
    return keys, out, inv


def block_boot(x, seed=SEED, n=N_BOOT, block=BLOCK):
    x = np.asarray(x, dtype=float)
    m = len(x)
    if m < 2 * block:
        return {"mean": float(np.mean(x)) if m else None, "lo": None, "hi": None, "P": None, "n": m}
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(m / block))
    starts = rng.integers(0, m - block + 1, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(block)).reshape(n, -1)[:, :m]
    means = x[idx].mean(1)
    return {"mean": float(x.mean()), "lo": float(np.percentile(means, 5)), "hi": float(np.percentile(means, 95)),
            "P": float((means <= 0).mean()), "n": m}


def event_boot(d, e_idx, vals, seed=SEED, n=N_BOOT, block=BLOCK):
    ok = np.isfinite(vals)
    vals = vals[ok]
    e_idx = e_idx[ok]
    if len(vals) == 0:
        return {"n": 0}
    m = d.month[e_idx]
    m0, m1 = m.min(), m.max()
    nm = int((m1 - m0).astype(int)) + 1
    mi = (m - m0).astype(int)
    sums = np.bincount(mi, weights=vals, minlength=nm)
    cnts = np.bincount(mi, minlength=nm).astype(float)
    res = {"n": int(len(vals)), "mean": float(vals.mean()), "median": float(np.median(vals)),
           "share_pos": float((vals > 0).mean()), "lo": None, "hi": None, "P": None}
    if nm >= 2 * block:
        rng = np.random.default_rng(seed)
        nb = int(np.ceil(nm / block))
        starts = rng.integers(0, nm - block + 1, size=(n, nb))
        idx = (starts[:, :, None] + np.arange(block)).reshape(n, -1)[:, :nm]
        s = sums[idx].sum(1)
        c = cnts[idx].sum(1)
        means = np.where(c > 0, s / np.maximum(c, 1), np.nan)
        means = means[np.isfinite(means)]
        res.update({"lo": float(np.percentile(means, 5)), "hi": float(np.percentile(means, 95)),
                    "P": float((means <= 0).mean())})
    return res


def worst_stretch(d, Rf, Rb, t0):
    w = np.cumprod(1 + Rf) / np.cumprod(1 + Rb)
    peak = np.maximum.accumulate(w)
    dd = 1 - w / peak
    k = int(np.argmax(dd))
    p = int(np.argmax(w[: k + 1])) if k > 0 else 0
    return {"depth": float(dd[k]), "peak": str(d.dates[t0 + p]), "trough": str(d.dates[t0 + k])}


def draw_null(d, js, es, h, rng, n_null=N_NULL):
    """For each signal, n_null random stocks with the same sector and size fifth, liquid at e and priced at e and
    min(e+h, T-1) (the plan's pool), other than the stock itself."""
    js = np.asarray(js)
    es = np.asarray(es)
    out = np.full((len(js), n_null), -1, dtype=np.int64)
    widen = {"sector_and_size": 0, "size_only": 0, "any": 0, "none": 0}
    xp = np.minimum(es + h, d.T - 1)
    order = np.lexsort((xp, es))
    k = 0
    allj = np.arange(d.J)
    base_ok = d.equity.copy()
    base_ok[d.spy] = False
    while k < len(order):
        e, x = es[order[k]], xp[order[k]]
        k2 = k
        while k2 < len(order) and es[order[k2]] == e and xp[order[k2]] == x:
            k2 += 1
        priced = (base_ok & np.isfinite(d.px[e]) & np.isfinite(d.px[x]) & (d.first <= e) & (d.last >= x)
                  & d.liquid[e])
        qe = d.q[e]
        cache = {}
        for ii in order[k:k2]:
            j = js[ii]
            key = (d.sec[j], qe[j])
            if key not in cache:
                pool = allj[priced & (d.sec == key[0]) & ((qe == key[1]) if key[1] >= 0 else True)]
                kind = "sector_and_size"
                if len(pool) < 6:
                    pool = allj[priced & (qe == key[1])] if key[1] >= 0 else allj[priced]
                    kind = "size_only"
                if len(pool) < 6:
                    pool = allj[priced]
                    kind = "any"
                cache[key] = (pool, kind)
            pool, kind = cache[key]
            pool = pool[pool != j]
            if len(pool) == 0:
                widen["none"] += 1
                continue
            widen[kind] += 1
            out[ii] = rng.choice(pool, size=n_null, replace=True)
        k = k2
    return out, widen


def period_bounds(d, period):
    if period == "fit":
        return 0, d.cut_idx, d.cut_idx
    if period == "holdout":
        return d.cut_idx, d.T - 1, d.T - 1
    if period == "full":
        return 0, d.T - 1, d.T - 1
    for name, a, b in PUB:
        if name == period:
            t1 = min(day_idx(d.days, b), d.T - 1)
            return day_idx(d.days, a), t1, t1
    raise ValueError(period)


def stats_block(d, js, es, h, period, nulls, cost, with_null=True, count=False):
    """All the plan's numbers for one variant on one period."""
    t0, t1, end_idx = period_bounds(d, period)
    res = {"n_signals": int(len(js))}
    if len(js) == 0:
        return res
    ev = event_excess(d, js, es, h, cost, end_idx)
    res["events"] = event_boot(d, es, ev)
    R, has, start, npos = portfolio(d, js, es, h, np.ones(len(js)), cost, t0, t1, count=count)
    if not has.any():
        return res
    first_pos = int(np.argmax(has))
    Rb = d.spy_r[t0:t1]
    tt0 = t0 + first_pos
    Rf_s = R[first_pos:]
    keys, mf, _ = to_months(d, Rf_s, tt0)
    _, mb, _ = to_months(d, Rb[first_pos:], tt0)
    mex = mf - mb
    hasm = np.bincount(np.unique(d.month[tt0:tt0 + len(Rf_s)], return_inverse=True)[1],
                       weights=has[first_pos:].astype(float))
    pb = block_boot(mex)
    ndays = len(Rf_s)
    g_f, g_b = float(np.prod(1 + Rf_s)), float(np.prod(1 + Rb[first_pos:]))
    cagr_f = g_f ** (252 / ndays) - 1
    cagr_b = g_b ** (252 / ndays) - 1
    res["port"] = {
        "from": str(keys[0]), "to": str(keys[-1]), "months": int(len(keys)),
        **{k: pb[k] for k in ("mean", "lo", "hi", "P")},
        "share_months_beat": float((mex[hasm > 0] > 0).mean()) if (hasm > 0).any() else None,
        "months_with_positions": int((hasm > 0).sum()),
        "cagr_follower": cagr_f, "cagr_spy": cagr_b, "ann_excess": cagr_f - cagr_b,
        "usd2000_follower": 2000 * g_f, "usd2000_spy": 2000 * g_b,
        "worst": worst_stretch(d, Rf_s, Rb[first_pos:], tt0),
    }
    if count:
        res["port"]["avg_open_positions"] = float(npos[first_pos:].mean())
        res["port"]["median_open_positions"] = float(np.median(npos[first_pos:]))
    res["_monthly"] = {"months": [str(k) for k in keys], "follower": mf.tolist(), "spy": mb.tolist()}
    if with_null and nulls is not None:
        ok = nulls[:, 0] >= 0
        nj = nulls[ok].ravel()
        ne = np.repeat(es[ok], nulls.shape[1])
        nc = np.repeat(np.broadcast_to(np.asarray(cost, dtype=float), es.shape)[ok], nulls.shape[1])
        Rn, _, _, _ = portfolio(d, nj, ne, h, np.full(len(nj), 1.0 / nulls.shape[1]), nc, t0, t1)
        _, mn, _ = to_months(d, Rn[first_pos:], tt0)
        res["vs_null"] = block_boot(mf - mn)
        g_n = float(np.prod(1 + Rn[first_pos:]))
        res["null_cagr"] = g_n ** (252 / ndays) - 1
        res["_monthly"]["null"] = mn.tolist()
        evn = np.full(len(js), np.nan)
        evn_all = event_excess(d, nj, ne, h, nc, end_idx).reshape(-1, nulls.shape[1])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            evn[ok] = np.nanmean(evn_all, axis=1) if evn_all.size else np.nan
        res["events_null_mean"] = float(np.nanmean(evn[np.isfinite(ev)])) if np.isfinite(ev).any() else None
        res["events_vs_null"] = event_boot(d, es, ev - evn)
    a_ok = res["port"]["mean"] > 0 and res["port"]["P"] is not None and res["port"]["P"] < BAR
    b_ok = "vs_null" in res and res["vs_null"]["mean"] > 0 and res["vs_null"]["P"] is not None and \
        res["vs_null"]["P"] < BAR
    res["passes_bar"] = bool(a_ok and b_ok)
    return res


def strip(r):
    return {k: v for k, v in r.items() if not k.startswith("_")}


def load_filings(path, d):
    rows = list(csv.DictReader(gzip.open(path, "rt") if path.endswith(".gz") else open(path)))
    F = {}
    F["j"] = np.array([d.j_of.get(r["symbol"], -1) for r in rows])
    F["e"] = np.array([int(r["entry_idx"]) for r in rows])
    F["ei"] = np.array([int(r["insider_idx"]) for r in rows])
    F["acc"] = np.array([np.datetime64(r["accepted"][:10], "D") for r in rows])
    F["delay"] = np.array([int(r["delay_days"]) for r in rows])
    F["delay_b"] = np.array([int(r["delay_bdays"]) for r in rows])
    F["insider"] = np.array([int(r["insider_id"]) for r in rows])
    F["value"] = np.array([float(r["value"]) for r in rows])
    for k in ("ceo_cfo", "large", "bigstake", "first_year", "cluster", "opportunistic"):
        F[k] = np.array([int(r[k]) for r in rows], dtype=bool)
    F["cmp"] = np.array([r["cmp_class"] for r in rows])
    return F


def build_events(d, F):
    """Base events: one company (symbol) on one buy day; flags OR-ed over its filings."""
    st = {}
    keep = (F["j"] >= 0) & (F["e"] < d.T) & (F["acc"] >= np.datetime64(START))
    st["filings_from_start"] = int(keep.sum())
    key = F["j"].astype(np.int64) * (d.T + 1) + F["e"]
    key = np.where(keep, key, -1)
    uk, inv = np.unique(key[keep], return_inverse=True)
    idx = np.where(keep)[0]
    E = {"j": (uk // (d.T + 1)).astype(np.int64), "e": (uk % (d.T + 1)).astype(np.int64)}
    n = len(uk)
    E["acc"] = np.full(n, np.datetime64("2100-01-01"), dtype="datetime64[D]")
    np.minimum.at(E["acc"], inv, F["acc"][idx])
    E["ei"] = np.full(n, 10 ** 9, dtype=np.int64)
    np.minimum.at(E["ei"], inv, F["ei"][idx])
    E["n_filings"] = np.bincount(inv, minlength=n)
    flagmap = {"C": "cluster", "E": "ceo_cfo", "L": "large", "O": "opportunistic", "F3": "bigstake",
               "F4": "first_year"}
    for code, col in flagmap.items():
        E[code] = np.bincount(inv, weights=F[col][idx].astype(float), minlength=n) > 0
    E["A"] = np.ones(n, bool)
    # the data rules: a price at the buy (after the stitch rule) and the liquidity floor there
    priced = np.isfinite(d.px[E["e"], E["j"]])
    liquid = d.liquid[E["e"], E["j"]]
    st["events"] = int(n)
    st["events_no_price_after_stitch_rule"] = int((~priced).sum())
    st["events_below_liquidity_floor"] = int((priced & ~liquid).sum())
    ok = priced & liquid
    E = {k: v[ok] for k, v in E.items()}
    st["events_kept"] = int(ok.sum())
    # F1 small: the two smallest size fifths; F2: lagged SPY by 10+ points over the 63 days before (opens to e-1)
    q = d.q[E["e"], E["j"]]
    E["small"] = (q >= 0) & (q <= 1)
    E["F1"] = E["small"].copy()
    a, b = E["e"] - 64, E["e"] - 1
    okb = a >= 0
    a = np.clip(a, 0, d.T - 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        rs = d.p(b, E["j"]) / d.p(a, E["j"]) - d.p(b, d.spy) / d.p(a, d.spy)
    E["F2"] = okb & np.isfinite(rs) & (rs <= DROP_LAG)
    E["prior_rel"] = rs
    order = np.lexsort((E["j"], E["e"]))
    E = {k: v[order] for k, v in E.items()}
    return E, st


def variant_signals(d, E, code):
    """The variant's buys: qualifying events, minus repeats of a company bought in the previous 30 days."""
    cand = np.where(E[code])[0]
    last = {}
    keep = []
    dn = d.days[E["e"][cand]]
    for i, ii in enumerate(cand):
        j = E["j"][ii]
        if j in last and dn[i] - last[j] <= REPEAT_DAYS:
            continue
        last[j] = dn[i]
        keep.append(ii)
    return np.array(keep, dtype=np.int64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--filings", required=True)
    ap.add_argument("--screener", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--monthly", required=True)
    ap.add_argument("--start", default=START, help="first filing date (the Nasdaq check, amendment 4: 2017-01-01)")
    a = ap.parse_args()
    globals()["START"] = a.start
    d = Data(a.panel, a.screener, a.meta)
    print("panel ready", d.T, d.J, flush=True)
    F = load_filings(a.filings, d)
    E, est = build_events(d, F)
    out = {"constants": {"H": H, "cost_side": COST, "cost_stress_small_side": COST_STRESS_SMALL, "start": START,
                         "cut": CUT, "n_null": N_NULL, "n_boot": N_BOOT, "block_months": BLOCK, "seed": SEED, "k": K,
                         "bar": BAR, "liquidity_floor": LIQ_FLOOR, "repeat_days": REPEAT_DAYS, "drop_lag": DROP_LAG},
           "data": {"first_day": str(d.dates[0]), "last_day": str(d.dates[-1]), "symbols": d.J,
                    "equities": int(d.equity.sum()), "series_cut_by_stitch_rule": len(d.stitch_cut),
                    "stitch_examples": d.stitch_cut[:30], **est,
                    "sectors": {n: int((d.sec == i).sum()) for i, n in enumerate(d.sector_names)}}}

    # the delay from the trade to the public filing, per filing (from 2004)
    fk = (F["j"] >= 0) & (F["acc"] >= np.datetime64(START))
    dl, db = F["delay"][fk], F["delay_b"][fk]
    yr = F["acc"][fk].astype("datetime64[Y]").astype(int) + 1970
    out["delay"] = {"filings": int(fk.sum()), "median_days": float(np.median(dl)),
                    "q25": float(np.percentile(dl, 25)), "q75": float(np.percentile(dl, 75)),
                    "share_within_2_business_days": float((db <= 2).mean()),
                    "share_over_30_days": float((dl > 30).mean()),
                    "by_year_median": {int(y): float(np.median(dl[yr == y])) for y in np.unique(yr)},
                    "by_year_within_2bd": {int(y): float((db[yr == y] <= 2).mean()) for y in np.unique(yr)}}
    out["cmp_classes"] = {c: int((F["cmp"][fk] == c).sum()) for c in np.unique(F["cmp"][fk])}

    sig = {c: variant_signals(d, E, c) for c in STRATS}
    period_of = np.where(E["acc"] < np.datetime64(CUT), "fit", "holdout")
    pub_of = np.full(len(E["acc"]), "", dtype=object)
    for name, p0, p1 in PUB:
        pub_of[(E["acc"] >= np.datetime64(p0)) & (E["acc"] < np.datetime64(p1))] = name
    out["signals"] = {}
    for c in STRATS:
        ii = sig[c]
        ym = d.month[E["e"][ii]]
        yrs = E["acc"][ii].astype("datetime64[Y]").astype(int) + 1970
        out["signals"][c] = {
            "n": int(len(ii)), "fit": int((period_of[ii] == "fit").sum()),
            "holdout": int((period_of[ii] == "holdout").sum()), "companies": int(len(np.unique(E["j"][ii]))),
            "small_share": float(E["small"][ii].mean()) if len(ii) else None,
            "per_month_by_year": {int(y): float(len(ii[yrs == y]) / max(1, len(np.unique(ym[yrs == y]))))
                                  for y in np.unique(yrs)},
            "per_month_fit": float((period_of[ii] == "fit").sum()
                                   / max(1, len(np.unique(ym[period_of[ii] == "fit"])))),
            "per_month_holdout": float((period_of[ii] == "holdout").sum()
                                       / max(1, len(np.unique(ym[period_of[ii] == "holdout"])))),
            "by_year": {int(y): int((yrs == y).sum()) for y in np.unique(yrs)},
        }
    rng = np.random.default_rng(SEED)
    variants = {}
    monthly_rows = []
    for h in H:
        nulls, widen = draw_null(d, E["j"], E["e"], h, rng)
        out.setdefault("null_widening", {})[HN[h]] = widen
        cost_main = np.full(len(E["j"]), COST)
        cost_stress = np.where(E["small"], COST_STRESS_SMALL, COST)
        for code in STRATS:
            ii = sig[code]
            for period in ("fit", "holdout", "full") + tuple(p[0] for p in PUB):
                if period in ("fit", "holdout"):
                    pm = period_of[ii] == period
                elif period == "full":
                    pm = np.ones(len(ii), bool)
                else:
                    pm = pub_of[ii] == period
                sel = ii[pm]
                r = stats_block(d, E["j"][sel], E["e"][sel], h, period, nulls[sel], cost_main[sel],
                                count=period in ("full", "fit", "holdout"))
                if period in ("fit", "holdout", "full"):
                    rs = stats_block(d, E["j"][sel], E["e"][sel], h, period, None, cost_stress[sel], with_null=False)
                    r["stress"] = {"port_mean": rs.get("port", {}).get("mean"), "port_P": rs.get("port", {}).get("P"),
                                   "ann_excess": rs.get("port", {}).get("ann_excess"),
                                   "events_mean": rs.get("events", {}).get("mean")}
                if period == "full":
                    mo = r.get("_monthly", {})
                    if code == "A":
                        for k_, mth in enumerate(mo.get("months", [])):
                            monthly_rows.append([HN[h], mth, mo["follower"][k_], mo["spy"][k_], mo["null"][k_]])
                    yy = {}
                    for k_, mth in enumerate(mo.get("months", [])):
                        y = int(mth[:4])
                        yy.setdefault(y, [1.0, 1.0, 1.0])
                        yy[y][0] *= 1 + mo["follower"][k_]
                        yy[y][1] *= 1 + mo["spy"][k_]
                        yy[y][2] *= 1 + mo["null"][k_]
                    ev = event_excess(d, E["j"][sel], E["e"][sel], h, COST, d.T - 1)
                    yrs = E["acc"][sel].astype("datetime64[Y]").astype(int) + 1970
                    by_year = {}
                    for y in sorted(yy):
                        v = ev[yrs == y]
                        v = v[np.isfinite(v)]
                        by_year[y] = {"follower": yy[y][0] - 1, "spy": yy[y][1] - 1, "null": yy[y][2] - 1,
                                      "signals": int((yrs == y).sum()), "events_n": int(len(v)),
                                      "events_mean": float(v.mean()) if len(v) else None,
                                      "events_median": float(np.median(v)) if len(v) else None}
                    out.setdefault("yearly", {}).setdefault(code, {})[HN[h]] = by_year
                variants.setdefault(code, {}).setdefault(HN[h], {})[period] = strip(r)
            # trade date vs filing: the insider-timed copy (open after the trade date) and the gap, full sample
            jj, e_f, e_i = E["j"][ii], E["e"][ii], E["ei"][ii]
            pri = (e_i <= e_f) & np.isfinite(d.px[np.minimum(e_i, d.T - 1), jj])
            ev_f = event_excess(d, jj, e_f, h, COST, d.T - 1)
            ev_i = event_excess(d, jj, np.minimum(e_i, d.T - 1), h, COST, d.T - 1)
            with np.errstate(invalid="ignore", divide="ignore"):
                ei_c = np.minimum(e_i, d.T - 1)
                gap = d.p(e_f, jj) / d.p(ei_c, jj) - d.p(e_f, d.spy) / d.p(ei_c, d.spy)
            both = pri & np.isfinite(ev_f) & np.isfinite(ev_i) & np.isfinite(gap)
            Ri, hasi, _, _ = portfolio(d, jj[both], ei_c[both], h, np.ones(int(both.sum())), COST, 0, d.T - 1)
            fp = int(np.argmax(hasi))
            _, mi_, _ = to_months(d, Ri[fp:], fp)
            _, mb_, _ = to_months(d, d.spy_r[fp:d.T - 1], fp)
            out.setdefault("timing", {}).setdefault(code, {})[HN[h]] = {
                "n": int(both.sum()), "same_day": int((e_i == e_f).sum()),
                "insider_events": event_boot(d, ei_c[both], ev_i[both]),
                "follower_events": event_boot(d, e_f[both], ev_f[both]),
                "gap_events": event_boot(d, ei_c[both], gap[both]),
                "insider_port": block_boot(mi_ - mb_),
            }
        print("done", HN[h], flush=True)
    out["variants"] = variants
    cands = [(c, hn) for c in STRATS for hn in HN.values() if variants[c][hn]["fit"].get("passes_bar")]
    out["candidates"] = [f"{c} {hn}" for c, hn in cands]
    hold = {}
    if cands:
        bar2 = 0.05 / len(cands)
        for c, hn in cands:
            r = variants[c][hn]["holdout"]
            okh = (r.get("port", {}).get("mean", -1) > 0 and (r["port"].get("P") or 1) < bar2
                   and r.get("vs_null", {}).get("mean", -1) > 0 and (r["vs_null"].get("P") or 1) < bar2)
            hold[f"{c} {hn}"] = bool(okh)
    out["holdout_verdict"] = hold
    out["answer"] = ("a variant held" if any(hold.values()) else
                     ("candidates failed on the scored years" if cands else "no variant found an edge"))
    json.dump(out, open(a.out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    with open(a.monthly, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["hold", "month", "follower", "spy", "null"])
        for r in monthly_rows:
            w.writerow([r[0], r[1]] + [f"{x:.6f}" for x in r[2:]])
    print("answer:", out["answer"], "candidates:", out["candidates"])


if __name__ == "__main__":
    main()
