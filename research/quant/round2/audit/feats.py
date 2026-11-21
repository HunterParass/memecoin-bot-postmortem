"""r2-audit's own tape features for every eligible buy of the 48 days, from qlab.curve alone, at decision_ts (only
trades with ts <= decision_ts - 1: the seconds a look at decision_ts has seen whole). Written from the round-1
finalists' descriptions, not their code, to re-check the round-2 agents' features.

  n60, buy60, sol60, bsol60   trades / buy share by count / SOL / buy share by SOL in [D-60, D-1]
  nsell5, nsell10             sell trades in [D-5, D-1] / [D-10, D-1]
  since_sell                  D - the last sell's ts (NaN if none in the coin's window)
  x_dec                       the last visible curve price over G
  n_vis                       trades visible at all (0: the decision is before the coin's data)
Also the same n60/buy60/nsell5 at look_ts (suffix _lk), to see the early-priced-entry gap (round 1's C1).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402

qlab = bar.qlab


def one(ts, px, buy, sol, D):
    i1 = int(np.searchsorted(ts, D - 1, side="right"))       # trades with ts <= D-1
    out = {"n_vis": i1}
    if i1 == 0:
        return out
    i60 = int(np.searchsorted(ts, D - 60, side="left"))
    w = slice(i60, i1)
    n = i1 - i60
    out["n60"] = n
    out["buy60"] = float(buy[w].mean()) if n else np.nan
    out["sol60"] = float(sol[w].sum())
    out["bsol60"] = float(sol[w][buy[w]].sum() / sol[w].sum()) if n and sol[w].sum() > 0 else np.nan
    for s in (5, 10):
        j = int(np.searchsorted(ts, D - s, side="left"))
        out[f"nsell{s}"] = int((~buy[j:i1]).sum())
    sells = np.nonzero(~buy[:i1])[0]
    out["since_sell"] = float(D - ts[sells[-1]]) if len(sells) else np.nan
    out["x_dec"] = float(px[i1 - 1] / qlab.G)
    return out


def main():
    import pandas as pd

    b = bar.base()
    c = qlab.con()
    rows = []
    for d, g in b.groupby("day"):
        tr = qlab.curve(d, list(g["mint"]), c=c)
        by = {m: t for m, t in tr.groupby("mint")}
        for r in g.itertuples():
            t = by.get(r.mint)
            rec = {"mint": r.mint, "day": d}
            if t is not None:
                ts, px = t["ts"].to_numpy(float), t["px"].to_numpy(float)
                buy, sol = t["is_buy"].to_numpy(bool), t["sol"].to_numpy(float)
                rec.update(one(ts, px, buy, sol, float(r.decision_ts)))
                lk = pd.to_numeric(r.look_ts, errors="coerce")
                if lk == lk:
                    o = one(ts, px, buy, sol, float(lk))
                    rec.update({f"{k}_lk": v for k, v in o.items() if k in ("n60", "buy60", "nsell5", "n_vis")})
            rows.append(rec)
        print(d, len(g), flush=True)
    df = pd.DataFrame(rows)
    df.to_parquet(HERE / "cache" / "feats.parquet", index=False)
    print(df.describe().T.to_string())


if __name__ == "__main__":
    main()
