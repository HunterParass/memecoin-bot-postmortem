"""Fit period only (Jan 2024 - Nov 2025): look at the trades a variant makes, and the discounts around each fill,
to tell real discounts from DefiLlama artefacts. Reads nothing after Nov 30 2025.

  python -I research/quant/round8/lst/inspect_fit.py --table <scratch>/r8lst/table/hourly.npz --variant 1 --thr 0.01
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
import sim  # noqa: E402
from stage import FIT_HI, FIT_LO  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True)
    ap.add_argument("--variant", type=int, default=1)
    ap.add_argument("--thr", type=float, default=0.01)
    ap.add_argument("--around", type=int, default=4)
    a = ap.parse_args()
    D = sim.Data(dict(np.load(a.table)), FIT_LO, FIT_HI)
    res = sim.run(D, a.variant, a.thr)
    for t in res["trades"]:
        e, x = t["e"], t["x"]
        base = t.get("frm", "JitoSOL")
        when = dt.datetime.fromtimestamp(int(D.h[e]) * 3600, dt.timezone.utc).strftime("%Y-%m-%d %H:00")
        r = f"{t['r'] * 1e4:+.0f}" if "r" in t else "-"
        print(f"{when} {base}->{x}: return {r} bps")
        lo, hi = max(0, e - a.around), min(D.n, e + a.around + 1)
        print("   d_x bps:  ", " ".join(f"{v * 1e4:+5.0f}" for v in D.d[x][lo:hi]))
        print("   d_base bps:", " ".join(f"{v * 1e4:+5.0f}" for v in D.d[base][lo:hi]))
        print("   P_x/P_base:", " ".join(f"{v:.4f}" for v in (D.P[x][lo:hi] / D.P[base][lo:hi])),
              " V_x/V_base:", f"{D.V[x][e] / D.V[base][e]:.4f}")


if __name__ == "__main__":
    main()
