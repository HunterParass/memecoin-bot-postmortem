"""Kamino's hourly prices around the Dec 12 2023 mSOL dip: mSOL / SOL and JitoSOL / SOL as Kamino recorded them,
relative to the week's median (in bps).

  python -I research/quant/round8/multiply/inspect_dec2023.py <scratch>/r8multiply/kamino_hourly
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

raw = Path(sys.argv[1])
h = {}
for n in ("main_mSOL", "main_JitoSOL", "main_SOL"):
    js = json.loads((raw / f"{n}.json").read_text())["history"]
    h[n] = pd.Series({pd.Timestamp(x["timestamp"]): float(x["metrics"]["assetOraclePriceUSD"]) for x in js})
m = h["main_mSOL"] / h["main_SOL"]
j = h["main_JitoSOL"] / h["main_SOL"]
df = pd.DataFrame({"mSOL/SOL bps": (m / m.median() - 1) * 1e4, "JitoSOL/SOL bps": (j / j.median() - 1) * 1e4,
                   "mSOL/JitoSOL bps": ((m / j) / (m / j).median() - 1) * 1e4})
print(df["2023-12-12 10:00":"2023-12-13 02:00"].round(1).to_string())
print("std over the week (bps):", df.std().round(1).to_dict())
