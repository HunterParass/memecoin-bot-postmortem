"""Features, targets and trading inputs (PLAN.md sections 5, 6 and 9) from prepared/arrays.npz.

build(h_bars, cut_ms) returns a panel (one row per member and decision time) with the 54 features, the targets and
what the trading rules need. Everything at grid times after cut_ms is blanked before anything is computed, so a run
with a cut cannot see later prices.
"""
import json

import numpy as np
import pandas as pd

from common import raw_dir

DAY = 6  # 4-hour bars a day
FEATURES = [
    "r_4h", "r_12h", "r_1d", "r_3d", "r_7d", "r_14d", "r_30d",
    "vol_1d", "vol_7d", "vol_30d", "vol_ratio",
    "hl_1d", "dist_hi_30d", "dist_lo_30d",
    "vlm_ratio_1d", "vlm_ratio_4h", "log_vlm_30d",
    "taker_1d", "taker_4h", "taker_1d_dev",
    "fund_last", "fund_1d", "fund_7d",
    "oi_chg_4h", "oi_chg_1d", "oi_chg_7d", "oi_to_vlm",
    "top_acct", "top_pos", "glob_ratio", "top_pos_chg_1d", "glob_ratio_chg_1d",
    "taker_ls_4h", "taker_ls_1d",
    "btc_r_1d", "btc_r_7d", "btc_r_30d", "btc_vol_7d", "btc_fund_1d", "btc_oi_chg_1d", "btc_top_pos", "btc_taker_1d",
    "mkt_r_1d", "mkt_r_7d", "mkt_breadth_7d",
    "xr_r_1d", "xr_r_7d", "xr_r_30d", "xr_fund_1d", "xr_oi_chg_7d", "xr_vol_30d", "xr_vlm_ratio_1d",
    "dow", "hour",
]
CALENDAR = ["dow", "hour"]


def load_arrays():
    z = np.load(raw_dir("prepared") / "arrays.npz", allow_pickle=False)
    # prices and funding stay float64 (returns, costs); the rest is float32 to save memory
    a = {k: (z[k].astype(np.float32) if k not in ("close", "fund", "grid", "syms") else z[k]) for k in z.files}
    uni = json.loads((raw_dir("listing") / "universe.json").read_text())
    return a, uni


def _df(x, idx):
    return pd.DataFrame(x.T, index=idx)


def _lag(df, k):
    return df.shift(k)


class F32(dict):
    """Feature frames are stored as float32 with infinities blanked (keeps memory under the machine's budget)."""
    def __setitem__(self, k, v):
        super().__setitem__(k, v.replace([np.inf, -np.inf], np.nan).astype(np.float32))


