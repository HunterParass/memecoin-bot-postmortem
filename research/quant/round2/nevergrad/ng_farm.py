"""r2-nevergrad: the farmers (filter-crowd's definition): wallets that SOLD into a graduated coin's buyback, in its
pool between g and g + 330 s, the agent (the coin's biggest pool buyer in that window) left out. One row a (wallet,
coin), public at g + 330 s. Then, for every look: how much of the coin the farmers of the last 7 days hold at the
decision, how many of the top 10 bags are theirs, and how much of what they bought they have already sold.
Writes cache/farm.parquet (the facts) and cache/farm_feats.parquet (f_* features by mint, day)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import qlab  # noqa: E402
import ng_feats as F  # noqa: E402

CACHE = HERE / "cache"
WIN = 330.0


def facts():
    f = CACHE / "farm.parquet"
    if f.exists():
        return pd.read_parquet(f)
    co = qlab.coins("all")
    gr = co[co["g"].notna()].sort_values("t60").drop_duplicates("mint")[["mint", "g"]]
    c = qlab.con(threads=2, memory_gb=2.5)
    c.register("gr", gr)
    fs = sorted((qlab.DATA / "pools").glob("*.parquet"))
    src = ", ".join(f"'{qlab.q(x)}'" for x in fs)
    # a file at a time (the source files overlap in time: a wallet's sums are taken as the largest of the files',
    # which is enough for "sold into the buyback" and "the biggest buyer"); no spill to disk
    del src
    parts = []
    for x in fs:
        parts.append(c.sql(f"""
            SELECT p.mint, p.wallet, any_value(gr.g) AS g, sum(CASE WHEN p.is_buy THEN p.sol ELSE 0 END) AS buy_sol,
                   sum(CASE WHEN p.is_buy THEN 0 ELSE p.sol END) AS sell_sol
            FROM read_parquet('{qlab.q(x)}') p JOIN gr USING (mint)
            WHERE p.sol >= {qlab.MIN_POOL_SOL} AND p.tok > 0 AND p.ts >= gr.g AND p.ts <= gr.g + {WIN}
            GROUP BY 1, 2""").df())
    w = pd.concat(parts).groupby(["mint", "wallet"], as_index=False).max()
    agent = w.sort_values("buy_sol").groupby("mint").tail(1)[["mint", "wallet"]].assign(agent=True)
    w = w.merge(agent, on=["mint", "wallet"], how="left")
    df = w[(w["sell_sol"] > 0) & w["agent"].isna()].copy()
    df["wh"] = pd.util.hash_array(df["wallet"].to_numpy(dtype=object)).view(np.int64)
    df["known"] = df["g"] + WIN
    df = df[["wh", "mint", "known", "sell_sol"]].sort_values("wh", kind="stable").reset_index(drop=True)
    df.to_parquet(f, index=False)
    return df


def feats():
    fa = facts()
    wh, known = fa["wh"].to_numpy(np.int64), fa["known"].to_numpy(float)
    mc, _ = pd.factorize(fa["mint"])
    mint_code = dict(zip(fa["mint"], mc))
    p = F.population()
    c = qlab.con()
    rows = []
    for d, grp in p.groupby("day"):
        wal = qlab.wallets(d, list(grp["mint"].unique()), c=c)
        by = {m: g for m, g in wal.groupby("mint", sort=False)}
        for r in grp.itertuples():
            o = {"mint": r.mint, "day": d}
            w = by.get(r.mint)
            cut = float(r.D) - 1
            if w is not None:
                w = w[w["ts"] <= cut]
            if w is not None and len(w):
                code, uniq = pd.factorize(w["wallet"], sort=False)
                nw = len(uniq)
                isb = w["is_buy"].to_numpy(bool)
                tok = w["tok"].to_numpy(float)
                tb = np.bincount(code, tok * isb, nw)
                tsl = np.bincount(code, tok * ~isb, nw)
                net = np.clip(tb - tsl, 0, None)
                held = net.sum()
                h = pd.util.hash_array(np.asarray(uniq, dtype=object)).view(np.int64)
                lo, hi = np.searchsorted(wh, h, "left"), np.searchsorted(wh, h, "right")
                cnt = hi - lo
                idx = np.repeat(np.arange(nw), cnt)
                rr = np.repeat(lo, cnt) + (np.arange(int(cnt.sum())) - np.repeat(np.cumsum(cnt) - cnt, cnt))
                ok = (known[rr] < cut) & (known[rr] >= cut - 7 * 86400) & (mc[rr] != mint_code.get(r.mint, -1))
                nf = np.bincount(idx[ok], None, nw)
                recent = np.bincount(idx[ok & (known[rr] >= cut - 86400)], None, nw)
                farm, farm3 = nf >= 1, nf >= 3
                if held > 0:
                    o["f_farm_held"] = float(net[farm].sum() / held)
                    o["f_farm3_held"] = float(net[farm3].sum() / held)
                    o["f_farm1d_held"] = float(net[recent >= 1].sum() / held)
                    top = np.argsort(net)[::-1][:10]
                    top = top[net[top] > 0]
                    o["f_farm_top10"] = int(farm[top].sum())
                    o["f_farm_top1"] = float(farm[top[0]]) if len(top) else np.nan
                buyer = tb > 0
                o["f_farm_b"] = float((farm & buyer).sum() / max(buyer.sum(), 1))
                o["f_farm_n"] = int((farm & buyer).sum())
                o["f_farm_bought"] = float(tb[farm].sum() / max(tb.sum(), 1e-9))
                o["f_farm_sold"] = float(tsl[farm].sum() / tb[farm].sum()) if tb[farm].sum() > 0 else np.nan
                o["f_farm_in"] = float((farm & (net > 0.5 * tb) & buyer).sum() / max((farm & buyer).sum(), 1))
                o["f_farm_bag_sol"] = float(net[farm].sum() * w["px"].to_numpy(float)[-1])
            rows.append(o)
        print(d, flush=True)
    out = pd.DataFrame(rows)
    out.to_parquet(CACHE / "farm_feats.parquet", index=False)
    return out


if __name__ == "__main__":
    fa = facts()
    print("farm facts", len(fa), "wallets", fa["wh"].nunique(), "coins", fa["mint"].nunique(), flush=True)
    feats()
