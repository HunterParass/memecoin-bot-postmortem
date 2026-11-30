"""The registered test (PLAN.md): copy politicians' disclosed purchases after the disclosure, against SPY and a
same-sector, same-size random null.

Usage: python -I analyze.py --panel panel.npz --signals signals.csv --screener screener.json --out results.json
           --monthly monthly_B.csv

Everything here follows PLAN.md; constants are the plan's.
"""
import argparse
import csv
import json
import re
import warnings

import numpy as np
import pandas as pd

H = [21, 63, 126, 252]
HN = {21: "1m", 63: "3m", 126: "6m", 252: "12m"}
COST = 0.001  # a side
COST_STRESS = 0.005
CUT = "2024-12-01"
N_NULL = 20
N_BOOT = 10000
BLOCK = 3
SEED = 20261129
LIQ_FLOOR = 1e6  # amendment 1: median daily dollar volume over the 63 days before a buy
STRATS = ["B", "F1", "F2", "F3", "F4", "S"]
K = len(STRATS) * len(H)
BAR = 0.05 / K


def yahoo_symbol(t):
    return t.strip().upper().replace(".", "-").replace("/", "-")


def member_key(name):
    w = [x for x in re.findall(r"[a-z]+", name.lower()) if len(x) > 1 and x not in ("hon", "jr", "sr", "ii", "iii")]
    return (w[0] + " " + w[-1]) if w else name.lower()


class Data:
    def __init__(self, panel, screener, meta=None):
        z = np.load(panel)
        self.days = z["days"]
        self.syms = [str(s) for s in z["symbols"]]
        self.j_of = {s: j for j, s in enumerate(self.syms)}
        # the null draws stocks only: funds that members disclosed are in the price set but not in the pool
        kind = {r["symbol"]: r["type"] for r in csv.DictReader(open(meta))} if meta else {}
        self.equity = np.array([kind.get(s, "EQUITY") == "EQUITY" for s in self.syms])
        raw = z["open"].copy()
        T, J = raw.shape
        self.T, self.J = T, J
        # amendment 1, rule 2: a one-day move of more than 10x either way is a bad stitch of two records (an old
        # share and a new one); the earlier part of the series is dropped
        self.stitch_cut = []
        for j in range(J):
            f = np.where(np.isfinite(raw[:, j]))[0]
            if len(f) < 2:
                continue
            ratio = raw[f[1:], j] / raw[f[:-1], j]
            bad = np.where((ratio > 10) | (ratio < 0.1))[0]
            if len(bad):
                raw[: f[bad[-1] + 1], j] = np.nan
                self.stitch_cut.append(self.syms[j])
        fin = np.isfinite(raw)
        has = fin.any(0)
        self.first = np.where(has, fin.argmax(0), T)
        self.last = np.where(has, T - 1 - fin[::-1].argmax(0), -1)
        opn = pd.DataFrame(raw).ffill().to_numpy().copy()
        tt = np.arange(T)[:, None]
        opn[(tt < self.first[None, :]) | (tt > self.last[None, :])] = np.nan
        self.O = opn
        self.Of = np.nan_to_num(opn)
        self.spy = self.j_of["SPY"]
        dv = pd.DataFrame(z["dvol"].astype(np.float64))
        dv[dv <= 0] = np.nan
        size = dv.rolling(63, min_periods=20).median().shift(1)
        size = size.mask(~np.isfinite(opn))
        # amendment 1, rule 1: only stocks with a median $1M a day of trading in the 63 days before can be bought;
        # the size fifths are ranked among those
        self.liquid = (size >= LIQ_FLOOR).to_numpy()
        size = size.where(self.liquid & self.equity[None, :])  # fifths ranked among liquid stocks only
        pct = size.rank(axis=1, pct=True).to_numpy()
        q = np.ceil(pct * 5) - 1
        q[~np.isfinite(pct)] = -1
        self.q = np.clip(q, -1, 4).astype(np.int8)
        sec = {}
        for r in json.load(open(screener))["data"]["rows"]:
            sec[yahoo_symbol(r["symbol"])] = r.get("sector") or "Unknown"
        names = sorted(set(sec.get(s, "Unknown") for s in self.syms))
        self.sector_names = names
        self.sec = np.array([names.index(sec.get(s, "Unknown")) for s in self.syms], dtype=np.int16)
        dates = self.days.astype("datetime64[D]")
        self.dates = dates
        self.month = dates.astype("datetime64[M]")
        self.cut_idx = int(np.searchsorted(self.days, np.datetime64(CUT, "D").astype(np.int64)))
        self.spy_r = opn[1:, self.spy] / opn[:-1, self.spy] - 1


