"""After the test: where did rule 3's (and rule 5's) edge come from? Picks, contributions, concentration, year by
year, and the funds behind the biggest months (to look for data errors). Writes inspect.json here.

Usage: python -I inspect_rule3.py <scratch-root>
"""
import collections
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402


def main(root):
    p = core.Panel(root)
    fz = core.load_frozen()
    K = len(p.dec)
    k0, k1 = core.k_index(p, core.TEST_FIRST_DECISION), K - 1
    picks = [core.sel_abs(p, k) for k in range(K)]
    ew = [core.sel_ew(p, k) for k in range(K)]
    out = {}
    rows = []
    for k in range(k0, k1):
        ewr = np.nanmean(p.ret[k, ew[k]])
        for i in picks[k]:
            rows.append({"hold_end": p.dec_dates[k + 1], "fund": p.tickers[i], "type": str(p.types[i]),
                         "disc": float(p.delta[k, i]), "ret": float(p.ret[k, i]), "nav": float(p.navret[k, i]),
                         "contrib_vs_ew": float((p.ret[k, i] - ewr) / len(picks[k]))})
    out["n_fund_months"] = len(rows)
    out["distinct_funds"] = len({r["fund"] for r in rows})
    out["type_share"] = dict(collections.Counter(r["type"] for r in rows))
    out["median_discount_of_picks"] = float(np.median([r["disc"] for r in rows]))
    byf = collections.defaultdict(float)
    cnt = collections.Counter()
    for r in rows:
        byf[r["fund"]] += r["contrib_vs_ew"]
        cnt[r["fund"]] += 1
    tot = sum(byf.values())
    top = sorted(byf.items(), key=lambda x: -x[1])
    out["total_contrib_vs_ew"] = tot
    out["top_funds"] = [[f, round(v, 4), cnt[f]] for f, v in top[:15]]
    out["bottom_funds"] = [[f, round(v, 4), cnt[f]] for f, v in top[-8:]]
    out["share_from_top5_funds"] = sum(v for _, v in top[:5]) / tot
    out["top_fund_months"] = sorted(rows, key=lambda r: -r["contrib_vs_ew"])[:20]
    # robustness: the rule without its 5 best funds (replaced by the next widest), and year by year vs the basket
    o = core.simulate(p, picks, k0, k1)
    e = core.simulate(p, ew, k0, k1)
    d = o["net"] - e["net"]
    yr = collections.defaultdict(list)
    for m in range(k1 - k0):
        yr[p.dec_dates[k0 + m + 1][:4]].append(d[m])
    out["excess_by_year"] = {y: round(float(np.sum(v)), 4) for y, v in sorted(yr.items())}
    drop = {p.tickers.index(f) for f, _ in top[:5]}
    picks2 = []
    for k in range(K):
        pl = core.pool(p, k)
        pl = np.array([i for i in pl if i not in drop], dtype=int)
        picks2.append(pl[np.argsort(p.delta[k, pl], kind="stable")[:core.TOPN]])
    o2 = core.simulate(p, picks2, k0, k1)
    d2 = o2["net"] - e["net"]
    out["without_top5_funds"] = {"excess_a_year": float(d2.mean() * 12), "p_basket": core.boot_p(d2),
                                 "excess_vs_nav_a_year": float((o2["net"] - o2["nav"]).mean() * 12),
                                 "p_nav": core.boot_p(o2["net"] - o2["nav"])}
    # month-of-year: is it a January (tax-loss) effect?
    mo = collections.defaultdict(list)
    for m in range(k1 - k0):
        mo[p.dec_dates[k0 + m + 1][5:7]].append(d[m])
    out["excess_by_hold_month"] = {m: round(float(np.mean(v)), 4) for m, v in sorted(mo.items())}
    # entering a day later (trade at the close after the decision day) to check for closing-price bounce
    out["rule5_picks_type_share"] = dict(collections.Counter(
        str(p.types[i]) for k in range(k0, k1) for i in core.sel_decile(p, k, p.zscore(fz["L"]))))
    json.dump(out, open(os.path.join(core.OUT, "inspect.json"), "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k != "top_fund_months"}, indent=1, default=str))
    for r in out["top_fund_months"][:12]:
        print(r)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
