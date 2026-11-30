"""Context only, not a registered test: the night and day rules at 0 and 0.5 bp a side, per period.

Usage: python -I night_costs.py <this folder>/study.py <scratch>/clean
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("study", sys.argv[1])
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)
C = Path(sys.argv[2])
tb = pd.read_csv(C / "DTB3.csv")
for t in ["SPY", "QQQ", "IWM"]:
    inst = st.load_stock(C, t, "2099-12-31", tb)
    n = inst.n
    for nm, segs in [("night", np.arange(0, 2 * n, 2)), ("day", np.arange(1, 2 * n, 2))]:
        m = np.zeros(2 * n, bool)
        m[segs] = True
        m &= inst.valid
        out = []
        for per, (d0, d1) in st.periods_for(inst, "night", True, inst.dates[-1]).items():
            for c in (0.0, 0.00005):
                ev = st.evaluate(inst, m, d0, d1, c)
                out.append(f"{per}@{c * 1e4:.1f}bp {ev['cagr_pct']:+.2f}%/yr (hold {ev['bh_cagr_pct']:+.2f})")
        print(t, nm, " | ".join(out))
