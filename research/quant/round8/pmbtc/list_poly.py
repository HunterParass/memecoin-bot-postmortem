"""List Polymarket's fixed-expiry BTC threshold markets (public Gamma API, no key) into an empty scratch folder.

    python -I list_poly.py --out <empty scratch folder>

Series read (PLAN.md section 3): 45 "Bitcoin above ___ on <date>?" (weekly from Jan 2025, daily from Sep 2025),
10147 (the one monthly "Bitcoin above... on July 31?") and 41 "Bitcoin Up or Down on <date>?" (daily, opens 48 h
before). Keeps titles, rules text, dates, volume, token ids and the fee schedule; every price field is dropped on
receipt. Each closed market's final outcomePrices goes to <out>/sealed_outcomes.jsonl, which nothing reads before
scoring. The blinding filter and the model-name filter run before anything is written or shown.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GAMMA, Client, blinded_out, names_model, ts  # noqa: E402

SERIES = {45: "above", 10147: "above", 41: "updown"}
FRAME_START = ts("2025-01-01T00:00:00Z")
FRAME_END = ts("2026-12-01T00:00:00Z")
KEEP = ["id", "question", "conditionId", "slug", "endDate", "startDate", "closedTime", "createdAt", "outcomes",
        "volumeNum", "clobTokenIds", "groupItemTitle", "feesEnabled", "feeSchedule", "feeType", "resolutionSource",
        "umaResolutionStatus", "closed", "negRisk", "orderPriceMinTickSize"]
ABOVE = re.compile(r"Will the price of Bitcoin be above \$([\d,]+(?:\.\d+)?)(k?) on ", re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if os.path.exists(a.out) and os.listdir(a.out):
        sys.exit(f"refusing: {a.out} is not empty")
    os.makedirs(a.out, exist_ok=True)
    cl = Client(1.0)
    kept = dropped = 0
    with open(os.path.join(a.out, "markets.jsonl"), "w") as f, \
            open(os.path.join(a.out, "sealed_outcomes.jsonl"), "w") as g:
        for sid, kind in SERIES.items():
            off = 0
            while True:
                evs = cl.get(GAMMA + "/events", {"series_id": sid, "limit": 100, "offset": off, "order": "endDate",
                                                 "ascending": "true"})
                if not evs:
                    break
                for e in evs:
                    end = ts(e.get("endDate"))
                    if end is None or not (FRAME_START <= end < FRAME_END):
                        continue
                    etext = (e.get("title") or "") + " " + (e.get("description") or "")
                    for m in e.get("markets") or []:
                        text = etext + " " + (m.get("question") or "") + " " + (m.get("description") or "")
                        if blinded_out(text) or names_model(text):
                            dropped += 1
                            continue
                        row = {k: m.get(k) for k in KEEP}
                        row["description"] = (m.get("description") or "")[:1500]
                        row.update(kind=kind, series_id=sid, event_id=e.get("id"), event_slug=e.get("slug"),
                                   event_title=(e.get("title") or "")[:200])
                        if kind == "above":
                            mm = ABOVE.search(m.get("question") or "")
                            row["strike"] = (float(mm.group(1).replace(",", "")) * (1000 if mm.group(2) else 1)
                                             if mm else None)
                        kept += 1
                        f.write(json.dumps(row) + "\n")
                        if m.get("closed"):
                            g.write(json.dumps({"id": m.get("id"), "outcomes": m.get("outcomes"),
                                                "outcomePrices": m.get("outcomePrices"),
                                                "umaResolutionStatus": m.get("umaResolutionStatus")}) + "\n")
                off += 100
                if len(evs) < 100:
                    break
            print("series", sid, "kept so far", kept, "dropped", dropped, "requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
