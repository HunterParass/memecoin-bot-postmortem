"""x-hazard (exits round 2, Ideas #406): the data every study here reads, built once and cached.

- cache/elig.parquet: qlab.coins() of all 48 days, the eligible buys (today's rule's certification buys).
- cache/pools.parquet: PumpSwap swaps 0-15 min after graduation of the eligible graduates (one scan of the pool
  files instead of one a day).
- cache/sim_<day>.pkl: exitsim's coin dicts (curve from 60 s before the entry, the pool, the agent's buys).
- cache/wal_<day>.parquet: every curve trade with its wallet of the day's eligible coins, from the coin's creation
  to 1 h after its trigger (qlab.wallets()).

Run: QLAB_HOLDOUT_FROM=2099-12-31 python xh_data.py
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
QUANT = HERE.parents[1]
sys.path.insert(0, str(QUANT))
sys.path.insert(0, str(QUANT / "exits"))

import pandas as pd  # noqa: E402

import qlab  # noqa: E402
import exitsim  # noqa: E402

CACHE = HERE / "cache"
CACHE.mkdir(exist_ok=True)
exitsim.CACHE = CACHE


def elig() -> pd.DataFrame:
    f = CACHE / "elig.parquet"
    if f.exists():
        return pd.read_parquet(f)
    df = qlab.coins("discovery")
    e = df[df["eligible"]].copy()
    e.to_parquet(f, index=False)
    return e


def pools_all(e: pd.DataFrame) -> pd.DataFrame:
    f = CACHE / "pools.parquet"
    if f.exists():
        return pd.read_parquet(f)
    gm = list(e.loc[e["g"].notna(), "mint"].unique())
    c = qlab.con()
    p = qlab.pools(gm, c)
    p.to_parquet(f, index=False)
    return p


def install_pools(p: pd.DataFrame) -> None:
    by = {m: g for m, g in p.groupby("mint")}

    def pools(mints, c=None):
        parts = [by[m] for m in mints if m in by]
        return pd.concat(parts) if parts else p.iloc[:0]

    qlab.pools = pools


def sim_coins(days=None) -> list[dict]:
    """exitsim's coin dicts for the eligible buys (all 48 days unless `days`)."""
    e = elig()
    ds = sorted(e["day"].unique()) if days is None else days
    need = [d for d in ds if not (CACHE / f"day_{d}_v{exitsim.CACHE_V}_{Path(str(qlab.DATA)).name}.pkl").exists()]
    if need:
        install_pools(pools_all(e))
    c = qlab.con()
    out = []
    for d in ds:
        out += exitsim.load_day(qlab, d, e, c)
    return out


def wal_day(d: str, e: pd.DataFrame | None = None, c=None) -> pd.DataFrame:
    f = CACHE / f"wal_{d}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    e = elig() if e is None else e
    ms = list(e.loc[e["day"] == d, "mint"])
    w = qlab.wallets(d, ms, c or qlab.con())
    w = w[["mint", "ts", "ord", "wallet", "is_buy", "sol", "tok", "px"]]
    w.to_parquet(f, index=False)
    return w


if __name__ == "__main__":
    t = time.time()
    e = elig()
    print("eligible", len(e), f"{time.time() - t:.0f}s", flush=True)
    p = pools_all(e)
    print("pools", len(p), f"{time.time() - t:.0f}s", flush=True)
    cs = sim_coins()
    print("sim coins", len(cs), f"{time.time() - t:.0f}s", flush=True)
    c = qlab.con()
    for d in sorted(e["day"].unique()):
        w = wal_day(d, e, c)
    print("wallets done", f"{time.time() - t:.0f}s", flush=True)
