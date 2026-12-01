"""Fetch the 1-minute mids around each copy signal, and at the random-time null's moments (PLAN.md sections 4, 7).

    python -I fetch_prices.py --signals <signals.csv> --out <empty scratch folder> --period fit
    python -I fetch_prices.py --signals <signals.csv> --out <same folder> --period test
    python -I fetch_prices.py --signals <signals.csv> --markets <markets.jsonl> --out <same folder> --null

Main: one request per distinct (token, signal time): [t - 180 s, t + 4,260 s] at one point a minute, enough for
the pre-signal mid, t + 1 minute and t + 1 hour. Writes prices.jsonl. --null: for every test-period signal, a time
drawn uniformly between the market's start and the earlier of its close - 1 hour and the cutoff (seeded), and
[u, u + 660 s] around it; writes null_prices.jsonl. Resumable.
"""
import argparse
import csv
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import common  # noqa: E402
import net  # noqa: E402

CLOB = "https://clob.polymarket.com/prices-history"


def ts(s):
    from datetime import datetime, timezone
    if not s:
        return None
    s = str(s).strip().replace(" ", "T")
    s = s[:-1] + "+00:00" if s.endswith("Z") else (s + ":00" if s.endswith("+00") else s)
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def null_time(row, mk):
    """The random-time null's moment for one signal, or None (seeded by the signal's identity)."""
    s = ts(mk.get("acceptingOrdersTimestamp")) or ts(mk.get("startDate")) or ts(mk.get("createdAt"))
    c = ts(mk.get("closedTime"))
    e = min(c - 3600 if c else common.CUTOFF, common.CUTOFF)
    if not s or e <= s:
        return None
    rng = random.Random(f"{common.SEED}|{row['set']}|{row['wallet']}|{row['token_id']}|{row['t']}")
    return int(s + rng.random() * (e - s))


def fetch(tok, a, b):
    d = net.get(CLOB, {"market": tok, "startTs": a, "endTs": b, "fidelity": 1})
    return [[int(x["t"]), float(x["p"])] for x in (d.get("history") or [])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--signals", required=True)
    ap.add_argument("--markets")
    ap.add_argument("--out", required=True)
    ap.add_argument("--period", choices=("fit", "test"))
    ap.add_argument("--null", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows = list(csv.DictReader(open(a.signals)))
    fn = os.path.join(a.out, "null_prices.jsonl" if a.null else "prices.jsonl")
    done = set()
    if os.path.exists(fn):
        for x in open(fn):
            try:
                done.add(json.loads(x)["key"])
            except (ValueError, KeyError):
                pass
    jobs = []
    if a.null:
        mk = {m["conditionId"]: m for m in map(json.loads, open(a.markets))}
        seen = set()
        for r in rows:
            if r["period"] != "test" or r["condition_id"] not in mk:
                continue
            key = f"{r['set']}|{r['wallet']}|{r['token_id']}|{r['t']}"
            u = null_time(r, mk[r["condition_id"]])
            if u is None or key in done or key in seen:
                continue
            seen.add(key)
            jobs.append((key, r["token_id"], u, u, u + 660))
    else:
        seen = set()
        for r in rows:
            if r["period"] != a.period:
                continue
            key = f"{r['token_id']}|{r['t']}"
            if key in done or key in seen:
                continue
            seen.add(key)
            t = int(r["t"])
            jobs.append((key, r["token_id"], t, t - 180, t + 4260))
    print(f"{len(done)} done, {len(jobs)} to fetch")
    t0 = time.time()
    with open(fn, "a") as f:
        for i, (key, tok, t, lo, hi) in enumerate(jobs):
            try:
                pts = fetch(tok, lo, hi)
            except RuntimeError as e:
                print("skip", key[:30], str(e)[:100])
                continue
            f.write(json.dumps({"key": key, "t": t, "pts": pts}, separators=(",", ":")) + "\n")
            if (i + 1) % 250 == 0:
                f.flush()
                print(f"{i + 1}/{len(jobs)} ({time.time() - t0:.0f}s)")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
