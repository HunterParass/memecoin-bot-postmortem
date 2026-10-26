"""Calibrate the BOOST buyback monitor (memebot/strategy/buyback_watch.py) on recent graduations, read-only from the
public RPC (Oct 26; research/BOOST_MONITOR_OCT26.md).

pump.fun's migration wallet signs (or joins) nearly every migration: its newest 1,000 transactions are ~26 h of
graduations. For --n of them, evenly spread and at least 15 min old, the coin is found in the migration transaction
and read by the monitor's own probe(), the requests the bot makes. Prints mechanism numbers only (SOL bought, buys,
their times, who signed, how many coins were boosted): no prices, no trading results.

  python research/boost_monitor_calibrate.py --n 100 --out data/buyback_calib.json
"""

from __future__ import annotations

import argparse
import asyncio
import collections
import json
import statistics as st
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.constants import SOL_MINT  # noqa: E402
from memebot.data.pool_price import canonical_pool  # noqa: E402
from memebot.data.solana_rpc import SolanaRpc  # noqa: E402
from memebot.strategy import buyback_watch as bw  # noqa: E402

MIGRATION_WALLET = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"   # signs pump.fun's MigrateV2 (Oct 26)


def coin_of(tx: dict) -> str | None:
    """The migrated coin: the mint in the transaction whose canonical PumpSwap pool is one of its accounts."""
    keys = set(bw._keys(tx))
    for m in sorted({b["mint"] for b in tx["meta"].get("postTokenBalances") or []} - {SOL_MINT}):
        if canonical_pool(m) in keys:
            return m
    return None


def quantiles(xs: list[float]) -> str:
    xs = sorted(xs)
    q = lambda p: xs[min(len(xs) - 1, int(p * len(xs)))]  # noqa: E731
    return f"n {len(xs)}, median {st.median(xs):g}, 5-95% {q(0.05):g}-{q(0.95):g}, min {xs[0]:g}, max {xs[-1]:g}"


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rps", type=float, default=0.8)
    ap.add_argument("--rpc", default="https://api.mainnet-beta.solana.com")
    args = ap.parse_args()
    rpc = SolanaRpc(args.rpc, args.rps, timeout_s=30, max_retries=6)
    rpc.max_retry_wait_s = 20.0
    out = Path(args.out)
    rows = json.loads(out.read_text()) if out.exists() else []
    done = {r["sig"] for r in rows}
    try:
        sigs = await rpc.get_signatures(MIGRATION_WALLET, 1000)
        now = time.time()
        old = [s for s in sigs if s.get("err") is None and s.get("blockTime") and now - s["blockTime"] > 900]
        picks = old[:: max(1, len(old) // args.n)][: args.n]
        for s in picks:
            if s["signature"] in done:
                continue
            tx = await rpc.get_transaction(s["signature"])
            mint = coin_of(tx) if tx else None
            row = {"sig": s["signature"], "ts": float(s["blockTime"]), "mint": mint}
            if mint is not None:
                got = await bw.probe(rpc, [mint], time.time())
                row.update(got.get(mint) or {"state": "unreadable"})
            else:
                row["state"] = "no_coin"
            rows.append(row)
            out.write_text(json.dumps(rows))
            print(f"{time.strftime('%H:%M', time.gmtime(row['ts']))} {row['state']} {row.get('buys', '')} "
                  f"{row.get('spent_sol', '')}", flush=True)
    finally:
        await rpc.close()

    rows.sort(key=lambda r: r["ts"])
    print(f"\n{len(rows)} graduations, {time.strftime('%b %d %H:%M', time.gmtime(rows[0]['ts']))} - "
          f"{time.strftime('%b %d %H:%M', time.gmtime(rows[-1]['ts']))} UTC")
    print("states:", dict(collections.Counter(r["state"] for r in rows)))
    print("ineligible:", dict(collections.Counter(("SOL" if r.get("quote_sol") else "other quote")
                                                 + (", Mayhem" if r.get("mayhem") else "")
                                                 for r in rows if r["state"] == "ineligible")))
    boosted = [r for r in rows if r["state"] == "boosted"]
    for key in ("spent_sol", "funded_sol", "boost_sol", "buys", "other_txs", "failed", "gap_s", "first_s", "last_s",
                "seen_lag_s"):
        xs = [r[key] for r in boosted if r.get(key) is not None]
        if xs:
            print(f"{key:>10}: {quantiles(xs)}")
    print("signed by:", dict(collections.Counter((r.get("authority") or "?")[:6] for r in boosted)))
    print("still running at the read:", sum(bool(r.get("running")) for r in boosted))
    # the rules on this sample: each coin outside its band around the sample's own median (the per-coin false-alarm
    # rate p), and the chance that 20 normal coins put k or more outside on one side
    stats = bw.evaluate([{**r, "ts": r["ts"]} for r in rows], bw.REF_AUTHORITY)
    for m in bw.METRICS:
        vals = [x for r in rows if (x := bw.value(m.key, r, bw.REF_AUTHORITY)) is not None]
        if not vals:
            continue
        center = st.median(vals)
        lo, hi = m.band(center)
        out_lo, out_hi = sum(x < lo for x in vals), sum(x > hi for x in vals)
        p = max(out_lo, out_hi, 0.5) / len(vals)   # a zero count: half a coin, so p is never 0
        fa = sum(_binom(bw.WINDOW_N, j, p) for j in range(m.k, bw.WINDOW_N + 1))
        print(f"{m.key:>10}: median {center:g}, band {lo:g}-{hi:g}, outside {out_lo} low / {out_hi} high of "
              f"{len(vals)}; p {p:.3f} -> P(>= {m.k} of 20 on one side) {fa:.1e}; last 20 now {stats[m.key]['now']}")


def _binom(n: int, k: int, p: float) -> float:
    from math import comb

    return comb(n, k) * p ** k * (1 - p) ** (n - k)


if __name__ == "__main__":
    asyncio.run(main())