def time_features(a, cut_ms=None):
    """Per-symbol features on the whole grid (T x S frames), using only rows at or before each t."""
    gms = a["grid"]
    idx = pd.to_datetime(gms, unit="ms", utc=True)
    keep = np.ones(len(gms), bool) if cut_ms is None else gms <= cut_ms
    blank = lambda x: np.where(keep[None, :], x, np.nan)  # noqa: E731
    close, high, low = _df(blank(a["close"]), idx), _df(blank(a["high"]), idx), _df(blank(a["low"]), idx)
    qv, tb = _df(blank(a["qv"]), idx), _df(blank(a["tbqv"]), idx)
    fund = _df(blank(np.where(np.isnan(a["fund"]) & (a["fund_n"] == 0), 0.0, a["fund"])), idx)
    fund_last = _df(blank(a["fund_last8"]), idx)
    oi, oiv = _df(blank(a["oi"]), idx), _df(blank(a["oiv"]), idx)
    topacct, toppos, glob, takerls = (_df(blank(a[k]), idx) for k in ("topacct", "toppos", "glob", "takerls"))

    lc = np.log(close)
    lcf = lc.ffill(limit=DAY)  # a lag point may sit on a missing candle: the last close within a day
    f = F32()
    for name, k in [("r_4h", 1), ("r_12h", 3), ("r_1d", DAY), ("r_3d", 3 * DAY), ("r_7d", 7 * DAY),
                    ("r_14d", 14 * DAY), ("r_30d", 30 * DAY)]:
        f[name] = lc - _lag(lcf, k)
    ret4 = lc - _lag(lcf, 1)
    f["vol_1d"] = ret4.rolling(DAY, min_periods=5).std()
    f["vol_7d"] = ret4.rolling(7 * DAY, min_periods=35).std()
    f["vol_30d"] = ret4.rolling(30 * DAY, min_periods=150).std()
    f["vol_ratio"] = f["vol_7d"] / f["vol_30d"]
    f["hl_1d"] = np.log(high.rolling(DAY, min_periods=5).max() / low.rolling(DAY, min_periods=5).min())
    f["dist_hi_30d"] = lc - np.log(high.rolling(30 * DAY, min_periods=150).max())
    f["dist_lo_30d"] = lc - np.log(low.rolling(30 * DAY, min_periods=150).min())
    q0 = qv.fillna(0.0)
    v1 = q0.rolling(DAY, min_periods=DAY).sum()
    v7 = q0.rolling(7 * DAY, min_periods=7 * DAY).sum()
    v30 = q0.rolling(30 * DAY, min_periods=30 * DAY).sum()
    with np.errstate(divide="ignore", invalid="ignore"):
        f["vlm_ratio_1d"] = np.log(v1 / (v30 / 30))
        f["vlm_ratio_4h"] = np.log(qv / (v7 / (7 * DAY)))
        f["log_vlm_30d"] = np.log(v30 / 30)
        t0 = tb.fillna(0.0)
        f["taker_1d"] = t0.rolling(DAY, min_periods=DAY).sum() / v1
        f["taker_4h"] = tb / qv
        f["taker_1d_dev"] = f["taker_1d"] - t0.rolling(30 * DAY, min_periods=30 * DAY).sum() / v30
        f["fund_last"] = fund_last
        f["fund_1d"] = fund.rolling(DAY, min_periods=DAY).sum()
        f["fund_7d"] = fund.rolling(7 * DAY, min_periods=7 * DAY).sum()
        loi = np.log(oi)
        f["oi_chg_4h"] = loi - _lag(loi, 1)
        f["oi_chg_1d"] = loi - _lag(loi, DAY)
        f["oi_chg_7d"] = loi - _lag(loi, 7 * DAY)
        f["oi_to_vlm"] = np.log(oiv / v1)
        f["top_acct"] = np.log(topacct)
        f["top_pos"] = np.log(toppos)
        f["glob_ratio"] = np.log(glob)
        f["top_pos_chg_1d"] = f["top_pos"] - _lag(f["top_pos"], DAY)
        f["glob_ratio_chg_1d"] = f["glob_ratio"] - _lag(f["glob_ratio"], DAY)
        f["taker_ls_4h"] = np.log(takerls)
        f["taker_ls_1d"] = np.log(takerls.rolling(DAY, min_periods=4).mean())
    del lcf, ret4, q0, v1, v7, t0, oi, oiv, topacct, toppos, glob, takerls, high, low, qv, tb, fund_last
    # trading inputs: the next h is added in build(); the price for returns carries a delisted coin's last close
    return f, close, fund, v30 / 30


