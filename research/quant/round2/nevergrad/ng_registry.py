"""r2-nevergrad: the cross-coin wallet registry. One row a (wallet, trigger coin): what the wallet did on that coin's
curve (to 1 h after its trigger) and the time the coin's outcome became public (`R`): its graduation, or 4 h after
its trigger with none. A decision at t may use only rows with R < t."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import qlab  # noqa: E402

CACHE = HERE / "cache"
CACHE.mkdir(exist_ok=True)
NOGRAD_S = 4 * 3600.0


def build():
    co = qlab.coins("all")
    co = co.sort_values("t60").drop_duplicates("mint", keep="first")
    c = qlab.con(threads=2, memory_gb=2.5)
    parts = []
    for d in qlab.days("all"):
        fs = qlab._files("wallets", [d])
        if not fs:
            continue
        src = ", ".join(f"'{qlab.q(f)}'" for f in fs)
        df = c.sql(f"""
            WITH t AS (SELECT *, min(slot) OVER (PARTITION BY mint) AS slot0,
                              first_value(wallet) OVER (PARTITION BY mint ORDER BY ord) AS creator
                       FROM read_parquet([{src}]))
            SELECT mint, wallet, min(ts) AS first_ts,
                   sum(CASE WHEN is_buy THEN sol ELSE 0 END) AS buy_sol,
                   sum(CASE WHEN is_buy THEN 0 ELSE sol END) AS sell_sol,
                   sum(CASE WHEN is_buy THEN tok ELSE 0 END) AS buy_tok,
                   sum(CASE WHEN is_buy THEN 0 ELSE tok END) AS sell_tok,
                   bool_or(wallet = creator) AS is_creator,
                   bool_or(is_buy AND slot <= slot0 + 10) AS snipe
            FROM t GROUP BY 1, 2""").df()
        df["day"] = d
        parts.append(df)
        print(d, len(df), flush=True)
    r = pd.concat(parts, ignore_index=True)
    r = r.sort_values("day", kind="stable").drop_duplicates(["wallet", "mint"], keep="first")
    r = r.merge(co[["mint", "t60", "g"]], on="mint", how="inner")
    grad = r["g"].notna()
    r["R"] = np.where(grad, r["g"], r["t60"] + NOGRAD_S)
    r["grad"] = grad.astype(np.int8)
    # the wallet's result on that coin: sales plus what it still held at the mark (graduation price, or 0) over buys
    left = (r["buy_tok"] - r["sell_tok"]).clip(lower=0)
    val = r["sell_sol"] + np.where(grad, left * qlab.G, 0.0)
    r["pnl"] = np.where(r["buy_sol"] > 0, val / r["buy_sol"].clip(lower=1e-9), np.nan).astype(np.float32)
    r["sold_frac"] = np.where(r["buy_tok"] > 0, (r["sell_tok"] / r["buy_tok"].clip(lower=1e-9)).clip(upper=1),
                              np.nan).astype(np.float32)
    r["wh"] = pd.util.hash_array(r["wallet"].to_numpy(dtype=object)).view(np.int64)
    mc, mu = pd.factorize(r["mint"])
    r["mc"] = mc.astype(np.int32)
    out = r[["wh", "mc", "first_ts", "t60", "R", "grad", "pnl", "sold_frac", "is_creator", "snipe"]].copy()
    out["buy_sol"] = r["buy_sol"].astype(np.float32)
    out = out.sort_values("wh", kind="stable").reset_index(drop=True)
    out.to_parquet(CACHE / "registry.parquet", index=False)
    pd.Series(mu).to_frame("mint").to_parquet(CACHE / "registry_mints.parquet", index=False)
    print("rows", len(out), "wallets", out["wh"].nunique())


if __name__ == "__main__":
    build()
