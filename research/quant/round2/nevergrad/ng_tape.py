"""r2-nevergrad follow-up, cut (e): the cheapest registry there is. The bot fetches only the LAST N trades before
its look of each coin it looks at (N = 300 is the tape it already has; 600 is 6 pages). Both the looked-at coin's
own wallet list and the 7-day registry come from those tapes alone; a registry row's sums cover only the trades in
the tape. Writes cache/x2_e_tape{N}_{0,1}.parquet in ng_x2's format (0 holds everything, 1 is empty).

usage: python ng_tape.py 300"""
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
import ng_x2 as X  # noqa: E402

CACHE = HERE / "cache"
NOGRAD_S = 4 * 3600.0


class TapeReg:
    pass


def main(N):
    p = F.population()
    co = qlab.coins("all").sort_values("t60")
    lk = co[co["look"] == "bought"].drop_duplicates("mint")[["mint", "look_ts", "t60", "g"]]
    c = qlab.con(threads=2, memory_gb=2.0)
    c.register("lk", lk[["mint", "look_ts"]])
    c.register("pp", p[["mint", "day", "D"]])
    reg_parts, own = [], {}
    for d in sorted(p["day"].unique()):
        fs = qlab._files("wallets", [d])
        src = ", ".join(f"'{qlab.q(f)}'" for f in fs)
        # the registry's rows: the last N trades before the look, by wallet
        reg_parts.append(c.sql(f"""
            WITH t AS (SELECT w.*, first_value(w.wallet) OVER (PARTITION BY w.mint ORDER BY w.ord) AS creator,
                              row_number() OVER (PARTITION BY w.mint ORDER BY w.ord DESC) AS rn
                       FROM read_parquet([{src}]) w JOIN lk USING (mint) WHERE w.ts <= lk.look_ts - 1)
            SELECT mint, wallet, count(*) AS n_tr, sum(CASE WHEN is_buy THEN sol ELSE 0 END) AS buy_sol,
                   sum(CASE WHEN is_buy THEN 0 ELSE sol END) AS sell_sol,
                   sum(CASE WHEN is_buy THEN tok ELSE 0 END) AS buy_tok,
                   sum(CASE WHEN is_buy THEN 0 ELSE tok END) AS sell_tok,
                   false AS is_creator
            FROM t WHERE rn <= {N} GROUP BY 1, 2""").df().assign(day=d))
        # the looked-at coin's own wallet list at its decision, from its last N trades
        o = c.sql(f"""
            WITH t AS (SELECT w.mint, w.wallet, w.is_buy, w.tok, w.ord,
                              row_number() OVER (PARTITION BY w.mint ORDER BY w.ord DESC) AS rn
                       FROM read_parquet([{src}]) w JOIN (SELECT * FROM pp WHERE day = '{d}') q USING (mint)
                       WHERE w.ts <= q.D - 1)
            SELECT mint, wallet, sum(CASE WHEN is_buy THEN tok ELSE 0 END) AS tb,
                   sum(CASE WHEN is_buy THEN 0 ELSE tok END) AS ts_, min(ord) AS o1
            FROM t WHERE rn <= {N} GROUP BY 1, 2""").df()
        for m, g in o.groupby("mint", sort=False):
            own[(m, d)] = g.sort_values("o1")
        print(d, flush=True)
    r = pd.concat(reg_parts, ignore_index=True).sort_values("day", kind="stable").drop_duplicates(["wallet", "mint"])
    r = r.merge(lk[["mint", "t60", "g"]], on="mint")
    grad = r["g"].notna()
    left = (r["buy_tok"] - r["sell_tok"]).clip(lower=0)
    val = r["sell_sol"] + np.where(grad, left * qlab.G, 0.0)
    pnl = np.where(r["buy_sol"] > 0, val / r["buy_sol"].clip(lower=1e-9), np.nan).astype(np.float32)
    sold = np.where(r["buy_tok"] > 0, (r["sell_tok"] / r["buy_tok"].clip(lower=1e-9)).clip(upper=1), np.nan)
    r["wh"] = pd.util.hash_array(r["wallet"].to_numpy(dtype=object)).view(np.int64)
    mc, mu = pd.factorize(r["mint"])
    order = np.argsort(r["wh"].to_numpy(), kind="stable")
    reg = TapeReg()
    reg.wh = r["wh"].to_numpy(np.int64)[order]
    reg.mc = mc.astype(np.int32)[order]
    reg.R = np.where(grad, r["g"], r["t60"] + NOGRAD_S).astype(float)[order]
    reg.grad = grad.to_numpy().astype(np.int8)[order]
    reg.lp = np.log(np.clip(np.nan_to_num(pnl, nan=1.0), 0.05, 20.0))[order]
    reg.haspnl = (~np.isnan(pnl))[order]
    reg.sold = np.nan_to_num(sold, nan=0.0).astype(np.float32)[order]
    reg.cr = np.zeros(len(r), bool)
    mcode = {m: i for i, m in enumerate(mu)}
    print("registry rows", len(r), "coins", len(mu), "trades", int(r["n_tr"].sum()), flush=True)
    rows = []
    for q in p.itertuples():
        o = {"mint": q.mint, "day": q.day}
        g = own.get((q.mint, q.day))
        if g is not None and len(g):
            tb = g["tb"].to_numpy(float)
            net = np.clip(tb - g["ts_"].to_numpy(float), 0, None)
            held = net.sum()
            if held > 0:
                whs = pd.util.hash_array(g["wallet"].to_numpy(dtype=object)).view(np.int64)
                o.update(X.lookup(reg, whs, net, held, tb > 0, 0, mcode.get(q.mint, -1), float(q.D) - 1))
                # no creator in a tape of the last trades
                for k in ("x_cr_n", "x_cr_grad", "x_cr_seen", "x_cr_pnl", "x_serialcr_held", "x_serialcr_n"):
                    o.pop(k, None)
        rows.append(o)
    pd.DataFrame(rows).to_parquet(CACHE / f"x2_e_tape{N}_0.parquet", index=False)
    pd.DataFrame({"mint": [], "day": []}).to_parquet(CACHE / f"x2_e_tape{N}_1.parquet", index=False)
    cost = pd.read_csv(HERE / "out_cuts_cost.csv")
    cost = cost[cost["cut"] != f"e_tape{N}"]
    cost = pd.concat([cost, pd.DataFrame([{"cut": f"e_tape{N}", "coins": len(mu), "trades_stored": int(r["n_tr"].sum()),
                                           "trades_fetched": int(r["n_tr"].sum())}])])
    cost.to_csv(HERE / "out_cuts_cost.csv", index=False)


if __name__ == "__main__":
    main(int(sys.argv[1]))
