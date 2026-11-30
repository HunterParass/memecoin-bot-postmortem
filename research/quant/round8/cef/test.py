"""Score the five frozen rules once on the test months (PLAN.md section 8). Writes results.json here.

Usage: python -I test.py <scratch-root>
Needs L and H in frozen.json (from fit.py, or the section-10 fallback values).
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ALPHA = 0.01


def yearly(panel, r, k0, k1):
    out = {}
    for m, k in enumerate(range(k0, k1)):
        y = panel.dec_dates[k + 1][:4]
        out[y] = out.get(y, 1.0) * (1 + r[m])
    return {y: round(v - 1, 4) for y, v in out.items()}


def main(root):
    panel = core.Panel(root)
    fz = core.load_frozen()
    L, H = fz["L"], fz["H"]
    first = fz.get("test_first_decision", core.TEST_FIRST_DECISION)
    K = len(panel.dec)
    k0, k1 = core.k_index(panel, first), K - 1
    tb = panel.tbm[k0:k1]
    z = panel.zscore(L)
    eq, bd = ["equity"], list(core.BOND_TYPES)
    ew = {"equity": [core.sel_ew(panel, k, eq) for k in range(K)],
          "bond": [core.sel_ew(panel, k, bd) for k in range(K)],
          "all": [core.sel_ew(panel, k) for k in range(K)]}
    ew_sim = {nm: core.simulate(panel, ew[nm], k0, k1) for nm in ew}
    filings = core.load_13d(panel)
    rules = {
        "1_equity_z": ([core.sel_z(panel, k, z, eq) for k in range(K)], "equity",
                       [core.pool(panel, k, eq, True, z) for k in range(K)]),
        "2_bond_z": ([core.sel_z(panel, k, z, bd) for k in range(K)], "bond",
                     [core.pool(panel, k, bd, True, z) for k in range(K)]),
        "3_all_abs": ([core.sel_abs(panel, k) for k in range(K)], "all", [core.pool(panel, k) for k in range(K)]),
        "4_activist": (None, "all", None),
        "5_narrowing": ([core.sel_decile(panel, k, z) for k in range(K)], "all",
                        [core.pool(panel, k, None, True, z) for k in range(K)]),
    }
    p4 = [core.sel_13d(panel, k, filings, H) for k in range(K)]
    held4 = [p4[k] if len(p4[k]) else ew["all"][k] for k in range(K)]
    # random twins of rule 4: random funds in months with targets, the same basket in months without
    rules["4_activist"] = (held4, "all", [core.pool(panel, k) if len(p4[k]) else ew["all"][k] for k in range(K)])
    res = {"L": L, "H": H, "first_decision": panel.dec_dates[k0], "last_hold_end": panel.dec_dates[k1],
           "months": k1 - k0, "alpha": ALPHA, "rules": {}, "benchmarks": {}}
    for nm, s in ew_sim.items():
        res["benchmarks"][f"ew_{nm}"] = {**core.summary(s["net"], tb), "yearly": yearly(panel, s["net"], k0, k1),
                                         "turnover_a_year": float(s["turn"].mean() * 12),
                                         "cost_a_year": float(s["cost"].mean() * 12),
                                         "narrowing_a_year": float((s["net"] - s["nav"]).mean() * 12),
                                         "nav_a_year": core.summary(s["nav"], tb)["a_year"],
                                         "avg_count": float(s["count"].mean())}
    for b in ("SPY", "AGG", "MUB"):
        r = panel.bench[b][k0:k1]
        res["benchmarks"][b] = {**core.summary(r, tb), "yearly": yearly(panel, r, k0, k1)} \
            if not np.isnan(r).any() else {"missing": True}
    res["benchmarks"]["tbills"] = {**core.summary(tb, tb), "yearly": yearly(panel, tb, k0, k1)}
    for nm, (picks, basket, pools) in rules.items():
        o = core.simulate(panel, picks, k0, k1)
        e = ew_sim[basket]
        narrowing = nm.startswith("5")
        if narrowing:
            series = o["net"] - o["nav"]
            d_b = series - (e["net"] - e["nav"])
            d_n = series
        else:
            d_b = o["net"] - e["net"]
            d_n = o["net"] - o["nav"]
        p_b, p_n = core.boot_p(d_b), core.boot_p(d_n)
        rnd = core.random_null(panel, picks, pools, k0, k1, narrowing=narrowing)
        stat = float(np.mean(series)) if narrowing else float(np.mean(o["net"]))
        p_r = float((1 + np.sum(rnd >= stat)) / (len(rnd) + 1))
        r = {"rule": {**core.summary(o["net"], tb), "yearly": yearly(panel, o["net"], k0, k1)},
             "own_nav": {**core.summary(o["nav"], tb), "yearly": yearly(panel, o["nav"], k0, k1)},
             "basket": basket,
             "excess_vs_basket_a_year": float(d_b.mean() * 12), "p_basket": p_b,
             "excess_vs_own_nav_a_year": float(d_n.mean() * 12), "p_nav": p_n,
             "random_mean_a_year": float(rnd.mean() * 12), "random_p95_a_year": float(np.quantile(rnd, 0.95) * 12),
             "rule_stat_a_year": stat * 12, "p_random": p_r,
             "pass": bool(p_b < ALPHA and p_n < ALPHA and p_r < ALPHA and d_b.mean() > 0 and d_n.mean() > 0),
             "turnover_a_year": float(o["turn"].mean() * 12), "cost_a_year": float(o["cost"].mean() * 12),
             "avg_count": float(o["count"].mean()), "narrowing_a_year": float((o["net"] - o["nav"]).mean() * 12)}
        for b in ("SPY", "AGG", "MUB"):
            br = panel.bench[b][k0:k1]
            if not np.isnan(br).any():
                r[f"excess_vs_{b}_a_year"] = float((o["net"] - br).mean() * 12)
                r[f"p_{b}"] = core.boot_p(o["net"] - br)
        if nm.startswith("4"):
            r["months_with_targets"] = int(sum(1 for k in range(k0, k1) if len(p4[k])))
            r["avg_targets_when_any"] = float(np.mean([len(p4[k]) for k in range(k0, k1) if len(p4[k])] or [0]))
        r["picks_last"] = [panel.tickers[i] for i in picks[k1 - 1]][:30]
        res["rules"][nm] = r
        print(nm, "pass" if r["pass"] else "fail", round(r["excess_vs_basket_a_year"], 4), round(p_b, 4),
              round(r["excess_vs_own_nav_a_year"], 4), round(p_n, 4), round(p_r, 4), flush=True)
    res["run_at"] = core.date_now()
    json.dump(res, open(os.path.join(core.HERE, "results.json"), "w"), indent=1)
    # monthly series for the report (small)
    np.savez_compressed(os.path.join(root, "panel", "test_series.npz"), k0=k0, k1=k1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
