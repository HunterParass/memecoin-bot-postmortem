"""Does buying in a coin's first seconds pay on *every* coin, or only on the ones that later got called?

research/wallet_behavior_study.py found the profitable wallets buy within ~1 minute of launch, cheap,
and sell within a minute; positions opened in the first 30 seconds returned +26% to +63%. But those
515 coins were picked by a call channel after they pumped. This repeats the test on a random sample
of every new pump.fun coin (research/boost_forward_test.py snapshots), using each coin's trades in its
first 3 minutes, and simulates the bot doing the same: buy X seconds after launch, sell Y seconds
later, with the bot's curve costs.

  python research/early_entry_study.py --coins data/boost_fwd/coins.jsonl --n 600 --cache data/early.jsonl
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
import copy_trading_study  # noqa: E402
from boost_features_study import STATUS, fetch  # noqa: E402
from copy_trading_study import HEADERS, TRADES_URL, _ts  # noqa: E402

WINDOW_S = 180
MAX_PAGES = 8
# curve buy and sell: 1.25% venue + 0.5% PumpPortal + ~2% slippage a side, two network fees at 0.07 SOL
SIDE_PCT, FIXED_PCT = 1.25 + 0.5 + 2.0, 2 * 0.0005 / 0.07 * 100


async def first_minutes(client, mint: str, created: float) -> list[list] | None:
    """All trades in the coin's first WINDOW_S seconds, oldest first (None if the download failed)."""
    cursor, out = f"9999999999999999999999-{int((created + WINDOW_S) * 1000)}", []
    for _ in range(MAX_PAGES):
        d = await fetch(client, TRADES_URL.format(mint=mint, cursor=cursor))
        if d is None:
            return None
        if not d.get("trades"):
            break
        for t in d["trades"]:
            out.append([_ts(t["timestamp"]), t["userAddress"], t["type"] == "buy", float(t["amountSol"]),
                        float(t["baseAmount"]), float(t.get("priceSol") or 0)])
        page = d.get("pagination") or {}
        if not page.get("hasMore") or out[-1][0] < created:
            break
        cursor = page["nextCursor"]
    return [t for t in out[::-1] if t[0] >= created - 5]


async def download(coins_path: Path, cache: Path, n: int, seed: int) -> None:
    coins = [json.loads(x) for x in coins_path.read_text().splitlines()]
    coins = [c for c in coins if time.time() - c["created_ms"] / 1000 > 3600]
    random.Random(seed).shuffle(coins)
    done = {json.loads(x)["mint"] for x in cache.read_text().splitlines()} if cache.exists() else set()
    todo = [c for c in coins[:n] if c["mint"] not in done]
    print(f"{len(done)} cached, {len(todo)} to download", flush=True)
    async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
        for k, c in enumerate(todo):
            trades = await first_minutes(client, c["mint"], c["created_ms"] / 1000)
            if trades is None:
                continue
            with cache.open("a") as f:
                f.write(json.dumps({"mint": c["mint"], "created": c["created_ms"] / 1000, "trades": trades}) + "\n")
            if (k + 1) % 50 == 0:
                print(f"{k + 1}/{len(todo)}, HTTP {dict(STATUS)}", flush=True)


def price_at(trades, t: float) -> float | None:
    """Price of the last trade at or before t."""
    px = None
    for x in trades:
        if x[0] > t:
            break
        if x[5]:
            px = x[5]
    return px


def analyze(cache: Path) -> None:
    rows = [json.loads(x) for x in cache.read_text().splitlines()]
    print(f"{len(rows)} random new coins (all launches, not picked by anyone)")
    active = [r for r in rows if len(r["trades"]) >= 5]
    print(f"  {len(active)} had 5+ trades in their first {WINDOW_S} s; "
          f"median trades in that window {statistics.median(len(r['trades']) for r in rows):.0f}")
    # 1. Every wallet's position in the first 3 minutes, marked at the price at 3 minutes
    buckets = defaultdict(lambda: [0.0, 0.0, 0, 0])  # delay bucket -> [invested, pnl, positions, profitable]
    edges = (0, 5, 30, 60, 120, WINDOW_S)
    for r in active:
        c0, tr = r["created"], r["trades"]
        end_px = price_at(tr, c0 + WINDOW_S) or 0.0
        pos = {}
        for t in tr:
            p = pos.setdefault(t[1], {"in": 0.0, "out": 0.0, "tok": 0.0, "first": t[0]})
            if t[2]:
                p["in"] += t[3]; p["tok"] += t[4]
            else:
                p["out"] += t[3]; p["tok"] -= t[4]
        for p in pos.values():
            if p["in"] <= 0.01:
                continue
            pnl = p["out"] + max(0.0, p["tok"]) * end_px - p["in"]
            d = p["first"] - c0
            for lo, hi in zip(edges, edges[1:]):
                if lo <= d < hi:
                    b = buckets[(lo, hi)]
                    b[0] += p["in"]; b[1] += pnl; b[2] += 1; b[3] += pnl > 0
    print("\nevery wallet's position by how soon after launch it first bought (marked at minute 3, before fees):")
    for (lo, hi), b in sorted(buckets.items()):
        print(f"  {lo:>3d}-{hi:<3d} s  {b[2]:7,d} positions  ROI {b[1] / b[0] * 100 if b[0] else 0:+6.1f}%  "
              f"profitable {b[3] / b[2] if b[2] else 0:4.0%}")
    # 2. The bot: buy X s after launch at the going price, sell Y s later, curve costs
    print(f"\nthe bot buying X s after launch and selling Y s later (round trip costs ~{2 * SIDE_PCT + FIXED_PCT:.1f}%), "
          f"every coin with a trade before X:")
    for x in (2, 5, 10, 20):
        cells = []
        for y in (15, 30, 60, 120):
            rets = []
            for r in rows:
                c0, tr = r["created"], r["trades"]
                e = price_at(tr, c0 + x)
                if not e:
                    continue
                s = price_at(tr, c0 + x + y) or e
                rets.append((s / e * (1 - SIDE_PCT / 100) ** 2 - FIXED_PCT / 100 - 1) * 100)
            if rets:
                cells.append(f"Y={y:3d}s avg {statistics.mean(rets):+6.1f}% med {statistics.median(rets):+6.1f}%")
        print(f"  X={x:2d}s ({len(rets)} coins): " + " | ".join(cells))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--coins", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--pace", type=float, default=0.9)
    ap.add_argument("cmd", choices=["download", "analyze"])
    args = ap.parse_args()
    if args.cmd == "download":
        copy_trading_study._PACE_S = args.pace
        asyncio.run(download(Path(args.coins), Path(args.cache), args.n, args.seed))
    else:
        analyze(Path(args.cache))


if __name__ == "__main__":
    main()
