"""After scoring (not part of the bar): where the test results came from. Writes inspect.json here.

Usage: python -I -B inspect_test.py <scratch-root>
- T2's monthly excess over the basket, the biggest months, and each trust's contribution (rule and basket);
- the rule's and the basket's return against their own coins (the discount part alone);
- the T1 relation by discount bucket in the test months;
- T2 with N = 1 and 2, and T3/T4 at the other X values (sensitivity, information only).
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import engine as E  # noqa: E402
import fit as F  # noqa: E402


def main(root):
    fr = json.load(open(os.path.join(C.HERE, C.out_name("frozen.json"))))
    n = fr["N"]
    data = E.load_panel(root)
    months = E.build_months(data, first=C.TEST_FIRST)
    out = {}
    for ex, key in ((False, "with_conv"), (True, "without_conv")):
        idx, rule, bask = E.run_t2(months, n, ex)
        exc = rule - bask
        rows = []
        contrib = {}
        for i, a, b, e in zip(idx, rule, bask, exc):
            m = months[i]
            pl = E.pool(m, ex)
            picks = E.widest(m, pl, n)
            for t in pl:
                r = m["trusts"][t]["r_trust"]
                c = contrib.setdefault(t, {"rule": 0.0, "basket": 0.0, "months_held": 0})
                c["basket"] += r / len(pl)
                if t in picks:
                    c["rule"] += r / len(picks)
                    c["months_held"] += 1
            rows.append({"d": m["d"], "rule": float(a), "basket": float(b), "excess": float(e), "picks": picks,
                         "trust_returns": {t: round(m["trusts"][t]["r_trust"], 4) for t in pl},
                         "coin_returns": {t: round(m["trusts"][t]["r_coin"], 4) for t in pl}})
        order = sorted(rows, key=lambda r: r["excess"])
        # discount part alone: rule and basket against their own coins (same months, same costs on the trust side)
        coins_rule = np.array(E.simulate([E._coin_step(months[i], E.widest(months[i], E.pool(months[i], ex), n))
                                          for i in idx]))
        coins_bask = np.array(E.simulate([E._coin_step(months[i], E.pool(months[i], ex)) for i in idx]))
        out[key] = {"T2_months": rows, "worst_5": order[:5], "best_5": order[-5:],
                    "sum_contrib_by_trust": {t: {k: round(v, 4) if isinstance(v, float) else v
                                                 for k, v in c.items()} for t, c in contrib.items()},
                    "rule_vs_own_coins_mean": float((rule - coins_rule).mean()),
                    "basket_vs_own_coins_mean": float((bask - coins_bask).mean()),
                    "rule_coins_a_year": E.a_year(coins_rule), "basket_coins_a_year": E.a_year(coins_bask),
                    "t1_test_relation": F.relation(E.t1_rows(months, ex)),
                    "t2_other_N": {k: float((lambda r: (r[1] - r[2]).mean())(E.run_t2(months, k, ex)))
                                   for k in (1, 2, 3)},
                    "t3_other_X": {int(100 * x): float((lambda r: (r[1] - r[2]).mean())(E.run_t3(months, x, ex)))
                                   for x in F.XS}}
        print(key, "rule vs own coins", round(out[key]["rule_vs_own_coins_mean"], 4), "basket vs own coins",
              round(out[key]["basket_vs_own_coins_mean"], 4), "N:", {k: round(v, 4) for k, v in
                                                                     out[key]["t2_other_N"].items()},
              "X:", {k: round(v, 4) for k, v in out[key]["t3_other_X"].items()})
        print("  worst:", [(r["d"], round(r["excess"], 3), r["picks"]) for r in order[:5]])
        print("  best:", [(r["d"], round(r["excess"], 3), r["picks"]) for r in order[-5:]])
        print("  contrib:", {t: (c["rule"] and round(c["rule"], 2), round(c["basket"], 2), c["months_held"])
                             for t, c in out[key]["sum_contrib_by_trust"].items()})
        rel = out[key]["t1_test_relation"]
        print("  T1 buckets:", [(b["D_from"], b["D_to"], b["n"], b["mean_rel"] and round(b["mean_rel"], 3))
                                for b in rel["buckets"]], "rank corr", rel["monthly_rank_corr_mean"])
    C.save_json(out, "inspect.json")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1])
