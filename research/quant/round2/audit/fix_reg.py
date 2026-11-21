"""The wallet registry rebuilt by r2-audit with the multi-day fix (mt_leak.py): one (wallet, coin) row, from the first
day file the wallet appears in for that coin, and R from THAT day's trigger row (its g, or its t60 + 4 h), so no row
is on record before its trades. Also the same build with R from the coin's first trigger (r2-nevergrad's rule), to
check that my build reproduces their x_ features and that any change comes from the fix alone.

Then the x_ features of every look in their feature table, with their own lookup (ng_x2.lookup, read only) on each
registry: cache/x_fixed.parquet and cache/x_asis.parquet.

python fix_reg.py reg | feats"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402

qlab = bar.qlab
NGD = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad")
NOGRAD_S = 4 * 3600.0


def build_reg():
    co = qlab.coins("discovery").sort_values("t60")
    c = qlab.con()
    parts = []
    for d in qlab.days("discovery"):
        fs = qlab._files("wallets", [d])
        src = ", ".join(f"'{qlab.q(f)}'" for f in fs)
        df = c.sql(f"""
            WITH t AS (SELECT *, first_value(wallet) OVER (PARTITION BY mint ORDER BY ord) AS creator
                       FROM read_parquet([{src}]))
            SELECT mint, wallet, min(ts) AS first_ts,
                   sum(CASE WHEN is_buy THEN sol ELSE 0 END) AS buy_sol,
                   sum(CASE WHEN is_buy THEN tok ELSE 0 END) AS buy_tok,
                   sum(CASE WHEN is_buy THEN 0 ELSE sol END) AS sell_sol,
                   sum(CASE WHEN is_buy THEN 0 ELSE tok END) AS sell_tok,
                   bool_or(wallet = creator) AS is_creator
            FROM t GROUP BY 1, 2""").df()
        df["day"] = d
        parts.append(df)
        print(d, len(df), flush=True)
    r = pd.concat(parts, ignore_index=True).sort_values("day", kind="stable").drop_duplicates(["wallet", "mint"])
    first = co.drop_duplicates("mint")[["mint", "t60", "g"]].rename(columns={"t60": "t60_1", "g": "g_1"})
    own = co.drop_duplicates(["mint", "day"])[["mint", "day", "t60", "g"]]
    r = r.merge(first, on="mint", how="inner").merge(own, on=["mint", "day"], how="left")
    r["t60"] = r["t60"].fillna(r["t60_1"])
    for tag, (t, g) in (("asis", ("t60_1", "g_1")), ("fixed", ("t60", "g"))):
        grad = r[g].notna()
        R = np.where(grad, r[g], r[t] + NOGRAD_S)
        left = (r["buy_tok"] - r["sell_tok"]).clip(lower=0)
        val = r["sell_sol"] + np.where(grad, left * qlab.G, 0.0)
        out = pd.DataFrame({
            "wh": pd.util.hash_array(r["wallet"].to_numpy(dtype=object)).view(np.int64),
            "mint": r["mint"].to_numpy(), "R": R, "grad": grad.astype(np.int8).to_numpy(),
            "pnl": np.where(r["buy_sol"] > 0, val / r["buy_sol"].clip(lower=1e-9), np.nan).astype(np.float32),
            "sold": np.where(r["buy_tok"] > 0, (r["sell_tok"] / r["buy_tok"].clip(lower=1e-9)).clip(upper=1),
                             np.nan).astype(np.float32),
            "is_creator": r["is_creator"].to_numpy(bool), "first_ts": r["first_ts"].to_numpy(float)})
        out = out.sort_values("wh", kind="stable").reset_index(drop=True)
        out.to_parquet(HERE / "cache" / f"myreg_{tag}.parquet", index=False)
        print(tag, "rows", len(out), "rows on record before their first trade:", int((out["first_ts"] > out["R"]).sum()))


class Reg:
    def __init__(self, r, mcode):
        self.wh = r["wh"].to_numpy(np.int64)
        self.mc = np.array([mcode[m] for m in r["mint"]], np.int32)
        self.R = r["R"].to_numpy(float)
        self.grad = r["grad"].to_numpy(np.int8)
        pnl = r["pnl"].to_numpy(np.float32)
        self.lp = np.log(np.clip(np.nan_to_num(pnl, nan=1.0), 0.05, 20.0))
        self.haspnl = ~np.isnan(pnl)
        self.sold = np.nan_to_num(r["sold"].to_numpy(np.float32), nan=0.0)
        self.cr = r["is_creator"].to_numpy(bool)


def build_feats():
    sys.path.insert(0, str(NGD))
    import ng_x2 as X  # noqa: E402  (their lookup, read only)

    regs = {}
    mints = None
    for tag in ("asis", "fixed"):
        r = pd.read_parquet(HERE / "cache" / f"myreg_{tag}.parquet")
        if mints is None:
            mints = pd.unique(r["mint"])
            mcode = {m: i for i, m in enumerate(mints)}
        regs[tag] = Reg(r, mcode)
    p = pd.read_parquet(NGD / "cache" / "feats_all.parquet", columns=["mint", "day", "D"])
    c = qlab.con()
    rows = {k: [] for k in regs}
    for d, pd_ in p.groupby("day"):
        wal = qlab.wallets(d, list(pd_["mint"].unique()), c=c)
        wby = {m: g for m, g in wal.groupby("mint", sort=False)}
        for r in pd_.itertuples():
            cut = float(r.D) - 1
            w = wby.get(r.mint)
            w = w[w["ts"] <= cut] if w is not None else None
            if w is None or not len(w):
                for k in regs:
                    rows[k].append({"mint": r.mint, "day": d})
                continue
            code, uniq = pd.factorize(w["wallet"], sort=False)
            nw = len(uniq)
            isb, tok = w["is_buy"].to_numpy(bool), w["tok"].to_numpy(float)
            tb = np.bincount(code, tok * isb, nw)
            net = np.clip(tb - np.bincount(code, tok * ~isb, nw), 0, None)
            held = net.sum()
            whs = pd.util.hash_array(np.asarray(uniq, dtype=object)).view(np.int64)
            for k, reg in regs.items():
                o = {"mint": r.mint, "day": d}
                if held > 0:
                    o.update(X.lookup(reg, whs, net, held, tb > 0, int(code[0]), mcode.get(r.mint, -1), cut))
                rows[k].append(o)
        print(d, flush=True)
    for k in regs:
        pd.DataFrame(rows[k]).to_parquet(HERE / "cache" / f"x_{k}.parquet", index=False)


if __name__ == "__main__":
    build_reg() if sys.argv[1] == "reg" else build_feats()
