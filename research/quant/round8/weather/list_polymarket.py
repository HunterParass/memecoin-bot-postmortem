"""List Polymarket's daily highest-temperature events for US cities (public Gamma API, no key). Prices dropped.

    python -I list_polymarket.py --out <empty scratch folder>

Step 1: find each US city's "<city>-daily-weather" series through the public search. Step 2: page through the
series' closed events. Saves only structure: event slug and dates, each market's question, bracket label,
YES token id, resolution source text and whether it resolved YES (outcomePrices after resolution are the result,
not a trading price). Bid, ask and last-trade fields are not kept. One request about every 1.5 s.
"""
import argparse
import json
import os
import time

import httpx

G = "https://gamma-api.polymarket.com"
CITIES = ["nyc", "chicago", "miami", "dallas", "atlanta", "seattle", "los-angeles", "denver", "austin", "houston",
          "phoenix", "boston", "san-francisco", "philadelphia", "washington-dc", "las-vegas", "toronto"]


def get(c, path, params):
    for attempt in range(6):
        try:
            r = c.get(G + path, params=params)
        except httpx.HTTPError:
            time.sleep(10 * (attempt + 1))
            continue
        time.sleep(1.5)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            time.sleep(20 * (attempt + 1))
            continue
        return None
    return None


def slim_event(e):
    ms = []
    for m in e.get("markets") or []:
        try:
            toks = json.loads(m.get("clobTokenIds") or "[]")
            outs = json.loads(m.get("outcomePrices") or "[]")
        except ValueError:
            toks, outs = [], []
        ms.append({"id": m.get("id"), "question": m.get("question"), "label": m.get("groupItemTitle"),
                   "yes_token": toks[0] if toks else None, "closed": m.get("closed"),
                   "resolved_yes": (outs[0] == "1") if m.get("umaResolutionStatus") == "resolved" and outs else None,
                   "uma": m.get("umaResolutionStatus"), "volume": m.get("volumeNum"),
                   "created": m.get("createdAt"), "closed_time": m.get("closedTime")})
    return {"slug": e.get("slug"), "title": e.get("title"), "start": e.get("startDate"), "end": e.get("endDate"),
            "series": [s.get("slug") for s in e.get("series") or []], "resolution": (e.get("resolutionSource") or ""),
            "description": (e.get("description") or "")[:600], "volume": e.get("volume"), "markets": ms}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    c = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
    found = {}
    for city in CITIES:
        j = get(c, "/series", {"slug": f"{city}-daily-weather"})
        if j:
            found[city] = j[0]["id"]
    print("series", found, flush=True)
    path = os.path.join(a.out, "events.jsonl")
    with open(path, "w") as f:
        for city, sid in found.items():
            off, n = 0, 0
            while True:
                j = get(c, "/events", {"series_id": sid, "closed": "true", "limit": 100, "offset": off,
                                       "order": "endDate", "ascending": "true"})
                if not j:
                    break
                for e in j:
                    r = slim_event(e)
                    r["city"] = city
                    f.write(json.dumps(r) + "\n")
                n += len(j)
                if len(j) < 100:
                    break
                off += 100
            print(city, n, flush=True)


if __name__ == "__main__":
    main()
