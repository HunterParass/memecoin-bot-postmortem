"""Checks run after the one-time score (not part of the bar): the NAV data fault found while reading the discount
paths, the in-sample results without the year-end it touches, and two descriptive numbers.

Usage: python -I -B checks.py <scratch-root>
Writes checks_after.json here.
- Fault scan: days where an unusual share (over 8%; normally 0.3%) of funds show a "NAV" equal to the market price
  (|P / NAV - 1| < 0.05%): Nasdaq's NAV symbols then carry the price, so the discount reads 0; which rule
  dates touch it.
- In-sample rules and discount paths without year-end 2013/14 (its reference, entry and exit days all fall in it).
- The all-CEF basket against SPY over the same test weeks, and rule 3's monthly gaps in the test Januaries/Decembers.
"""
import json
import os
import sys
import warnings

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
from engine import core  # noqa: E402


def main(root):
    warnings.simplefilter("ignore", RuntimeWarning)
    dd = E.Data(root)
    p = dd.p
    out = {"note": "after the one-time score; not part of the bar"}
    with np.errstate(all="ignore"):
        same = np.abs(p.P / p.NAV - 1) < 0.0005
    have = ~np.isnan(p.P) & ~np.isnan(p.NAV)
    share = same.sum(0) / np.maximum(have.sum(0), 1)
    bad = [j for j in range(p.T) if share[j] > 0.08]
    runs = []
    for j in bad:
        if runs and j - runs[-1][1] <= 3:
            runs[-1][1] = j
        else:
            runs.append([j, j])
    out["fault_runs"] = [{"from": dd.days[a], "to": dd.days[b], "days": int(np.sum(share[a:b + 1] > 0.08)),
                          "max_share": float(share[a:b + 1].max())} for a, b in runs]
    out["normal_daily_share"] = float(np.median(share))
    badset = {j for a, b in runs for j in range(a, b + 1)}
    touched = {}
    for y in E.FIT_YEARS + E.TEST_YEARS:
        for ent in ("near20", "last"):
            r, e, x = dd.dates(y, 12, ent)
            t = sorted(dd.days[j] for j in (r, e - 1, e, x) if j in badset)
            if t:
                touched[f"{y} {ent}"] = t
    out["rule_dates_in_fault"] = touched
    # in-sample without year-end 2013/14
    ys = [y for y in E.FIT_YEARS if y != 2013]
    out["fit_without_2013"] = {}
    for name in E.VARIANTS:
        _, s = E.run_rule(dd, name, ys)
        out["fit_without_2013"][name] = s
        print(name, {k: round(v, 4) for k, v in s.items() if k in ("excess_basket", "p_basket", "excess_nav",
                                                                     "p_nav", "random_share")}, flush=True)
    pa = json.load(open(os.path.join(E.OUT, "paths_all.json")))
    avg = {}
    for tn in ("all", "equity", "muni", "bond"):
        v = [pa["years"][str(y)][tn] for y in ys]
        avg[tn] = {"widening_median": float(np.mean([a["widening_median"] for a in v])),
                   "narrowing_median": float(np.mean([a["narrowing_median"] for a in v])),
                   "years_widened": int(sum(a["widening_median"] < 0 for a in v)),
                   "years_narrowed": int(sum(a["narrowing_median"] > 0 for a in v)), "n_years": len(v)}
    out["fit_paths_without_2013"] = avg
    # descriptive: the all-CEF basket against SPY over the same test weeks (V1's dates)
    res = json.load(open(os.path.join(E.OUT, "results.json")))
    w = res["rules"]["V1_widening_all"]["years"]
    gap = np.array([x["basket"] - x["spy"] for x in w])
    out["basket_vs_spy_test_weeks"] = {"per_year": [float(g) for g in gap], "mean": float(gap.mean()),
                                       "years_ahead": int(np.sum(gap > 0)), "p_boot": E.boot_p(gap),
                                       "basket_minus_own_nav_mean": float(np.mean([x["basket"] - x["basket_nav"]
                                                                                   for x in w]))}
    # rule 3's monthly gaps over the basket in the test Decembers and Januaries
    K = len(p.dec)
    picks = [core.sel_abs(p, k) for k in range(K)]
    ew = [core.sel_ew(p, k) for k in range(K)]
    k0, k1 = core.k_index(p, core.TEST_FIRST_DECISION), K - 1
    o, b = core.simulate(p, picks, k0, k1), core.simulate(p, ew, k0, k1)
    d = o["net"] - b["net"]
    held = [p.dec_dates[k + 1][:7] for k in range(k0, k1)]
    out["rule3_test_dec_jan_gaps"] = {h: float(g) for h, g in zip(held, d) if h[5:7] in ("12", "01")}
    jan = np.array([g for h, g in zip(held, d) if h[5:7] == "01"])
    out["rule3_test_january"] = {"mean": float(jan.mean()), "p_boot": E.boot_p(jan), "positive": int(np.sum(jan > 0)),
                                 "mean_without_best": float(np.sort(jan)[:-1].mean())}
    out["run_at"] = E.now()
    E.dump(out, "checks_after.json")
    print(json.dumps({k: v for k, v in out.items() if k not in ("fit_without_2013",)}, indent=1, default=str))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
