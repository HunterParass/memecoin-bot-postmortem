"""Variant 4 in detail (descriptive, after the verdict of variants 1-3): the deepest hours, month by month, and the
named episodes (Dec 2023 mSOL; dSOL around the Drift hack of Apr 1 2026).

  python -I research/quant/round8/lst/events_detail.py --table <scratch>/r8lst/table/hourly.npz
Writes events_detail.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))      # -I drops the script's folder; add it back
import sim  # noqa: E402
from stage import ALL, EARLY, SCORE_HI, hour  # noqa: E402


def utc(h) -> str:
    return dt.datetime.fromtimestamp(int(h) * 3600, dt.timezone.utc).strftime("%Y-%m-%d %H:00")


def window(D: sim.Data, R: sim.Data, n: str, lo: int, hi: int) -> dict:
    m = (D.h >= lo) & (D.h < hi)
    out = {}
    for lab, X in (("filtered", D), ("unfiltered", R)):
        d = X.d[n][m]
        if not np.isfinite(d).any():
            out[lab] = None
            continue
        i = int(np.nanargmax(d))
        daily = [float(np.nanmedian(d[k:k + 24])) if np.isfinite(d[k:k + 24]).sum() >= 6 else None
                 for k in range(0, len(d), 24)]
        out[lab] = {"max_hourly_bps": round(float(d[i]) * 1e4, 1), "at": utc(X.h[m][i]),
                    "hours_ge_1pct": int(np.nansum(d >= 0.01)), "hours_ge_2pct": int(np.nansum(d >= 0.02)),
                    "daily_median_bps": [round(x * 1e4, 1) if x is not None else None for x in daily]}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True)
    a = ap.parse_args()
    npz = dict(np.load(a.table))
    D = sim.Data(npz, EARLY, SCORE_HI)
    R = sim.Data(npz, EARLY, SCORE_HI, clean=False)
    res = {"named": {}, "monthly_max_hourly_bps": {}}
    res["named"]["mSOL Dec 2023 (V approximate)"] = window(D, R, "mSOL", hour(2023, 12, 1), hour(2024, 1, 1))
    res["named"]["dSOL Mar 28 - Apr 14 2026 (Drift hack Apr 1)"] = window(D, R, "dSOL", hour(2026, 3, 28),
                                                                          hour(2026, 4, 14))
    res["named"]["JitoSOL Mar 28 - Apr 14 2026"] = window(D, R, "JitoSOL", hour(2026, 3, 28), hour(2026, 4, 14))
    res["named"]["hSOL/vSOL Jan 17-24 2025"] = {n: window(D, R, n, hour(2025, 1, 17), hour(2025, 1, 24))
                                                for n in ("hSOL", "vSOL", "JitoSOL", "jupSOL")}
    res["named"]["Sep 28 - Oct 4 2025"] = {n: window(D, R, n, hour(2025, 9, 28), hour(2025, 10, 4))
                                           for n in ("dSOL", "hSOL", "vSOL", "dfdvSOL", "JitoSOL", "jupSOL")}
    res["named"]["Feb 18-23 2026"] = {n: window(D, R, n, hour(2026, 2, 18), hour(2026, 2, 23))
                                      for n in ("dSOL", "hSOL", "JitoSOL", "jupSOL")}
    months = sorted({utc(h)[:7] for h in D.h})
    for n in ALL:
        row = {}
        for mo in months:
            y, m_ = int(mo[:4]), int(mo[5:])
            lo = hour(y, m_, 1)
            hi = hour(y + (m_ == 12), m_ % 12 + 1, 1)
            m = (D.h >= lo) & (D.h < hi)
            d = D.d[n][m]
            row[mo] = round(float(np.nanmax(d)) * 1e4, 1) if np.isfinite(d).any() else None
        res["monthly_max_hourly_bps"][n] = row
    (HERE / "events_detail.json").write_text(json.dumps(res, indent=1))
    for k, v in res["named"].items():
        print(k)
        print("  ", json.dumps(v)[:900])
    print("monthly max hourly discount (filtered), bps:")
    for n in ("JitoSOL", "mSOL", "jupSOL", "bSOL", "dSOL"):
        print(f"  {n:8s}", " ".join(f"{x:5.0f}" if x is not None else "    -" for x in
                                     res["monthly_max_hourly_bps"][n].values()))


if __name__ == "__main__":
    main()
