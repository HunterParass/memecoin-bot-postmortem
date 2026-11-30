"""Mechanics check of study.py on synthetic prices (no real returns): random walks with two planted effects.

Usage: python -I selftest.py --work <scratch folder> --repo <this folder>
Plants +0.4% on SPY's turn-of-the-month days and +1% on BTC's Mondays; everything else is noise. Expect those two
rules to show tiny P values, the night rule to show the planted overnight drift, and the rest to look like chance.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def bdays(start, end):
    return pd.bdate_range(start, end).strftime("%Y-%m-%d").to_numpy()


def stock(dates, rng, tom=False, night_drift=0.0002):
    n = len(dates)
    on = rng.normal(night_drift, 0.005, n)
    day = rng.normal(0.0, 0.008, n)
    if tom:
        ym = pd.Series(dates).str[:7].to_numpy()
        last = np.where(ym != np.append(ym[1:], "x"))[0]
        for L in last:
            for d in (L, L + 1, L + 2, L + 3):
                if d < n:
                    day[d] += 0.001
    c = np.empty(n)
    o = np.empty(n)
    p = 100.0
    for i in range(n):
        o[i] = p * np.exp(on[i])
        c[i] = o[i] * np.exp(day[i])
        p = c[i]
    h = np.maximum(o, c) * 1.002
    lo = np.minimum(o, c) * 0.998
    return pd.DataFrame({"date": dates, "o": o, "h": h, "l": lo, "c": c, "v": 1, "div": 0.0})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--repo", required=True)
    a = ap.parse_args()
    W, R = Path(a.work), Path(a.repo)
    clean, repo = W / "clean", W / "repo"
    for p in (clean, repo / "data"):
        p.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1)
    end = "2026-11-27"
    stock(bdays("1993-01-29", end), rng, tom=True).to_csv(clean / "SPY.csv", index=False)
    stock(bdays("1999-03-10", end), rng).to_csv(clean / "QQQ.csv", index=False)
    stock(bdays("2000-05-26", end), rng).to_csv(clean / "IWM.csv", index=False)
    d = bdays("1975-01-02", end)
    pd.DataFrame({"date": d, "spx": 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(d))))}).to_csv(
        clean / "SPX.csv", index=False)
    d = bdays("1990-01-02", end)
    pd.DataFrame({"date": d, "vix": rng.uniform(10, 35, len(d))}).to_csv(clean / "VIX.csv", index=False)
    pd.DataFrame({"date": d, "dtb3": 3.0}).to_csv(clean / "DTB3.csv", index=False)
    for name, start, mon in [("BTC", "2017-08-17", 0.01), ("SOL", "2020-08-11", 0.0)]:
        dd = pd.date_range(start, "2026-11-28")
        r = rng.normal(0, 0.03, len(dd)) + np.where(dd.day_of_week == 0, mon, 0.0)
        c = 100 * np.exp(np.cumsum(r))
        o = c / np.exp(r)
        pd.DataFrame({"date": dd.strftime("%Y-%m-%d"), "o": o, "h": np.maximum(o, c), "l": np.minimum(o, c),
                      "c": c, "v": 1}).to_csv(clean / f"{name}.csv", index=False)
    dd = pd.date_range("2018-02-01", "2026-11-30")
    pd.DataFrame({"date": dd.strftime("%Y-%m-%d"),
                  "fng": np.clip(50 + 30 * np.sin(np.arange(len(dd)) / 40), 0, 100).astype(int)}).to_csv(
        clean / "FNG.csv", index=False)
    for f in ("fomc_dates.csv", "cpi_dates.csv", "jobs_dates.csv"):
        shutil.copy(R / "data" / f, repo / "data" / f)
    py = sys.executable
    for stage in ("pre", "final"):
        subprocess.run([py, "-I", str(R / "study.py"), "--clean", str(clean), "--repo", str(repo), "--stage", stage],
                       check=True, stderr=subprocess.DEVNULL)
    res = json.load(open(repo / "results_final.json"))
    ps = {k: v["periods"].get("B+H", {}).get("p_main") for k, v in res["variants"].items()}
    nt = {k: v["periods"].get("B+H", {}).get("n_trades") for k, v in res["variants"].items()}
    show = ["S3 TOM SPY", "S3 TOM QQQ", "C1 Mon BTC", "C1 Mon SOL", "C2 Tue BTC", "S1 Night SPY", "S2 Day SPY",
            "S4 FOMC-1 SPY", "S6 CPI day SPY", "S9 Jobs day SPY", "C8 Weekend BTC", "C9 Fear-in BTC",
            "C10 Fear-to-greed BTC", "S1 Night SPY+F1", "C8 Weekend BTC+F3"]
    for k in show:
        print(f"{k:24s} trades {nt[k]}  P {ps[k]}")
    others = [p for k, p in ps.items() if p is not None and k not in ("S3 TOM SPY", "C1 Mon BTC", "S1 Night SPY",
                                                                       "S1 Night QQQ", "S1 Night IWM")]
    print(f"variants {len(ps)}; noise variants with P < 0.05: {sum(p < 0.05 for p in others)} of {len(others)}; "
          f"median P {np.median(others):.2f}")
    print("FOMC trades a year (SPY B+H):", round(nt["S4 FOMC-1 SPY"] / res["variants"]["S4 FOMC-1 SPY"]["periods"]
                                                ["B+H"]["years"], 2))


if __name__ == "__main__":
    main()
