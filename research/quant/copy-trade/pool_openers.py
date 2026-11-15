"""Pool-opener record (research): wallets that buy a graduated coin's pool in its first 30 s; their P&L on it to g+900
(known at g+900). For each coin, at g+30: how many openers already bought, and how many have a profitable record
from EARLIER coins whose g+900 came before this coin's g+30."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import qlab  # noqa: E402

CACHE = HERE / "cache"


def build(min_buy=0.01):
    c = qlab.con(memory_gb=3)
    co = qlab.coins()
    g = co[co.g.notna()].groupby("mint")["g"].first().rename("g").reset_index()
    c.register("gm", g)
    px = pd.read_parquet(CACHE / "pool_px.parquet")
    c.register("px", px[["mint", "px900", "px32", "px302"]])
    ev = c.sql(f"""
        SELECT w.mint, w.wallet, gm.g, w.first_dt, w.buy_sol,
               (w.sell_sol + greatest(w.buy_tok - w.sell_tok, 0) * px.px900) / w.buy_sol AS ratio,
               gm.g + 900 AS known_ts, gm.g + w.first_dt AS buy_ts
        FROM read_parquet('{CACHE}/pool_wallets.parquet') w JOIN gm USING (mint) JOIN px USING (mint)
        WHERE w.first_dt <= 30 AND w.buy_sol >= {min_buy} AND w.buy_tok > 0""").df()
    ev.to_parquet(CACHE / "openers.parquet", index=False)
    return ev


if __name__ == "__main__":
    ev = build()
    print(len(ev), ev.ratio.describe())