def event_excess(d, j, e, h, cost, end_idx):
    """Net excess over SPY of buying at open e and selling at open e+h (a series that ends early: sold at its last
    open, the money in SPY until e+h). NaN when not complete by end_idx or no price at entry."""
    j = np.asarray(j)
    e = np.asarray(e)
    xp = e + h
    ok = (xp <= end_idx) & (e >= d.first[j]) & (e <= d.last[j]) & (xp < d.T)
    xp_c = np.minimum(xp, d.T - 1)
    x = np.minimum(xp_c, d.last[j])
    with np.errstate(invalid="ignore", divide="ignore"):
        stock = d.O[x, j] / d.O[e, j] * (1 - cost) ** 2 * (d.O[xp_c, d.spy] / d.O[x, d.spy])
        bench = d.O[xp_c, d.spy] / d.O[e, d.spy]
    out = stock - bench
    out[~ok] = np.nan
    return out


def portfolio(d, js, es, h, ws, cost, t0, t1):
    """The follower's real portfolio over intervals [t0, t1): equal dollars (ws) at each buy, held at buy-and-hold
    value, sold at open min(e+h, the series' last open, t1). Days with nothing open: SPY. Returns (R, has_pos)."""
    js = np.asarray(js)
    es = np.asarray(es)
    ws = np.asarray(ws, dtype=float)
    xs = np.minimum(np.minimum(es + h, d.last[js]), t1)
    keep = (xs > es) & (es >= t0) & (es >= d.first[js])
    js, es, xs, ws = js[keep], es[keep], xs[keep], ws[keep]
    T, J = d.T, d.J
    D = np.zeros((T + 1, J))
    inv = ws / d.O[es, js]
    np.add.at(D, (es, js), inv)
    np.add.at(D, (xs, js), -inv)
    np.cumsum(D, axis=0, out=D)
    D = D[:T]
    start = np.einsum("tj,tj->t", d.Of[:-1], D[:-1])
    endv = np.einsum("tj,tj->t", d.Of[1:], D[:-1])
    del D
    entry_cost = np.bincount(es, weights=ws, minlength=T)[: T - 1] * cost
    exit_val = ws * d.O[xs, js] / d.O[es, js]
    exit_cost = np.bincount(xs - 1, weights=exit_val, minlength=T)[: T - 1] * cost
    has = start > 1e-12
    R = d.spy_r.copy()
    R[has] = (endv[has] - entry_cost[has] - exit_cost[has]) / start[has] - 1
    sl = slice(t0, t1)
    return R[sl], has[sl], start[sl]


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
    """For each signal, n_null random stocks with the same sector and size fifth, priced at e and min(e+h, T-1)."""
    js = np.asarray(js)
    es = np.asarray(es)
    out = np.full((len(js), n_null), -1, dtype=np.int64)
    widen = {"sector_and_size": 0, "size_only": 0, "any": 0, "none": 0}
    xp = np.minimum(es + h, d.T - 1)
    order = np.lexsort((xp, es))
    k = 0
    allj = np.arange(d.J)
    while k < len(order):
        e, x = es[order[k]], xp[order[k]]
        k2 = k
        while k2 < len(order) and es[order[k2]] == e and xp[order[k2]] == x:
            k2 += 1
        priced = np.isfinite(d.O[e]) & np.isfinite(d.O[x]) & (d.first <= e) & (d.last >= x) & d.liquid[e]
        priced[d.spy] = False
        priced &= d.equity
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


def load_signals(path, d):
    rows = list(csv.DictReader(open(path)))
    S = {}
    S["side"] = np.array([r["side"] for r in rows])
    S["chamber"] = np.array([r["chamber"] for r in rows])
    S["member"] = np.array([member_key(r["member"]) for r in rows])
    S["j"] = np.array([d.j_of[r["symbol"]] for r in rows])
    S["e"] = np.array([int(r["entry_idx"]) for r in rows])
    S["ei"] = np.array([int(r["insider_idx"]) for r in rows])
    S["fd"] = np.array([np.datetime64(r["filing_date"], "D") for r in rows])
    S["delay"] = np.array([int(r["delay_days"]) for r in rows])
    S["amount"] = np.array([int(r["amount_lo"]) for r in rows])
    S["year"] = np.array([int(r["filing_date"][:4]) for r in rows])
    return S


