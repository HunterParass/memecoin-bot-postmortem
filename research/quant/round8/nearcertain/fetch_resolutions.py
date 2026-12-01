"""Resolution state of the sampled Polymarket markets: payouts, disputes, settlement time (PLAN.md section 4).

    python -I fetch_resolutions.py --sample <scratch>/sample_fit.jsonl --out <empty scratch folder>

Public Data API v2 `/v2/resolutions?condition=` (no key), 20 markets a request. Keeps status, was_disputed, the
settled price or payouts, and the last update time. Writes <out>/resolutions.jsonl; resumes.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, Client  # noqa: E402

KEEP = ["condition_id", "status", "was_disputed", "extended_review", "price", "payouts", "last_update_timestamp",
        "market_type", "reporter"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True, nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "resolutions.jsonl")
    have = {json.loads(x)["asked"] for x in open(path)} if os.path.exists(path) else set()
    conds = []
    for s in a.sample:
        conds += [json.loads(x)["conditionId"] for x in open(s)]
    conds = [c for c in dict.fromkeys(conds) if c not in have]
    cl = Client(1.0)
    for i in range(0, len(conds), 20):
        chunk = conds[i:i + 20]
        j = cl.get(DATA + "/v2/resolutions", {"condition": ",".join(chunk)})
        rows = (j or {}).get("data") or []
        by = {}
        for r in rows:
            by.setdefault((r.get("condition_id") or "").lower(), []).append({k: r.get(k) for k in KEEP})
        with open(path, "a") as f:
            for c in chunk:
                f.write(json.dumps({"asked": c, "rows": by.get(c.lower(), []), "ok": j is not None}) + "\n")
        if i % 1000 == 0:
            print("resolutions", i, len(conds), flush=True)
    print("done, requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
