"""List Polymarket's resolved markets, one scheduled-end day at a time (public Gamma API, no key).

For each UTC day D it asks for closed markets with lifetime volume >= --vmin whose scheduled end date falls in
[D, D+1) and that opened at least a day before D (so they ran for a day or more). It keeps only the fields the study
needs (no descriptions or images) and writes one JSON line a market to <out>/markets_YYYY-MM.jsonl. One request at a
time, --sleep seconds apart; it resumes from <out>/done_days.txt.

    python -I list_markets.py --out <empty scratch folder> --start 2023-01-01 --end 2026-11-25
"""
import argparse
import json
import os
import time
from datetime import date, datetime, timedelta

import httpx

API = "https://gamma-api.polymarket.com/markets"
KEEP = ["id", "question", "conditionId", "slug", "endDate", "startDate", "closedTime", "createdAt", "outcomes",
        "outcomePrices", "volumeNum", "clobTokenIds", "negRisk", "negRiskMarketID", "category", "feesEnabled",
        "feeType", "umaResolutionStatus", "automaticallyResolved", "orderPriceMinTickSize", "enableOrderBook",
        "groupItemTitle", "holdingRewardsEnabled"]


def slim(m):
    out = {k: m.get(k) for k in KEEP}
    ev = (m.get("events") or [{}])[0]
    out["event_id"] = ev.get("id")
    out["event_slug"] = ev.get("slug")
    out["event_title"] = (ev.get("title") or "")[:200]
    out["tags"] = [t.get("label") for t in (m.get("tags") or []) if t.get("label")]
    out["question"] = (out["question"] or "")[:300]
    return out


def get(client, params, sleep):
    for attempt in range(8):
        try:
            r = client.get(API, params=params)
            if r.status_code == 200:
                return r.json()
            wait = 30 * (attempt + 1) if r.status_code == 429 else 10 * (attempt + 1)
            print("status", r.status_code, "waiting", wait, flush=True)
        except httpx.HTTPError as e:
            wait = 10 * (attempt + 1)
            print("error", type(e).__name__, "waiting", wait, flush=True)
        time.sleep(wait)
    raise SystemExit("gave up on " + json.dumps(params))


def band(client, base, vmin, vmax, sleep):
    """All markets with vmin <= volume < vmax. The API refuses offsets past 2,000, so a crowded band is split in
    two (at the geometric middle of its volume range) and each half listed on its own."""
    rows, off, n = [], 0, 0
    while True:
        params = dict(base, offset=off, volume_num_min=vmin)
        if vmax is not None:
            params["volume_num_max"] = vmax
        page = get(client, params, sleep)
        n += 1
        time.sleep(sleep)
        rows += [slim(m) for m in page]
        off += 100
        if len(page) < 100:
            return rows, n
        if off > 2000:
            mid = (vmin * (vmax if vmax is not None else vmin * 1000)) ** 0.5
            lo, n1 = band(client, base, vmin, mid, sleep)
            hi, n2 = band(client, base, mid, vmax, sleep)
            return lo + hi, n + n1 + n2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", default="2023-01-01")
    ap.add_argument("--end", default="2026-11-25")
    ap.add_argument("--vmin", type=float, default=10000)
    ap.add_argument("--sleep", type=float, default=1.1)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    done_path = os.path.join(a.out, "done_days.txt")
    done = set(open(done_path).read().split()) if os.path.exists(done_path) else set()
    client = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
    d, last = date.fromisoformat(a.start), date.fromisoformat(a.end)
    requests = 0
    while d <= last:
        if d.isoformat() in done:
            d += timedelta(days=1)
            continue
        d0 = datetime(d.year, d.month, d.day)
        d1 = d0 + timedelta(days=1) - timedelta(seconds=1)
        base = {"limit": 100, "closed": "true", "end_date_min": d0.isoformat() + "Z",
                "end_date_max": d1.isoformat() + "Z", "start_date_max": (d0 - timedelta(days=1)).isoformat() + "Z",
                "include_tag": "true"}
        rows, n = band(client, base, a.vmin, None, a.sleep)
        requests += n
        with open(os.path.join(a.out, f"markets_{d:%Y-%m}.jsonl"), "a") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
        with open(done_path, "a") as f:
            f.write(d.isoformat() + "\n")
        if d.day == 1:
            print(d, "markets", len(rows), "requests so far", requests, flush=True)
        d += timedelta(days=1)
    print("done, requests", requests)


if __name__ == "__main__":
    main()
