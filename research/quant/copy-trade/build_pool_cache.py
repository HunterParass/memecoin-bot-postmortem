"""Cache the pool side of every graduated discovery trigger coin, through qlab.pools() in batches:
- pool_px.parquet: the pool price at g + k s (last swap at or before), k in SNAP
- pool_wallets.parquet: one row a (mint, wallet): SOL/tokens bought and sold in the pool 0-15 min, first/last ts
Research only (discovery mints); finalists never need it."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import qlab  # noqa: E402

SNAP = [0, 2, 10, 20, 32, 45, 60, 90, 120, 182, 242, 302, 420, 600, 900]
CACHE = HERE / "cache"
CACHE.mkdir(exist_ok=True)


def main(batch=1500):
    co = qlab.coins()
    gm = co[co.g.notna()].groupby("mint")["g"].first()
    mints = list(gm.index)
    pxs, wals = [], []
    c = qlab.con()
    for i in range(0, len(mints), batch):
        ms = mints[i:i + batch]
        p = qlab.pools(ms, c=c)
        p["g"] = p["mint"].map(gm)
        p["dt"] = p["ts"] - p["g"]
        for m, grp in p.groupby("mint", sort=False):
            t = grp["dt"].to_numpy()
            px = grp["px"].to_numpy()
            row = {"mint": m, "n_swaps": len(grp)}
            for k in SNAP:
                j = int(np.searchsorted(t, k, side="right")) - 1
                row[f"px{k}"] = float(px[j]) if j >= 0 else np.nan
            pxs.append(row)
        p["bs"] = np.where(p.is_buy, p.sol, 0.0)
        p["ss"] = np.where(p.is_buy, 0.0, p.sol)
        p["bt"] = np.where(p.is_buy, p.tok, 0.0)
        p["st"] = np.where(p.is_buy, 0.0, p.tok)
        w = p.groupby(["mint", "wallet"]).agg(buy_sol=("bs", "sum"), sell_sol=("ss", "sum"), buy_tok=("bt", "sum"),
                                               sell_tok=("st", "sum"), first_dt=("dt", "min"),
                                               last_dt=("dt", "max"), n=("ts", "size")).reset_index()
        wals.append(w)
        print(i, len(p), flush=True)
    pd.DataFrame(pxs).to_parquet(CACHE / "pool_px.parquet", index=False)
    pd.concat(wals).to_parquet(CACHE / "pool_wallets.parquet", index=False)


if __name__ == "__main__":
    main()
