"""BOOST's rhythm over time, in seconds AND in Solana slots (Nov 6; research/LAUNCHPADS_NOV06.md, section 2).

On Nov 5-6 the buyback agent's buys came ~11 s apart and the last one ~328 s after graduation, against 12 s and ~340 s
on Oct 25-26 (research/BOOST_MONITOR_OCT26.md). This reads one graduation every --every hours since --since from
pump.fun's migration wallet, finds the coin's boost vault and prints, per coin: the agent's buys, the mean gap between
them in seconds and in slots, the first and last buy after graduation, and the chain's milliseconds per slot over the
buyback. If the gap is fixed in slots, the buyback's length in seconds follows Solana's slot time, not a pump.fun
change; if the slots per gap move while the slot time doesn't, pump.fun changed its agent.

Mechanism only (signatures, slots and block times of the boost vault): no prices, no pool reserves, no outcomes.
Read-only, public RPC, at most ~1.7 requests a second.

  python research/boost_rhythm_study.py --since 2026-10-15 --every 8
"""

from __future__ import annotations

import argparse
import calendar
import json
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.constants import SOL_MINT  # noqa: E402
from memebot.data.pool_price import canonical_pool  # noqa: E402
from memebot.strategy.buyback_watch import agent_rhythm, boost_vault, split_sigs  # noqa: E402

MIGRATION_WALLET = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"   # signs pump.fun's MigrateV2 (Oct 26)
RPC = "https://api.mainnet-beta.solana.com"
_last = [0.0]


def call(method: str, params: list, gap: float = 0.8, tries: int = 10):
    err = None
    for i in range(tries):
        wait = gap - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(RPC, data=body, headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.loads(r.read())
        except Exception as e:  # noqa: BLE001  (429s, timeouts: back off and retry)
            err = e
            time.sleep(min(60, 5 * 2 ** i))
            continue
        if "error" in d:
            err = d["error"]
            if "429" not in str(err) and "Too many" not in str(err):
                break   # a real error (e.g. a version the request didn't allow): retrying won't help
            time.sleep(min(60, 5 * 2 ** i))
            continue
        return d.get("result")
    raise RuntimeError(f"{method}: {err}")


def coin_of(tx: dict) -> str | None:
    """The migrated coin: the mint whose canonical PumpSwap pool is one of the transaction's accounts."""
    msg = tx["transaction"]["message"]
    loaded = tx["meta"].get("loadedAddresses") or {}
    keys = set(msg["accountKeys"]) | set(loaded.get("writable") or []) | set(loaded.get("readonly") or [])
    for m in sorted({b["mint"] for b in tx["meta"].get("postTokenBalances") or []} - {SOL_MINT}):
        if canonical_pool(m) in keys:
            return m
    return None


def rhythm(mint: str) -> dict | None:
    sigs = call("getSignaturesForAddress", [boost_vault(canonical_pool(mint)), {"limit": 200}]) or []
    mig, later, failed = split_sigs(sigs)
    if mig is None:
        return None
    buys = [s for s in later if s["blockTime"] in set(agent_rhythm([x["blockTime"] for x in later]))]
    if len(buys) < 5:
        return {"mint": mint, "buys": len(buys)}
    # the agent's chain only: drop a retry that shares a second with a buy (keep the latest per second)
    by_t: dict[int, dict] = {}
    for s in buys:
        by_t[s["blockTime"]] = s
    chain = [by_t[t] for t in agent_rhythm(sorted(by_t))]
    slots = [s["slot"] for s in chain]
    secs = [s["blockTime"] for s in chain]
    n = len(chain)
    return {
        "mint": mint, "t0": mig["blockTime"], "buys": n,
        "gap_s": (secs[-1] - secs[0]) / (n - 1), "gap_slots": (slots[-1] - slots[0]) / (n - 1),
        "ms_per_slot": 1000 * (secs[-1] - secs[0]) / max(1, slots[-1] - slots[0]),
        "first_s": secs[0] - mig["blockTime"], "last_s": secs[-1] - mig["blockTime"],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-10-15", help="UTC, YYYY-MM-DD or YYYY-MM-DDTHH:MM")
    ap.add_argument("--until", default=None, help="UTC, as --since; default: 15 min ago")
    ap.add_argument("--every", type=float, default=8.0, help="hours between sampled graduations")
    ap.add_argument("--out", default=None, help="optional JSON of the rows")
    args = ap.parse_args()
    when = lambda x: calendar.timegm(time.strptime(x, "%Y-%m-%dT%H:%M" if "T" in x else "%Y-%m-%d"))  # noqa: E731
    since = when(args.since)
    picks, before, want = [], None, min(time.time() - 900, when(args.until) if args.until else time.time())
    while True:
        opt = {"limit": 1000, **({"before": before} if before else {})}
        page = call("getSignaturesForAddress", [MIGRATION_WALLET, opt]) or []
        if not page:
            break
        for s in page:
            t = s.get("blockTime")
            if t and s.get("err") is None and t <= want:
                picks.append(s)
                want = t - args.every * 3600
        before = page[-1]["signature"]
        print(f"paged to {time.strftime('%m-%d %H:%M', time.gmtime(page[-1].get('blockTime') or 0))}", flush=True)
        if (page[-1].get("blockTime") or 0) < since:
            break
    picks = [p for p in picks if p["blockTime"] >= since]
    rows = []
    for s in picks:
        tx = call("getTransaction", [s["signature"], {"encoding": "json", "maxSupportedTransactionVersion": 1}])
        mint = coin_of(tx) if tx else None
        # a Mayhem coin's vault is never funded and a non-SOL coin's wrapped-SOL vault doesn't exist: try the
        # wallet's next migrations until one is boosted (at most 4 tries a pick)
        r = rhythm(mint) if mint else None
        tries, b4 = 0, s["signature"]
        while (r is None or r.get("buys", 0) < 5) and tries < 4:
            tries += 1
            nxt = call("getSignaturesForAddress", [MIGRATION_WALLET, {"limit": 3, "before": b4}]) or []
            nxt = [x for x in nxt if x.get("err") is None]
            if not nxt:
                break
            b4 = nxt[0]["signature"]
            tx = call("getTransaction", [b4, {"encoding": "json", "maxSupportedTransactionVersion": 1}])
            mint = coin_of(tx) if tx else None
            r = rhythm(mint) if mint else None
        if r and r.get("buys", 0) >= 5:
            rows.append(r)
            print(f"{time.strftime('%m-%d %H:%M', time.gmtime(r['t0']))} buys {r['buys']:2d} gap {r['gap_s']:5.2f} s"
                  f" = {r['gap_slots']:5.1f} slots x {r['ms_per_slot']:5.1f} ms; first {r['first_s']:3d} s,"
                  f" last {r['last_s']:3d} s", flush=True)
    if args.out:
        Path(args.out).write_text(json.dumps(rows))
    print("\nby UTC day (medians): coins, buys, gap s, gap slots, ms a slot, last buy s")
    days: dict[str, list[dict]] = {}
    for r in rows:
        days.setdefault(time.strftime("%Y-%m-%d", time.gmtime(r["t0"])), []).append(r)
    for d in sorted(days):
        rs = days[d]
        med = lambda k: st.median(x[k] for x in rs)  # noqa: E731
        print(f"{d}: {len(rs)}, {med('buys'):.0f}, {med('gap_s'):.2f}, {med('gap_slots'):.1f}, "
              f"{med('ms_per_slot'):.1f}, {med('last_s'):.0f}")


if __name__ == "__main__":
    main()
