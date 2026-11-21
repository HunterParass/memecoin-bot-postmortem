"""r2-audit's own training labels for r2-nevergrad's candidate, built from qlab alone for every row of their feature
table (eligible buys and the other looks): dead (eligible: qlab's grad is false; another look: no graduation within
D + 7500 s) and fast (dead, and the last curve price at D - 1 + 300 s under half the last price at D - 1).
Writes cache/my_labels.parquet."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402

qlab = bar.qlab
NG = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache")


def main():
    fa = pd.read_parquet(NG / "feats_all.parquet", columns=["mint", "day", "D", "eligible"])
    co = qlab.coins("discovery")[["mint", "day", "g", "grad"]]
    x = fa.merge(co, on=["mint", "day"], how="left")
    c = qlab.con()
    rows = []
    for d, grp in x.groupby("day"):
        cur = qlab.curve(d, list(grp["mint"].unique()), c=c)
        by = {m: t for m, t in cur.groupby("mint", sort=False)}
        for r in grp.itertuples():
            t = by.get(r.mint)
            p0 = p5 = None
            if t is not None:
                ts, px = t["ts"].to_numpy(float), t["px"].to_numpy(float)
                p0 = qlab.price_at(ts, px, r.D - 1)
                p5 = qlab.price_at(ts, px, r.D - 1 + 300)
            if r.eligible:
                dead = not bool(r.grad) if r.grad == r.grad else np.nan
            else:
                dead = not (r.g == r.g and r.g - r.D <= 7500)
            rows.append({"mint": r.mint, "day": d, "my_dead": dead,
                         "my_px300": (p5 / p0) if p0 and p5 else np.nan})
    out = pd.DataFrame(rows)
    out["my_fast"] = (out["my_dead"] == True) & (out["my_px300"] < 0.5)  # noqa: E712
    out.to_parquet(HERE / "cache" / "my_labels.parquet", index=False)
    lf = NG / "labels.parquet"
    if lf.exists():
        th = pd.read_parquet(lf)[["mint", "day", "px_300"]]
        y = out.merge(th, on=["mint", "day"])
        ok = y["my_px300"].notna() & y["px_300"].notna()
        print("px_300 equal to theirs:", np.isclose(y.loc[ok, "my_px300"], y.loc[ok, "px_300"]).mean(), ok.sum())
    print(out[["my_dead", "my_fast"]].mean())


if __name__ == "__main__":
    main()
