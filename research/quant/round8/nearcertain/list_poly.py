"""List resolved two-outcome Polymarket markets with lifetime volume >= $10,000, one scheduled-end day at a time.

    python -I list_poly.py --out <empty scratch folder> --start 2024-01-01 --end 2026-11-25

Public Gamma API, no key. Keeps titles, dates, volume, tags, token ids, fee schedule; drops every price field on
receipt (the final outcomePrices go to <out>/sealed_outcomes.jsonl, read only by the scorer; bestBid, bestAsk,
lastTradePrice, spread and price changes are never kept). Applies the filters in common.py before anything is
written: pump.fun and memecoins, small-cap crypto, and AI-model markets. The API refuses offsets past 2,000, so a
crowded day is split by volume. Resumes from <out>/done_days.txt.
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
        "feeType", "sportsMarketType", "gameStartTime", "umaEndDate", "umaResolutionStatus", "closed",
        "enableOrderBook", "automaticallyResolved"]


def slim(m):
    out = {k: m.get(k) for k in KEEP}
    ev = (m.get("events") or [{}])[0]
    out["event_id"] = ev.get("id")
    out["event_slug"] = ev.get("slug")
    out["event_title"] = (ev.get("title") or "")[:200]
    out["event_start"] = ev.get("startTime") or ev.get("startDate")
    out["event_end"] = ev.get("endDate")
    out["tags"] = [t.get("label") for t in (m.get("tags") or []) if t.get("label")]
    out["question"] = (out["question"] or "")[:300]
    out["description"] = (m.get("description") or "")[:600]
    for k in ("outcomes", "clobTokenIds"):
        if isinstance(out[k], str):
            try:
                out[k] = json.loads(out[k])
            except ValueError:
                out[k] = None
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
    ap.add_argument("--sleep", type=float, default=0.9)
    ap.add_argument("--max-seconds", type=float, default=1e9)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    done_path = os.path.join(a.out, "done_days.txt")
    done = set(open(done_path).read().split()) if os.path.exists(done_path) else set()
    cl = Client(a.sleep)
    t_start = datetime.now().timestamp()
    d, last = date.fromisoformat(a.start), date.fromisoformat(a.end)
    kept = dropped = other = 0
    while d <= last:
        if datetime.now().timestamp() - t_start > a.max_seconds:
            print("time budget reached at", d, flush=True)
            break
        if d.isoformat() in done:
            d += timedelta(days=1)
            continue
        d0 = datetime(d.year, d.month, d.day)
        d1 = d0 + timedelta(days=1) - timedelta(seconds=1)
        base = {"limit": 100, "end_date_min": d0.isoformat() + "Z", "end_date_max": d1.isoformat() + "Z",
                "include_tag": "true", "closed": "true"}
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
                                                       " ".join(row["tags"]), row["groupItemTitle"], row["slug"],
                                                       row["event_slug"]))
                if blinded_out(text, "Crypto" in row["tags"]):
                    dropped += 1
                    continue
                if not isinstance(row["outcomes"], list) or len(row["outcomes"]) != 2 \
                        or not isinstance(row["clobTokenIds"], list) or len(row["clobTokenIds"]) != 2:
                    other += 1
                    continue
                kept += 1
                f.write(json.dumps(row) + "\n")
                g.write(json.dumps({"id": m.get("id"), "outcomePrices": m.get("outcomePrices")}) + "\n")
        with open(done_path, "a") as f:
            f.write(d.isoformat() + "\n")
        if d.day == 1:
            print(d, "kept", kept, "dropped", dropped, "not binary", other, "requests", cl.n, flush=True)
        d += timedelta(days=1)
    print("done, requests", cl.n, "kept", kept, "dropped", dropped, "not binary", other, flush=True)


if __name__ == "__main__":
    main()
