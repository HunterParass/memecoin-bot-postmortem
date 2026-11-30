"""Step 2: download daily klines for every eligible USDT pair (public, keyless, ~1 request a second).

  python -I fetch_klines.py plan        # print counts only (no prices): universe, exclusions, blinding, sources
  python -I fetch_klines.py daily       # 1d klines: API for pairs exchangeInfo knows, monthly zips for the rest
  python -I fetch_klines.py crosscheck  # one month of zips for 20 random pairs the API also serves
  python -I fetch_klines.py firstdays   # first day of every other-quote pair of the same base (listing dates)
  python -I fetch_klines.py hourly      # 1h klines: BTCUSDT 2017-12..2026-11, and each new listing's first 2 days

Each source goes in its own folder under SCRATCH: api_klines_1d/, vision_monthly_1d/, vision_crosscheck/,
api_firstdays/, api_klines_1h/, vision_monthly_1h/. Resumable: files already on disk are skipped.
"""
import json
import random
import sys
from datetime import datetime, timezone

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import API, SCRATCH, VISION, get  # noqa: E402
from universe import base_of, blinded, exclusion_reason, load_listing  # noqa: E402

START_MS = int(datetime(2017, 7, 1, tzinfo=timezone.utc).timestamp() * 1000)
END_MS = int(datetime(2026, 11, 30, tzinfo=timezone.utc).timestamp() * 1000)  # candles opening before this
DAY_MS = 86_400_000


def first_day(sym, s3, ei_map):
    """The pair's first Binance day from file names only (no price): monthly files, or daily names in Oct 2026."""
    r = s3.get(sym)
    if r and r["months"]:
        if r["months"][0] < "2026-10":
            return r["months"][0] + "-01"  # upper bound is enough: anything before October 2026 passes
        return r.get("first_daily_file")
    return None  # no monthly file: listed in November 2026 or never traded: excluded


def universe():
    sym, ei = load_listing()
    ei_map = {x["symbol"]: x for x in ei["symbols"]}
    s3 = sym["usdt"]
    names = sorted(set(s3) | {s for s, x in ei_map.items() if x["quoteAsset"] == "USDT"})
    bases = {base_of(s, ei_map) for s in names}
    rows = []
    for s in names:
        b = base_of(s, ei_map)
        fd = first_day(s, s3, ei_map)
        why = exclusion_reason(s, b, bases, ei_map.get(s))
        if why is None and blinded(fd):
            why = "blinded (first day on/after 2026-10-17, or no monthly file)"
        rows.append({"symbol": s, "base": b, "in_api": s in ei_map, "in_s3": s in s3,
                     "status": ei_map.get(s, {}).get("status"), "months": (s3.get(s) or {}).get("months", []),
                     "excluded": why})
    return rows, ei_map


def cmd_plan():
    rows, _ = universe()
    from collections import Counter
    print("USDT pairs (S3 or exchangeInfo):", len(rows))
    print("in S3 monthly:", sum(r["in_s3"] for r in rows), " in exchangeInfo:", sum(r["in_api"] for r in rows),
          " both:", sum(r["in_s3"] and r["in_api"] for r in rows))
    print("exclusions:", Counter(r["excluded"] for r in rows))
    keep = [r for r in rows if not r["excluded"]]
    print("kept:", len(keep), " via API:", sum(r["in_api"] for r in keep),
          " via zips:", sum(not r["in_api"] for r in keep),
          " zip months:", sum(len(r["months"]) for r in keep if not r["in_api"]))
    print("statuses kept:", Counter(r["status"] for r in keep))
    for why in sorted({r["excluded"] for r in rows if r["excluded"]}):
        print(why, ":", " ".join(r["base"] for r in rows if r["excluded"] == why))


def api_daily(sym, out):
    p = out / f"{sym}.json"
    if p.exists():
        return
    allrows, start = [], START_MS
    while True:
        rows = json.loads(get(f"{API}/klines?symbol={sym}&interval=1d&startTime={start}&limit=1000"))
        rows = [r for r in rows if r[0] < END_MS]
        allrows += rows
        if len(rows) < 1000:
            break
        start = rows[-1][0] + DAY_MS
    p.write_text(json.dumps(allrows))


def zips(sym, months, out, interval="1d"):
    d = out / sym
    d.mkdir(parents=True, exist_ok=True)
    for ym in months:
        p = d / f"{ym}.zip"
        if p.exists():
            continue
        b = get(f"{VISION}/data/spot/monthly/klines/{sym}/{interval}/{sym}-{interval}-{ym}.zip", ok404=True)
        p.write_bytes(b if b is not None else b"")


