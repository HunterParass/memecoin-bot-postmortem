"""Score the five frozen tests once on the test months (PLAN.md section 8). Writes results.json here.

Usage: python -I -B test.py <scratch-root>        needs N and X in frozen.json (from fit.py)
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import engine as E  # noqa: E402


def series_stats(r, base, months, idx):
    r, base = np.asarray(r), np.asarray(base)
    ex = r - base
    by_year = {}
    for i, a, b in zip(idx, r, base):
        y = months[i]["label"][0]
        g = by_year.setdefault(y, [1.0, 1.0])
        g[0] *= 1 + a
        g[1] *= 1 + b
    return {"months": int(len(r)), "mean_month": float(r.mean()), "base_mean_month": float(base.mean()),
            "mean_excess": float(ex.mean()), "excess_sd": float(ex.std(ddof=1)) if len(ex) > 1 else None,
            "months_ahead": int((ex > 0).sum()),
            "a_year": E.a_year(r), "base_a_year": E.a_year(base), "usd_2000": E.growth(r),
            "base_usd_2000": E.growth(base), "worst_fall": E.worst_fall(r), "base_worst_fall": E.worst_fall(base),
            "by_year": {y: [g[0] - 1, g[1] - 1] for y, g in sorted(by_year.items())}}


def verdict(p, share, sign_ok):
    return bool(p < C.ALPHA and share < C.ALPHA and sign_ok)


def main(root):
    fr = json.load(open(os.path.join(C.HERE, C.out_name("frozen.json"))))
    n, x = fr["N"], fr["X"]
    data = E.load_panel(root)
    months = E.build_months(data, first=C.TEST_FIRST)
    assert months[0]["d"] == C.TEST_FIRST and months[-1]["d"] == C.LAST_DECISION, (months[0]["d"], months[-1]["d"])
    res = {"frozen": fr, "test_months": len(months), "results": {}, "picks": {}}
    for ex, key in ((False, "with_conv"), (True, "without_conv")):
        out = {}
        # T1
        rows = E.t1_rows(months, ex)
        b = E.slope(rows)
        p = E.boot_p_slope(rows)
        share = E.rotation_share(rows)
        out["T1"] = {"rows": len(rows), "months": len({r[0] for r in rows}), "slope": b, "P": p,
                     "rotation_share": share, "pass": verdict(p, share, b < 0),
                     "mean_rel": float(np.mean([r[3] for r in rows])) if rows else None}
        # T2
        idx, rule, bask = E.run_t2(months, n, ex)
        p = E.boot_p_mean(rule - bask)
        share, rmean = E.random_share(months, "t2", float(rule.mean()), idx, [n] * len(idx), ex)
        gross = np.array(E.simulate([E._trust_step(months[i], E.widest(months[i], E.pool(months[i], ex), n))
                                     for i in idx], cost_scale=0.0))
        out["T2"] = {**series_stats(rule, bask, months, idx), "P": p, "random_share": share,
                     "random_mean_month": rmean, "cost_drag_a_year": E.a_year(gross) - E.a_year(rule),
                     "pass": verdict(p, share, rule.mean() > bask.mean())}
        res["picks"][f"T2_{key}"] = [(months[i]["d"], E.widest(months[i], E.pool(months[i], ex), n),
                                      {t: round(months[i]["trusts"][t]["D"], 4) for t in E.pool(months[i], ex)})
                                     for i in idx]
        # T3, T4
        for name, xx in (("T3", x), ("T4", 0.20)):
            idx, rule, coins, held, picks = E.run_t3(months, xx, ex)
            sc = rule - coins
            p = E.boot_p_mean(sc)
            share, rmean = E.random_share(months, "t3", float(sc.mean()), idx, [len(q) for q in picks], ex)
            out[name] = {**series_stats(rule, coins, months, idx), "X": xx, "P": p, "random_share": share,
                         "random_mean_month": rmean, "trust_months_held": held,
                         "months_with_a_trust": int(sum(1 for q in picks if q)),
                         "pass": verdict(p, share, sc.mean() > 0)}
            res["picks"][f"{name}_{key}"] = [(months[i]["d"], q) for i, q in zip(idx, picks)]
        # T5
        idx, rule, tb, picks = E.run_t5(months, n, ex)
        p = E.boot_p_mean(rule - tb)
        share, rmean = E.random_share(months, "t5", float((rule - tb).mean()), idx, [n] * len(idx), ex)
        liq = sum(1 for i, q in zip(idx, picks) for t in q if months[i]["trusts"][t]["perp"][2])
        out["T5"] = {**series_stats(rule, tb, months, idx), "P": p, "random_share": share,
                     "random_mean_month": rmean, "liquidations": liq,
                     "pass": verdict(p, share, rule.mean() > tb.mean())}
        res["picks"][f"T5_{key}"] = [(months[i]["d"], q) for i, q in zip(idx, picks)]
        res["results"][key] = out
        for k, v in out.items():
            print(key, k, {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items()
                           if kk in ("slope", "mean_excess", "P", "random_share", "rotation_share", "pass", "months",
                                     "a_year", "base_a_year", "usd_2000", "base_usd_2000")}, flush=True)
    res["passed"] = [k for k in ("T1", "T2", "T3", "T4", "T5")
                     if res["results"]["with_conv"][k]["pass"] and res["results"]["without_conv"][k]["pass"]]
    C.save_json(res, "results.json")
    print("passed:", res["passed"])


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1])
