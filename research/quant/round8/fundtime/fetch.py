"""Download what the study needs from data.binance.vision (public, keyless, ~1 request a second).

Each monthly (or daily, for November 2026) 1-minute file is turned into compact per-minute arrays right away and the
zip is deleted, so the scratch folder stays small. Re-running skips months already converted.

Usage: python -I fetch.py probe     (metadata only: which months exist and how big the files are)
       python -I fetch.py funding   (funding-rate history, monthly files)
       python -I fetch.py minutes   (1-minute klines: spot, perp, perp premium index; BTC, ETH, SOL)
"""
import json
import os
import re
import sys
import zipfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import COINS, KCOLS, N_MIN, VISION, get, minute_index, raw_dir, read_zip_csv, s3_list, to_ms

# (kind, archive prefix template, file template); {s} = symbol, {p} = period (YYYY-MM or YYYY-MM-DD)
KINDS = {
    "spot": ("data/spot/{f}/klines/{s}/1m/", "{s}-1m-{p}.zip"),
    "perp": ("data/futures/um/{f}/klines/{s}/1m/", "{s}-1m-{p}.zip"),
    "prem": ("data/futures/um/{f}/premiumIndexKlines/{s}/1m/", "{s}-1m-{p}.zip"),
}
NOV = [f"2026-11-{d:02d}" for d in range(1, 30)]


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
            out[f"{s} {kind}"] = {"first": ms[0], "last": ms[-1], "n": len(ms), "MB": round(mb)}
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


def convert(path, close, vol):
    """Write a 1-minute file's closes (and quote volumes) into the per-minute arrays."""
    df = read_zip_csv(path, names=KCOLS)
    i = minute_index(to_ms(df.iloc[:, 0]))
    ok = (i >= 0) & (i < N_MIN)
    close[i[ok]] = df.iloc[:, 4].to_numpy(dtype="float64")[ok]
    if vol is not None:
        vol[i[ok]] = df.iloc[:, 7].to_numpy(dtype="float64")[ok]
    return int(ok.sum())


def do_minutes(only=None):
    tmp = raw_dir("zips")
    arr = raw_dir("arrays")
    for c in COINS:
        s = c + "USDT"
        for kind, (pre, ftmp) in KINDS.items():
            if only and kind != only:
                continue
            fc, fv = arr / f"{s}_{kind}_close.npy", arr / f"{s}_{kind}_qv.npy"
            done_f = arr / f"{s}_{kind}_done.json"
            done = json.loads(done_f.read_text()) if done_f.exists() else []
            if fc.exists():
                close = np.load(fc)
                vol = np.load(fv) if kind != "prem" else None
            else:
                close = np.full(N_MIN, np.nan, dtype="float64")
                vol = np.full(N_MIN, np.nan, dtype="float64") if kind != "prem" else None
            periods = [("monthly", m) for m in months_listed(pre.format(f="monthly", s=s)) if "2019-12" < m < "2026-11"]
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
                n = convert(dest, close, vol)
                dest.unlink()
                done.append(p)
                if j % 12 == 0 or j == len(todo):
                    np.save(fc, close.astype("float64"))
                    if vol is not None:
                        np.save(fv, vol)
                    done_f.write_text(json.dumps(done))
                    print(s, kind, p, n, f"{j}/{len(todo)}", flush=True)
            np.save(fc, close)
            if vol is not None:
                np.save(fv, vol)
            done_f.write_text(json.dumps(done))
            print(s, kind, "done", int(np.isfinite(close).sum()), "minutes", flush=True)


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "probe":
        do_probe()
    elif what == "funding":
        do_funding()
    elif what == "minutes":
        do_minutes(sys.argv[2] if len(sys.argv) > 2 else None)
