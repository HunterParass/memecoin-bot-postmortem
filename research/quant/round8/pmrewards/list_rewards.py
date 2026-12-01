"""Part F1/L frame: every market in the CLOB rewards listing, Gamma metadata, blinding filter.

Usage: python -I list_rewards.py --out <empty scratch folder>
Writes <out>/listing_raw.json, <out>/gamma_meta.json, <out>/frame.json (blinded, active today).
"""

import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CLOB, GAMMA, blinded_out, http, load, redact, save  # noqa: E402

TODAY = "2026-12-01"


def listing(out):
    p = os.path.join(out, "listing_raw.json")
    if os.path.exists(p):
        return load(p)
    rows, cur, zero_pages = [], None, 0
    while True:
        params = {"page_size": 500, "order_by": "rate_per_day", "position": "DESC"}
        if cur:
            params["next_cursor"] = cur
        r = http(CLOB + "/rewards/markets/multi", params)
        page = r.get("data") or []
        rows += page
        cur = r.get("next_cursor")
        n_rate = sum(1 for m in page if any((c.get("rate_per_day") or 0) > 0 for c in (m.get("rewards_config") or [])))
        print("listing", len(rows), cur, "with a rate on this page:", n_rate, flush=True)
        # sorted by rate, highest first: two pages in a row with no rate at all end the walk
        zero_pages = zero_pages + 1 if n_rate == 0 else 0
        if not cur or cur == "LTE=" or not page or zero_pages >= 2:
            break
    save(p, rows)
    return rows


def gamma_meta(out, cids):
    p = os.path.join(out, "gamma_meta.json")
    meta = load(p) if os.path.exists(p) else {}
    todo = [c for c in cids if c not in meta]
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        r = http(GAMMA + "/markets", {"condition_ids": chunk, "limit": 100}) or []
        for m in r:
            ev = (m.get("events") or [{}])[0]
            meta[m["conditionId"]] = {
                "slug": m.get("slug"), "question": m.get("question"), "createdAt": m.get("createdAt"),
                "endDate": m.get("endDate"), "tick": m.get("orderPriceMinTickSize"), "negRisk": m.get("negRisk"),
                "clobTokenIds": m.get("clobTokenIds"), "outcomes": m.get("outcomes"), "volumeNum": m.get("volumeNum"),
                "event_title": ev.get("title"), "event_slug": ev.get("slug"), "event_id": ev.get("id"),
                "tags": [t.get("label") for t in (ev.get("tags") or []) if isinstance(t, dict)],
                "category": m.get("category") or ev.get("category"), "feeSchedule": m.get("feeSchedule"),
                "holding": m.get("holdingRewardsEnabled"), "closed": m.get("closed"),
                "sportsMarketType": m.get("sportsMarketType"), "gameStartTime": m.get("gameStartTime"),
            }
        for c in chunk:
            meta.setdefault(c, None)
        if i % 500 == 0:
            print("gamma", i, len(todo), flush=True)
            save(p, meta)
    save(p, meta)
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows = listing(a.out)
    seen, uniq = set(), []
    for m in rows:  # the sort is not stable across pages: keep each market once
        if m["condition_id"] not in seen:
            seen.add(m["condition_id"])
            uniq.append(m)
    print("rows", len(rows), "unique", len(uniq), flush=True)
    active = []
    for m in uniq:
        cfg = [c for c in (m.get("rewards_config") or [])
               if (c.get("start_date") or "") <= TODAY <= (c.get("end_date") or "9999")
               and (c.get("rate_per_day") or 0) > 0]
        if cfg:
            m["rate"] = sum(c["rate_per_day"] for c in cfg)
            m["cfg_start"] = min(c["start_date"] for c in cfg)
            active.append(m)
    print("listed", len(rows), "active today", len(active), flush=True)
    meta = gamma_meta(a.out, [m["condition_id"] for m in active])
    frame, dropped = [], 0
    for m in active:
        g = meta.get(m["condition_id"]) or {}
        text = " | ".join(str(x or "") for x in (m.get("question"), m.get("market_slug"), m.get("event_slug"),
                                                    g.get("event_title"), g.get("slug")))
        if blinded_out(text, g.get("tags") or []):
            dropped += 1
            continue
        frame.append({
            "condition_id": m["condition_id"], "market_id": m.get("market_id"), "event_id": m.get("event_id"),
            "question": redact(m.get("question")), "slug": redact(m.get("market_slug")),
            "event_slug": redact(m.get("event_slug")), "event_title": redact(g.get("event_title")),
            "tags": [redact(t) for t in (g.get("tags") or [])], "category": g.get("category"),
            "rate": m["rate"], "cfg_start": m["cfg_start"], "min_size": m.get("rewards_min_size"),
            "max_spread": m.get("rewards_max_spread"), "created_at": m.get("created_at") or g.get("createdAt"),
            "end_date": m.get("end_date") or g.get("endDate"), "volume_24hr": m.get("volume_24hr"),
            "tokens": m.get("tokens"), "tick": g.get("tick"), "negRisk": g.get("negRisk"), "fee": g.get("feeSchedule"),
            "holding": g.get("holding"), "gamma_found": bool(g), "competitiveness": m.get("market_competitiveness"),
            "sportsMarketType": g.get("sportsMarketType"), "gameStartTime": g.get("gameStartTime"),
        })
    print("blinded out", dropped, "frame", len(frame), "at", dt.datetime.utcnow().isoformat(), flush=True)
    save(os.path.join(a.out, "frame.json"), frame)


if __name__ == "__main__":
    main()
