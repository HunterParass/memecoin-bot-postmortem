"""Post-hoc check (after rg_score.py's read; no verdict): is the search's most consistent variant, grads|6h|rel (trade
when the last 6 h had fewer graduations than the trailing 14 days' median), the hour of the day in disguise?

Prints the rule's mean a buy by UTC hour block and by week, that variant's kept share by hour block, and its lift
within each hour block (so the hour itself can't carry it).

  QLAB_FINAL_EXAM=1 .venv/bin/python research/quant/round3/regime/rg_hours.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rg_score as R  # noqa: E402

BLOCKS = [(6, 12), (12, 18), (18, 24)]


def main() -> int:
    if os.environ.get("QLAB_FINAL_EXAM") != "1":
        print("set QLAB_FINAL_EXAM=1")
        return 2
    buys, ds, _ = R.load_buys()
    loaded = set(ds)
    lab = R.Lab(buys, R.grids(R.events(buys), loaded), loaded)
    gm, wk = lab.mapped(np.arange(R.L))
    srch = lab.search(gm, wk)
    skip, chosen = srch["grads|6h|rel"]
    print("chosen (direction, skip-share index) by fold:", chosen)
    hour = ((buys["D"] % 86400) // 3600).astype(int).to_numpy()
    blk = np.select([(hour >= a) & (hour < b) for a, b in BLOCKS], [f"{a:02d}-{b:02d}" for a, b in BLOCKS], "night")
    df = pd.DataFrame({"ret": lab.ret, "blk": blk, "week": buys["week"], "skip": skip, "oos": lab.oos})
    o = df[df["oos"]]
    print("\nmean a buy by hour block (out-of-sample weeks):")
    print(o.groupby("blk")["ret"].agg(["count", "mean", "median"]).round(2).to_string())
    print("\nby week and hour block:")
    print(o.pivot_table(index="week", columns="blk", values="ret", aggfunc="mean").round(1).to_string())
    print("\nkept share by hour block:", o.groupby("blk")["skip"].apply(lambda s: round(1 - s.mean(), 2)).to_dict())
    print("\nlift within each hour block (kept mean minus the block's mean):")
    for b, g in o.groupby("blk"):
        if (~g["skip"]).any() and g["skip"].any():
            print(f"  {b}: {g.loc[~g['skip'], 'ret'].mean() - g['ret'].mean():+.2f} ({len(g)} buys, kept "
                  f"{1 - g['skip'].mean():.0%})")
    # the hour-balanced lift: each block's lift weighted by its buys
    parts = [(len(g), g.loc[~g["skip"], "ret"].mean() - g["ret"].mean()) for _, g in o.groupby("blk")
             if (~g["skip"]).any()]
    print(f"hour-balanced lift: {sum(n * x for n, x in parts) / sum(n for n, _ in parts):+.2f}; "
          f"raw lift {o.loc[~o['skip'], 'ret'].mean() - o['ret'].mean():+.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
