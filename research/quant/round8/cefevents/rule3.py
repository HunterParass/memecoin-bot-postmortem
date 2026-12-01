"""(c) How much of round8/cef's rule 3 (the 10 widest discounts each month, Jan 2017 - Nov 2026) came from fund-months
touched by an event (PLAN.md section 8). Run after the test score.

Usage: python -I -B rule3.py <scratch-root>
Rebuilds rule 3 with round8/cef's own code on this study's fresh panel, compares it with round8/cef's published
results, and writes rule3.json here.
"""
import collections
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study  # noqa: E402
from study import core  # noqa: E402

GROUPS = {"closing (T or S)": ("T", "S"), "activist 13D (A)": ("A",), "any (T, S or A)": ("T", "S", "A"),
          "tender only (T)": ("T",)}


def windows(dd, events):
    """{fund: [(day of announcement, exit day, type)]}: exit as in the rules (completion or 63 trading days)."""
    out = collections.defaultdict(list)
    for e in events:
        i = dd.tix.get(e["ticker"])
        if i is None or not e["announce"] or e["type"] not in ("T", "S", "A"):
            continue
        a = dd.idx_on_or_after(e["announce"])
        j0 = dd.idx_after(e["announce"])
        x = j0 + study.HOLD
        if e["type"] == "T" and e["complete"]:
            xc = dd.idx_before(e["complete"])
            if xc > j0:
                x = min(x, xc)
        out[i].append((a, min(x, len(dd.days) - 1), e["type"]))
    return out


def main(root):
    dd = study.Days(root)
    p = dd.p
    K = len(p.dec)
    k0, k1 = core.k_index(p, core.TEST_FIRST_DECISION), K - 1
    picks = [core.sel_abs(p, k) for k in range(K)]
    ew = [core.sel_ew(p, k) for k in range(K)]
    o = core.simulate(p, picks, k0, k1)
    e = core.simulate(p, ew, k0, k1)
    pub = json.load(open(os.path.join(study.CEF, "results.json")))
    res = {"rebuilt": {"rule3_a_year": core.summary(o["net"], p.tbm[k0:k1])["a_year"],
                       "excess_vs_basket_a_year": float((o["net"] - e["net"]).mean() * 12),
                       "p_basket": core.boot_p(o["net"] - e["net"]), "months": k1 - k0},
           "published": {"rule3_a_year": pub["rules"]["3_all_abs"]["rule"]["a_year"],
                         "excess_vs_basket_a_year": pub["rules"]["3_all_abs"]["excess_vs_basket_a_year"],
                         "p_basket": pub["rules"]["3_all_abs"]["p_basket"]}}
    W = windows(dd, study.load_events())

    def touched(k, i, types):
        a, b = p.dec[k] + 1, p.dec[k + 1]
        return any(s <= b and x >= a for s, x, t in W.get(i, []) if t in types)

    def later(k, i, types, days=252):
        a = p.dec[k] + 1
        return any(a <= s <= a + days for s, x, t in W.get(i, []) if t in types)

    fm = []
    for k in range(k0, k1):
        ewr = np.nanmean(p.ret[k, ew[k]])
        for i in picks[k]:
            fm.append({"k": k, "i": int(i), "c": float((p.ret[k, i] - ewr) / len(picks[k]))})
    tot = sum(r["c"] for r in fm)
    res["fund_months"] = len(fm)
    res["funds"] = len({r["i"] for r in fm})
    res["gross_excess_sum"] = tot
    res["groups"] = {}
    first_pick = {}
    for r in fm:
        first_pick.setdefault(r["i"], r["k"])
    for g, types in GROUPS.items():
        tf = [r for r in fm if touched(r["k"], r["i"], types)]
        lt = [r for r in fm if later(r["k"], r["i"], types)]
        funds_later = {i for i, k in first_pick.items() if later(k, i, types)}
        funds_any = {r["i"] for r in fm if touched(r["k"], r["i"], types) or later(r["k"], r["i"], types)}
        gr = {"fund_months_touched": len(tf), "share_of_fund_months": len(tf) / len(fm),
              "fund_months_with_event_within_12m": len(lt),
              "funds_with_event_within_12m_of_first_pick": len(funds_later),
              "funds_touched_or_event_within_12m": len(funds_any),
              "excess_from_touched": sum(r["c"] for r in tf), "share_of_gross_excess": sum(r["c"] for r in tf) / tot,
              "touched_funds": sorted({p.tickers[r["i"]] for r in tf})}
        # rule 3 with touched fund-months swapped for the next-widest fund
        picks2 = list(picks)
        for k in range(k0, k1):
            pl = core.pool(p, k)
            pl = np.array([i for i in pl if not touched(k, i, types)], dtype=int)
            picks2[k] = pl[np.argsort(p.delta[k, pl], kind="stable")[:core.TOPN]]
        o2 = core.simulate(p, picks2, k0, k1)
        d2 = o2["net"] - e["net"]
        gr["swapped"] = {"a_year": core.summary(o2["net"], p.tbm[k0:k1])["a_year"],
                         "excess_vs_basket_a_year": float(d2.mean() * 12), "p_basket": core.boot_p(d2),
                         "excess_vs_own_nav_a_year": float((o2["net"] - o2["nav"]).mean() * 12),
                         "p_nav": core.boot_p(o2["net"] - o2["nav"])}
        res["groups"][g] = gr
        print(g, {k: v for k, v in gr.items() if k != "touched_funds"}, flush=True)
    res["run_at"] = study.now()
    study.dump(res, "rule3.json")
    print(json.dumps(res["rebuilt"]), json.dumps(res["published"]))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
