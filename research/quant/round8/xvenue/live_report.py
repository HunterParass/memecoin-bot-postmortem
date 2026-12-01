"""Read the live snapshot's books (PLAN.md section 9): real net gaps on both venues, and capacity.

    python -I live_report.py --books <snap>/books.jsonl --pairs pairs_live.csv --out <snap>/capacity.json
        [--reread <snap2>/books.jsonl]

For each live pair and direction (A: Kalshi YES + Polymarket's other token; B: Kalshi NO + the aligned token): the
net gap at the best asks after both taker fees, and the capacity: walking both books level by level, how many
pairs can be bought while the marginal pair still costs under $1 after fees, and what that would make.
"""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import kalshi_fee, poly_fee  # noqa: E402


def asks_from_bids(bids):
    return sorted([[round(1 - p, 4), q] for p, q in bids if 0 < p < 1 and q > 0])


def walk(ka, pa, kfee, pfee):
    """Both ask ladders ascending; returns (pairs, cost, profit) bought while the marginal pair costs < $1."""
    ka = [list(x) for x in ka]
    pa = [list(x) for x in pa]
    i = j = 0
    n = cost = 0.0
    while i < len(ka) and j < len(pa):
        unit = ka[i][0] + kfee(ka[i][0]) + pa[j][0] + pfee(pa[j][0])
        if unit >= 1:
            break
        q = min(ka[i][1], pa[j][1])
        n += q
        cost += q * unit
        ka[i][1] -= q
        pa[j][1] -= q
        if ka[i][1] <= 1e-9:
            i += 1
        if pa[j][1] <= 1e-9:
            j += 1
    return n, cost, n - cost


def analyse(rec, pr):
    kb, pa_b, po_b = rec.get("kalshi"), rec.get("poly_aligned"), rec.get("poly_other")
    if not kb or not pa_b or not po_b:
        return None
    mult = float(pr.get("k_fee_mult") or 1)
    tags = json.loads(pr.get("p_tags") or "[]")
    sched = json.loads(pr.get("p_fee_schedule") or "null")
    fe = pr.get("p_fees_enabled") == "True"
    t = rec["read_at"]

    def kfee(p):
        return kalshi_fee(p, mult)

    def pfee(p):
        return poly_fee(p, t, fe, sched, tags, pr.get("p_fee_type"))
    k_yes_asks = asks_from_bids(kb["no_bids"])
    k_no_asks = asks_from_bids(kb["yes_bids"])
    out = {"pair": rec["pair"]}
    for d, ka, pa in (("A", k_yes_asks, po_b["asks"]), ("B", k_no_asks, pa_b["asks"])):
        if not ka or not pa:
            out[d] = None
            continue
        top = 1 - (ka[0][0] + kfee(ka[0][0]) + pa[0][0] + pfee(pa[0][0]))
        n, cost, profit = walk(ka, pa, kfee, pfee)
        out[d] = {"gap_top": top, "depth_top": min(ka[0][1], pa[0][1]), "cap_pairs": n, "cap_cost": cost,
                  "cap_profit": profit, "k_ask": ka[0][0], "p_ask": pa[0][0]}
    # Polymarket's real half-spread on the aligned token, to compare with the model
    if pa_b["asks"] and pa_b["bids"]:
        out["p_half_spread"] = (pa_b["asks"][0][0] - pa_b["bids"][0][0]) / 2
        out["p_mid"] = (pa_b["asks"][0][0] + pa_b["bids"][0][0]) / 2
    if kb["yes_bids"] and kb["no_bids"]:
        out["k_half_spread"] = ((1 - kb["no_bids"][0][0]) - kb["yes_bids"][0][0]) / 2
    return out


def summarise(rows):
    best = []
    for r in rows:
        ds = [r[d] for d in ("A", "B") if r.get(d)]
        if ds:
            best.append(max(ds, key=lambda x: x["gap_top"]))
    g = np.array([b["gap_top"] for b in best])
    gap = [b for b in best if b["gap_top"] > 0]
    s = {"pairs_read": len(rows), "pairs_with_both_books": len(best),
         "share_gap_gt0": float((g > 0).mean()) if len(g) else None,
         "share_gap_ge1c": float((g >= 0.01).mean()) if len(g) else None,
         "share_gap_ge3c": float((g >= 0.03).mean()) if len(g) else None,
         "gap_median_cents": float(np.median(g) * 100) if len(g) else None,
         "gap_p90_cents": float(np.percentile(g, 90) * 100) if len(g) else None,
         "gap_pairs": len(gap),
         "cap_pairs_median": float(np.median([b["cap_pairs"] for b in gap])) if gap else None,
         "cap_cost_median": float(np.median([b["cap_cost"] for b in gap])) if gap else None,
         "cap_profit_median": float(np.median([b["cap_profit"] for b in gap])) if gap else None,
         "cap_profit_sum": float(sum(b["cap_profit"] for b in gap)) if gap else 0.0,
         "depth_top_median_all": float(np.median([b["depth_top"] for b in best])) if best else None,
         "p_half_spread_median": float(np.median([r["p_half_spread"] for r in rows if "p_half_spread" in r]))
         if any("p_half_spread" in r for r in rows) else None,
         "k_half_spread_median": float(np.median([r["k_half_spread"] for r in rows if "k_half_spread" in r]))
         if any("k_half_spread" in r for r in rows) else None}
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--books", required=True)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--reread")
    a = ap.parse_args()
    pairs = {r["pair"]: r for r in csv.DictReader(open(a.pairs))}
    rows = [x for x in (analyse(json.loads(line), pairs[json.loads(line)["pair"]]) for line in open(a.books)) if x]
    res = {"made_at": time.time(), "first": summarise(rows), "rows": rows}
    gap = [r for r in rows if any(r.get(d) and r[d]["gap_top"] > 0 for d in ("A", "B"))]
    if gap:
        res["contracts"] = float(np.median([max((r[d] for d in ("A", "B") if r.get(d)),
                                                key=lambda x: x["gap_top"])["cap_pairs"] for r in gap]))
        res["basis"] = "median capacity of the snapshot's pairs with a net gap"
    else:
        res["contracts"] = res["first"]["depth_top_median_all"]
        res["basis"] = "no snapshot pair had a net gap: median of min(top-of-book depth on the two sides)"
    with open(os.path.join(os.path.dirname(a.out), "gap_pairs.txt"), "w") as f:
        f.write("\n".join(r["pair"] for r in gap))
    if a.reread and os.path.exists(a.reread):
        rr = [x for x in (analyse(json.loads(line), pairs[json.loads(line)["pair"]]) for line in open(a.reread))
              if x]
        lasted = []
        for r in rr:
            ds = [r[d] for d in ("A", "B") if r.get(d)]
            if ds:
                lasted.append(max(ds, key=lambda x: x["gap_top"])["gap_top"] > 0)
        res["reread"] = {"pairs": len(rr), "still_gap": int(sum(lasted)), "rows": rr}
    json.dump(res, open(a.out, "w"), indent=1)
    print(json.dumps(res["first"], indent=1), res["contracts"], res["basis"])
    if "reread" in res:
        print("reread", res["reread"]["pairs"], "still gap", res["reread"]["still_gap"])


if __name__ == "__main__":
    main()
