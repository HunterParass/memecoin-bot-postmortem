"""Fetch Gamma's record of every market that has a copy signal: tags, volume, outcome prices, close time.

    python -I fetch_markets.py --signals <signals.csv> --out <empty scratch folder>    # resumable

Writes markets.jsonl (one compact row per market). Twenty markets a request, closed ones first (Gamma hides closed
markets unless asked with closed=true); then the rest without that filter.
"""
import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import net  # noqa: E402

GAMMA = "https://gamma-api.polymarket.com/markets"
KEEP = ("conditionId", "question", "slug", "outcomes", "outcomePrices", "clobTokenIds", "closed", "closedTime",
        "startDate", "endDate", "createdAt", "volumeNum", "umaResolutionStatus", "negRisk", "feesEnabled",
        "feeType", "takerBaseFee", "sportsMarketType", "gameStartTime", "acceptingOrdersTimestamp")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--signals", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    fn = os.path.join(a.out, "markets.jsonl")
    have = set()
    if os.path.exists(fn):
        have = {json.loads(x)["conditionId"] for x in open(fn)}
    conds = sorted({r["condition_id"] for r in csv.DictReader(open(a.signals))} - have)
    print(f"{len(have)} have, {len(conds)} to fetch")
    missing = []
    with open(fn, "a") as f:
        for extra in ({"closed": "true"}, {}):
            todo = conds if extra else missing
            missing = []
            for i in range(0, len(todo), 20):
                chunk = todo[i:i + 20]
                got = net.get(GAMMA, [("condition_ids", c) for c in chunk] + [("include_tag", "true"),
                                                                                 ("limit", 50)] +
                              list(extra.items()))
                seen = set()
                for m in got:
                    if m.get("conditionId") not in chunk or m["conditionId"] in seen:
                        continue
                    seen.add(m["conditionId"])
                    row = {k: m.get(k) for k in KEEP}
                    row["tags"] = [t.get("label") for t in (m.get("tags") or [])]
                    f.write(json.dumps(row, separators=(",", ":")) + "\n")
                missing += [c for c in chunk if c not in seen]
                if (i // 20) % 50 == 0:
                    print(f"{i + len(chunk)}/{len(todo)} (missing so far {len(missing)})")
                    sys.stdout.flush()
            f.flush()
    print("still missing:", len(missing))


if __name__ == "__main__":
    main()
