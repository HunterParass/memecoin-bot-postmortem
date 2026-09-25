"""Forward test of the late-curve BOOST trade on *every* new pump.fun coin, not just called ones.

The BOOST trade (research/DEEP_RESEARCH.md, #11) was measured on coins a call channel picked. The bot
would see every coin, so this collects all new launches as they happen (pump.fun's list only reaches
about an hour back) and, once they are old enough, replays the trade on them:

  python research/boost_forward_test.py --out data/boost_fwd snapshot --every-min 45 --hours 8
  python research/boost_forward_test.py --out data/boost_fwd evaluate --sol-prices sol_daily.json

`snapshot` keeps adding the newest ~1,000 coins every `--every-min` minutes; `evaluate` downloads each
coin's candles (6 hours from launch), finds whether it graduated, and simulates: buy when the price
first reaches `--entry` x the graduation price while still on the curve, stop at -30%, sell
`--exit-after-s` seconds after graduation.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from entry_features_study import load_sol  # noqa: E402

from memebot.constants import PUMP_GRADUATION_MCAP_SOL  # noqa: E402

LIST_URL = ("https://frontend-api-v3.pump.fun/coins?offset={offset}&limit=200&sort=created_timestamp"
            "&order=DESC&includeNsfw=true")
POOL_URL = "https://swap-api.pump.fun/v1/pools/pump-pool?base={mint}"
CANDLES_URL = ("https://swap-api.pump.fun/v2/coins/{mint}/candles?interval=1m&currency=USD&limit=1000"
               "&createdTs={created_ms}&beforeTs={before_s}")
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
BUY_SIDE, SELL_SIDE, FIXED = (1.25 + 2.0) / 100, (1.25 + 0.5 + 1.0) / 100, 2 * 0.0005 / 0.07
HOLD_S = 6 * 3600


def snapshot(out: Path, every_min: float, hours: float) -> None:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "coins.jsonl"
    seen = {json.loads(x)["mint"] for x in path.read_text().splitlines()} if path.exists() else set()
    end = time.time() + hours * 3600
    with httpx.Client(headers=HEADERS, timeout=30) as client:
        while True:
            added = 0
            for offset in range(0, 1000, 200):
                page = None
                for k in range(20):
                    r = client.get(LIST_URL.format(offset=offset))
                    if r.status_code == 200:
                        page = r.json()
                        break
                    time.sleep(3 + k)
                if not page:
                    break
                with path.open("a") as f:
                    for c in page:
                        if c["mint"] not in seen:
                            seen.add(c["mint"])
                            f.write(json.dumps({"mint": c["mint"], "created_ms": c["created_timestamp"],
                                                "symbol": c.get("symbol")}) + "\n")
                            added += 1
                time.sleep(2)
            print(f"{datetime.utcnow():%H:%M} snapshot: +{added} coins, {len(seen)} total", flush=True)
            if time.time() + every_min * 60 > end:
                break
            time.sleep(every_min * 60)


async def evaluate(out: Path, sol_prices: str, entry: float, exit_after_s: float, concurrency: int) -> None:
    sol_at = load_sol(sol_prices)
    coins = [json.loads(x) for x in (out / "coins.jsonl").read_text().splitlines()]
    now = time.time()
    coins = [c for c in coins if now - c["created_ms"] / 1000 > HOLD_S]
    cache = out / "candles"
    cache.mkdir(exist_ok=True)
    sem = asyncio.Semaphore(concurrency)
    async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
        async def get(url):
            for k in range(15):
                try:
                    r = await client.get(url)
                except httpx.TransportError:
                    await asyncio.sleep(1 + k)
                    continue
                if r.status_code == 429 or r.status_code >= 500:
                    await asyncio.sleep(1 + k)
                    continue
                return r.json() if r.status_code == 200 else None
            return None

        async def one(c):
            f = cache / f"{c['mint']}.json"
            if f.exists():
                return
            async with sem:
                created = c["created_ms"] / 1000
                rows = await get(CANDLES_URL.format(mint=c["mint"], created_ms=c["created_ms"],
                                                    before_s=int(created + HOLD_S)))
                pool = await get(POOL_URL.format(mint=c["mint"]))
            grad = (datetime.fromisoformat(pool["timestamp"].replace("Z", "+00:00")).timestamp()
                    if pool and pool.get("timestamp") else None)
            candles = [[int(x["timestamp"]) // 1000, float(x["open"]), float(x["high"]), float(x["low"]),
                        float(x["close"])] for x in rows or []]
            f.write_text(json.dumps({"mint": c["mint"], "created": created, "grad": grad, "candles": candles}))
        await asyncio.gather(*(one(c) for c in coins))
    rets, graduated_share = [], []
    n_grad = 0
    for f in cache.glob("*.json"):
        d = json.loads(f.read_text())
        cs, g = d["candles"], d["grad"]
        n_grad += g is not None
        gp = PUMP_GRADUATION_MCAP_SOL * sol_at(d["created"]) / 1e9
        i = next((k for k, x in enumerate(cs[:-1]) if x[4] >= entry * gp and (g is None or x[0] + 60 <= g)), None)
        if i is None:
            continue
        px = cs[i + 1][1]
        if px <= 0 or px > gp * 1.05:
            continue
        stop, exit_px, sold_in_boost = px * 0.7, None, False
        for x in cs[i + 1:]:
            if g is not None and x[0] >= g + exit_after_s:
                exit_px, sold_in_boost = x[1], True
                break
            if x[3] <= stop:
                exit_px = stop
                break
        exit_px = exit_px if exit_px is not None else (cs[-1][4] if cs else px)
        rets.append((exit_px / px * (1 - BUY_SIDE) * (1 - SELL_SIDE) - FIXED - 1) * 100)
        graduated_share.append(sold_in_boost)
    print(f"{len(list(cache.glob('*.json')))} coins old enough, {n_grad} graduated")
    if rets:
        print(f"BOOST trade (entry {entry:.0%} of graduation price, stop -30%, sell {exit_after_s:.0f} s after "
              f"graduation): {len(rets)} trades, avg {statistics.mean(rets):+.1f}%, median {statistics.median(rets):+.1f}%, "
              f"win {sum(r > 0 for r in rets) / len(rets):.0%}, sold into BOOST {sum(graduated_share) / len(rets):.0%}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--every-min", type=float, default=45)
    s.add_argument("--hours", type=float, default=8)
    e = sub.add_parser("evaluate")
    e.add_argument("--sol-prices", required=True)
    e.add_argument("--entry", type=float, default=0.6)
    e.add_argument("--exit-after-s", type=float, default=180)
    e.add_argument("--concurrency", type=int, default=6)
    args = ap.parse_args()
    if args.cmd == "snapshot":
        snapshot(Path(args.out), args.every_min, args.hours)
    else:
        asyncio.run(evaluate(Path(args.out), args.sol_prices, args.entry, args.exit_after_s, args.concurrency))


if __name__ == "__main__":
    main()
