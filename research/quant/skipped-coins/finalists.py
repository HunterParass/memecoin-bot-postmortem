"""skipped-coins finalists: pool-only trades on INSTANT GRADUATES, the coins today's rule never sees (bought from
under 60% to graduation in one go, so the scanner never finds them on the curve; seen_ts empty).

The trade: at g+30 s (g = graduation) the frozen LightGBM model scores the pool's first 30 s (swaps with ts <= g+30
only). If the score clears the frozen threshold, buy in the pool, filled at g+32 s; sell at g+300 s, filled at
g+302 s. One 0.07 SOL stake; costs through lab.net (venue 'amm').

FILLS: a swap's px (sol/tok) is its AVERAGE price. After a big swap that is far from the pool's price (instant
graduates open with creator buys of 300-700 SOL: the next trade prints up to 20x the big buy's px). The fill price
here is the pool's price AFTER the last swap at or before the fill time: for a constant-product pool,
px * x_after / x_before, with x the pool's SOL reserve rebuilt from the swaps (85 SOL at the open). On discovery the
next small swap prints at a median 1.000x this price (10-90%: 0.98-1.01x), against 3.3x for the raw px after a
100+ SOL swap (RESULTS.md).

Run: FINALISTS[name](qlab, day) -> list of trade dicts. Uses qlab.day_coins(day) and qlab.pools() only; reads
nothing after g+302 s and no feature after g+30 s.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
X0_SOL = 85.0          # the pool's SOL reserve at the open (fits the data: see RESULTS.md)
T_DECIDE = 30.0        # decision at g+30 s
T_EXIT = 300.0         # exit decision at g+300 s
FEAT_TS = (2, 5, 10, 20, 30)
_MODEL = {}


def instant_coins(day_df):
    """Standard-curve coins never seen on the curve that graduated: one row a mint."""
    d = day_df[day_df["seen_ts"].isna() & day_df["standard"] & day_df["g"].notna()]
    return d.sort_values("t60").drop_duplicates("mint", keep="first")


def pool_prices(sw, g):
    """One coin's swaps (sorted) -> (t since g, pool price after each swap, sol, is_buy, wallet)."""
    t = sw["ts"].to_numpy(float) - g
    sol = sw["sol"].to_numpy(float)
    buy = sw["is_buy"].to_numpy(bool)
    px = sw["px"].to_numpy(float)
    signed = np.where(buy, sol, -sol)
    x_after = X0_SOL + np.cumsum(signed)
    x_before = x_after - signed
    with np.errstate(divide="ignore", invalid="ignore"):
        mc = np.where(x_before > 0, px * x_after / x_before, px)
    return t, mc, sol, buy, sw["wallet"].to_numpy()


def _last(t, v, at):
    i = int(np.searchsorted(t, at, side="right")) - 1
    return None if i < 0 else float(v[i])


def features(t, mc, sol, buy, wallet, G):
    """Features from swaps with t <= T_DECIDE only."""
    f = {}
    for T in FEAT_TS:
        w = t <= T
        n = int(w.sum())
        b = float(sol[w & buy].sum())
        s = float(sol[w & ~buy].sum())
        a = _last(t, mc, T)
        hi = float(mc[w].max()) if n else float("nan")
        f.update({f"n{T}": n, f"b{T}": b, f"s{T}": s, f"w{T}": len(set(wallet[w])) if n else 0,
                  f"big{T}": float(sol[w].max()) if n else 0.0, f"lv{T}": (a / G) if a else float("nan"),
                  f"net{T}": b - s, f"hr{T}": (hi / a) if a else float("nan")})
    w = t <= T_DECIDE
    a2, a30 = _last(t, mc, 2), _last(t, mc, T_DECIDE)
    f["mom"] = (a30 / a2) if (a2 and a30) else float("nan")
    # the top buyer by T: its SOL bought, SOL sold; sellers; the biggest sale
    tb, ts_ = 0.0, 0.0
    if w.any():
        bought: dict = {}
        sold: dict = {}
        for wl, sl, bb in zip(wallet[w], sol[w], buy[w]):
            if bb:
                bought[wl] = bought.get(wl, 0.0) + sl
            else:
                sold[wl] = sold.get(wl, 0.0) + sl
        if bought:
            top = max(bought, key=bought.get)
            tb, ts_ = bought[top], sold.get(top, 0.0)
    f["tb30"], f["ts30"] = tb, ts_
    f["ns30"] = len(set(wallet[w & ~buy]))
    f["bs30"] = float(sol[w & ~buy].max()) if (w & ~buy).any() else 0.0
    return f


def day_rows(lab, day):
    """Every instant graduate of the day with pool data: features at g+30, the entry and exit fills."""
    import pandas as pd

    coins = instant_coins(lab.day_coins(day))
    if coins.empty:
        return pd.DataFrame()
    gmap = dict(zip(coins["mint"], coins["g"]))
    sw = lab.pools(list(gmap))
    rows = []
    for m, s in sw.groupby("mint", sort=False):
        g = float(gmap[m])
        s = s.sort_values(["ts", "slot", "tx_index"])
        t, mc, sol, buy, wallet = pool_prices(s, g)
        f = features(t, mc, sol, buy, wallet, lab.G)
        if f["n30"] <= 2:          # no pool trading by g+30 beyond the open: nothing to score
            continue
        entry = _last(t, mc, T_DECIDE + lab.LATENCY_S)
        lab.pool_px_at(np.array([]), np.array([]), g, g + T_EXIT + lab.LATENCY_S)   # raises past the data's edge
        exit_ = _last(t, mc, T_EXIT + lab.LATENCY_S)
        f.update({"mint": m, "day": day, "g": g, "hod": pd.Timestamp(g, unit="s").hour, "entry_px": entry,
                  "exit_px": exit_, "entry_ts": g + T_DECIDE + lab.LATENCY_S,
                  "exit_ts": g + T_EXIT + lab.LATENCY_S})
        rows.append(f)
    return pd.DataFrame(rows)


def _model():
    if not _MODEL:
        import lightgbm as lgb

        meta = json.loads((HERE / "model_meta.json").read_text())
        _MODEL["booster"] = lgb.Booster(model_file=str(HERE / "model_t30.txt"))
        _MODEL["meta"] = meta
    return _MODEL["booster"], _MODEL["meta"]


def _trades(lab, day, key):
    booster, meta = _model()
    d = day_rows(lab, day)
    if d.empty:
        return []
    pred = booster.predict(d[meta["feats"]].astype(float))
    pick = d[pred >= meta[key]]
    out = []
    for _, r in pick.iterrows():
        if not (r.entry_px and r.exit_px) or math.isnan(r.entry_px) or math.isnan(r.exit_px):
            continue
        out.append({"mint": r.mint, "day": day, "entry_ts": r.entry_ts, "exit_ts": r.exit_ts,
                    "ret": lab.net(r.entry_px, r.exit_px, "amm"), "size": 1})
    return out


def instant_pool_top20(lab, day):
    """Score >= the 80th percentile of the training scores (a fixed number, frozen in model_meta.json)."""
    return _trades(lab, day, "thr_top20")


def instant_pool_pos(lab, day):
    """Score > 0 (the model expects a positive net return)."""
    return _trades(lab, day, "thr_pos")


FINALISTS = {"instant_pool_top20": instant_pool_top20, "instant_pool_pos": instant_pool_pos}
