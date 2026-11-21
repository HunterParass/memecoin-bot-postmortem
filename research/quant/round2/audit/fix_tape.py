"""(e) rebuilt by r2-audit with both fixes: the look keyed by (mint, day) from each day file (not qlab's mint-keyed
look, A4), and each registry row's R from its own trigger day (A15). For every coin whose look said "bought" on a
day, the last 300 curve trades at or before that look's look_ts - 1 in that day's wallets file; one (wallet, coin)
row from the first such day; R = that day's g, or its t60 + 4 h. The looked-at coin's own list: its last 300 trades
at or before D - 1 (as theirs). Features with their own lookup (ng_x2.lookup), the creator ones dropped as theirs.
Writes cache/x_e_fixed.parquet."""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402
import fix_reg as FR  # noqa: E402

qlab = bar.qlab
N = 300


def day_looks():
    rows = []
    for d in qlab.days("discovery"):
        for r in json.loads(gzip.decompress((qlab.DATA / "days" / f"day_{d}.json.gz").read_bytes())):
            if r["kind"] == "c" and r.get("look") and r["look"][0] == "bought" and r["look"][1] is not None:
                rows.append({"mint": r["mint"], "day": d, "look_ts": float(r["look"][1])})
    return pd.DataFrame(rows).drop_duplicates(["mint", "day"])


def main():
    sys.path.insert(0, str(FR.NGD))
    import ng_x2 as X  # noqa: E402  (their lookup, read only)

    lk = day_looks()
    co = qlab.coins("discovery").sort_values("t60").drop_duplicates(["mint", "day"])[["mint", "day", "t60", "g"]]
    c = qlab.con()
    parts = []
    for d in qlab.days("discovery"):
        ld = lk[lk["day"] == d]
        if ld.empty:
            continue
        c.register("ld", ld[["mint", "look_ts"]])
        src = ", ".join(f"'{qlab.q(f)}'" for f in qlab._files("wallets", [d]))
        parts.append(c.sql(f"""
            WITH t AS (SELECT w.*, row_number() OVER (PARTITION BY w.mint ORDER BY w.ord DESC) AS rn
                       FROM read_parquet([{src}]) w JOIN ld USING (mint) WHERE w.ts <= ld.look_ts - 1)
            SELECT mint, wallet, sum(CASE WHEN is_buy THEN sol ELSE 0 END) AS buy_sol,
                   sum(CASE WHEN is_buy THEN 0 ELSE sol END) AS sell_sol,
                   sum(CASE WHEN is_buy THEN tok ELSE 0 END) AS buy_tok,
                   sum(CASE WHEN is_buy THEN 0 ELSE tok END) AS sell_tok
            FROM t WHERE rn <= {N} GROUP BY 1, 2""").df().assign(day=d))
        c.unregister("ld")
    r = pd.concat(parts, ignore_index=True).sort_values("day", kind="stable").drop_duplicates(["wallet", "mint"])
    r = r.merge(co, on=["mint", "day"], how="inner")
    grad = r["g"].notna()
    left = (r["buy_tok"] - r["sell_tok"]).clip(lower=0)
    val = r["sell_sol"] + np.where(grad, left * qlab.G, 0.0)
    reg_df = pd.DataFrame({
        "wh": pd.util.hash_array(r["wallet"].to_numpy(dtype=object)).view(np.int64), "mint": r["mint"].to_numpy(),
        "R": np.where(grad, r["g"], r["t60"] + 4 * 3600.0), "grad": grad.astype(np.int8).to_numpy(),
        "pnl": np.where(r["buy_sol"] > 0, val / r["buy_sol"].clip(lower=1e-9), np.nan).astype(np.float32),
        "sold": np.where(r["buy_tok"] > 0, (r["sell_tok"] / r["buy_tok"].clip(lower=1e-9)).clip(upper=1),
                         np.nan).astype(np.float32), "is_creator": False}).sort_values("wh", kind="stable")
    mints = pd.unique(reg_df["mint"])
    mcode = {m: i for i, m in enumerate(mints)}
    reg = FR.Reg(reg_df.reset_index(drop=True), mcode)
    print("registry rows", len(reg_df), "coins", len(mints), flush=True)
    p = pd.read_parquet(FR.NGD / "cache" / "feats_all.parquet", columns=["mint", "day", "D"])
    out = []
    for d, pd_ in p.groupby("day"):
        wal = qlab.wallets(d, list(pd_["mint"].unique()), c=c)
        wby = {m: g for m, g in wal.groupby("mint", sort=False)}
        for q in pd_.itertuples():
            o = {"mint": q.mint, "day": d}
            w = wby.get(q.mint)
            if w is not None:
                w = w[w["ts"] <= float(q.D) - 1].iloc[-N:]
                g = w.groupby("wallet", sort=False).agg(
                    tb=("tok", lambda s: s[w.loc[s.index, "is_buy"]].sum()),
                    ts_=("tok", lambda s: s[~w.loc[s.index, "is_buy"]].sum()))
                tb = g["tb"].to_numpy(float)
                net = np.clip(tb - g["ts_"].to_numpy(float), 0, None)
                if len(g) and net.sum() > 0:
                    whs = pd.util.hash_array(np.asarray(g.index, dtype=object)).view(np.int64)
                    o.update(X.lookup(reg, whs, net, net.sum(), tb > 0, 0, mcode.get(q.mint, -1), float(q.D) - 1))
                    for k in ("x_cr_n", "x_cr_grad", "x_cr_seen", "x_cr_pnl", "x_serialcr_held", "x_serialcr_n"):
                        o.pop(k, None)
            out.append(o)
        print(d, flush=True)
    pd.DataFrame(out).to_parquet(HERE / "cache" / "x_e_fixed.parquet", index=False)


if __name__ == "__main__":
    main()
