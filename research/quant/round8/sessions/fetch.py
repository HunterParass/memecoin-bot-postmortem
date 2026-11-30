"""Download what the study needs from data.binance.vision (public, keyless, ~1 request a second).

Each monthly (or daily, for November 2026) 30-minute kline file is turned into compact per-bar arrays right away and
the zip is deleted, so the scratch folder stays small. Re-running skips periods already converted.

Usage: python -I fetch.py probe     (metadata only: which months exist and how big the files are)
       python -I fetch.py bars      (30-minute klines: spot and USD-M perpetual; BTC, ETH, SOL)
       python -I fetch.py funding   (funding-rate history, monthly files; kept zipped, they are small)
"""
import json
import os
import re
import sys
import zipfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import COINS, KCOLS, N_BAR, VISION, bar_index, get, raw_dir, read_zip_csv, s3_list, to_ms

KINDS = {
    "spot": ("data/spot/{f}/klines/{s}/30m/", "{s}-30m-{p}.zip"),
    "perp": ("data/futures/um/{f}/klines/{s}/30m/", "{s}-30m-{p}.zip"),
}
NOV = [f"2026-11-{d:02d}" for d in range(1, 30)]
FIELDS = {"open": 1, "high": 2, "low": 3, "close": 4, "qv": 7}


def months_listed(prefix):
    keys = [k for k in s3_list(prefix, delimiter=False) if k.endswith(".zip")]
    return sorted(re.search(r"-(\d{4}-\d{2})\.zip$", k).group(1) for k in keys)


def do_probe():
    out = {}
    for c in COINS:
        s = c + "USDT"
        for kind, (pre, _) in KINDS.items():
            ks = [(k, b) for k, b in s3_list(pre.format(f="monthly", s=s), delimiter=False, sizes=True)
                  if k.endswith(".zip")]
            ms = sorted(re.search(r"-(\d{4}-\d{2})\.zip$", k).group(1) for k, _ in ks)
            mb = sum(b for _, b in ks) / 1e6
            dl = [k for k in s3_list(pre.format(f="daily", s=s) + f"{s}-30m-2026-11", delimiter=False)
                  if k.endswith(".zip")]
            days = sorted(re.search(r"-(\d{4}-\d{2}-\d{2})\.zip$", k).group(1) for k in dl)
            out[f"{s} {kind}"] = {"first": ms[0], "last": ms[-1], "n": len(ms), "MB": round(mb, 1),
                                  "nov_daily": [days[0], days[-1], len(days)] if days else None}
            print(s, kind, out[f"{s} {kind}"], flush=True)
        ms = months_listed(f"data/futures/um/monthly/fundingRate/{s}/")
        out[f"{s} funding"] = {"first": ms[0], "last": ms[-1], "n": len(ms)}
        print(s, "funding", out[f"{s} funding"], flush=True)
    print(json.dumps(out, indent=1))


def do_funding():
    d = raw_dir("funding")
    for c in COINS:
        s = c + "USDT"
        for m in months_listed(f"data/futures/um/monthly/fundingRate/{s}/"):
            dest = d / f"{s}-fundingRate-{m}.zip"
            if dest.exists():
                continue
            b = get(f"{VISION}/data/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip")
            dest.write_bytes(b)
        print(s, "funding done", flush=True)


def convert(path, arrs):
    """Write a 30-minute file's fields into the per-bar arrays."""
    df = read_zip_csv(path, names=KCOLS)
    i = bar_index(to_ms(df.iloc[:, 0]))
    ok = (i >= 0) & (i < N_BAR)
    for name, col in FIELDS.items():
        arrs[name][i[ok]] = df.iloc[:, col].to_numpy(dtype="float64")[ok]
    return int(ok.sum())


def do_bars():
    tmp = raw_dir("zips")
    arr = raw_dir("arrays")
    for c in COINS:
        s = c + "USDT"
        for kind, (pre, ftmp) in KINDS.items():
            fn = arr / f"{s}_{kind}.npz"
            done_f = arr / f"{s}_{kind}_done.json"
            done = json.loads(done_f.read_text()) if done_f.exists() else []
            if fn.exists():
                z = np.load(fn)
                arrs = {k: z[k].copy() for k in FIELDS}
            else:
                arrs = {k: np.full(N_BAR, np.nan) for k in FIELDS}
            periods = [("monthly", m) for m in months_listed(pre.format(f="monthly", s=s)) if m < "2026-11"]
            periods += [("daily", p) for p in NOV]
            todo = [(f, p) for f, p in periods if p not in done]
            for j, (f, p) in enumerate(todo, 1):
                url = f"{VISION}/{pre.format(f=f, s=s)}{ftmp.format(s=s, p=p)}"
                dest = tmp / ftmp.format(s=s, p=p)
                b = get(url, ok404=True)
                if b is None:
                    print("404", url, flush=True)
                    done.append(p)
                    continue
                dest.write_bytes(b)
                zipfile.ZipFile(dest).testzip()
                n = convert(dest, arrs)
                dest.unlink()
                done.append(p)
                if j % 24 == 0 or j == len(todo):
                    np.savez(fn, **arrs)
                    done_f.write_text(json.dumps(done))
                    print(s, kind, p, n, f"{j}/{len(todo)}", flush=True)
            np.savez(fn, **arrs)
            done_f.write_text(json.dumps(done))
            print(s, kind, "done", int(np.isfinite(arrs["close"]).sum()), "bars", flush=True)


if __name__ == "__main__":
    what = sys.argv[1]
    {"probe": do_probe, "funding": do_funding, "bars": do_bars}[what]()
