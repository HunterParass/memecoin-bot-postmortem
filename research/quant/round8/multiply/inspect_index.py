"""Fit-period look at Kamino's own borrow index against debt indexes built from other fields, month by month
(Oct 12 2023 - Jun 3 2024: the only days Kamino's history carries the borrow index; all inside the fit period).

  python -I research/quant/round8/multiply/inspect_index.py --raw <scratch>/r8multiply [--out index_check.json]

Candidates for the real debt growth on days without the index (amendment 2):
  apy    the day's mean stated borrow APY: (1 + APY)^(1/365)
  A      the stated APY scaled by the month's ratio of the deposits' real growth (exchangeRate) to the growth the
         stated supply APY implies: log-growth = k_m x ln(1 + APY) / 365
  B      the deposits' real daily growth divided by (utilisation x (1 - take rate)): what lenders got, grossed up to
         what borrowers paid
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from build import load_hist, num  # noqa: E402


def supply_index(raw: Path, name: str) -> pd.Series:
    rows = []
    for f in sorted((raw / "kamino_hist").glob(f"{name}_*.json")):
        for h in json.loads(f.read_text())["history"]:
            rows.append({"date": pd.Timestamp(h["timestamp"][:10]), "x": num(h["metrics"].get("exchangeRate"))})
    s = pd.DataFrame(rows).drop_duplicates("date", keep="last").set_index("date")["x"]
    return 1 / s


def candidates(df: pd.DataFrame, sidx: pd.Series) -> pd.DataFrame:
    days = pd.date_range(df.index[0], df.index[-1], freq="D")
    x = df.reindex(days)
    s = sidx.reindex(days).interpolate()
    lb_apy = np.log1p(x["apy"].ffill()) / 365
    ls_apy = np.log1p(x["supply"].ffill()) / 365
    ls_real = np.log(s / s.shift(1))
    month = days.to_period("M")
    k = (ls_real.groupby(month).sum() / ls_apy.groupby(month).sum()).reindex(month).to_numpy()
    lb_a = k * lb_apy
    lb_b = ls_real / (x["util"].ffill() * (1 - x["take"].ffill()))
    out = pd.DataFrame({"apy": lb_apy, "A": lb_a, "B": lb_b, "k": k}, index=days)
    out["raw"] = np.log(x["rawidx"] / x["rawidx"].shift(1))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    raw = Path(a.raw)
    df = load_hist(raw, "main_SOL")
    c = candidates(df, supply_index(raw, "main_SOL"))[:"2024-06-03"]
    res = {}
    for p, g in c.groupby(c.index.to_period("M")):
        g = g.dropna(subset=["raw"])
        if len(g) < 5:
            continue
        ann = {m: float(np.expm1(g[m].sum() / len(g) * 365) * 100) for m in ["raw", "apy", "A", "B"]}
        res[str(p)] = {**{m: round(v, 2) for m, v in ann.items()}, "k": round(float(g["k"].mean()), 3),
                       "days": len(g)}
        print(p, " ".join(f"{m} {v:6.2f}%" for m, v in ann.items()), f"k {g['k'].mean():.3f} days {len(g)}")
    g = c.dropna(subset=["raw"])
    tot = {m: round(float(np.expm1(g[m].sum() - g["raw"].sum()) * 100), 3) for m in ["apy", "A", "B"]}
    print("whole span, debt growth minus the real index's, %:", tot)
    res["whole_span_minus_real_pct"] = tot
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
