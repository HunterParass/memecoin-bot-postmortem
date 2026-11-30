"""Load the per-minute arrays and the funding files; build the predicted funding rate at every minute and the
event table per coin (PLAN.md sections 2-3). Nothing here computes a return.

Usage: python -I prepare.py [COIN ...]   (writes events_<C>.parquet and fhat_<C>.npy to the scratch folder's "panel")
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import COINS, N_MIN, T0, T_END, raw_dir, read_zip_csv, to_ms

I8 = 0.0001       # interest component, per 8 hours (0.01%)
CLAMP = 0.0005    # +-0.05%
FORMULA_SCALED_FROM = pd.Timestamp("2025-09-18 08:01")  # Binance divides by 8/N from here (PLAN section 3)


def arrays(coin, kind):
    d = raw_dir("arrays")
    c = np.load(d / f"{coin}USDT_{kind}_close.npy")
    v = np.load(d / f"{coin}USDT_{kind}_qv.npy") if kind != "prem" else None
    return c, v


def funding_file(coin):
    """Settlements from the monthly files: minute index, interval hours, rate (as in the file)."""
    fs = sorted(glob.glob(str(raw_dir("funding") / f"{coin}USDT-fundingRate-*.zip")))
    df = pd.concat([read_zip_csv(f, names=["calc_time", "funding_interval_hours", "last_funding_rate"]) for f in fs])
    ms = to_ms(df["calc_time"])
    t = np.round((ms - int(T0.value // 10**6)) / 60_000).astype("int64")  # rounded to the minute
    out = pd.DataFrame({"t": t, "N": df["funding_interval_hours"].astype(int).to_numpy(),
                        "F": df["last_funding_rate"].astype(float).to_numpy()})
    return out.drop_duplicates("t").sort_values("t").reset_index(drop=True)


def per8(F, N, t):
    """The rate on a per-8-hours basis (PLAN section 3)."""
    when = T0 + pd.to_timedelta(t, unit="min")
    scaled = np.asarray(when >= FORMULA_SCALED_FROM)
    return np.where(scaled, F * 8.0 / N, F)


def settlements(coin):
    """File settlements plus November 2026's scheduled ones (rate rebuilt later); interval of the last file row."""
    f = funding_file(coin)
    f["src"] = "file"
    last = f.iloc[-1]
    step = int(last["N"]) * 60
    extra = np.arange(int(last["t"]) + step, N_MIN + 1, step)
    if len(extra):
        f = pd.concat([f, pd.DataFrame({"t": extra, "N": int(last["N"]), "F": np.nan, "src": "rebuilt"})])
    return f.reset_index(drop=True)


def predicted_all(prem, sett_t):
    """F^ at every minute t from the premium closes of bars opening in [S_prev, t-1], weights 1..n (per 8 hours).

    Returns (fhat, a): fhat[t] for t in 0..N_MIN (NaN before the first settlement or with no bars yet) and
    a[t], the start of the interval that the bar opening at t - 1 belongs to.
    """
    n = len(prem)
    valid = np.isfinite(prem)
    p = np.where(valid, prem, 0.0)
    g = np.arange(n, dtype="float64")
    c_p = np.concatenate([[0.0], np.cumsum(p)])
    c_gp = np.concatenate([[0.0], np.cumsum(g * p)])
    c_v = np.concatenate([[0.0], np.cumsum(valid.astype("float64"))])
    c_gv = np.concatenate([[0.0], np.cumsum(g * valid)])
    t = np.arange(n + 1)
    # interval start for the bars before t: the last settlement s with s <= t - 1
    k = np.searchsorted(sett_t, t - 1, side="right") - 1
    a = np.where(k >= 0, sett_t[np.clip(k, 0, None)], -1)
    ok = (k >= 0) & (t > a)
    a = np.clip(a, 0, None)
    num = (c_gp[t] - c_gp[a]) - (a - 1) * (c_p[t] - c_p[a])
    den = (c_gv[t] - c_gv[a]) - (a - 1) * (c_v[t] - c_v[a])
    with np.errstate(invalid="ignore", divide="ignore"):
        P = np.where(ok & (den > 0), num / den, np.nan)
    fhat = P + np.clip(I8 - P, -CLAMP, CLAMP)
    return fhat, a


def build(coin):
    prem, _ = arrays(coin, "prem")
    s = settlements(coin)
    st = s["t"].to_numpy()
    fhat, _ = predicted_all(prem, st)
    # rebuilt settled rate = F^ at the settlement itself (all bars of the interval); per 8 h
    s["F_rebuilt8"] = fhat[st]
    s["F8"] = np.where(s["src"] == "file", per8(s["F"].to_numpy(), s["N"].to_numpy(), st), np.nan)
    s["F8_prev"] = s["F8"].shift(1)
    for m in (60, 30, 15, 5):
        s[f"fhat_{m}"] = fhat[np.clip(st - m, 0, None)]
    s["time"] = T0 + pd.to_timedelta(s["t"], unit="min")
    s = s[(s["t"] > 0) & (s["t"] <= N_MIN)].reset_index(drop=True)
    return s, fhat


def main(coins):
    out = raw_dir("panel")
    for c in coins:
        s, fhat = build(c)
        s.to_parquet(out / f"events_{c}.parquet")
        np.save(out / f"fhat_{c}.npy", fhat)
        print(c, len(s), "settlements", s["time"].min(), s["time"].max(), dict(s["N"].value_counts()), flush=True)
    assert T_END == T0 + pd.Timedelta(minutes=N_MIN)


if __name__ == "__main__":
    main(sys.argv[1:] or COINS)
