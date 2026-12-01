"""Download the 1-minute klines (and funding files) the plan needs from data.binance.vision, about one request a second.

Each monthly zip is converted at once into per-minute arrays on the month's UTC minute grid (open, close, quote
volume; NaN where no bar) saved as a compressed .npz in the scratch folder, and the zip is deleted. Re-running skips
what is already converted.

Usage: python -I fetch.py btc | fit | scored | perp | funding
  btc     BTCUSDT spot, every month Jan 2019 - Oct 2026
  fit     universe altcoins, spot, odd months Jan 2019 - Jan 2024
  scored  universe altcoins, spot, every month Mar 2024 - Oct 2026
  perp    BTCUSDT and universe altcoins, USD-M perpetual, even months Apr 2024 - Oct 2026
  funding funding-rate files for the perp symbols and months
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, VISION, get, raw_dir, read_zip_csv, to_ms

ALL_MONTHS = [f"{y}-{m:02d}" for y in range(2019, 2027) for m in range(1, 13) if f"{y}-{m:02d}" <= "2026-10"]
FIT_MONTHS = [m for m in ALL_MONTHS if m < "2024-03" and int(m[5:]) % 2 == 1]
SCORED_MONTHS = [m for m in ALL_MONTHS if m >= "2024-03"]
PERP_MONTHS = [m for m in SCORED_MONTHS if int(m[5:]) % 2 == 0]


def half_of(month):
    return f"{month[:4]}-01-01" if int(month[5:]) <= 6 else f"{month[:4]}-07-01"


def universe(month):
    u = json.loads((HERE / "universe.json").read_text())["dates"][half_of(month)]
    return [x["base"] + "USDT" for x in u]


def month_grid(month):
    t0 = pd.Timestamp(month + "-01")
    n = int(((t0 + pd.offsets.MonthBegin(1)) - t0) / pd.Timedelta(minutes=1))
    return int(t0.value // 10**6), n


def convert(b, month):
    """Zip bytes -> (open, close, qv) arrays on the month's minute grid."""
    df = read_zip_csv(b)
    ms0, n = month_grid(month)
    i = (to_ms(df.iloc[:, 0]) - ms0) // 60000
    ok = (i >= 0) & (i < n)
    o = np.full(n, np.nan)
    c = np.full(n, np.nan)
    q = np.full(n, np.nan, dtype="float32")
    o[i[ok]] = df.iloc[:, 1].to_numpy(dtype="float64")[ok]
    c[i[ok]] = df.iloc[:, 4].to_numpy(dtype="float64")[ok]
    q[i[ok]] = df.iloc[:, 7].to_numpy(dtype="float64")[ok]
    return o, c, q, int(ok.sum())


def fetch_set(kind, pairs):
    """kind 'spot' or 'perp'; pairs = [(symbol, month)]."""
    pre = {"spot": "data/spot/monthly/klines", "perp": "data/futures/um/monthly/klines"}[kind]
    base = raw_dir(f"min1_{kind}")
    miss_f = base / "missing.json"
    missing = json.loads(miss_f.read_text()) if miss_f.exists() else []
    todo = [(s, m) for s, m in pairs if not (base / s / f"{m}.npz").exists() and f"{s} {m}" not in missing]
    print(kind, len(pairs), "wanted,", len(todo), "to download", flush=True)
    alias_f = base / "alias.json"
    alias = json.loads(alias_f.read_text()) if alias_f.exists() else {}
    for j, (s, m) in enumerate(todo, 1):
        b = None
        # perps of low-priced coins trade in units of 1000 (1000PEPEUSDT); the npz is saved under the spot name
        names = [s] if kind == "spot" else [s] + [p + s for p in ("1000", "1000000", "1M")]
        for nm in names:
            b = get(f"{VISION}/{pre}/{nm}/1m/{nm}-1m-{m}.zip", ok404=True)
            if b is not None:
                if nm != s:
                    alias[s] = nm
                    alias_f.write_text(json.dumps(alias))
                break
        if b is None:
            missing.append(f"{s} {m}")
            miss_f.write_text(json.dumps(missing))
            continue
        o, c, q, n = convert(b, m)
        (base / s).mkdir(exist_ok=True)
        np.savez_compressed(base / s / f"{m}.npz", open=o, close=c, qv=q)
        if j % 25 == 0 or j == len(todo):
            print(kind, j, "/", len(todo), s, m, n, flush=True)
    print(kind, "done; missing:", len(missing), flush=True)


def do_funding():
    d = raw_dir("funding")
    af = raw_dir("min1_perp") / "alias.json"
    alias = json.loads(af.read_text()) if af.exists() else {}
    pairs = sorted({(s, m) for m in PERP_MONTHS for s in ["BTCUSDT"] + universe(m)
                    if (raw_dir("min1_perp") / s / f"{m}.npz").exists()})
    for j, (s, m) in enumerate(pairs, 1):
        f = d / f"{s}-{m}.npz"
        if f.exists():
            continue
        nm = alias.get(s, s)
        b = get(f"{VISION}/data/futures/um/monthly/fundingRate/{nm}/{nm}-fundingRate-{m}.zip", ok404=True)
        if b is None:
            np.savez(f, t=np.array([], dtype="int64"), rate=np.array([]))
            continue
        df = read_zip_csv(b, names=["calc_time", "interval_h", "rate"])
        np.savez(f, t=to_ms(df.iloc[:, 0]), rate=df.iloc[:, 2].to_numpy(dtype="float64"))
        if j % 50 == 0:
            print("funding", j, "/", len(pairs), flush=True)
    print("funding done", len(pairs), flush=True)


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "btc":
        fetch_set("spot", [("BTCUSDT", m) for m in ALL_MONTHS])
    elif what == "fit":
        fetch_set("spot", [(s, m) for m in FIT_MONTHS for s in universe(m)])
    elif what == "scored":
        fetch_set("spot", [(s, m) for m in SCORED_MONTHS for s in universe(m)])
    elif what == "perp":
        fetch_set("perp", [(s, m) for m in PERP_MONTHS for s in ["BTCUSDT"] + universe(m)])
    elif what == "funding":
        do_funding()
