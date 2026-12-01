"""Score the five frozen rules once (PLAN.md sections 5-8). Writes results.json here.

Usage: python -I test.py <scratch-root>
Reads D0 and the NAV cut-off from frozen.json.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ALPHA = 0.01
COVER = 0.8


def years_between(panel, a, b):
    return (core.day(panel.days[b]) - core.day(panel.days[a])).days / 365.25


def perf(panel, marks, value, tb):
    r = core.rets(value)
    yrs = years_between(panel, marks[0], marks[-1])
    s = core.summary(r, tb)
    s["a_year"] = float(value[-1] / value[0]) ** (1 / yrs) - 1
    s["end_2000"] = float(2000 * value[-1] / value[0])
    s["years"] = round(yrs, 2)
    return s


def yearly(panel, marks, value):
    out = {}
    for a, b, va, vb in zip(marks[:-1], marks[1:], value[:-1], value[1:]):
        y = panel.days[b][:4]
        out[y] = out.get(y, 1.0) * vb / va
    return {y: round(v - 1, 4) for y, v in out.items()}


def score(panel, sig, ks, picks, pools, basket, name, narrowing=False, nav_cut=None):
    """ks: decision positions (into sig) of this rule's window; picks/pools/basket: lists over ks."""
    decs = [sig["decs"][k] for k in ks]
    cost = sig["cost"][ks]
    book = core.Book(panel, decs)
    o = book.run(picks, cost)
    e = book.run(basket, cost)
    marks = o["marks"]
    tb = core.rets(panel.TBI[marks])
    spy = core.rets(panel.SPY[marks])
    rn, re_ = core.rets(o["value"]), core.rets(e["value"])
    nn, ne = core.rets(o["nav"]), core.rets(e["nav"])
    cut = len(marks) - 1 if nav_cut is None else max(i for i, m in enumerate(marks) if m <= nav_cut)
    if narrowing:
        series = (rn - nn)[:cut]
        d_b = series - (re_ - ne)[:cut]
        d_n = series
    else:
        d_b = rn - re_
        d_n = (rn - nn)[:cut]
    p_b, p_n = core.boot_p(d_b), core.boot_p(d_n)
    if narrowing:
        def stat(x):
            return float(np.mean((core.rets(x["value"]) - core.rets(x["nav"]))[:cut]))
    else:
        def stat(x):
            return float(np.mean(core.rets(x["value"])))
    obs = stat(o)
    rnd = core.random_null(book, picks, pools, cost, stat=stat)
    p_r = float((1 + np.sum(rnd >= obs)) / (len(rnd) + 1))
    res = {"name": name, "first_decision": panel.days[decs[0]], "last_decision": panel.days[decs[-1]],
           "decisions": len(decs), "months": len(rn), "nav_months": int(cut),
           "rule": {**perf(panel, marks, o["value"], tb), "yearly": yearly(panel, marks, o["value"])},
           "own_nav": {**perf(panel, marks[:cut + 1], o["nav"][:cut + 1], tb[:cut]),
                       "yearly": yearly(panel, marks[:cut + 1], o["nav"][:cut + 1])},
           "basket": {**perf(panel, marks, e["value"], tb), "yearly": yearly(panel, marks, e["value"]),
                      "narrowing_a_year": float(np.mean((re_ - ne)[:cut]) * 12),
                      "turnover_a_year": float(e["turn"].sum() / years_between(panel, marks[0], marks[-1])),
                      "avg_count": float(e["count"].mean())},
           "spy": {**perf(panel, marks, panel.SPY[marks], tb), "yearly": yearly(panel, marks, panel.SPY[marks])},
           "excess_vs_basket_a_year": float(np.mean(d_b) * 12), "p_basket": p_b,
           "excess_vs_own_nav_a_year": float(np.mean(d_n) * 12), "p_nav": p_n,
           "rule_stat_a_year": obs * 12, "random_mean_a_year": float(rnd.mean() * 12),
           "random_p95_a_year": float(np.quantile(rnd, 0.95) * 12), "p_random": p_r,
           "excess_vs_spy_a_year": float(np.mean(rn - spy) * 12), "p_spy": core.boot_p(rn - spy),
           "narrowing_a_year": float(np.mean((rn - nn)[:cut]) * 12),
           "turnover_a_year": float(o["turn"].sum() / years_between(panel, marks[0], marks[-1])),
           "cost_a_year": float(o["cost"].sum() / years_between(panel, marks[0], marks[-1])),
           "avg_count": float(o["count"].mean()),
           "picks": {panel.days[d]: [panel.tickers[i] for i in s] for d, s in zip(decs, picks)},
           "monthly": {"marks": [panel.days[m] for m in marks], "rule": rn.round(6).tolist(),
                       "basket": re_.round(6).tolist(), "own_nav": nn.round(6).tolist(),
                       "basket_nav": ne.round(6).tolist(), "spy": spy.round(6).tolist()}}
    res["pass"] = bool(p_b < ALPHA and p_n < ALPHA and p_r < ALPHA and np.mean(d_b) > 0 and np.mean(d_n) > 0)
    print(name, "pass" if res["pass"] else "fail", round(res["excess_vs_basket_a_year"], 4), round(p_b, 4),
          round(res["excess_vs_own_nav_a_year"], 4), round(p_n, 4), round(p_r, 4), flush=True)
    return res


def first_covered(sig, ks, have):
    """The first decision position in ks where at least 80% of eligible BDCs have the input (have[k] mask)."""
    for k in ks:
        e = sig["elig"][k]
        if e.sum() and (have[k] & e).sum() >= COVER * e.sum():
            return k
    return None


def main(root):
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    panel = core.Panel(root)
    alld = panel.decision_days()
    sig = panel.signals(alld)
    z = panel.zscore(sig)
    ks = [k for k, d in enumerate(alld) if panel.days[d] >= fz["D0"]]
    nav_cut = max(j for j, d in enumerate(panel.days) if d <= fz["nav_cutoff"])
    k3 = first_covered(sig, ks, ~np.isnan(z))
    k4 = first_covered(sig, ks, ~np.isnan(sig["navchg"]))
    ks3 = [k for k in ks if k >= k3]
    ks4 = [k for k in ks if k >= k4]
    ew = {k: core.pool(sig, k) for k in ks}
    rules = {
        "1_widest5": (ks, [core.widest(sig, k, 5) for k in ks], [ew[k] for k in ks], False),
        "2_widest10": (ks, [core.widest(sig, k, 10) for k in ks], [ew[k] for k in ks], False),
        "3_z5": (ks3, [core.lowest_z(sig, k, z, 5) for k in ks3], [core.pool(sig, k, True, z) for k in ks3], False),
        "4_navstable5": (ks4, [core.widest(sig, k, 5, navfilter=True) for k in ks4],
                         [core.pool(sig, k, navfilter=True) for k in ks4], False),
        "5_narrowing10": (ks, [core.widest(sig, k, 10) for k in ks], [ew[k] for k in ks], True),
    }
    out = {"D0": fz["D0"], "nav_cutoff": fz["nav_cutoff"], "data_end": panel.days[-1], "alpha": ALPHA,
           "eligible_counts": {panel.days[alld[k]]: int(sig["elig"][k].sum()) for k in ks}, "rules": {}}
    for nm, (kk, picks, pools, narrowing) in rules.items():
        out["rules"][nm] = score(panel, sig, kk, picks, pools, [ew[k] for k in kk], nm, narrowing, nav_cut)
    out["run_at"] = core.date_now()
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
