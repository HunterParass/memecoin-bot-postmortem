"""List Polymarket markets with lifetime volume >= $10,000, one scheduled-end day at a time (public Gamma API).

    python -I list_poly.py --out <empty scratch folder> --start 2024-01-01 --end 2026-11-25        # resolved
    python -I list_poly.py --out <empty scratch folder> --open --start 2026-12-02 --end 2027-01-29  # open now

Keeps titles, rules text (first 1,500 characters), dates, volume, tags, token ids and the fee schedule; drops every
price field on receipt (outcomePrices goes to <out>/sealed_outcomes.jsonl, which matching never reads; bestBid,
bestAsk, lastTradePrice, spread and price changes are not kept). The API refuses offsets past 2,000, so a crowded
day is split by volume. Applies the blinding filter (common.py). Resumes from <out>/done_days.txt.
"""
import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GAMMA, Client, blinded_out  # noqa: E402

KEEP = ["id", "question", "conditionId", "slug", "endDate", "startDate", "closedTime", "createdAt", "outcomes",
        "volumeNum", "clobTokenIds", "negRisk", "negRiskMarketID", "groupItemTitle", "feesEnabled", "feeSchedule",
        "feeType", "holdingRewardsEnabled", "sportsMarketType", "gameStartTime", "umaResolutionStatus",
        "resolutionSource", "closed", "active", "acceptingOrders", "orderPriceMinTickSize", "enableOrderBook"]


def slim(m):
    out = {k: m.get(k) for k in KEEP}
    ev = (m.get("events") or [{}])[0]
    out["event_id"] = ev.get("id")
    out["event_slug"] = ev.get("slug")
    out["event_title"] = (ev.get("title") or "")[:200]
    out["event_resolution_source"] = ev.get("resolutionSource")
    out["event_start"] = ev.get("startTime") or ev.get("startDate")
    out["tags"] = [t.get("label") for t in (m.get("tags") or []) if t.get("label")]
    out["question"] = (out["question"] or "")[:300]
    out["description"] = (m.get("description") or "")[:1500]
    return out


def band(cl, base, vmin, vmax):
    rows, off, n = [], 0, 0
    while True:
        params = dict(base, offset=off, volume_num_min=vmin)
        if vmax is not None:
            params["volume_num_max"] = vmax
        page = cl.get(GAMMA + "/markets", params)
        if page is None:
            page = []
        n += 1
        rows += page
        off += 100
        if len(page) < 100:
            return rows, n
        if off > 2000:
            mid = (vmin * (vmax if vmax is not None else vmin * 1000)) ** 0.5
            lo, n1 = band(cl, base, vmin, mid)
            hi, n2 = band(cl, base, mid, vmax)
            return lo + hi, n + n1 + n2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2026-11-25")
    ap.add_argument("--vmin", type=float, default=10000)
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--sleep", type=float, default=0.9)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    done_path = os.path.join(a.out, "done_days.txt")
    done = set(open(done_path).read().split()) if os.path.exists(done_path) else set()
    cl = Client(a.sleep)
    d, last = date.fromisoformat(a.start), date.fromisoformat(a.end)
    kept = dropped = 0
    while d <= last:
        if d.isoformat() in done:
            d += timedelta(days=1)
            continue
        d0 = datetime(d.year, d.month, d.day)
        d1 = d0 + timedelta(days=1) - timedelta(seconds=1)
        base = {"limit": 100, "end_date_min": d0.isoformat() + "Z", "end_date_max": d1.isoformat() + "Z",
                "include_tag": "true"}
        base.update({"closed": "false", "active": "true"} if a.open else {"closed": "true"})
        raw, n = band(cl, base, a.vmin, None)
        seen = set()
        with open(os.path.join(a.out, f"markets_{d:%Y-%m}.jsonl"), "a") as f, \
                open(os.path.join(a.out, "sealed_outcomes.jsonl"), "a") as g:
            for m in raw:
                if m.get("id") in seen:
                    continue
                seen.add(m.get("id"))
                row = slim(m)
                text = " ".join(str(x or "") for x in (row["question"], row["event_title"], row["description"],
                                                       " ".join(row["tags"]), row["groupItemTitle"]))
                if blinded_out(text, "Crypto" in row["tags"]):
                    dropped += 1
                    continue
                kept += 1
                f.write(json.dumps(row) + "\n")
                if not a.open:  # an open market's outcomePrices are live prices: never kept
                    g.write(json.dumps({"id": m.get("id"), "outcomePrices": m.get("outcomePrices")}) + "\n")
        with open(done_path, "a") as f:
            f.write(d.isoformat() + "\n")
        if d.day == 1 or a.open:
            print(d, "kept", kept, "dropped", dropped, "requests", cl.n, flush=True)
        d += timedelta(days=1)
    print("done, requests", cl.n, "kept", kept, "dropped", dropped, flush=True)


if __name__ == "__main__":
    main()
