"""x-entry: the optimal-entry problem's two surfaces, read off the scan table (all 48 days, reported only, nothing
chosen from it): at a scan k after the look, for the coins still on the curve, the share that graduate and the
mean net % of a buy decided there, by the level the bot sees (x) and the time since the look. Writes
out/surface_<uni>.txt."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import xpol

HERE = Path(__file__).resolve().parent

if __name__ == "__main__":
    uni = sys.argv[1] if len(sys.argv) > 1 else "look"
    ct, st = xpol.load(uni)
    st = st.copy()
    st["grad"] = st["ci"].map(ct["grad"])
    st["r"] = np.where(st["missed"], 0.0, st["ret"])
    st["xb"] = pd.cut(st["x"], [0, 0.7, 0.8, 0.85, 0.9, 0.95, 0.98, 1.01])
    st["tb"] = pd.cut(st["k"], [-1, 0, 2, 6, 12, 24, 60, 120], labels=["0 s", "5-10 s", "15-30 s", "35-60 s",
                                                                      "65-120 s", "2-5 min", "5-10 min"])
    lines = [f"universe {uni}: {len(ct)} coins; cells: graduate share / mean net % of a buy there (rows)"]
    g = st.groupby(["tb", "xb"], observed=True).agg(n=("r", "size"), grad=("grad", "mean"), r=("r", "mean"))
    tab = g.apply(lambda r: f"{r['grad']:.0%} / {r['r']:+.1f} ({int(r['n'])})" if r["n"] >= 30 else "", axis=1)
    lines.append(tab.unstack("xb").to_string())
    txt = "\n".join(lines)
    (HERE / "out" / f"surface_{uni.replace(':', '_')}.txt").write_text(txt + "\n")
    print(txt)