def cmd_daily():
    rows, _ = universe()
    keep = [r for r in rows if not r["excluded"]]
    out_api = SCRATCH / "api_klines_1d"
    out_zip = SCRATCH / "vision_monthly_1d"
    out_api.mkdir(parents=True, exist_ok=True)
    out_zip.mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(keep):
        if r["in_api"]:
            api_daily(r["symbol"], out_api)
        else:
            zips(r["symbol"], r["months"], out_zip)
        if i % 25 == 0:
            print(i, len(keep), r["symbol"], flush=True)
    print("done")


def cmd_crosscheck():
    rows, _ = universe()
    both = [r for r in rows if not r["excluded"] and r["in_api"] and r["months"]]
    rng = random.Random(20261130)
    out = SCRATCH / "vision_crosscheck"
    out.mkdir(parents=True, exist_ok=True)
    picks = rng.sample(both, 20)
    for r in picks:
        zips(r["symbol"], [rng.choice(r["months"])], out)
    (out / "picks.json").write_text(json.dumps([r["symbol"] for r in picks]))
    print("done")


def cmd_firstdays():
    """For each kept base, the first day of every OTHER spot pair with that base (exchangeInfo pairs via the API,
    one 1-candle request each; S3-only pairs via their monthly file names). Only the date is kept."""
    rows, ei_map = universe()
    sym, _ = load_listing()
    keep_bases = {r["base"] for r in rows if not r["excluded"]}
    out = SCRATCH / "api_firstdays"
    out.mkdir(parents=True, exist_ok=True)
    p = out / "firstdays.json"
    res = json.loads(p.read_text()) if p.exists() else {}
    others = [s for s, x in ei_map.items() if x["baseAsset"] in keep_bases and x["quoteAsset"] != "USDT"]
    for i, s in enumerate(sorted(others)):
        if s in res:
            continue
        rr = json.loads(get(f"{API}/klines?symbol={s}&interval=1d&startTime=0&limit=1", ok404=True) or b"[]")
        res[s] = {"base": ei_map[s]["baseAsset"], "quote": ei_map[s]["quoteAsset"],
                  "first": datetime.fromtimestamp(rr[0][0] / 1000, timezone.utc).date().isoformat() if rr else None}
        if i % 50 == 0:
            p.write_text(json.dumps(res))
            print(i, len(others), s, flush=True)
    # S3-only symbols (not in exchangeInfo): base unknown, recorded with their first month for a by-name check
    s3_only = [s for s in sym["all_spot"] if s not in ei_map]
    res["_s3_only"] = s3_only
    p.write_text(json.dumps(res))
    print("done; S3-only spot symbols:", len(s3_only))


def cmd_hourly():
    out = SCRATCH / "api_klines_1h"
    out.mkdir(parents=True, exist_ok=True)
    p = out / "BTCUSDT.json"
    if not p.exists():
        allrows, start = [], int(datetime(2017, 12, 1, tzinfo=timezone.utc).timestamp() * 1000)
        while True:
            rows = json.loads(get(f"{API}/klines?symbol=BTCUSDT&interval=1h&startTime={start}&limit=1000"))
            rows = [r for r in rows if r[0] < END_MS]
            allrows += rows
            if len(rows) < 1000:
                break
            start = rows[-1][0] + 3_600_000
        p.write_text(json.dumps(allrows))
    # new-listing candidates: written by prepare.py (listings.json: symbol, first day, in_api)
    cands = json.loads((SCRATCH / "work" / "listing_candidates.json").read_text())
    outz = SCRATCH / "vision_monthly_1h"
    outz.mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(cands):
        sym, day = c.get("api_symbol", c["symbol"]), c["first_day"]
        t0 = int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() * 1000)
        q = out / f"{sym}.json"
        if c["in_api"]:
            if not q.exists():
                q.write_text(get(f"{API}/klines?symbol={sym}&interval=1h&startTime={t0}&limit=48").decode())
        else:
            zips(sym, [day[:7]], outz, interval="1h")
        if i % 25 == 0:
            print(i, len(cands), sym, flush=True)
    print("done")


if __name__ == "__main__":
    {"plan": cmd_plan, "daily": cmd_daily, "crosscheck": cmd_crosscheck, "firstdays": cmd_firstdays,
     "hourly": cmd_hourly}[sys.argv[1]]()