def cluster_flags(S, idx):
    """Another member disclosed a purchase of the same stock in the 30 days up to this filing date."""
    out = np.zeros(len(idx), dtype=bool)
    by = {}
    for n, i in enumerate(idx):
        by.setdefault(S["j"][i], []).append(n)
    fd = S["fd"][idx].astype(np.int64)
    mem = S["member"][idx]
    for j, ns in by.items():
        ns = np.array(ns)
        f = fd[ns]
        for a_ in range(len(ns)):
            near = (f >= f[a_] - 30) & (f <= f[a_]) & (mem[ns] != mem[ns[a_]])
            out[ns[a_]] = near.any()
    return out


def winners_flags(d, S, idx, h, outcome):
    """The member's own earlier buy signals, entered in the 3 years (756 trading days) before and already exited at
    this horizon, number 5 or more and beat SPY on average after costs."""
    out = np.zeros(len(idx), dtype=bool)
    e = S["e"][idx]
    mem = S["member"][idx]
    for m in np.unique(mem):
        ns = np.where(mem == m)[0]
        ep = e[ns]
        oc = outcome[ns]
        fin = np.isfinite(oc)
        for a_ in range(len(ns)):
            es = ep[a_]
            mask = fin & (ep >= es - 756) & (ep + h < es)
            if mask.sum() >= 5 and oc[mask].mean() > 0:
                out[ns[a_]] = True
    return out


def stats_block(d, js, es, h, period, nulls, side, cost=COST, with_null=True):
    """All the plan's numbers for one variant on one period."""
    if period == "fit":
        t0, t1, end_idx = 0, d.cut_idx, d.cut_idx
    elif period == "holdout":
        t0, t1, end_idx = d.cut_idx, d.T - 1, d.T - 1
    else:
        t0, t1, end_idx = 0, d.T - 1, d.T - 1
    res = {"n_signals": int(len(js))}
    if len(js) == 0:
        return res
    # a sale is copied as "long SPY, short the stock": the short pays the costs, so the stock leg is computed with
    # the cost sign flipped (a higher basket return hurts the short) and the excess is SPY minus that
    c_leg = cost if side == "buy" else -cost
    ev = event_excess(d, js, es, h, c_leg, end_idx)
    if side != "buy":
        ev = -ev
    res["events"] = event_boot(d, es, ev)
    R, has, start = portfolio(d, js, es, h, np.ones(len(js)), c_leg, t0, t1)
    first_pos = int(np.argmax(has)) if has.any() else len(has)
    Rb = d.spy_r[t0:t1]
    exc_d = (R - Rb) if side == "buy" else np.where(has, Rb - R, 0.0)
    if first_pos >= len(R):
        return res
    tt0 = t0 + first_pos
    Rf_s = Rb[first_pos:] + exc_d[first_pos:]
    keys, mf, _ = to_months(d, Rf_s, tt0)
    _, mb, _ = to_months(d, Rb[first_pos:], tt0)
    mex = mf - mb
    hasm = np.bincount(np.unique(d.month[tt0:tt0 + len(Rf_s)], return_inverse=True)[1],
                       weights=has[first_pos:].astype(float))
    pb = block_boot(mex)
    ndays = len(Rf_s)
    cagr_f = float(np.prod(1 + Rf_s) ** (252 / ndays) - 1)
    cagr_b = float(np.prod(1 + Rb[first_pos:]) ** (252 / ndays) - 1)
    res["port"] = {
        "from": str(keys[0]), "to": str(keys[-1]), "months": int(len(keys)), **{k: pb[k] for k in ("mean", "lo", "hi",
                                                                                                   "P")},
        "share_months_beat": float((mex[hasm > 0] > 0).mean()) if (hasm > 0).any() else None,
        "months_with_positions": int((hasm > 0).sum()),
        "cagr_follower": cagr_f, "cagr_spy": cagr_b, "ann_excess": cagr_f - cagr_b,
        "worst": worst_stretch(d, Rf_s, Rb[first_pos:], tt0),
        "avg_open_value": float(start[first_pos:].mean()),
    }
    res["_monthly"] = {"months": [str(k) for k in keys], "follower": mf.tolist(), "spy": mb.tolist()}
    if with_null and nulls is not None:
        ok = nulls[:, 0] >= 0
        nj = nulls[ok].ravel()
        ne = np.repeat(es[ok], nulls.shape[1])
        Rn, hasn, _ = portfolio(d, nj, ne, h, np.full(len(nj), 1.0 / nulls.shape[1]), c_leg, t0, t1)
        Rn_s = Rn[first_pos:]
        _, mn, _ = to_months(d, Rn_s, tt0)
        if side == "buy":
            vs = mf - mn
        else:
            # the sold stock against stocks like it: short the stock, long the null basket
            _, mbask, _ = to_months(d, R[first_pos:], tt0)
            vs = mn - mbask
        res["vs_null"] = block_boot(vs)
        res["_monthly"]["null"] = mn.tolist()
        evn = np.full(len(js), np.nan)
        evn_all = event_excess(d, nj, ne, h, c_leg, end_idx).reshape(-1, nulls.shape[1])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            evn[ok] = np.nanmean(evn_all, axis=1) if evn_all.size else np.nan
        if side != "buy":
            evn = -evn  # the null's "long SPY, short a similar stock"
        res["events_null_mean"] = float(np.nanmean(evn[np.isfinite(ev)])) if np.isfinite(ev).any() else None
        res["events_vs_null"] = event_boot(d, es, ev - evn)
    a_ok = res["port"]["mean"] > 0 and res["port"]["P"] is not None and res["port"]["P"] < BAR
    b_ok = "vs_null" in res and res["vs_null"]["mean"] > 0 and res["vs_null"]["P"] is not None and \
        res["vs_null"]["P"] < BAR
    res["passes_bar"] = bool(a_ok and b_ok)
    return res


