"""Data checks before any return (PLAN.md section 2): coverage, launches per year, source agreement. No returns.

Usage: R8THEME_RAW=<scratch> python -I checks.py [--rebuild]   -> checks.json
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json, raw  # noqa: E402
from core import get_panel, launches  # noqa: E402


def main():
    P = get_panel(rebuild="--rebuild" in sys.argv)
    c = dict(P.checks)
    lst = P.lst
    meta = [json.loads(x) for x in open(raw("nasdaq", "meta.jsonl"))]
    want = [s for s, r in lst.items() if r["kind"] in ("specialized", "broad")]
    live = [s for s in want if lst[s]["listed_now"] == "1"]
    closed = [s for s in want if lst[s]["listed_now"] == "0" and not lst[s]["note"].startswith("renamed")]
    served = {m["symbol"] for m in meta if m["n"] > 0}
    c["live_candidates"] = len(live)
    c["live_without_nasdaq_prices"] = sorted(s for s in live if s not in served)
    c["closed_candidates"] = len(closed)
    c["closed_candidates_by_kind"] = dict(Counter(lst[s]["kind"] for s in closed))
    c["closed_recovered"] = len(c["closed_from_yahoo"])
    c["closed_rejected_n"] = len(c["closed_rejected"])
    ya = raw("yahoo", "meta.jsonl")
    if os.path.exists(ya):
        c["yahoo_codes"] = dict(Counter(str(json.loads(x)["code"]) for x in open(ya)))
    sa = [json.loads(x) for x in open(raw("stockanalysis", "meta.jsonl"))]
    c["stockanalysis_codes"] = dict(Counter(str(m["code"]) for m in sa))
    c["no_dividend_data_n"] = len(c["no_dividend_data"])
    c["sa_close_mismatch_share"] = c["sa_close_mismatch_months"] / max(c["sa_close_months_compared"], 1)
    recs = launches(P, 20080101, 20251128)
    by = {}
    for r in recs:
        key = r["why"] if r["kind"] == "specialized" else "broad"
        y = str(r["day"] // 10000)
        by.setdefault(y, Counter())[key] += 1
    c["launches_by_year"] = {y: dict(v) for y, v in sorted(by.items())}
    c["launches_closed"] = sum(r["closed"] for r in recs)
    c["launches_no_dividend_data"] = sum(1 for r in recs if r["sym"] in set(c["no_dividend_data"]))
    c["calendar"] = [int(P.cal[0]), int(P.cal[-1]), int(P.n)]
    dump_json(c, os.path.join(HERE, "checks.json"))
    for k, v in c.items():
        if isinstance(v, list) and len(v) > 12:
            v = f"{len(v)} items"
        print(k, v)


if __name__ == "__main__":
    main()
