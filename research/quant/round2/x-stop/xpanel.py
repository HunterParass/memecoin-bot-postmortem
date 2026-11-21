"""x-stop: the decision panel. One row a (graduated buy, decision time g+s): the state the bot would know at that
moment (only swaps with ts <= g+s) and the fill a sale decided then would get (the pool price 2 s later, priced
exactly as the calibrated simulator's exitsim.pool_fill_px does).

Grid: s = 5, 10, ..., 895, and the forced sale at 898 (the pool is known to g+900 only).
"""
import pickle

import numpy as np

from xload import HERE, coins, lab, xs

STEP = 5.0
GRID = np.concatenate([np.arange(5.0, 896.0, STEP), [898.0]])   # 180 decision times
K = len(GRID)
AGENT_BUDGET = 17.58

FEATS = ["s", "lx", "lent", "ldd", "l0", "mom10", "mom30", "mom60", "ag_n", "ag_spent", "ag_left", "ag_since",
         "ag_seen", "buy10", "sell10", "buy30", "sell30", "buy60", "sell60", "netcum", "n30", "big_sell60",
         "wait_g", "vol30"]


def _last_idx(ts, t):
    return np.searchsorted(ts, t, side="right") - 1


def build_coin(c):
    """(X [K, F], fill [K]: the price a sale decided at each grid time gets, known [K]: a pool price is known by
    then, px [K]: the last price seen)."""
    g, ent = c["g"], c["entry_px"]
    pts, ppx, buy, sol = c["pts"], c["ppx"], c["pbuy"], c["psol"]
    fl, spent = c["pagent"], c["pspent"]
    G = lab.G
    t = g + GRID
    i = _last_idx(pts, t)
    known = i >= 0
    ii = np.maximum(i, 0)
    px = ppx[ii]
    # fills: the pool price at t+2 (the first swap's if none yet), as exitsim.pool_fill_px
    j = _last_idx(pts, np.minimum(t + xs.LAT, g + xs.POOL_END))
    fill = np.where(j >= 0, ppx[np.maximum(j, 0)], ppx[0])
    cmax = np.maximum.accumulate(ppx)
    X = np.full((K, len(FEATS)), np.nan)
    f = {k: n for n, k in enumerate(FEATS)}
    X[:, f["s"]] = GRID
    X[:, f["lx"]] = np.log(px / G)
    X[:, f["lent"]] = np.log(px / ent)
    X[:, f["ldd"]] = np.log(cmax[ii] / px)
    X[:, f["l0"]] = np.log(px / ppx[0])

    def back(d):
        b = _last_idx(pts, t - d)
        return np.where(b >= 0, ppx[np.maximum(b, 0)], ppx[0])
    for d in (10, 30, 60):
        X[:, f[f"mom{d}"]] = np.log(px / back(d))
    # the agent, as the bot could know it (causal flags: exitsim.agent_flags)
    cf = np.concatenate([[0], np.cumsum(fl)])
    X[:, f["ag_n"]] = cf[i + 1]
    sp = np.maximum.accumulate(np.where(fl, spent, 0.0))
    X[:, f["ag_spent"]] = np.where(known, sp[ii], 0.0)
    X[:, f["ag_left"]] = AGENT_BUDGET - X[:, f["ag_spent"]]
    lastf = np.maximum.accumulate(np.where(fl, pts, -np.inf))
    since = np.where(known, t - lastf[ii], np.inf)
    X[:, f["ag_since"]] = np.clip(since, 0, 120)
    X[:, f["ag_seen"]] = (cf[i + 1] > 0).astype(float)
    # flow without the agent's flagged buys
    other = ~fl
    cb = np.concatenate([[0], np.cumsum(np.where(buy & other, sol, 0.0))])
    cs = np.concatenate([[0], np.cumsum(np.where(~buy, sol, 0.0))])
    cn = np.arange(len(pts) + 1)
    cbig = np.concatenate([[0], np.cumsum((~buy) & (sol >= 2.0))])
    for d in (10, 30, 60):
        b = _last_idx(pts, t - d)
        X[:, f[f"buy{d}"]] = cb[i + 1] - cb[b + 1]
        X[:, f[f"sell{d}"]] = cs[i + 1] - cs[b + 1]
    b30 = _last_idx(pts, t - 30)
    b60 = _last_idx(pts, t - 60)
    X[:, f["n30"]] = cn[i + 1] - cn[b30 + 1]
    X[:, f["big_sell60"]] = cbig[i + 1] - cbig[b60 + 1]
    X[:, f["netcum"]] = cb[i + 1] - cs[i + 1]
    X[:, f["wait_g"]] = np.log1p(max(g - c["entry_ts"], 0.0))
    # realised volatility of the last 30 s (per-swap log returns)
    lr = np.concatenate([[0.0], np.diff(np.log(ppx))]) ** 2
    cl = np.concatenate([[0], np.cumsum(lr)])
    X[:, f["vol30"]] = np.sqrt(cl[i + 1] - cl[b30 + 1])
    X[~known, 1:] = np.nan
    return X, fill, known, px


def build(refresh=False):
    f = HERE / "cache" / "panel_v1.pkl"
    if f.exists() and not refresh:
        out = pickle.loads(f.read_bytes())
        out["rowday"] = np.array([m["day"] for m in out["meta"] if m["pool"]])
        return out
    cs = coins()
    cost = lab.costs()
    meta, Xs, fills, knowns, pxs = [], [], [], [], []
    for c in cs:
        ref = xs.simulate(lab, c, xs.P(), cost)
        if ref is None:
            continue
        refa = xs.simulate(lab, c, xs.P(sale_agent=True, sale_s=306.0), cost)
        grad = c["g"] is not None and len(c["pts"]) > 0 and ref["venue"] == "amm" and ref["why"] in (
            "hybrid sell", "sale g+300")
        m = {"mint": c["mint"], "day": c["day"], "week": lab.week_of(c["day"]), "entry_ts": c["entry_ts"],
             "entry_px": c["entry_px"], "g": c["g"], "ref": ref["ret"], "ref_why": ref["why"],
             "refa": refa["ret"] if refa else ref["ret"], "pool": grad, "ret": c["ret"], "row": -1}
        if grad:
            X, fill, known, px = build_coin(c)
            m["row"] = len(Xs)
            Xs.append(X.astype(np.float32))
            fills.append(fill)
            knowns.append(known)
            pxs.append(px)
        meta.append(m)
    out = {"meta": meta, "X": np.stack(Xs), "fill": np.stack(fills), "known": np.stack(knowns),
           "px": np.stack(pxs), "feats": FEATS, "grid": GRID}
    f.write_bytes(pickle.dumps(out))
    out["rowday"] = np.array([m["day"] for m in out["meta"] if m["pool"]])
    return out


if __name__ == "__main__":
    d = build(refresh=True)
    m = d["meta"]
    print(len(m), d["X"].shape, "pool rows", sum(x["pool"] for x in m))
    import collections
    print(collections.Counter(x["ref_why"] for x in m))
    print(collections.Counter(x["week"] for x in m))
