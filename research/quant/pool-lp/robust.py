"""The drained-pool scalp's robustness: the choice on the choosing weeks, then size (0.07-1 SOL, our own impact
replayed), the conservative pricing (our impact charged twice), a slower fill (3 s), coins whose rebuild explains
98%+ of swaps only, and the most positions held.

  python robust.py
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

import mm
import poolmodel as pm
import qlab
import strategies as st
from grid import CHOOSE_TO


def ev(rows):
    e = qlab.evaluate(rows, boot=1000)
    if not e.get("n"):
        return {"n": 0}
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in e.items() if k != "week_means"} | {
        "sol_per_day": None}


def main(force=None):
    days = qlab.days("discovery")
    grid = pd.read_parquet(pm.CACHE / "rows_scalp2.parquet")
    pick = []
    for name, g in grid.groupby("variant", sort=False):
        a = g[g["day"] < CHOOSE_TO].to_dict("records")
        e = qlab.evaluate(a, boot=1000)
        pick.append((e["lo90"], e["mean"], e["n"], name))
    pick.sort(reverse=True)
    print("choosing weeks, by the 90% interval's low end:")
    for lo, m, n, name in pick[:8]:
        print(f"  {name}: lo90 {lo:+.2f} mean {m:+.2f} n {n}")
    best = force or pick[0][3]
    print("chosen:", best)
    out = {"chosen": best}
    # parse the chosen variant's parameters
    parts = best.split()
    xm, early, ml = float(parts[1][1:]), float(parts[2][1:]), float(parts[3][4:])
    cases = {f"size {s:g}": dict(size=s) for s in (0.07, 0.15, 0.25, 0.5, 1.0)}
    cases["size 0.07, impact charged twice (no overlay)"] = dict(size=0.07, overlay=False)
    cases["size 1, impact charged twice (no overlay)"] = dict(size=1.0, overlay=False)
    rows = {k: [] for k in cases}
    rows["3 s fill"] = []
    rows["coins explained 98%+"] = []
    for d in days:
        cs = mm.load(d)
        for k, kw in cases.items():
            rows[k] += st.agent_scalp(cs, d, xm, early, min_left=ml, **kw)
        lat = mm.LAT
        mm.LAT = 3.0
        try:
            rows["3 s fill"] += st.agent_scalp(cs, d, xm, early, min_left=ml)
        finally:
            mm.LAT = lat
        mm.SLOT_END = True
        try:
            rows.setdefault("fills after their whole slot", [])
            rows["fills after their whole slot"] += st.agent_scalp(cs, d, xm, early, min_left=ml)
        finally:
            mm.SLOT_END = False
        df, info = pm.load_day(d)
        good = set(info.loc[info["ok_share"] >= 0.98, "mint"])
        rows["coins explained 98%+"] += st.agent_scalp([c for c in cs if c.mint in good], d, xm, early,
                                                        min_left=ml)
    n_days = len(days)
    for k, r in rows.items():
        line = qlab.report(f"{best} | {k}", r, 1)
        size = cases.get(k, {}).get("size", 0.07)
        sol = sum(x["ret"] for x in r) / 100 * size
        mo = mm.most_open(r) if r else 0
        print(line, f"| {sol / n_days:+.4f} SOL a day at {size:g} SOL, at most {mo} open", flush=True)
        out[k] = {"line": line, "sol_per_day": sol / n_days, "most_open": mo}
    (pm.CACHE / f"robust_{best.replace(' ', '_')}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    import sys
    main(" ".join(sys.argv[1:]) or None)
