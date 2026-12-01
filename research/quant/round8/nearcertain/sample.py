"""Draw the stratified sample of Polymarket markets (PLAN.md section 3) from the listing; reads no price.

    python -I sample.py --list <poly_list> --out <scratch>/sample_fit.jsonl --period fit  [--months 2024-01:2024-10]
    python -I sample.py --list <poly_list> --out <scratch>/sample_test.jsonl --period test

Strata = month of resolution (closedTime) x category (--months limits it to a range of months; each stratum has
its own seeded generator, so drawing months in parts gives the same markets as drawing them at once). Within a
stratum: random order (seed), at most 2 markets a Gamma event, quota 50 (fit) or 100 (test). Output order is
round-robin over the strata (rank 0 of every stratum, then rank 1, ...), so a download that stops early still leaves
a balanced sample. Writes <out> and <out>.counts.json (the frame's size by stratum, for weighting). Left out: the
intraday recurring price series, markets with no closedTime, and markets that closed more than 7 days before their
scheduled end (no trade can fall in any window).
"""
import argparse
import glob
import json
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAY, FRAME_START, SEED, SPLIT, TEST_END, category, ts  # noqa: E402

INTRADAY = {"Up or Down", "5M", "15M", "1H", "4H"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--period", choices=["fit", "test"], required=True)
    ap.add_argument("--quota", type=int, default=None)
    ap.add_argument("--months", default=None, help="only these resolution months, e.g. 2024-01:2024-10 (inclusive)")
    a = ap.parse_args()
    m_lo, m_hi = a.months.split(":") if a.months else ("0000-00", "9999-99")
    quota = a.quota or (50 if a.period == "fit" else 100)
    lo, hi = (FRAME_START, SPLIT) if a.period == "fit" else (SPLIT, TEST_END)
    why = defaultdict(int)
    strata = defaultdict(list)
    seen = set()
    for p in sorted(glob.glob(os.path.join(a.list, "markets_*.jsonl"))):
        for line in open(p):
            m = json.loads(line)
            if m["id"] in seen:
                continue
            seen.add(m["id"])
            s, c = ts(m.get("endDate")), ts(m.get("closedTime"))
            if s is None or c is None:
                why["no dates"] += 1
                continue
            if not (lo <= c < hi):
                continue
            if INTRADAY & set(m.get("tags") or []):
                why["intraday series"] += 1
                continue
            if c < s - 7 * DAY:
                why["closed >7 days before scheduled end"] += 1
                continue
            month = datetime.fromtimestamp(c, timezone.utc).strftime("%Y-%m")
            if not (m_lo <= month <= m_hi):
                continue
            strata[(month, category(m.get("tags")))].append(m)
    picked, counts = {}, {}
    for key in sorted(strata):
        ms = sorted(strata[key], key=lambda m: m["id"])
        random.Random(f"{SEED}|{key[0]}|{key[1]}").shuffle(ms)  # one generator a stratum: subsets draw the same
        per_event, out = defaultdict(int), []
        for m in ms:
            ev = m.get("event_id") or m["id"]
            if per_event[ev] >= 2:
                continue
            per_event[ev] += 1
            out.append(m)
            if len(out) >= quota:
                break
        picked[key] = out
        counts["|".join(key)] = {"frame": len(strata[key]), "sampled": len(out)}
    rows = []
    rank = 0
    while True:
        added = False
        for key in sorted(picked):
            if rank < len(picked[key]):
                m = picked[key][rank]
                rows.append({"id": m["id"], "conditionId": m["conditionId"], "tokens": m["clobTokenIds"],
                             "outcomes": m["outcomes"], "S": ts(m["endDate"]), "closed": ts(m["closedTime"]),
                             "month": key[0], "cat": key[1], "event_id": m.get("event_id"), "rank": rank})
                added = True
        if not added:
            break
        rank += 1
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    json.dump({"period": a.period, "quota": quota, "left_out": why, "strata": counts},
              open(a.out + ".counts.json", "w"), indent=1)
    print(a.period, "sampled", len(rows), "strata", len(picked), "left out", dict(why))


if __name__ == "__main__":
    main()
