"""Part H fixed set (PLAN section 6): chosen by rate, creation date and event only, before any trade is read.

Usage: python -I freeze.py --frame <listing>/frame.json --out <repo>/set.csv
"""

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load  # noqa: E402

N = 40
PER_EVENT = 2
CREATED_BEFORE = "2026-11-01"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    frame = load(a.frame)
    cand = [m for m in frame if (m.get("created_at") or "9999") < CREATED_BEFORE and m.get("tokens")
            and len(m["tokens"]) == 2 and m.get("min_size") and m.get("max_spread")]
    cand.sort(key=lambda m: (-m["rate"], m["condition_id"]))
    per_ev, chosen = {}, []
    for m in cand:
        ev = m.get("event_id") or m["condition_id"]
        if per_ev.get(ev, 0) >= PER_EVENT:
            continue
        per_ev[ev] = per_ev.get(ev, 0) + 1
        chosen.append(m)
        if len(chosen) >= N:
            break
    cols = ["condition_id", "event_id", "question", "category", "rate", "cfg_start", "min_size", "max_spread",
            "tick", "created_at", "end_date", "negRisk", "token_yes", "token_no", "outcome_yes", "outcome_no",
            "fee_rate", "holding"]
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for m in chosen:
            t = m["tokens"]
            w.writerow([m["condition_id"], m.get("event_id"), m.get("question"), m.get("category"), m["rate"],
                        m["cfg_start"], m["min_size"], m["max_spread"], m.get("tick"), m.get("created_at"),
                        m.get("end_date"), m.get("negRisk"), t[0].get("token_id"), t[1].get("token_id"),
                        t[0].get("outcome"), t[1].get("outcome"), (m.get("fee") or {}).get("rate"), m.get("holding")])
    print("candidates", len(cand), "chosen", len(chosen), "pool of chosen per day", sum(m["rate"] for m in chosen))
    print(json.dumps([[m["rate"], m["min_size"], m["max_spread"], m.get("question")] for m in chosen[:40]], indent=0))


if __name__ == "__main__":
    main()
