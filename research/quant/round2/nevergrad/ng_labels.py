"""r2-nevergrad: training labels that use the future (never features): the curve price 60/120/300/900 s after the
decision over the price at it, for every look. `fast` = never graduated and under half its decision price 5 minutes
later (the sudden deaths); `slow` = the other never-graduates."""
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

p = F.population()
c = qlab.con()
rows = []
for d, grp in p.groupby("day"):
    cur = qlab.curve(d, list(grp["mint"].unique()), c=c)
    by = {m: g for m, g in cur.groupby("mint", sort=False)}
    for r in grp.itertuples():
        t = by.get(r.mint)
        o = {"mint": r.mint, "day": d}
        if t is not None:
            ts, px = t["ts"].to_numpy(float), t["px"].to_numpy(float)
            p0 = qlab.price_at(ts, px, r.D - 1)
            if p0:
                for s in (60, 120, 300, 900):
                    o[f"px_{s}"] = qlab.price_at(ts, px, r.D - 1 + s) / p0
                w = (ts > r.D - 1) & (ts <= r.D - 1 + 300)
                o["pxmin_300"] = float(px[w].min() / p0) if w.any() else 1.0
        rows.append(o)
    print(d, flush=True)
pd.DataFrame(rows).to_parquet(F.CACHE / "labels.parquet", index=False)
