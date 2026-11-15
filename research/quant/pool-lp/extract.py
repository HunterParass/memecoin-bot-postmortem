"""Caches each discovery day's pool swaps (qlab.pools() of the day's graduated coins) as cache/raw_<day>.parquet:
mint, g, t (s after graduation), slot, ix, is_buy, sol, tok, wid (a wallet id within the coin), agent (the buyback
agent's swaps, poolmodel.label_agent). One heavy query a day (the swap files are scanned whole)."""

from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd

import poolmodel as pm
import qlab


def raw_day(day: str, c=None) -> pd.DataFrame:
    dc = qlab.day_coins(day)
    gr = dc[dc["g"].notna()].drop_duplicates("mint")
    gmap = dict(zip(gr["mint"], gr["g"]))
    own = c is None
    c = c or qlab.con()
    p = qlab.pools(list(gmap), c=c)
    if own:
        c.close()
    parts = []
    for mint, sw in p.groupby("mint", sort=False):
        sw = sw.sort_values(["slot", "tx_index", "ts"], kind="stable").reset_index(drop=True)
        t = sw["ts"].to_numpy(float) - gmap[mint]
        keep = (t >= -5) & (t <= qlab.POOL_AFTER_S + 1)
        sw = sw[keep].reset_index(drop=True)
        if len(sw) < 5:
            continue
        parts.append(pd.DataFrame({
            "mint": mint, "g": gmap[mint], "t": t[keep], "slot": sw["slot"].fillna(-1).to_numpy(np.int64),
            "ix": sw["tx_index"].fillna(-1).to_numpy(np.int32), "is_buy": sw["is_buy"].to_numpy(bool),
            "sol": sw["sol"].to_numpy(float), "tok": sw["tok"].to_numpy(float),
            "wid": pd.factorize(sw["wallet"])[0].astype(np.int32), "agent": pm.label_agent(sw)}))
    df = pd.concat(parts, ignore_index=True)
    df["mint"] = df["mint"].astype("category")
    return df


def cached_raw(day: str) -> pd.DataFrame:
    path = pm.CACHE / f"raw_{day}.parquet"
    if not path.exists():
        df = raw_day(day)
        df.to_parquet(path.with_suffix(".tmp"), index=False)
        path.with_suffix(".tmp").rename(path)
    return pd.read_parquet(path)


if __name__ == "__main__":
    for d in sys.argv[1:] or qlab.days("discovery"):
        t = time.time()
        path = pm.CACHE / f"raw_{d}.parquet"
        if path.exists():
            continue
        df = raw_day(d)
        df.to_parquet(path.with_suffix(".tmp"), index=False)
        path.with_suffix(".tmp").rename(path)
        print(d, len(df), df["mint"].nunique(), f"{time.time() - t:.0f}s", flush=True)
