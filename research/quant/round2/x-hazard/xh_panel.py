"""x-hazard: the decision panel. One row per eligible buy per decision time on a 5 s grid after the buy, from
entry+5 s until the graduation, the 2 h time stop or the curve data's end. Every feature uses only trades with
ts <= the decision time; the labels (fate, crash in the next minute, the value of selling now) are the future and
are for training and scoring only.

Columns:
  keys     mint, day, k (grid step), t (decision time), age (t - entry)
  price    x (last curve price / entry), xmax / xmin (since the entry, the entry included), dd (x / xmax),
           prog (last price / graduation price), under_s (seconds since the curve last traded at or over the entry),
           flat_s (seconds the price has stayed within 5% of now)
  flow     nb60 / ns60 (buys / sells in the last 60 s), bsol30/60/120, ssol30/60/120, net30/60/120 (SOL),
           netall (net SOL since the entry), since_buy, since_trade (s), bigsell60 (largest sale in 60 s, SOL)
  holders  (from qlab.wallets, known to the trigger + 1 h; NaN after): top1_sold, top3_sold, top10_sold (share of
           the largest holders' bags at the entry sold since; tokens), top10_sold60 (in the last 60 s),
           hold_sold (all holders at the entry: tokens sold since / their tokens), early_sold (the first 20 buyers:
           tokens sold / tokens bought, since creation), nsell_h60 (holders at the entry who sold in 60 s)
  static   top10_share (top-10 holders' tokens / all holders' at the entry), churn0 (tokens sold / bought before
           the entry), nhold0 (holders at the entry)
  labels   ng (never graduated), crash60 (the price is under half of now within 60 s), sell_ret (net % of a curve
           sale decided now, filled 2 s later through exitsim.curve_fill), base_ret (today's hybrid, exitsim),
           look_sell_ret / look_base_ret (the same at the look's entry price, `ret_look`'s entries)
"""

from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xh_data  # noqa: E402
from xh_data import exitsim, qlab  # noqa: E402

STEP = 5.0
LAT = 2.0
TOPK = 10
EARLY_N = 20
WAL_AFTER_T60 = 3600.0


def _lastidx(mask: np.ndarray) -> np.ndarray:
    idx = np.where(mask, np.arange(len(mask)), -1)
    return np.maximum.accumulate(idx) if len(idx) else idx