def strip(r):
    return {k: v for k, v in r.items() if not k.startswith("_")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", required=True)
    ap.add_argument("--signals", required=True)
    ap.add_argument("--screener", required=True)
    ap.add_argument("--meta", required=True, help="meta.csv from build_prices.py (each symbol's instrument type)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--monthly", required=True)
    a = ap.parse_args()
    d = Data(a.panel, a.screener, a.meta)
    S = load_signals(a.signals, d)
    # amendment 1: a signal needs a price at the buy (after the stitch rule) and the liquidity floor there
    priced = np.isfinite(d.O[S["e"], S["j"]])
    liquid = d.liquid[S["e"], S["j"]]
    amend = {"signals_before": {s: int((S["side"] == s).sum()) for s in ("buy", "sale")},
             "dropped_no_price_after_stitch_rule": {s: int(((S["side"] == s) & ~priced).sum())
                                                    for s in ("buy", "sale")},
             "dropped_below_liquidity_floor": {s: int(((S["side"] == s) & priced & ~liquid).sum())
                                               for s in ("buy", "sale")},
             "series_cut_by_stitch_rule": len(d.stitch_cut), "stitch_examples": d.stitch_cut[:40]}
    keep = priced & liquid
    S = {k: v[keep] for k, v in S.items()}
    buy = np.where(S["side"] == "buy")[0]
    sale = np.where(S["side"] == "sale")[0]
    out = {"constants": {"H": H, "cost_side": COST, "cost_stress_side": COST_STRESS, "cut": CUT, "n_null": N_NULL,
                         "n_boot": N_BOOT, "block_months": BLOCK, "seed": SEED, "k": K, "bar": BAR,
                         "liquidity_floor": LIQ_FLOOR},
           "amendment_1": amend,
           "data": {"first_day": str(d.dates[0]), "last_day": str(d.dates[-1]), "symbols": d.J,
                    "buy_signals": int(len(buy)), "sale_signals": int(len(sale)),
                    "sectors": {n: int((d.sec == i).sum()) for i, n in enumerate(d.sector_names)}}}
    rng = np.random.default_rng(SEED)

    # how busy a follower would be: buy signals a month, by year of filing
    ym = S["fd"][buy].astype("datetime64[M]")
    out["buys_per_month"] = {int(y): float(np.mean(np.unique(ym[S["year"][buy] == y], return_counts=True)[1]))
                             for y in np.unique(S["year"][buy])}
    # delays
    dl = S["delay"][buy]
    out["delay"] = {"median": float(np.median(dl)), "q25": float(np.percentile(dl, 25)),
                    "q75": float(np.percentile(dl, 75)), "share_over_45": float((dl > 45).mean()),
                    "share_le_14": float((dl <= 14).mean()),
                    "by_year": {int(y): float(np.median(dl[S["year"][buy] == y])) for y in np.unique(S["year"][buy])}}

    fixed = {"B": np.ones(len(buy), bool), "F1": S["amount"][buy] >= 50001, "F2": cluster_flags(S, buy),
             "F3": S["delay"][buy] <= 14}
    out["filter_share"] = {k: float(v.mean()) for k, v in fixed.items()}
    period_of = np.where(S["fd"] < np.datetime64(CUT), "fit", "holdout")
    variants = {}
    monthly_rows = []
    for h in H:
        nb = draw_null(d, S["j"][buy], S["e"][buy], h, rng)
        ns = draw_null(d, S["j"][sale], S["e"][sale], h, rng)
        out.setdefault("null_widening", {})[HN[h]] = {"buy": nb[1], "sale": ns[1]}
        null_buy, null_sale = nb[0], ns[0]
        outcome_full = event_excess(d, S["j"][buy], S["e"][buy], h, COST, d.T - 1)
        flags = dict(fixed)
        flags["F4"] = winners_flags(d, S, buy, h, outcome_full)
        out.setdefault("filter_share_F4", {})[HN[h]] = float(flags["F4"].mean())
        for code in STRATS:
            if code == "S":
                idx, nul, side = sale, null_sale, "sale"
            else:
                m = flags[code]
                idx, nul, side = buy[m], null_buy[m], "buy"
            for period in ("fit", "holdout", "full"):
                pm = (period_of[idx] == period) if period != "full" else np.ones(len(idx), bool)
                r = stats_block(d, S["j"][idx][pm], S["e"][idx][pm], h, period, nul[pm], side)
                rs = stats_block(d, S["j"][idx][pm], S["e"][idx][pm], h, period, None, side, cost=COST_STRESS,
                                 with_null=False)
                r["stress_port_mean"] = rs.get("port", {}).get("mean")
                r["stress_port_P"] = rs.get("port", {}).get("P")
                r["stress_ann_excess"] = rs.get("port", {}).get("ann_excess")
                if period == "full":
                    mo = r.get("_monthly", {})
                    if code == "B":
                        for k_, mth in enumerate(mo.get("months", [])):
                            monthly_rows.append([HN[h], mth, mo["follower"][k_], mo["spy"][k_], mo["null"][k_]])
                    # year by year, from the full-sample portfolio's months and the events by filing year
                    yy = {}
                    for k_, mth in enumerate(mo.get("months", [])):
                        y = int(mth[:4])
                        yy.setdefault(y, [1.0, 1.0, 1.0])
                        yy[y][0] *= 1 + mo["follower"][k_]
                        yy[y][1] *= 1 + mo["spy"][k_]
                        yy[y][2] *= 1 + mo["null"][k_]
                    ev = event_excess(d, S["j"][idx], S["e"][idx], h, COST if side == "buy" else -COST, d.T - 1)
                    if side != "buy":
                        ev = -ev
                    by_year = {}
                    for y in sorted(yy):
                        sel = S["year"][idx] == y
                        v = ev[sel]
                        v = v[np.isfinite(v)]
                        by_year[y] = {"follower": yy[y][0] - 1, "spy": yy[y][1] - 1, "null": yy[y][2] - 1,
                                      "signals_filed": int(sel.sum()), "events_n": int(len(v)),
                                      "events_mean": float(v.mean()) if len(v) else None,
                                      "events_median": float(np.median(v)) if len(v) else None}
                    out.setdefault("yearly", {}).setdefault(code, {})[HN[h]] = by_year
                variants.setdefault(code, {}).setdefault(HN[h], {})[period] = strip(r)
            # timing: insider-timed copy and the gap, full sample
            if code != "S":
                ii = idx
                ev_f = event_excess(d, S["j"][ii], S["e"][ii], h, COST, d.T - 1)
                ev_i = event_excess(d, S["j"][ii], S["ei"][ii], h, COST, d.T - 1)
                with np.errstate(invalid="ignore", divide="ignore"):
                    gap = (d.O[S["e"][ii], S["j"][ii]] / d.O[S["ei"][ii], S["j"][ii]]
                           - d.O[S["e"][ii], d.spy] / d.O[S["ei"][ii], d.spy])
                both = np.isfinite(ev_f) & np.isfinite(ev_i) & np.isfinite(gap)
                Ri, hasi, _ = portfolio(d, S["j"][ii], S["ei"][ii], h, np.ones(len(ii)), COST, 0, d.T - 1)
                fp = int(np.argmax(hasi))
                _, mi_, _ = to_months(d, Ri[fp:], fp)
                _, mb_, _ = to_months(d, d.spy_r[fp:d.T - 1], fp)
                out.setdefault("timing", {}).setdefault(code, {})[HN[h]] = {
                    "n": int(both.sum()),
                    "insider_events": event_boot(d, S["ei"][ii][both], ev_i[both]),
                    "follower_events": event_boot(d, S["e"][ii][both], ev_f[both]),
                    "gap_events": event_boot(d, S["ei"][ii][both], gap[both]),
                    "insider_port": block_boot(mi_ - mb_),
                }
        print("done", HN[h], flush=True)
    out["variants"] = variants

    # chamber check (B, full and fit)
    for h in H:
        for ch in ("House", "Senate"):
            idx = buy[S["chamber"][buy] == ch]
            for period in ("fit", "full"):
                pm = (period_of[idx] == period) if period != "full" else np.ones(len(idx), bool)
                r = stats_block(d, S["j"][idx][pm], S["e"][idx][pm], h, period, None, "buy", with_null=False)
                out.setdefault("chamber_B", {}).setdefault(HN[h], {}).setdefault(ch, {})[period] = strip(r)

    # candidates and the scored years
    cands = [(c, hn) for c in STRATS for hn in HN.values() if variants[c][hn]["fit"].get("passes_bar")]
    out["candidates"] = [f"{c} {hn}" for c, hn in cands]
    hold = {}
    if cands:
        bar2 = 0.05 / len(cands)
        for c, hn in cands:
            r = variants[c][hn]["holdout"]
            ok = (r.get("port", {}).get("mean", -1) > 0 and (r["port"].get("P") or 1) < bar2
                  and r.get("vs_null", {}).get("mean", -1) > 0 and (r["vs_null"].get("P") or 1) < bar2)
            hold[f"{c} {hn}"] = bool(ok)
    out["holdout_verdict"] = hold
    out["answer"] = ("a filter held" if any(hold.values()) else
                     ("candidates failed on the scored years" if cands else "no filter found an edge"))

    # NANC, KRUZ against SPY since launch
    etf = {}
    for s in ("NANC", "KRUZ"):
        if s not in d.j_of:
            continue
        j = d.j_of[s]
        f, lst = int(d.first[j]), int(d.last[j])
        lst = min(lst, d.T - 1)
        tr = d.O[lst, j] / d.O[f, j] - 1
        sp = d.O[lst, d.spy] / d.O[f, d.spy] - 1
        yrs = (lst - f) / 252
        yr = {}
        for y in range(int(str(d.dates[f])[:4]), int(str(d.dates[lst])[:4]) + 1):
            ii = np.where((d.dates.astype("datetime64[Y]").astype(int) + 1970) == y)[0]
            ii = ii[(ii >= f) & (ii <= lst)]
            if len(ii) < 2:
                continue
            yr[y] = {"etf": float(d.O[ii[-1], j] / d.O[ii[0], j] - 1),
                     "spy": float(d.O[ii[-1], d.spy] / d.O[ii[0], d.spy] - 1)}
        etf[s] = {"from": str(d.dates[f]), "to": str(d.dates[lst]), "total": float(tr), "spy_total": float(sp),
                  "cagr": float((1 + tr) ** (1 / yrs) - 1), "spy_cagr": float((1 + sp) ** (1 / yrs) - 1),
                  "by_year": yr}
    out["etf"] = etf
    json.dump(out, open(a.out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    with open(a.monthly, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["hold", "month", "follower", "spy", "null"])
        for r in monthly_rows:
            w.writerow([r[0], r[1]] + [f"{x:.6f}" for x in r[2:]])
    print("answer:", out["answer"], "candidates:", out["candidates"])


if __name__ == "__main__":
    main()
