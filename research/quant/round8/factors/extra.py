"""Descriptive add-ons, written after the single scoring run was seen (PLAN.md amendment, Nov 30 19:12); no test,
no verdict. For each fund: its tracking error against SPY (how far its yearly result typically strays from SPY's),
the years of history needed before a true edge of 1% or 2% a year would clear a one-sided P < 0.01 (z = 2.33), the
dividends paid over the last 12 months as a share of the price (what many tax systems tax every year), and the last
share price (for the small-account section). Writes extra.json.

Run: /home/user/ClaudeBot/.venv/bin/python -I extra.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

Z = 2.33


def main():
    out = {}
    for t in ["SPY", "VTI"] + list(C.FZ["funds"]):
        row = {}
        if t not in ("SPY", "VTI"):
            a = C.aligned(t, "SPY")
            te = float(np.std(a["fund"] - a["bench"], ddof=1) * np.sqrt(12))
            row.update({"tracking_error": te, "years_to_detect_1pct": (Z * te / 0.01) ** 2,
                        "years_to_detect_2pct": (Z * te / 0.02) ** 2})
        df = C.load_yahoo(t)
        last = df.index[-1]
        divs = df.loc[df.index > last - pd.Timedelta(days=365), "div"].sum()
        row.update({"last_close": float(df["close"].iloc[-1]), "last_date": str(last.date()),
                    "dividend_yield_12m": float(divs / df["close"].iloc[-1])})
        out[t] = row
    with open(os.path.join(C.HERE, "extra.json"), "w") as f:
        json.dump(out, f, indent=1)
    for t, r in out.items():
        print(t, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