def coin_panel(coin: dict, w: pd.DataFrame | None, erow, cost: dict) -> pd.DataFrame | None:
    e0, ent, g = coin["entry_ts"], coin["entry_px"], coin["g"]
    end = e0 + 7200.0
    if g is not None:
        end = min(end, g)
    if coin["curve_end"] is not None:
        end = min(end, coin["curve_end"] - LAT)
    n = int(math.floor((end - e0 - 1e-9) / STEP))
    if n < 1:
        return None
    ks = np.arange(1, n + 1)
    T = e0 + STEP * ks
    cts, cpx, csol, cbuy = coin["cts"], coin["cpx"], coin["csol"], coin["cbuy"].astype(bool)
    if not len(cts):
        return None
    G = qlab.G
    i = np.searchsorted(cts, T, side="right") - 1
    lo = int(np.searchsorted(cts, e0, side="right"))          # first trade after the entry
    px_now = np.where(i >= 0, cpx[np.maximum(i, 0)], ent)
    post = np.where(np.arange(len(cpx)) >= lo, cpx, np.nan)
    cmax = np.fmax.accumulate(np.nan_to_num(post, nan=-np.inf)) if len(cpx) else cpx
    cmin = np.fmin.accumulate(np.nan_to_num(post, nan=np.inf)) if len(cpx) else cpx
    has_post = i >= lo
    xmax = np.where(has_post, np.maximum(ent, cmax[np.maximum(i, 0)] if len(cpx) else ent), ent) / ent
    xmin = np.where(has_post, np.minimum(ent, cmin[np.maximum(i, 0)] if len(cpx) else ent), ent) / ent
    x = px_now / ent
    bs = np.concatenate([[0.0], np.cumsum(np.where(cbuy, csol, 0.0))])
    ss = np.concatenate([[0.0], np.cumsum(np.where(~cbuy, csol, 0.0))])
    nb = np.concatenate([[0], np.cumsum(cbuy)])
    ns = np.concatenate([[0], np.cumsum(~cbuy)])
    out = {"k": ks, "t": T, "age": T - e0, "x": x, "xmax": xmax, "xmin": xmin, "dd": x / xmax,
           "prog": px_now / G}
    for W in (30, 60, 120):
        j = np.searchsorted(cts, T - W, side="right") - 1
        b = bs[i + 1] - bs[j + 1]
        s = ss[i + 1] - ss[j + 1]
        out[f"bsol{W}"], out[f"ssol{W}"], out[f"net{W}"] = b, s, b - s
        if W == 60:
            out["nb60"], out["ns60"] = nb[i + 1] - nb[j + 1], ns[i + 1] - ns[j + 1]
            j60 = j
    out["netall"] = (bs[i + 1] - bs[lo]) - (ss[i + 1] - ss[lo])
    lb = _lastidx(cbuy)
    lbi = np.where(i >= 0, lb[np.maximum(i, 0)] if len(lb) else -1, -1)
    out["since_buy"] = np.minimum(np.where(lbi >= 0, T - cts[np.maximum(lbi, 0)], 900.0), 900.0)
    out["since_trade"] = np.minimum(np.where(i >= 0, T - cts[np.maximum(i, 0)], 900.0), 900.0)
    la = _lastidx((cpx >= ent) & (np.arange(len(cpx)) >= lo))
    lai = np.where(i >= 0, la[np.maximum(i, 0)] if len(la) else -1, -1)
    out["under_s"] = np.where(x >= 1.0, 0.0, np.where(lai >= lo, T - cts[np.maximum(lai, 0)], T - e0))
    flat = np.empty(n)
    big = np.zeros(n)
    for r in range(n):
        ii = i[r]
        if ii < 0:
            flat[r] = T[r] - e0
            continue
        a = max(0, ii - 3000)
        seg = cpx[a:ii + 1]
        dev = np.abs(seg / px_now[r] - 1.0) > 0.05
        if dev.any():
            jj = a + int(np.where(dev)[0][-1])
            flat[r] = T[r] - cts[jj]
        else:
            flat[r] = T[r] - cts[a]
        s0 = j60[r] + 1
        if ii >= s0:
            sl = csol[s0:ii + 1][~cbuy[s0:ii + 1]]
            big[r] = sl.max() if len(sl) else 0.0
    out["flat_s"] = np.minimum(flat, 3600.0)
    out["bigsell60"] = big
    # ---- holders
    nan = np.full(n, np.nan)
    for c in ("top1_sold", "top3_sold", "top10_sold", "top10_sold60", "hold_sold", "early_sold", "nsell_h60"):
        out[c] = nan.copy()
    out["top10_share"], out["churn0"], out["nhold0"] = nan.copy(), nan.copy(), nan.copy()
    if w is not None and len(w):
        wts = w["ts"].to_numpy(float)
        wal = w["wallet"].to_numpy()
        wb = w["is_buy"].fillna(False).to_numpy(bool)
        tok = w["tok"].to_numpy(float)
        sg = np.where(wb, tok, -tok)
        wend = float(erow.t60) + WAL_AFTER_T60
        pre = wts <= e0
        bal0 = pd.Series(sg[pre]).groupby(wal[pre]).sum()
        bal0 = bal0[bal0 > 0].sort_values(ascending=False)
        if len(bal0):
            H0 = float(bal0.sum())
            bought0 = float(tok[pre & wb].sum())
            sold0 = float(tok[pre & ~wb].sum())
            out["top10_share"][:] = float(bal0.iloc[:TOPK].sum()) / H0
            out["churn0"][:] = sold0 / bought0 if bought0 > 0 else np.nan
            out["nhold0"][:] = len(bal0)
            aft = ~pre
            ok = T <= wend
            for K, name in ((1, "top1_sold"), (3, "top3_sold"), (TOPK, "top10_sold")):
                top = set(bal0.index[:K])
                B0 = float(bal0.iloc[:K].sum())
                m = aft & np.isin(wal, list(top))
                cs = np.concatenate([[0.0], np.cumsum(sg[m])])
                tsm = wts[m]
                jj = np.searchsorted(tsm, T, side="right")
                sold = np.clip(-cs[jj] / B0, 0.0, 1.0)
                out[name] = np.where(ok, sold, np.nan)
                if K == TOPK:
                    j6 = np.searchsorted(tsm, T - 60, side="right")
                    out["top10_sold60"] = np.where(ok, np.clip((cs[j6] - cs[jj]) / B0, 0.0, 1.0), np.nan)
            holders = set(bal0.index)
            mh = aft & ~wb & np.isin(wal, list(holders))
            cs = np.concatenate([[0.0], np.cumsum(tok[mh])])
            tsm = wts[mh]
            jj = np.searchsorted(tsm, T, side="right")
            out["hold_sold"] = np.where(ok, np.clip(cs[jj] / H0, 0.0, 1.5), np.nan)
            j6 = np.searchsorted(tsm, T - 60, side="right")
            wh = wal[mh]
            out["nsell_h60"] = np.where(ok, [len(set(wh[a:b])) for a, b in zip(j6, jj)], np.nan)
        # the first EARLY_N buyers since creation
        first = pd.Series(wts[wb]).groupby(wal[wb]).min().sort_values()
        early = set(first.index[:EARLY_N])
        me = np.isin(wal, list(early))
        eb = np.concatenate([[0.0], np.cumsum(np.where(me & wb, tok, 0.0))])
        es = np.concatenate([[0.0], np.cumsum(np.where(me & ~wb, tok, 0.0))])
        jj = np.searchsorted(wts, T, side="right")
        with np.errstate(divide="ignore", invalid="ignore"):
            out["early_sold"] = np.where(T <= wend, np.clip(es[jj] / eb[jj], 0.0, 1.5), np.nan)
    # ---- labels
    jn = np.searchsorted(cts, T, side="right")
    j60f = np.searchsorted(cts, T + 60, side="right")
    fut_min = np.array([cpx[a:b].min() if b > a else np.inf for a, b in zip(jn, j60f)])
    out["crash60"] = (fut_min < 0.5 * px_now) & (g is None)
    # a sale decided at T fills 2 s later on the curve (qlab.fill_curve), or in the pool if the curve completed
    # first (exitsim.curve_fill); vectorized, with exitsim's own function for the rows that reach the pool
    tf = T + LAT
    jf = np.searchsorted(cts, tf, side="right") - 1
    sell = np.where(jf >= 0, cpx[np.maximum(jf, 0)], np.nan)
    amm = np.zeros(n, bool)
    if g is not None:
        for r in np.where(tf >= g)[0]:
            px, venue, _ = exitsim.curve_fill(qlab, coin, float(T[r]))
            sell[r] = np.nan if px is None else px
            amm[r] = venue == "amm"
    out["sell_px"] = sell
    out["sell_amm"] = amm
    df = pd.DataFrame(out)
    df["mint"], df["day"] = coin["mint"], coin["day"]
    df["ng"] = g is None
    return df


