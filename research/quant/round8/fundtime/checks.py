"""Checks before any return (PLAN.md section 2): coverage, settlement intervals and times, the rebuild check.

Usage: python -I checks.py   (writes checks.json)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import COINS, FIT_END, HERE, N_MIN, T0, raw_dir
from prepare import arrays

FIRST = {"BTC": "2020-01-01", "ETH": "2020-01-01", "SOL": "2020-09-14"}


def coverage(coin):
    out = {}
    years = (T0 + pd.to_timedelta(np.arange(N_MIN), unit="min")).year
    for kind in ("spot", "perp", "prem"):
        c, _ = arrays(coin, kind)
        miss = pd.Series(~np.isfinite(c)).groupby(years).mean()
        out[kind] = {int(y): round(float(v) * 100, 3) for y, v in miss.items()}
    sp, _ = arrays(coin, "spot")
    pp, _ = arrays(coin, "perp")
    with np.errstate(invalid="ignore"):
        gap = np.abs(pp / sp - 1)
    out["perp_vs_spot_gap_over_2pct_minutes"] = int(np.nansum(gap > 0.02))
    return out


def settle_checks(ev):
    f = ev[ev["src"] == "file"]
    hm = f["time"].dt.strftime("%H:%M").value_counts()
    per_day = f.groupby(f["time"].dt.normalize()).size().value_counts()
    return {"intervals_hours": {int(k): int(v) for k, v in f["N"].value_counts().items()},
            "times_of_day": {k: int(v) for k, v in hm.items()},
            "settlements_per_day": {int(k): int(v) for k, v in per_day.items()},
            "first": str(f["time"].min()), "last_file": str(f["time"].max()),
            "rebuilt_scheduled": int((ev["src"] == "rebuilt").sum())}


def rebuild_check(ev, lo, hi):
    f = ev[(ev["src"] == "file") & (ev["time"] >= lo) & (ev["time"] < hi)].dropna(subset=["F8", "F_rebuilt8"])
    err = (f["F_rebuilt8"] - f["F8"]).abs() * 100  # percentage points
    corr = float(np.corrcoef(f["F_rebuilt8"], f["F8"])[0, 1])
    med = float(err.median())
    return {"n": int(len(f)), "corr": round(corr, 4), "median_abs_err_pp": round(med, 6),
            "p90_abs_err_pp": round(float(err.quantile(0.9)), 6),
            "share_exact_within_0.0005pp": round(float((err <= 0.0005).mean()), 4),
            "passes": bool(corr >= 0.95 and med <= 0.0005)}


def main():
    pan = raw_dir("panel")
    out = {}
    for c in COINS:
        ev = pd.read_parquet(pan / f"events_{c}.parquet")
        out[c] = {"coverage_missing_pct_by_year": coverage(c), "settlements": settle_checks(ev),
                  "rebuild_fit": rebuild_check(ev, pd.Timestamp(FIRST[c]), FIT_END),
                  "rebuild_sep_oct_2026": rebuild_check(ev, pd.Timestamp("2026-09-01"), pd.Timestamp("2026-11-01")),
                  "rebuild_scored_file_months": rebuild_check(ev, FIT_END, pd.Timestamp("2026-11-01"))}
        print(c, json.dumps(out[c]["settlements"]), out[c]["rebuild_fit"], out[c]["rebuild_sep_oct_2026"], flush=True)
    (HERE / "checks.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
