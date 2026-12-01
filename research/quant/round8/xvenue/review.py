"""Print the text candidates grouped by (Kalshi event, Polymarket event) for the hand check (PLAN.md section 4).

    python -I review.py --cands <scratch>/match/text_candidates.csv [--from N --to M]
        [--rules <kalshi_list> <poly_list> --groups 3,7]

Each group shows the two event titles and end dates, then one line a candidate: id, score, Kalshi yes subtitle,
Polymarket question (group item) and outcomes, and the numbers found in each. With --rules it adds the first lines
of both rules texts (for groups where titles leave doubt). Metadata only.
"""
import argparse
import csv
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", required=True)
    ap.add_argument("--from", dest="lo", type=int, default=0)
    ap.add_argument("--to", dest="hi", type=int, default=10 ** 9)
    ap.add_argument("--rules", nargs=2)
    ap.add_argument("--groups", help="comma-separated group numbers to show with rules")
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.cands)))
    groups = defaultdict(list)
    for r in rows:
        groups[(r["k_event"], r["p_event"])].append(r)
    keys = sorted(groups, key=lambda k: (groups[k][0]["k_end"], k))
    K, P = {}, {}
    if a.rules:
        from match import load_kalshi, load_poly
        K = {m["ticker"]: m for m in load_kalshi(a.rules[0])}
        P = {p["id"]: p for p in load_poly(a.rules[1])}
    only = {int(x) for x in a.groups.split(",")} if a.groups else None
    for gi, k in enumerate(keys):
        if gi < a.lo or gi >= a.hi or (only is not None and gi not in only):
            continue
        g = groups[k]
        r0 = g[0]
        print(f"## G{gi} [{r0['k_cat']}] K {r0['k_event']} '{r0['k_title']}' end {r0['k_end']} || "
              f"P '{r0['p_event_title']}' end {r0['p_end']}")
        for r in sorted(g, key=lambda x: (x["k_yes"] or "", -float(x["score"]))):
            print(f"  {r['cand']} {r['score']} K[{r['k_yes']}] | P[{r['p_question']}] ({r['p_group']}) "
                  f"{r['p_outcomes']} | n {r['k_nums']} / {r['p_nums']}")
        if a.rules:
            km, pm = K.get(r0["k_ticker"]), P.get(r0["p_id"])
            if km:
                print("   K rules:", (km.get("rules_primary") or "")[:400].replace("\n", " "))
                print("   K src:", km.get("settlement_sources"))
            if pm:
                print("   P rules:", (pm.get("description") or "")[:500].replace("\n", " "))
                print("   P src:", pm.get("resolutionSource") or pm.get("event_resolution_source"))


if __name__ == "__main__":
    main()
