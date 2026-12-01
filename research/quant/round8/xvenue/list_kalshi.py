"""List the Kalshi frame (PLAN.md section 3): series, then each series' markets, keeping no price field.

    python -I list_kalshi.py --series <folder with series_vol.json> --out <empty scratch folder>

series_vol.json is `GET /series?include_volume=true` saved as is. Writes <out>/markets.jsonl (metadata only: titles,
rules, dates, volume) and <out>/sealed_outcomes.jsonl (result, settlement value; never read by matching). Every
price or quote field (last price, bids, asks, previous prices) is dropped on receipt. One request at a time,
--sleep seconds apart; resumes from <out>/series_done.txt.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FRAME_END, FRAME_START, KALSHI, Client, blinded_out, ts  # noqa: E402

GAME_SERIES = {"KXNFLGAME", "KXNBAGAME", "KXMLBGAME", "KXNHLGAME", "KXNCAAFGAME", "KXNCAAMBGAME", "KXWNBAGAME",
               "KXEPLGAME", "KXUCLGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME", "KXLIGUE1GAME",
               "KXMLSGAME", "KXWCGAME", "KXATPMATCH", "KXWTAMATCH", "KXUFCFIGHT"}
META = ["ticker", "event_ticker", "title", "subtitle", "yes_sub_title", "no_sub_title", "market_type", "strike_type",
        "floor_strike", "cap_strike", "custom_strike", "open_time", "close_time", "expected_expiration_time",
        "latest_expiration_time", "occurrence_datetime", "settlement_ts", "can_close_early", "created_time", "status",
        "volume_fp", "mve_collection_ticker"]
SEALED = ["result", "settlement_value_dollars", "settlement_value", "expiration_value"]


def frame(series):
    out = []
    for s in series:
        if s.get("frequency") in ("hourly", "fifteen_min"):
            continue
        if float(s.get("volume_fp") or 0) < 1000000:  # amended from 100,000 (PLAN.md section 12)
            continue
        if s.get("category") == "Sports":
            if s["ticker"] not in GAME_SERIES and s.get("frequency") not in ("annual", "one_off"):
                continue
        out.append(s)
    return out


def keep(m, s):
    """Frame rules for one market; returns 'hist', 'open' or None."""
    if m.get("market_type") != "binary" or m.get("mve_collection_ticker"):
        return None
    if float(m.get("volume_fp") or 0) < 10000:
        return None
    text = " ".join(str(x or "") for x in (s.get("title"), " ".join(s.get("tags") or []), m.get("title"),
                                            m.get("subtitle"), m.get("yes_sub_title"), m.get("rules_primary")))
    if blinded_out(text, s.get("category") == "Crypto"):
        return None
    if m.get("status") in ("active", "open", "initialized", "unopened"):
        return "open"
    c = ts(m.get("close_time"))
    if c is not None and FRAME_START <= c < FRAME_END:
        return "hist"
    return None


def write_meta(f, m, s, k, src):
    meta = {x: m.get(x) for x in META}
    meta["rules_primary"] = (m.get("rules_primary") or "")[:1500]
    meta["rules_secondary"] = (m.get("rules_secondary") or "")[:800]
    meta.update(series=s["ticker"], category=s.get("category"), series_title=s.get("title"),
                frequency=s.get("frequency"), settlement_sources=s.get("settlement_sources"),
                fee_type=s.get("fee_type"), fee_multiplier=s.get("fee_multiplier"), kind=k, source=src)
    f.write(json.dumps(meta) + "\n")


def open_bulk(a, frame_series):
    """Every open, non-combination Kalshi market (one pass over /markets?status=open), kept when its series is in the
    frame; metadata only, no outcome file (nothing has resolved)."""
    cl = Client(a.sleep)
    cur, n = None, 0
    with open(os.path.join(a.out, "markets.jsonl"), "w") as f:
        for _ in range(2000):
            p = {"status": "open", "mve_filter": "exclude", "limit": 1000}
            if cur:
                p["cursor"] = cur
            j = cl.get(KALSHI + "/markets", p)
            if not j:
                break
            for m in j.get("markets", []):
                s = frame_series.get((m.get("event_ticker") or "").split("-")[0])
                if s and keep(m, s) == "open":
                    write_meta(f, m, s, "open", "live")
                    n += 1
            cur = j.get("cursor")
            if not cur or not j.get("markets"):
                break
    print("open markets kept", n, "requests", cl.n, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sleep", type=float, default=0.9)
    ap.add_argument("--max-seconds", type=float, default=1e9, help="stop after this long (run in chunks)")
    ap.add_argument("--open-bulk", action="store_true", help="today's open markets of the frame, for the snapshot")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    allser = json.load(open(os.path.join(a.series, "series_vol.json")))["series"]
    picked = sorted(frame(allser), key=lambda s: -float(s["volume_fp"]))
    if a.open_bulk:
        return open_bulk(a, {s["ticker"]: s for s in picked})
    print("series in frame", len(picked), flush=True)
    dpath = os.path.join(a.out, "series_done.txt")
    done = set(open(dpath).read().split()) if os.path.exists(dpath) else set()
    cl = Client(a.sleep)
    t_start = time.time()
    for i, s in enumerate(picked):
        if time.time() - t_start > a.max_seconds:
            print("chunk time reached; rerun to resume", flush=True)
            break
        if s["ticker"] in done:
            continue
        rows = []
        for path, src in (("/historical/markets", "hist"), ("/markets", "live")):
            cur = None
            for _ in range(60):
                p = {"series_ticker": s["ticker"], "limit": 1000}
                if cur:
                    p["cursor"] = cur
                j = cl.get(KALSHI + path, p, sleep=5.2 if src == "hist" else None)
                if not j:
                    break
                for m in j.get("markets", []):
                    k = keep(m, s)
                    if k:
                        rows.append((k, src, m))
                cur = j.get("cursor")
                if not cur or not j.get("markets"):
                    break
        with open(os.path.join(a.out, "markets.jsonl"), "a") as f, \
                open(os.path.join(a.out, "sealed_outcomes.jsonl"), "a") as g:
            for k, src, m in rows:
                meta = {x: m.get(x) for x in META}
                meta["rules_primary"] = (m.get("rules_primary") or "")[:1500]
                meta["rules_secondary"] = (m.get("rules_secondary") or "")[:800]
                meta.update(series=s["ticker"], category=s.get("category"), series_title=s.get("title"),
                            frequency=s.get("frequency"), settlement_sources=s.get("settlement_sources"),
                            fee_type=s.get("fee_type"), fee_multiplier=s.get("fee_multiplier"), kind=k, source=src)
                f.write(json.dumps(meta) + "\n")
                g.write(json.dumps({"ticker": m.get("ticker"), **{x: m.get(x) for x in SEALED}}) + "\n")
        with open(dpath, "a") as f:
            f.write(s["ticker"] + "\n")
        if i % 50 == 0:
            print("series", i, len(picked), "requests", cl.n, "kept", len(rows), flush=True)
    print("done, requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