def build(h_bars, cut_ms=None, daily_only=None):
    """Panel of member rows. h_bars = 6 (daily decisions at 00:00 UTC) or 1 (every 4 hours)."""
    a, uni = load_arrays()
    syms = list(a["syms"])
    gms = a["grid"]
    idx = pd.to_datetime(gms, unit="ms", utc=True)
    f, close, fund, avgvol = time_features(a, cut_ms)
    T, S = close.shape
    daily = h_bars == DAY if daily_only is None else daily_only
    dec = np.where(idx.hour == 0)[0] if daily else np.arange(T)
    months = idx.strftime("%Y-%m")
    member = np.zeros((T, S), bool)
    pos = {s: i for i, s in enumerate(syms)}
    dp = raw_dir("listing") / "dropped.json"
    dropped = json.loads(dp.read_text()) if dp.exists() else {}  # member-months with > 5% of candles missing
    for m, ss in uni.items():
        rows = months == m
        for s in ss:
            if s not in dropped.get(m, []):
                member[rows, pos[s]] = True
    c = close.to_numpy()
    member &= ~np.isnan(c)  # a decision needs a close at t
    # next-h price return (target) and the trading return (a delisted coin's last close)
    cf = close.ffill().to_numpy()
    nxt = np.full_like(c, np.nan)
    nxt[:-h_bars] = c[h_bars:]
    nxtf = np.full_like(c, np.nan)
    nxtf[:-h_bars] = cf[h_bars:]
    y = np.log(nxt / c)
    ret = nxtf / c - 1.0
    fz = fund.fillna(0.0).to_numpy()
    fcum = np.vstack([np.zeros((1, S)), np.cumsum(fz, axis=0)])
    fnext = np.full_like(c, np.nan)
    fnext[:-h_bars] = fcum[h_bars + 1:T + 1][:T - h_bars] - fcum[1:T + 1 - h_bars]
    # cross-sectional context among members at each t
    def xs_mean(x):
        v = np.where(member, x.to_numpy(), np.nan)
        with np.errstate(invalid="ignore"):
            return np.nanmean(v, axis=1)
    def xs_rank(x):
        v = pd.DataFrame(np.where(member, x.to_numpy(), np.nan))
        return v.rank(axis=1, pct=True).to_numpy(np.float32)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        mkt = {"mkt_r_1d": xs_mean(f["r_1d"]), "mkt_r_7d": xs_mean(f["r_7d"]),
               "mkt_breadth_7d": xs_mean((f["r_7d"] > 0).astype(float).where(f["r_7d"].notna()))}
    xr = {"xr_r_1d": xs_rank(f["r_1d"]), "xr_r_7d": xs_rank(f["r_7d"]), "xr_r_30d": xs_rank(f["r_30d"]),
          "xr_fund_1d": xs_rank(f["fund_1d"]), "xr_oi_chg_7d": xs_rank(f["oi_chg_7d"]),
          "xr_vol_30d": xs_rank(f["vol_30d"]), "xr_vlm_ratio_1d": xs_rank(f["vlm_ratio_1d"])}
    b = pos["BTCUSDT"]
    btc = {"btc_r_1d": f["r_1d"], "btc_r_7d": f["r_7d"], "btc_r_30d": f["r_30d"], "btc_vol_7d": f["vol_7d"],
           "btc_fund_1d": f["fund_1d"], "btc_oi_chg_1d": f["oi_chg_1d"], "btc_top_pos": f["top_pos"],
           "btc_taker_1d": f["taker_1d"]}
    ti, si = np.nonzero(member[dec])
    ti = dec[ti]
    out = {"t": gms[ti], "sym": np.array(syms)[si], "si": si}
    for k in FEATURES:
        if k in f:
            out[k] = f[k].to_numpy()[ti, si]
        elif k in btc:
            out[k] = btc[k].to_numpy()[ti, b]
        elif k in mkt:
            out[k] = mkt[k][ti]
        elif k in xr:
            out[k] = xr[k][ti, si]
        elif k == "dow":
            out[k] = idx.dayofweek.to_numpy()[ti].astype(float)
        elif k == "hour":
            out[k] = idx.hour.to_numpy()[ti].astype(float)
    out["y"] = y[ti, si]
    out["ret"] = ret[ti, si]
    out["fnext"] = fnext[ti, si]
    out["avgvol"] = avgvol.to_numpy()[ti, si]
    p = pd.DataFrame(out)
    for k in FEATURES:
        p[k] = p[k].astype(np.float32)
    # the XS target: rank of y among the members at t, scaled to (-0.5, 0.5)
    g = p.groupby("t")["y"]
    n = g.transform("count")
    p["yrank"] = (g.rank(method="average") - 0.5) / n - 0.5
    p["up"] = (p["y"] > 0).astype(float).where(p["y"].notna())
    p = p.sort_values(["t", "sym"]).reset_index(drop=True)
    # dense inputs for the trading rules at every decision time (non-members too, to close their positions)
    dense = {"times": gms[dec], "syms": syms, "member": member[dec], "ret": ret[dec], "fnext": fnext[dec],
             "avgvol": avgvol.to_numpy()[dec], "r_30d": f["r_30d"].to_numpy()[dec], "btc": b}
    return p, dense
