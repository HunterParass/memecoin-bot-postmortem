"""The discount path from November to February, year by year (PLAN.md section 8).

Usage: python -I -B paths.py <scratch-root> fit|all
For each year-end Y, the funds eligible at the Dec ~20 entry (a fixed set, so funds coming and going do not move
the path): their median and mean discount at fixed checkpoints, all funds and by type. "fit" covers Y = 2002-2015
(in-sample); "all" adds the test year-ends and may run only after the one-time test score. Writes paths_<x>.json.
"""
import bisect
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402

TYPES = {"all": None, "equity": ("equity",), "muni": ("muni",), "bond": ("bond",)}


def first_on_or_after(dd, date):
    return bisect.bisect_left(dd.days, date)


def main(root, which):
    if which == "all" and not os.path.exists(os.path.join(E.OUT, "results.json")):
        sys.exit("test-year paths only after the one-time score")
    dd = E.Data(root)
    years = E.FIT_YEARS + (E.TEST_YEARS if which == "all" else [])
    out = {"checkpoints": ["Nov 1", "Nov 15", "Dec 1", "day before entry", "last Dec", "Jan 15", "last Jan",
                           "last Feb"], "years": {}}
    for y in years:
        r, e, x = dd.dates(y, 12, "near20")
        cps = [first_on_or_after(dd, f"{y}-11-01"), r, first_on_or_after(dd, f"{y}-12-01"), e - 1,
               dd.month_days(f"{y}-12")[1] - 1, dd.last_on_or_before(f"{y + 1}-01-15"), x,
               dd.month_days(f"{y + 1}-02")[1] - 1]
        el, dl, _ = dd.eligible(e)
        row = {"entry": dd.days[e], "dates": [dd.days[j] for j in cps]}
        for tn, tt in TYPES.items():
            s = np.where(el & dd.type_mask(tt))[0]
            if len(s) == 0:
                continue
            M = dd.D[np.ix_(s, cps)]
            ch = M[:, 6] - M[:, 3]
            with np.errstate(all="ignore"):
                row[tn] = {"n": int(len(s)), "median": [float(np.nanmedian(M[:, k])) for k in range(len(cps))],
                           "mean": [float(np.nanmean(M[:, k])) for k in range(len(cps))],
                           # per-fund change Dec ~19 -> last Jan, and Nov 15 -> Dec ~19 (median, points)
                           "widening_median": float(np.nanmedian(M[:, 3] - M[:, 1])),
                           "narrowing_median": float(np.nanmedian(ch)),
                           "share_narrower_by_exit": float(np.mean(ch[~np.isnan(ch)] > 0))}
        out["years"][y] = row
    for tag, ys in (("fit", E.FIT_YEARS), ("test", E.TEST_YEARS if which == "all" else [])):
        if not ys:
            continue
        avg = {}
        for tn in TYPES:
            v = [out["years"][y][tn] for y in ys if tn in out["years"][y]]
            avg[tn] = {"median_path": list(np.mean([a["median"] for a in v], axis=0)),
                       "widening_median": float(np.mean([a["widening_median"] for a in v])),
                       "narrowing_median": float(np.mean([a["narrowing_median"] for a in v])),
                       "years_widened": int(sum(a["widening_median"] < 0 for a in v)),
                       "years_narrowed": int(sum(a["narrowing_median"] > 0 for a in v)), "n_years": len(v)}
        out["average_" + tag] = avg
    out["run_at"] = E.now()
    E.dump(out, f"paths_{which}.json")
    for tag in ("average_fit", "average_test"):
        if tag in out:
            print(tag, {tn: (round(a["widening_median"], 4), round(a["narrowing_median"], 4), a["years_widened"],
                             a["years_narrowed"]) for tn, a in out[tag].items()})


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("fit", "all"):
        sys.exit(__doc__)
    main(*sys.argv[1:])
