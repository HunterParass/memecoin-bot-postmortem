"""Score the four frozen rules once on the test events (PLAN.md sections 5-6: entries 2017-01-01 - 2026-11-25).

Usage: python -I -B test.py <scratch-root>
Needs X in frozen.json (fit.py). Writes results.json and test_trades.csv here.
"""
import csv
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study  # noqa: E402

START_CASH = 2000.0
SLOTS = 10


def slots(dd, rows, period, kind="net"):
    """A 10-slot account: each new event takes a free $200 slot (skipped if none is free); idle slots earn T-bills.
    kind 'net' uses the event's net return, 'basket' the basket's return over the same window."""
    j_start = dd.idx_on_or_after(period[0])
    j_end = len(dd.days) - 1 if period[2] >= dd.days[-1] else dd.idx_before(period[2]) + 1
    tbi = dd.p.TBI
    val = [START_CASH / SLOTS] * SLOTS
    at = [j_start] * SLOTS            # day each slot's value refers to
    free = [j_start] * SLOTS
    used = skipped = 0
    for r in sorted(rows, key=lambda r: (r["entry"], r["ticker"])):
        k = next((s for s in range(SLOTS) if free[s] <= r["entry"]), None)
        if k is None:
            skipped += 1
            continue
        val[k] *= tbi[r["entry"]] / tbi[at[k]]
        val[k] *= 1 + (r["net"] if kind == "net" else r["basket"])
        at[k] = free[k] = r["exit"]
        used += 1
    end = sum(v * tbi[j_end] / tbi[a] for v, a in zip(val, at))
    return {"end_value": end, "trades": used, "skipped_no_free_slot": skipped}


def main(root):
    fz = json.load(open(os.path.join(study.OUT, "frozen.json")))
    X = fz["X"]
    dd = study.Days(root)
    events = study.load_events()
    excl = study.exclusion(dd, events)
    res = {"X": X, "period": study.TEST, "alpha": study.ALPHA, "rules": {}}
    allrows = []
    for nm, types in study.RULES.items():
        trades, drop, jcut = study.build_trades(dd, events, types, study.TEST, X)
        stats, rows = study.score(dd, trades, excl, study.TEST, X, jcut)
        stats["dropped"] = drop
        if rows:
            stats["by_type"] = {t: {"n": sum(r["type"] == t for r in rows),
                                    "mean_e": float(np.mean([r["e"] for r in rows if r["type"] == t]))}
                                for t in sorted({r["type"] for r in rows})}
            stats["by_year"] = {y: {"n": sum(r["date"][:4] == y for r in rows),
                                    "mean_e": float(np.mean([r["e"] for r in rows if r["date"][:4] == y]))}
                                for y in sorted({r["date"][:4] for r in rows})}
            stats["dollars"] = {"rule": slots(dd, rows, study.TEST), "same_windows_in_basket":
                                slots(dd, rows, study.TEST, "basket")}
        res["rules"][nm] = stats
        for r in study.public(rows):
            allrows.append({"rule": nm, **{k: r[k] for k in ("ticker", "type", "announce", "date", "exit_date",
                                                              "hold", "disc_entry", "net", "basket", "e", "spy",
                                                              "null2_n", "null2_mean")}})
        print(nm, "pass" if stats.get("pass") else "fail",
              {k: (round(v, 4) if isinstance(v, float) else v) for k, v in stats.items()
               if k not in ("by_type", "by_year", "dropped", "dollars")}, flush=True)
    # SPY and T-bills over the test span, for the dollar comparison
    j0, j1 = dd.idx_on_or_after(study.TEST[0]), len(dd.days) - 1
    res["spy_2000"] = float(2000 * dd.p.SPY[j1] / dd.p.SPY[j0])
    res["tbills_2000"] = float(2000 * dd.p.TBI[j1] / dd.p.TBI[j0])
    res["span"] = [dd.days[j0], dd.days[j1]]
    res["run_at"] = study.now()
    study.dump(res, "results.json")
    with open(os.path.join(study.OUT, "test_trades.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(allrows[0].keys()))
        w.writeheader()
        w.writerows(allrows)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
