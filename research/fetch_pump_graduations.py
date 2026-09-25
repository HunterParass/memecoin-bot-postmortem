"""Download 1-minute candles for recent pump.fun graduations, straight from pump.fun.

Every graduated token is included (not only tokens someone called in a channel), and pump.fun's
own API is much faster than GeckoTerminal's free tier:

  - graduated tokens, newest first: frontend-api-v3.pump.fun/coins?complete=true
  - the PumpSwap pool and the moment it opened: swap-api.pump.fun/v1/pools/pump-pool?base=<mint>
  - 1-minute USD candles (curve and pool): swap-api.pump.fun/v2/coins/<mint>/candles

Each token is saved in the backtester's format from the minute its pool opened, so
`memebot backtest --compare --dir <out>` and research/candle_replay_study.py run on it directly.

  python research/fetch_pump_graduations.py --out data/pump --n 3000 --hours 16
  python research/fetch_pump_graduations.py --out data/calls_all --calls calls.jsonl   # every called token
                                                                                       # that graduated

These are undocumented endpoints; they may change or rate-limit. The list endpoint is slow
(it rate-limits hard), the candle endpoints are not.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import datetime
from pathlib import Path

import httpx

from memebot.backtest.candles import PoolHistory

LIST_URL = ("https://frontend-api-v3.pump.fun/coins?offset={offset}&limit=200&sort=created_timestamp"
            "&order=DESC&includeNsfw=true&complete=true")
POOL_URL = "https://swap-api.pump.fun/v1/pools/pump-pool?base={mint}"
CANDLES_URL = ("https://swap-api.pump.fun/v2/coins/{mint}/candles?interval=1m&currency=USD&limit=1000"
               "&createdTs={created_ms}&beforeTs={before_s}")
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
# A new PumpSwap pool holds the curve's ~85 SOL against the unsold tokens, so its liquidity (both
# sides, ~170 SOL) is about 0.41 x the ~411 SOL market cap at graduation. Used for price impact.
LIQUIDITY_PER_MCAP_AT_OPEN = 0.41


async def get_json(client: httpx.AsyncClient, url: str, tries: int = 30):
    for k in range(tries):
        try:
            r = await client.get(url)
        except httpx.TransportError:
            await asyncio.sleep(2 * (k + 1))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            # The list endpoint turns requests away in bursts; a short, steady retry gets through.
            await asyncio.sleep(2.0 + min(k, 10))
            continue
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"gave up on {url}")


async def list_graduated(client, n: int, min_age_s: float, list_path: Path) -> list[dict]:
    """Graduated coins, newest first, at least `min_age_s` old. Cached in list_path."""
    have = [json.loads(x) for x in list_path.read_text().splitlines()] if list_path.exists() else []
    if len(have) >= n:
        return have[:n]
    seen = {c["mint"] for c in have}
    offset = int(list_path.with_suffix(".offset").read_text()) if list_path.with_suffix(".offset").exists() else 0
    now_ms = time.time() * 1000
    with list_path.open("a") as f:
        while len(have) < n:
            page = await get_json(client, LIST_URL.format(offset=offset))
            if not page:
                break
            for c in page:
                if c["mint"] in seen or not c.get("complete") or now_ms - c["created_timestamp"] < min_age_s * 1000:
                    continue
                row = {"mint": c["mint"], "name": c.get("name", ""), "symbol": c.get("symbol", ""),
                       "created_ms": c["created_timestamp"], "twitter": c.get("twitter"),
                       "website": c.get("website"), "telegram": c.get("telegram"), "creator": c.get("creator")}
                seen.add(c["mint"])
                have.append(row)
                f.write(json.dumps(row) + "\n")
            offset += len(page)
            list_path.with_suffix(".offset").write_text(str(offset))
            f.flush()
            print(f"listed {len(have)} (offset {offset}, oldest {datetime.utcfromtimestamp(page[-1]['created_timestamp'] / 1000):%Y-%m-%d %H:%M})",
                  flush=True)
            await asyncio.sleep(1.5)
    return have[:n]


async def fetch_one(client, coin: dict, hours: float, out: Path) -> str:
    pool = await get_json(client, POOL_URL.format(mint=coin["mint"]))
    if not pool or not pool.get("timestamp"):
        return "no pool"
    opened = datetime.fromisoformat(pool["timestamp"].replace("Z", "+00:00")).timestamp()
    if time.time() - opened < hours * 3600:
        return "too recent"
    start_min = int(opened // 60) * 60
    before = int(opened + hours * 3600)
    candles: dict[int, list[float]] = {}
    for _ in range(10):  # page backwards until the pool's opening minute
        page = await get_json(client, CANDLES_URL.format(mint=coin["mint"], created_ms=coin["created_ms"], before_s=before))
        if not page:
            break
        for c in page:
            ts = int(c["timestamp"]) // 1000
            if ts >= start_min:
                candles[ts] = [float(ts), float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"]),
                               float(c["volume"])]
        earliest = int(page[0]["timestamp"]) // 1000
        if len(page) < 1000 or earliest <= start_min:
            break
        before = earliest
    # pump.fun candles are per token, so the minute the pool opened also holds the last bonding-curve
    # trades (for tokens that bonded within a minute of launch, the whole curve). Start one minute later.
    rows = [candles[t] for t in sorted(candles) if t > start_min]
    if len(rows) < 5:
        return "too few candles"
    liq = LIQUIDITY_PER_MCAP_AT_OPEN * rows[0][1] * 1e9
    ph = PoolHistory(pool["address"], coin["name"], coin["mint"], opened, liq, rows, "pumpswap")
    extra = {"token_created_at": coin["created_ms"] / 1000, "curve_seconds": opened - coin["created_ms"] / 1000,
             "open_mcap_usd": rows[0][1] * 1e9, "creator": coin.get("creator"),
             "twitter": coin.get("twitter"), "website": coin.get("website"), "telegram": coin.get("telegram")}
    (out / f"{pool['address']}.json").write_text(json.dumps({**ph.__dict__, **extra}))
    return "ok"


async def main_async(args) -> None:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    meta = out.parent / (out.name + "_list.jsonl")
    async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
        if args.calls:  # tokens from the public calls dataset; the pool lookup tells which graduated
            coins, seen = [], set()
            for line in Path(args.calls).read_text().splitlines():
                c = json.loads(line)
                if c["mint"] not in seen:
                    seen.add(c["mint"])
                    coins.append({"mint": c["mint"], "name": c.get("sym", ""), "created_ms": int(c["t"] * 1000)})
        else:
            coins = await list_graduated(client, args.n, args.hours * 3600 + 3600, meta)
        print(f"{len(coins)} graduated coins listed", flush=True)
        done_path = out.parent / (out.name + "_done.txt")
        done = set(done_path.read_text().split()) if done_path.exists() else set()
        todo = [c for c in coins if c["mint"] not in done]
        sem = asyncio.Semaphore(args.concurrency)
        stats: dict[str, int] = {}

        async def work(c):
            async with sem:
                try:
                    res = await fetch_one(client, c, args.hours, out)
                except Exception as exc:  # keep going; the token is retried on the next run
                    stats["error"] = stats.get("error", 0) + 1
                    print(f"error {c['mint'][:8]}: {exc}", flush=True)
                    return
                stats[res] = stats.get(res, 0) + 1
                if res != "too recent":
                    with done_path.open("a") as f:
                        f.write(c["mint"] + "\n")
                n = sum(stats.values())
                if n % 100 == 0:
                    print(f"progress {n}/{len(todo)} {stats}", flush=True)

        await asyncio.gather(*(work(c) for c in todo))
        print(f"done {stats}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=2000, help="how many graduated tokens to list")
    ap.add_argument("--hours", type=float, default=16.0, help="candles to keep after each pool opens")
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--calls", help="take tokens from a calls .jsonl (mint, sym, t) instead of pump.fun's list")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
