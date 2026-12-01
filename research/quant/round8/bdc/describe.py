"""The descriptive tables (PLAN.md section 10), run after the score. Writes describe.json here.

Usage: python -I describe.py <scratch-root>
  - the average discount at each quarterly decision (eligible BDCs) and the count
  - how often wide discounts narrowed (next decision; four decisions later), against all BDC-decisions
  - value traps: wide discounts whose next reported NAV fell by more than 2%
  - the 2020 crash, prices only (equal-weight BDCs alive then, and SPY)
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def narrowing(sig, ks, mask_fn, lag):
    n = narrower = 0
    ch = []
    for a, k in enumerate(ks):
        if a + lag >= len(ks):
            break
        k2 = ks[a + lag]
        for i in np.nonzero(mask_fn(k))[0]:
            x, y = sig["delta"][k, i], sig["delta"][k2, i]
            if np.isnan(y):
                continue
            n += 1
            narrower += y > x
            ch.append(y - x)
    return {"n": n, "share_narrower": round(narrower / n, 3) if n else None,
            "avg_change_points": round(float(np.mean(ch)) * 100, 2) if ch else None}


def main(root):
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    res = json.load(open(os.path.join(HERE, "results.json")))
    panel = core.Panel(root)
    alld = panel.decision_days()
    sig = panel.signals(alld)
    ks = [k for k, d in enumerate(alld) if panel.days[d] >= fz["D0"]]
    out = {"average_discount": {}, "narrowing": {}, "value_traps": {}, "crash_2020": {}}
    for k in ks:
        e = sig["elig"][k]
        x = sig["delta"][k][e]
        out["average_discount"][panel.days[alld[k]]] = {
            "median": round(float(np.median(x)), 4), "mean": round(float(np.mean(x)), 4), "count": int(e.sum()),
            "share_below_minus_10pct": round(float(np.mean(x <= -0.10)), 3),
            "share_at_premium": round(float(np.mean(x > 0)), 3)}
    groups = {"all eligible": lambda k: sig["elig"][k],
              "discount <= -10%": lambda k: sig["elig"][k] & (sig["delta"][k] <= -0.10),
              "discount <= -20%": lambda k: sig["elig"][k] & (sig["delta"][k] <= -0.20),
              "premium > 0": lambda k: sig["elig"][k] & (sig["delta"][k] > 0)}
    for g, fn in groups.items():
        out["narrowing"][g] = {"next decision": narrowing(sig, ks, fn, 1), "four decisions later": narrowing(sig, ks,
                                                                                                         fn, 4)}
    # value traps: for each wide discount, the NAV of the company's next report vs the NAV used, and what followed
    rows = []
    for a, k in enumerate(ks[:-1]):
        k2 = ks[a + 1]
        d, d2 = alld[k], alld[k2]
        for i in np.nonzero(sig["elig"][k])[0]:
            e = sig["navend"][k][i]
            later = sorted((pe, pv) for pe, pv in panel.navs[i].items() if pe > e)
            if not later:
                continue
            nav_next = later[0][1] / panel.navs[i][e] - 1
            pr = panel.TR[i, min(d2, panel.last_px[i])] / panel.TR[i, d] - 1
            rows.append((sig["delta"][k, i], nav_next, sig["delta"][k2, i], pr))
    rows = np.array(rows, float)

    def trap_stats(mask):
        r = rows[mask]
        fell = r[:, 1] < -0.02
        wid = fell & (r[:, 2] < r[:, 0])
        return {"n": int(len(r)), "share_nav_fell_over_2pct": round(float(fell.mean()), 3) if len(r) else None,
                "share_nav_fell_and_discount_widened": round(float(wid.mean()), 3) if len(r) else None,
                "next_quarter_price_return_nav_fell": round(float(np.mean(r[fell, 3])), 4) if fell.any() else None,
                "next_quarter_price_return_rest": round(float(np.mean(r[~fell, 3])), 4) if (~fell).any() else None}
    out["value_traps"]["all eligible"] = trap_stats(np.ones(len(rows), bool))
    out["value_traps"]["discount <= -15%"] = trap_stats(rows[:, 0] <= -0.15)
    out["value_traps"]["discount <= -25%"] = trap_stats(rows[:, 0] <= -0.25)
    out["value_traps"]["discount > -5%"] = trap_stats(rows[:, 0] > -0.05)
    # 2020 crash, prices only: every member with prices on all three days
    for a, b in (("2020-02-19", "2020-03-23"), ("2020-03-23", "2020-12-31"), ("2020-02-19", "2020-12-31")):
        ja = int(np.searchsorted(panel.days, a))
        jb = int(np.searchsorted(panel.days, b))
        ok = ~np.isnan(panel.TR[:, ja]) & ~np.isnan(panel.P[:, jb])
        r = panel.TR[ok, jb] / panel.TR[ok, ja] - 1
        out["crash_2020"][f"{a} to {b}"] = {"bdcs": int(ok.sum()), "equal_weight": round(float(r.mean()), 4),
                                           "median": round(float(np.median(r)), 4),
                                           "spy": round(float(panel.SPY[jb] / panel.SPY[ja] - 1), 4)}
    out["rule_picks_seen"] = {nm: len({t for v in r["picks"].values() for t in v}) for nm, r in res["rules"].items()}
    json.dump(out, open(os.path.join(HERE, "describe.json"), "w"), indent=1)
    print(json.dumps(out, indent=1)[:4000])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
