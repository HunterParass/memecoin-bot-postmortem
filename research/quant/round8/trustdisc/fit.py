"""Fit period (PLAN.md section 7): choose N (T2, T5) and X (T3) on the fit months without conversions; describe the
discount -> next-month relation; the GBTC/ETHE-only version. Only decision dates up to Dec 29, 2023 are built.

Usage: python -I -B fit.py <scratch-root>      writes fit_results.json and frozen.json here
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import engine as E  # noqa: E402

NS = [1, 2, 3]
XS = [0.10, 0.15, 0.20, 0.25, 0.30, 0.40]
BUCKETS = [(-1.0, -0.30), (-0.30, -0.20), (-0.20, -0.10), (-0.10, 0.0), (0.0, 0.10), (0.10, 0.50), (0.50, 99.0)]


def summary(r):
    r = np.asarray(r)
    return {"months": int(len(r)), "mean_month": float(r.mean()) if len(r) else None,
            "a_year": E.a_year(r) if len(r) else None, "usd_2000": E.growth(r), "worst_fall": E.worst_fall(r)}


def relation(rows):
    out = {"rows": len(rows), "slope": E.slope(rows)}
    if len(rows) > 5:
        x = np.array([r[2] for r in rows])
        y = np.array([r[3] for r in rows])
        out["corr"] = float(np.corrcoef(x, y)[0, 1])
    # monthly rank correlation (months with 3+ trusts)
    by = {}
    for r in rows:
        by.setdefault(r[0], []).append(r)
    rc = []
    for lst in by.values():
        if len(lst) >= 3:
            x = np.argsort(np.argsort([r[2] for r in lst]))
            y = np.argsort(np.argsort([r[3] for r in lst]))
            if x.std() > 0 and y.std() > 0:
                rc.append(float(np.corrcoef(x, y)[0, 1]))
    out["monthly_rank_corr_mean"] = float(np.mean(rc)) if rc else None
    out["monthly_rank_corr_months"] = len(rc)
    out["buckets"] = []
    for lo, hi in BUCKETS:
        sel = [r[3] for r in rows if lo < r[2] <= hi]
        out["buckets"].append({"D_from": lo, "D_to": hi, "n": len(sel),
                               "mean_rel": float(np.mean(sel)) if sel else None,
                               "median_rel": float(np.median(sel)) if sel else None,
                               "share_positive": float(np.mean(np.array(sel) > 0)) if sel else None})
    return out


def main(root):
    data = E.load_panel(root)
    allm = E.build_months(data, last=C.FIT_LAST)
    start = next(i for i, m in enumerate(allm) if len(E.pool(m, False)) >= 2)
    months = allm[start:]
    res = {"fit_first_decision": months[0]["d"], "fit_last_decision": months[-1]["d"], "fit_months": len(months),
           "eligible_counts": [(m["d"], E.pool(m, False), m["event"],
                                [t for t in E.pool(m, False) if m["trusts"][t]["affected"]]) for m in months],
           "ineligible_reasons": {m["d"].isoformat(): {t: r["why"] for t, r in m["trusts"].items() if r["why"]}
                                  for m in months}}
    # T1 relation
    res["t1"] = {k: relation(E.t1_rows(months, ex)) for k, ex in (("with_conv", False), ("without_conv", True))}
    # T2: N
    res["t2"] = {}
    for ex, key in ((True, "without_conv"), (False, "with_conv")):
        for n in NS:
            idx, rule, bask = E.run_t2(months, n, ex)
            res["t2"][f"{key}_N{n}"] = {"rule": summary(rule), "basket": summary(bask),
                                        "mean_excess": float((rule - bask).mean())}
    best_n = max(NS, key=lambda n: (round(res["t2"][f"without_conv_N{n}"]["mean_excess"], 12), n))
    # T3: X
    res["t3"] = {}
    for ex, key in ((True, "without_conv"), (False, "with_conv")):
        for x in XS:
            idx, rule, coins, held, picks = E.run_t3(months, x, ex)
            res["t3"][f"{key}_X{int(x * 100)}"] = {"rule": summary(rule), "coins": summary(coins),
                                                   "mean_excess": float((rule - coins).mean()),
                                                   "trust_months_held": held,
                                                   "months_with_a_trust": int(sum(1 for p in picks if p))}
    ok = [x for x in XS if res["t3"][f"without_conv_X{int(x * 100)}"]["trust_months_held"] >= 12]
    best_x = max(ok, key=lambda x: (round(res["t3"][f"without_conv_X{int(x * 100)}"]["mean_excess"], 12), x))
    # T5 for information at each N
    res["t5"] = {}
    for ex, key in ((True, "without_conv"), (False, "with_conv")):
        for n in NS:
            idx, rule, tb, picks = E.run_t5(months, n, ex)
            res["t5"][f"{key}_N{n}"] = {"rule": summary(rule), "tbills": summary(tb),
                                        "mean_excess": float((rule - tb).mean()) if len(rule) else None,
                                        "first": months[idx[0]]["d"] if idx else None}
    # GBTC / ETHE only (information)
    ge = [i for i, m in enumerate(months) if {"GBTC", "ETHE"} <= set(E.pool(m, False))]
    steps_w, steps_b = [], []
    for i in ge:
        m = months[i]
        steps_w.append(E._trust_step(m, E.widest(m, ["GBTC", "ETHE"], 1)))
        steps_b.append(E._trust_step(m, ["GBTC", "ETHE"]))
    rw, rb = np.array(E.simulate(steps_w)), np.array(E.simulate(steps_b))
    res["gbtc_ethe"] = {"months": len(ge), "first": months[ge[0]]["d"] if ge else None,
                        "wider_of_two": summary(rw), "both": summary(rb),
                        "mean_excess": float((rw - rb).mean()) if len(ge) else None}
    for t in ("GBTC", "ETHE"):
        for x in (0.20, best_x):
            idx = [i for i, m in enumerate(months) if t in E.pool(m, False)]
            pk = [[t] if months[i]["trusts"][t]["D"] <= -x else [] for i in idx]
            r1 = np.array(E.simulate([E._trust_step(months[i], p) for i, p in zip(idx, pk)]))
            r2 = np.array(E.simulate([E._coin_step(months[i], p) for i, p in zip(idx, pk)]))
            res["gbtc_ethe"][f"{t}_vs_coin_X{int(x * 100)}"] = {
                "months": len(idx), "months_held": int(sum(1 for p in pk if p)),
                "mean_excess": float((r1 - r2).mean()) if len(idx) else None,
                "excess_when_held": float(np.mean([a - b for a, b, p in zip(r1, r2, pk) if p]))
                if any(pk) else None}
    frozen = {"N": best_n, "X": best_x, "fit_first_decision": months[0]["d"], "fit_last_decision": C.FIT_LAST,
              "test_first_decision": C.TEST_FIRST, "test_last_decision": C.LAST_DECISION,
              "alpha": C.ALPHA, "k": 5, "seed": C.SEED}
    C.save_json(res, "fit_results.json")
    C.save_json(frozen, "frozen.json")
    print("fit", months[0]["d"], "->", months[-1]["d"], len(months), "months; N =", best_n, "X =", best_x)
    for k, v in res["t2"].items():
        print("T2", k, round(v["mean_excess"], 4), v["rule"]["months"])
    for k, v in res["t3"].items():
        print("T3", k, round(v["mean_excess"], 4), v["trust_months_held"])
    for k, v in res["t5"].items():
        print("T5", k, v["mean_excess"] and round(v["mean_excess"], 4), v["rule"]["months"])
    for k, v in res["t1"].items():
        print("T1", k, v["rows"], round(v["slope"], 4), v.get("monthly_rank_corr_mean"))


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1])
