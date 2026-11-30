"""Draw the study's sample from the listing (PLAN.md section 2). Reads no prices.

    python -I sample_markets.py --list <listing folder> --out <scratch>/sample.csv --counts <scratch>/universe.json

Keeps binary order-book markets with lifetime volume >= $10,000 that resolved cleanly, scheduled to end
2023-01-01 to 2026-11-25, and that were trading at one of the study's moments (30 days before the scheduled end,
or any time in its last 14 days). Then at most 10 markets an event and 120 a scheduled-end month (fit) or 400 a month
(test), at random (seed 20261130). Writes the sample and the universe's counts by month, period and category.
"""
import argparse
import csv
import glob
import json
import os
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAY, FIT_END, HOUR, SEED, STUDY_END, STUDY_START, category, fee_rate, ts, winner  # noqa: E402

COLS = ["id", "event_id", "period", "month", "E", "start", "closed", "volume", "category", "fee_rate", "yes_token",
        "no_token", "yes_name", "win_yes", "neg_risk", "question"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--counts", required=True)
    ap.add_argument("--fit-cap", type=int, default=120)
    ap.add_argument("--test-cap", type=int, default=400)
    a = ap.parse_args()
    seen, rows = set(), []
    drop = Counter()
    for path in sorted(glob.glob(os.path.join(a.list, "markets_*.jsonl"))):
        for line in open(path):
            m = json.loads(line)
            if m["id"] in seen:
                drop["duplicate"] += 1
                continue
            seen.add(m["id"])
            try:
                outs = json.loads(m.get("outcomes") or "[]")
                toks = json.loads(m.get("clobTokenIds") or "[]")
            except ValueError:
                drop["bad json"] += 1
                continue
            if len(outs) != 2 or len(toks) != 2:
                drop["not binary / no order book"] += 1
                continue
            E, start, closed = ts(m.get("endDate")), ts(m.get("startDate")), ts(m.get("closedTime"))
            if E is None or closed is None:
                drop["no end or close time"] += 1
                continue
            if not (STUDY_START <= E < STUDY_END):
                drop["outside dates"] += 1
                continue
            if (m.get("volumeNum") or 0) < 10000:
                drop["volume under 10k"] += 1
                continue
            w = winner(m.get("outcomePrices"))
            if w is None:
                drop["not a clean 0/1 resolution"] += 1
                continue
            start = start if start is not None else ts(m.get("createdAt"))
            last = closed - HOUR
            ok = last > E - 14 * DAY or (start is not None and start <= E - 30 * DAY and last > E - 30 * DAY)
            if not ok:
                drop["closed before every moment"] += 1
                continue
            d = datetime.fromtimestamp(E, tz=timezone.utc)
            rows.append({
                "id": m["id"], "event_id": m.get("event_id") or "m" + m["id"],
                "period": "fit" if E < FIT_END else "test", "month": f"{d:%Y-%m}", "E": int(E),
                "start": int(start) if start else "", "closed": int(closed), "volume": round(m["volumeNum"], 2),
                "category": category(m.get("tags"), m.get("category")), "fee_rate": fee_rate(m.get("tags")),
                "yes_token": toks[0], "no_token": toks[1], "yes_name": outs[0][:60], "win_yes": int(w == 0),
                "neg_risk": int(bool(m.get("negRisk"))), "question": (m.get("question") or "")[:160]})
    rows.sort(key=lambda r: int(r["id"]))
    universe = {"kept": len(rows), "dropped": dict(drop),
                "by_period_category": Counter(f"{r['period']} {r['category']}" for r in rows),
                "by_month": Counter(r["month"] for r in rows)}
    # one seeded generator per event and per month, so a month's draw doesn't depend on the rest of the listing
    by_event = defaultdict(list)
    for r in rows:
        by_event[r["event_id"]].append(r)
    capped = []
    for e in sorted(by_event):
        ms = by_event[e]
        capped += random.Random(f"{SEED}-event-{e}").sample(ms, 10) if len(ms) > 10 else ms
    by_month = defaultdict(list)
    for r in capped:
        by_month[r["month"]].append(r)
    sample = []
    for mth in sorted(by_month):
        ms = sorted(by_month[mth], key=lambda r: int(r["id"]))
        cap = a.fit_cap if ms[0]["period"] == "fit" else a.test_cap
        sample += random.Random(f"{SEED}-month-{mth}").sample(ms, cap) if len(ms) > cap else ms
    sample.sort(key=lambda r: (r["period"] != "fit", r["E"], int(r["id"])))
    universe["after_event_cap"] = len(capped)
    universe["sample"] = len(sample)
    universe["sample_by_period_category"] = Counter(f"{r['period']} {r['category']}" for r in sample)
    universe["sample_by_month"] = Counter(r["month"] for r in sample)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(sample)
    json.dump(universe, open(a.counts, "w"), indent=1, sort_keys=True)
    print("kept", len(rows), "after event cap", len(capped), "sample", len(sample))
    print("dropped", dict(drop))


if __name__ == "__main__":
    main()