def build_day(d: str, coins_d: list[dict], e: pd.DataFrame, base: dict, cost: dict) -> pd.DataFrame:
    w = xh_data.wal_day(d, e)
    wg = {m: x.sort_values("ord") for m, x in w.groupby("mint")}
    er = e.set_index("mint")
    parts = []
    for coin in coins_d:
        if coin["mint"] not in base:
            continue
        p = coin_panel(coin, wg.get(coin["mint"]), er.loc[coin["mint"]], cost)
        if p is not None:
            parts.append(p)
    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if len(df):
        ent = df["mint"].map({c["mint"]: c["entry_px"] for c in coins_d}).to_numpy(float)
        c = cost
        sellc = np.where(df["sell_amm"], c["sell_amm_pct"], c["sell_curve_pct"])
        gross = df["sell_px"].to_numpy(float) / ent
        df["sell_ret"] = (gross * (1 - c["buy_pct"] / 100) * (1 - sellc / 100) - c["fixed_pct"] / 100 - 1) * 100
        df["base_ret"] = df["mint"].map(base).astype(float)
        lp = df["mint"].map(er["look_px"]).astype(float).to_numpy()
        r = np.where(np.isfinite(lp) & (lp > 0), ent / lp, 1.0)
        # ret_look's convention (qlab.coins): the same exit bought at the look's fill, first order in the costs
        df["look_sell_ret"] = ((1 + df["sell_ret"] / 100) * r - 1) * 100
        df["look_base_ret"] = ((1 + df["base_ret"] / 100) * r - 1) * 100
        lt = df["mint"].map(er["look_ts"]).astype(float).to_numpy()
        df["before_look"] = np.isfinite(lt) & (df["t"].to_numpy() < lt + LAT)
        for col in df.columns:
            if df[col].dtype == np.float64 and col not in ("t",):
                df[col] = df[col].astype(np.float32)
    return df


def baseline(coins: list[dict], cost: dict) -> dict:
    f = xh_data.CACHE / "base.parquet"
    if f.exists():
        b = pd.read_parquet(f)
        return dict(zip(b["mint"], b["ret"]))
    rows = exitsim.run(qlab, coins, exitsim.P(), cost)
    b = pd.DataFrame(rows)
    b.to_parquet(f, index=False)
    return dict(zip(b["mint"], b["ret"]))


def load_panel() -> pd.DataFrame:
    fs = sorted(xh_data.CACHE.glob("panel_*.parquet"))
    return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)


if __name__ == "__main__":
    t0 = time.time()
    e = xh_data.elig()
    coins = xh_data.sim_coins()
    cost = qlab.costs()
    base = baseline(coins, cost)
    print("base", len(base), np.mean(list(base.values())), f"{time.time() - t0:.0f}s", flush=True)
    by: dict = {}
    for c in coins:
        by.setdefault(c["day"], []).append(c)
    for d in sorted(by):
        f = xh_data.CACHE / f"panel_{d}.parquet"
        if f.exists():
            continue
        df = build_day(d, by[d], e, base, cost)
        df.to_parquet(f, index=False)
        print(d, len(df), f"{time.time() - t0:.0f}s", flush=True)
