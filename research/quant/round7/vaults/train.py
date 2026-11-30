"""Training months only (PLAN.md sections 3-4): every history is cut at Dec 1, 2025 00:00 UTC before anything is
computed. Runs the 54 grid versions, B, P, HLP and the benchmarks on the training months, picks the T30 and T90
winners and writes frozen.json and train_results.json.

Usage: python -I train.py --raw <scratch>/r7vaults/raw
"""
import argparse
import datetime as dt
import itertools
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HLP, MONTHLY_COST, TEST_START, cagr, month_starts, ms  # noqa: E402
from rules import (  # noqa: E402
    GRID_AGE,
    GRID_N,
    GRID_TVL,
    build_panel,
    eligible,
    jitosol_usd_monthly,
    kamino_monthly,
    load_vaults,
    run_rule,
    summarize,
)

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    cut = ms(TEST_START)
    vaults, missing, guards = load_vaults(a.raw, cut)
    starts_all = month_starts(dt.datetime(2023, 6, 1, tzinfo=dt.timezone.utc),
                              dt.datetime(2025, 11, 1, tzinfo=dt.timezone.utc))
    p = build_panel(vaults, starts_all, cut)
    # first training month: >= 20 vaults eligible under the loosest filter (age >= 30 days, TVL >= $10k)
    counts = [len(eligible(p, j, 30, 10_000, "tvl")) for j in range(len(starts_all))]
    j0 = next(j for j, c in enumerate(counts) if c >= 20)
    months = list(range(j0, len(starts_all)))
    starts = [starts_all[j] for j in months]
    labels = [s.strftime("%Y-%m") for s in starts]
    res = {"train_months": labels, "eligible_loosest_by_month": dict(zip(labels, [counts[j] for j in months])),
           "guards": guards, "missing_details": len(missing), "user_vaults": len(p["vaults"])}

    grid = []
    for rank, n, age, tvl in itertools.product(("tr30", "tr90"), GRID_N, GRID_AGE, GRID_TVL):
        if rank == "tr90" and age < 90:
            age_eff = 90
        else:
            age_eff = age
        o = run_rule(p, rank, n, age_eff, tvl, months=months)
        s = summarize(o["net"], o["picks"])
        s.update({"rank": rank, "n": n, "min_age": age, "min_age_used": age_eff, "min_tvl": tvl,
                  "null_yearly_pct": 100 * cagr(o["null"]), "mean_eligible": float(np.mean(o["n_elig"]))})
        grid.append(s)
    res["grid"] = grid

    def pick(rank):
        rows = [g for g in grid if g["rank"] == rank]
        best = max(g["yearly_pct"] for g in rows)
        near = [g for g in rows if g["yearly_pct"] >= best - 0.5]
        near.sort(key=lambda g: (g["min_tvl"], g["n"]), reverse=True)  # ties: larger min TVL, then larger N
        return near[0]

    w30, w90 = pick("tr30"), pick("tr90")
    frozen = {"written_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
              "train_months": [labels[0], labels[-1]],
              "T30": {k: w30[k] for k in ("rank", "n", "min_age", "min_tvl", "yearly_pct")},
              "T90": {k: w90[k] for k in ("rank", "n", "min_age_used", "min_tvl", "yearly_pct")},
              "B": {"rank": "tr30", "n": 5, "min_age": 30, "min_tvl": 100_000, "fixed": True},
              "P": {"rank": "tvl", "n": 5, "min_age": 30, "null_min_tvl": 100_000, "fixed": True}}

    # fixed rules and benchmarks on the training months (description)
    b = run_rule(p, "tr30", 5, 30, 100_000, months=months)
    pp = run_rule(p, "tvl", 5, 30, 0, null_min_tvl=100_000, months=months)
    res["B"] = summarize(b["net"], b["picks"]) | {"null": summarize(b["null"])}
    res["P"] = summarize(pp["net"], pp["picks"]) | {"null": summarize(pp["null"])}
    hlp = next(v for v in vaults if v.addr == HLP)
    T = [ms(s) for s in starts] + [cut]
    hl = [hlp.hold(x, y) - MONTHLY_COST for x, y in zip(T[:-1], T[1:])]
    res["HLP"] = summarize(hl)
    km, kapy, ksrc = kamino_monthly(a.raw, starts, cut)
    res["kamino_usdc"] = summarize(km) | {"months_flat5": ksrc.count("flat5")}
    res["jitosol_usd"] = summarize(jitosol_usd_monthly(a.raw, starts, cut))
    res["monthly"] = {"month": labels, "B": b["net"], "B_null": b["null"], "P": pp["net"], "P_null": pp["null"],
                      "HLP": hl, "kamino": km, "kamino_apy_pct": kapy}
    json.dump(res, open(os.path.join(HERE, "train_results.json"), "w"), indent=1, default=float)
    json.dump(frozen, open(os.path.join(HERE, "frozen.json"), "w"), indent=1, default=float)
    print(json.dumps(frozen, indent=1, default=float))
    print("train months", labels[0], "..", labels[-1], len(labels))


if __name__ == "__main__":
    main()
