"""r2-stack: rebuild every round-1 survivor's features on all 48 days with its own agent's code (filter round 2).

    python build.py tape     filter-tape's tape_features (nsell_5, since_sell_s, ...), curve only
    python build.py fml      filter-ml's fml_feats (the market's state + the coin's tape + pace): pools via slab
    python build.py crowd    filter-crowd's features (xf_farm_held and the rest; the 7-day wallet registry)
    python build.py ct [18] [raw]  copy-trade's wallet record (kh = known share, sh = smart share of the buyers);
                             `18` = only the 18 wallet days copy-trade had (its reproduction check); wallets hashed
                             to 64-bit (memory) unless `raw`

Each writes cache/feat_<name>.parquet: one row an eligible buy (mint, day) with the agent's features at qlab's
decision_ts, built from trades before it only (each agent's own leak rules, unchanged). Resumable by day.
"""
from __future__ import annotations

import gc
import importlib.util
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import slab  # noqa: E402

LAB = slab.LAB
qlab = slab.qlab
Q = slab.QUANT
CACHE = slab.CACHE


def _load(path: Path, key: str):
    spec = importlib.util.spec_from_file_location(key, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[key] = m
    spec.loader.exec_module(m)
    return m


def eligible():
    c = slab.coins_all()
    return c[c["eligible"]].copy()


def _days():
    return qlab.all_days()


def _run(name: str, fn, days=None):
    out_dir = CACHE / f"feat_{name}"
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    for d in days or _days():
        p = out_dir / f"{d}.parquet"
        if p.exists():
            continue
        t = time.time()
        f = fn(d)
        if f is None or not len(f):
            f = pd.DataFrame({"mint": pd.Series([], dtype=str), "day": pd.Series([], dtype=str)})
        f.to_parquet(p, index=False)
        print(f"{name} {d}: {len(f)} rows, {time.time() - t:.0f} s (total {time.time() - t0:.0f} s)", flush=True)
        gc.collect()
    parts = [pd.read_parquet(p) for p in sorted(out_dir.glob("*.parquet"))]
    parts = [p for p in parts if len(p)]
    allf = pd.concat(parts, ignore_index=True)
    allf.to_parquet(CACHE / f"feat_{name}.parquet", index=False)
    print(f"{name}: {len(allf)} rows", flush=True)


def tape():
    sys.path.insert(0, str(Q / "filter-tape"))
    TF = _load(Q / "filter-tape" / "tape_features.py", "r2_tape_features")
    el = eligible()
    c = qlab.con()

    def fn(d):
        sub = el[el["day"] == d]
        return TF.day_features(d, sub, c=c, lab=LAB)
    _run("tape", fn)


def fml():
    F = _load(Q / "filter-ml" / "fml_feats.py", "r2_fml_feats")
    cache: dict = {}

    def fn(d):
        f = F.day_features(LAB, d, cache)
        for k in [k for k in cache if k[1] not in (d, F.prev_day(d))]:
            del cache[k]
        return f
    _run("fml", fn)


def crowd():
    sys.path.insert(0, str(Q / "filter-crowd"))
    CF = _load(Q / "filter-crowd" / "features.py", "r2_crowd_features")
    CF.CACHE = CACHE / "crowd"                # the registry's day files go to this folder's cache

    def fn(d):
        co = LAB.day_coins(d)
        buys = co[co["eligible"]]
        if not len(buys):
            return None
        return CF.day_features(LAB, d, LAB.day_coins, buys, with_wallets=True, with_registry=True, cache=True)
    _run("crowd", fn)


ORIG18 = None   # copy-trade's 18 wallet days (RESULTS.md: Aug 11-14, 18-19, 25-27, 29, 31, Sep 1 were missing)


def _hashed_lab():
    """The lab with every wallet address replaced by a 64-bit hash (filter-crowd's _hash): copy-trade's record over
    48 days holds ~12M (wallet, coin) events, too big with string addresses; joins on the hash are the same."""
    lab = slab.make_lab()

    def hw(df):
        if len(df) and "wallet" in df:
            df = df.copy()
            df["wallet"] = pd.util.hash_array(np.asarray(df["wallet"], dtype=object)).view(np.int64)
        return df
    lab.wallets = lambda *a, **k: hw(qlab.wallets(*a, **k))
    lab.pools = lambda *a, **k: hw(slab.pools(*a, **k))
    return lab


def ct(only18: bool = False, hashed: bool = True):
    sys.path.insert(0, str(Q / "copy-trade"))
    CT = _load(Q / "copy-trade" / "ct.py", "ct")
    CTF = _load(Q / "copy-trade" / "finalists.py", "r2_ct_finalists")
    LAB = _hashed_lab() if hashed else slab.LAB
    name = ("ct18" if only18 else "ct") + ("h" if hashed and only18 else "")
    missing = {"2026-08-11", "2026-08-12", "2026-08-14", "2026-08-18", "2026-08-19", "2026-08-25", "2026-08-26",
               "2026-08-27", "2026-08-29", "2026-08-31", "2026-09-01"}
    days = [d for d in _days() if (d < "2026-09-14" if only18 else True)]
    if only18:
        orig = CTF._has_wallets
        CTF._has_wallets = lambda lab, d: d not in missing and orig(lab, d)
    out_dir = CACHE / f"feat_{name}"
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    for d in days:
        t = time.time()
        CTF._advance(LAB, d)
        f = CTF._S["feat"].get(d)
        if f is not None and len(f):
            keep = [k for k in ("mint", "day", "nbuy", "smart", "dumb", "known", "smart_sol", "mlr_mean", "kh", "sh")
                    if k in f]
            f[keep].to_parquet(out_dir / f"{d}.parquet", index=False)
            CTF._S["feat"][d] = f[keep]
        print(f"{name} {d}: {0 if f is None else len(f)} rows, record {len(CTF._S['rec'].ev)} events, "
              f"{time.time() - t:.0f} s (total {time.time() - t0:.0f} s)", flush=True)
        gc.collect()
    parts = [pd.read_parquet(p) for p in sorted(out_dir.glob("*.parquet"))]
    pd.concat(parts, ignore_index=True).to_parquet(CACHE / f"feat_{name}.parquet", index=False)


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "tape":
        tape()
    elif what == "fml":
        fml()
    elif what == "crowd":
        crowd()
    elif what == "ct":
        ct(only18="18" in sys.argv[2:], hashed="raw" not in sys.argv[2:])
    else:
        raise SystemExit(__doc__)
