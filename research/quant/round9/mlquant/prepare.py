"""Turn the raw archive files into arrays on one 4-hour UTC grid (PLAN.md sections 2 and 4), saved in the scratch
folder as prepared/arrays.npz. Prices are not looked at here; the checks are written by checks.py.

Grid point t = the end of a 4-hour candle (its open + 4 hours); the candle's close is the price at t.
Funding: each settlement goes to the grid interval (t - 4h, t] that contains it.
Metrics: the row stamped at or before t - 5 minutes (levels) and the mean of the rows stamped in [t - 4h, t - 5 min]
(the taker long/short ratio).

Usage: R9ML_SCRATCH=... python -I prepare.py
"""
import io
import json
import os
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import raw_dir

H4 = 4 * 3600 * 1000
GRID0 = pd.Timestamp("2020-01-01 04:00", tz="UTC")
GRID1 = pd.Timestamp("2026-12-01 00:00", tz="UTC")
MET_COLS = ["oi", "oiv", "topacct", "toppos", "glob", "takerls"]


def grid():
    return pd.date_range(GRID0, GRID1, freq="4h")


def read_csv_zip(path):
    with zipfile.ZipFile(path) as z:
        return z.read(z.namelist()[0]).decode()


def load_klines(sym, files):
    rows = []
    for p in files:
        for ln in read_csv_zip(p).splitlines():
            if ln and ln[0].isdigit():
                rows.append(ln.split(","))
    if not rows:
        return None
    a = np.array([[float(x) for x in r[:11]] for r in rows])
    ot = a[:, 0].astype(np.int64)
    ot = np.where(ot > 10**14, ot // 1000, ot)  # microsecond stamps in newer files
    df = pd.DataFrame({"t": ot + H4, "high": a[:, 2], "low": a[:, 3], "close": a[:, 4], "qv": a[:, 7],
                       "tbqv": a[:, 10]})
    return df.drop_duplicates("t", keep="last").set_index("t").sort_index()


def load_funding(files):
    rows = []
    for p in files:
        for ln in read_csv_zip(p).splitlines():
            if ln and ln[0].isdigit():
                x = ln.split(",")
                rows.append((int(x[0]), float(x[1]) if x[1] else 8.0, float(x[2])))
    if not rows:
        return None
    df = pd.DataFrame(rows, columns=["ts", "interval", "rate"]).drop_duplicates("ts").sort_values("ts")
    df["ts"] = (df["ts"] + 30_000) // 60_000 * 60_000  # stamps sit a few ms after the settlement minute
    return df


def load_metrics(files):
    parts = []
    for p in files:
        txt = read_csv_zip(p)
        if not txt.strip():
            continue
        d = pd.read_csv(io.StringIO(txt))
        if "create_time" not in d.columns or d.empty:
            continue
        parts.append(d)
    if not parts:
        return None
    d = pd.concat(parts, ignore_index=True)
    ts = pd.to_datetime(d["create_time"], utc=True, format="mixed")
    out = pd.DataFrame({"ts": ts.astype("int64") // 10**6})
    for c, src in zip(MET_COLS, ["sum_open_interest", "sum_open_interest_value", "count_toptrader_long_short_ratio",
                                 "sum_toptrader_long_short_ratio", "count_long_short_ratio",
                                 "sum_taker_long_short_vol_ratio"]):
        v = pd.to_numeric(d[src], errors="coerce").astype(float)
        out[c] = v.where(v > 0)
    return out.drop_duplicates("ts", keep="last").sort_values("ts").reset_index(drop=True)


def main():
    lst = raw_dir("listing")
    uni = json.loads((lst / "universe.json").read_text())
    syms = sorted({s for v in uni.values() for s in v})
    g = grid()
    gms = (g.astype("int64") // 10**6).to_numpy()
    T, S = len(g), len(syms)
    arr = {k: np.full((S, T), np.nan) for k in
           ["close", "high", "low", "qv", "tbqv", "fund", "fund_last8", "fund_n"] + MET_COLS}
    dk, dfu, dme = raw_dir("kl4h"), raw_dir("funding"), raw_dir("metrics")
    allk, allf, allm = os.listdir(dk), os.listdir(dfu), os.listdir(dme)
    for i, s in enumerate(syms):
        kf = sorted(dk / f for f in allk if f.startswith(s + "-4h-") and f.endswith(".zip"))
        kl = load_klines(s, kf)
        if kl is not None:
            idx = np.searchsorted(gms, kl.index.to_numpy())
            ok = (idx < T) & (gms[np.minimum(idx, T - 1)] == kl.index.to_numpy())
            for c in ["high", "low", "close", "qv", "tbqv"]:
                arr[c][i, idx[ok]] = kl[c].to_numpy()[ok]
        ff = sorted(dfu / f for f in allf if f.startswith(s + "-fundingRate-") and f.endswith(".zip"))
        fu = load_funding(ff)
        if fu is not None:
            b = np.searchsorted(gms, fu["ts"].to_numpy(), side="left")  # the grid point at or after the settlement
            ok = b < T
            sums = np.bincount(b[ok], weights=fu["rate"].to_numpy()[ok], minlength=T)
            cnt = np.bincount(b[ok], minlength=T)
            has = cnt > 0
            arr["fund"][i, has] = sums[has]
            span = (gms >= fu["ts"].iloc[0]) & (gms <= fu["ts"].iloc[-1] + 8 * 3600_000)
            arr["fund_n"][i, span] = cnt[span]
            # last settlement known at t, scaled to 8 hours
            last8 = (fu["rate"] * 8.0 / fu["interval"]).to_numpy()
            j = np.searchsorted(fu["ts"].to_numpy(), gms, side="right") - 1
            arr["fund_last8"][i] = np.where(j >= 0, last8[np.maximum(j, 0)], np.nan)
        mf = sorted(dme / f for f in allm if f.startswith(s + "-metrics-") and f.endswith(".zip"))
        me = load_metrics(mf)
        if me is not None:
            ts = me["ts"].to_numpy()
            j = np.searchsorted(ts, gms - 5 * 60_000, side="right") - 1  # last row stamped <= t - 5 min
            fresh = (j >= 0) & (gms - 5 * 60_000 - ts[np.maximum(j, 0)] <= 60 * 60_000)  # at most an hour old
            for c in MET_COLS[:5]:
                v = me[c].to_numpy()
                arr[c][i] = np.where(fresh, v[np.maximum(j, 0)], np.nan)
            # taker ratio: mean over rows stamped in [t - 4h, t - 5 min]
            v = me["takerls"].to_numpy()
            okv = ~np.isnan(v)
            cs = np.concatenate([[0.0], np.cumsum(np.where(okv, v, 0.0))])
            cn = np.concatenate([[0], np.cumsum(okv)])
            hi = np.searchsorted(ts, gms - 5 * 60_000, side="right")
            lo = np.searchsorted(ts, gms - H4, side="left")
            n = cn[hi] - cn[lo]
            arr["takerls"][i] = np.where(n >= 24, (cs[hi] - cs[lo]) / np.maximum(n, 1), np.nan)
        print(f"{i + 1}/{S} {len(kf)} candle files, {len(ff)} funding files, {len(mf)} metrics files", flush=True)
    out = raw_dir("prepared")
    np.savez_compressed(out / "arrays.npz", syms=np.array(syms), grid=gms, **arr)
    print("saved", out / "arrays.npz", flush=True)


if __name__ == "__main__":
    main()
