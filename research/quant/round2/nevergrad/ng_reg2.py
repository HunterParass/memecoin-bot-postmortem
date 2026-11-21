"""r2-nevergrad follow-up: the registry again, with what the cheaper cuts need. One row a (wallet, trigger coin):
the full-window sums (to 1 h after the trigger), the same sums over the trades up to the bot's look only (`*_pre`,
for coins the bot looked at), trade counts, the wallet's rank by SOL bought in that coin, and the coin's flags
(looked at by the bot, reached 85% within the wait, reached 75% in the window)."""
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
NOGRAD_S = 4 * 3600.0


def build():
    co = qlab.coins("all").sort_values("t60")
    lk = co[co["look"] == "bought"].drop_duplicates("mint")[["mint", "look_ts"]]
    co = co.drop_duplicates("mint", keep="first")
    c = qlab.con(threads=2, memory_gb=2.5)
    c.register("lk", lk)
    parts, flags = [], []
    g75 = 0.75 * qlab.G
    for d in qlab.days("all"):
        fs = qlab._files("wallets", [d])
        if not fs:
            continue
        src = ", ".join(f"'{qlab.q(f)}'" for f in fs)
        df = c.sql(f"""
            WITH t AS (SELECT w.*, first_value(w.wallet) OVER (PARTITION BY w.mint ORDER BY w.ord) AS creator,
                              lk.look_ts AS lt
                       FROM read_parquet([{src}]) w LEFT JOIN lk USING (mint))
            SELECT mint, wallet, count(*) AS n_tr,
                   sum(CASE WHEN is_buy THEN sol ELSE 0 END) AS buy_sol,
                   sum(CASE WHEN is_buy THEN 0 ELSE sol END) AS sell_sol,
                   sum(CASE WHEN is_buy THEN tok ELSE 0 END) AS buy_tok,
                   sum(CASE WHEN is_buy THEN 0 ELSE tok END) AS sell_tok,
                   bool_or(wallet = creator) AS is_creator,
                   count(*) FILTER (WHERE ts <= lt - 1) AS n_tr_pre,
                   sum(CASE WHEN is_buy AND ts <= lt - 1 THEN sol ELSE 0 END) AS buy_sol_pre,
                   sum(CASE WHEN NOT is_buy AND ts <= lt - 1 THEN sol ELSE 0 END) AS sell_sol_pre,
                   sum(CASE WHEN is_buy AND ts <= lt - 1 THEN tok ELSE 0 END) AS buy_tok_pre,
                   sum(CASE WHEN NOT is_buy AND ts <= lt - 1 THEN tok ELSE 0 END) AS sell_tok_pre
            FROM t GROUP BY 1, 2""").df()
        df["day"] = d
        parts.append(df)
        flags.append(c.sql(f"SELECT mint, max(px) >= {g75!r} AS r75 FROM read_parquet([{src}]) GROUP BY 1").df())
        print(d, len(df), flush=True)
    r = pd.concat(parts, ignore_index=True)
    r = r.sort_values("day", kind="stable").drop_duplicates(["wallet", "mint"], keep="first")
    fl = pd.concat(flags).groupby("mint", as_index=False)["r75"].max()
    r = r.merge(co[["mint", "t60", "g", "t85"]], on="mint", how="inner").merge(fl, on="mint", how="left")
    r["looked"] = r["mint"].isin(set(lk["mint"]))
    grad = r["g"].notna()
    r["R"] = np.where(grad, r["g"], r["t60"] + NOGRAD_S)
    r["grad"] = grad.astype(np.int8)
    for sfx in ("", "_pre"):
        left = (r["buy_tok" + sfx] - r["sell_tok" + sfx]).clip(lower=0)
        val = r["sell_sol" + sfx] + np.where(grad, left * qlab.G, 0.0)
        bs = r["buy_sol" + sfx]
        r["pnl" + sfx] = np.where(bs > 0, val / bs.clip(lower=1e-9), np.nan).astype(np.float32)
        bt = r["buy_tok" + sfx]
        r["sold" + sfx] = np.where(bt > 0, (r["sell_tok" + sfx] / bt.clip(lower=1e-9)).clip(upper=1), np.nan).astype(np.float32)
    r["rank"] = r.groupby("mint")["buy_sol"].rank(ascending=False, method="first").astype(np.int32)
    r["rank_pre"] = r.groupby("mint")["buy_sol_pre"].rank(ascending=False, method="first").astype(np.int32)
    r["wh"] = pd.util.hash_array(r["wallet"].to_numpy(dtype=object)).view(np.int64)
    mc, mu = pd.factorize(r["mint"])
    r["mc"] = mc.astype(np.int32)
    r["r85"] = r["t85"].notna()
    out = r[["wh", "mc", "R", "grad", "pnl", "sold", "pnl_pre", "sold_pre", "is_creator", "n_tr", "n_tr_pre", "rank",
             "rank_pre", "looked", "r85", "r75"]].sort_values("wh", kind="stable").reset_index(drop=True)
    out["n_tr"] = out["n_tr"].astype(np.int32)
    out["n_tr_pre"] = out["n_tr_pre"].astype(np.int32)
    out.to_parquet(CACHE / "registry2.parquet", index=False)
    pd.Series(mu).to_frame("mint").to_parquet(CACHE / "registry2_mints.parquet", index=False)
    print("rows", len(out))


if __name__ == "__main__":
    build()
