"""Every trade around graduation for a sample of the last week's graduated coins (Oct 5, Ideas #223).

The September exit studies had 1-minute candles only; pump.fun's trade history has every trade to the second for
recent coins. This lists the graduated coins pump.fun created in the last `--days` days (newest first, with its
own `boost_mode`, the quote currency and the pool; the list stops at ~1,050 coins, about the last day, whatever
`--days` says), takes every `--every`-th one, and saves each coin's trades
from 90 s before graduation to 420 s after: the end of the climb (did our rule's look at +15 s see it?), the
buyback and the farmers' exit. One file per coin; research/boost_week_study.py reads them.

  python research/boost_week_download.py --out data/boost_week --days 2 --every 7 --rate 0.4
  python research/boost_week_download.py --out data/boost_1s --days 2 --every 1 --rate 2 --candles
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

LIST_URL = ("https://frontend-api-v3.pump.fun/coins?offset={offset}&limit=200&sort=created_timestamp"
            "&order=DESC&includeNsfw=true&complete=true")
BEFORE_S, AFTER_S, PAGES = 90.0, 420.0, 30


async def list_coins(days: float, path: Path) -> list[dict]:
    """Graduated coins created in the last `days` (+1 day, since coins can take a while to graduate), cached."""
    if path.exists():
        return [json.loads(x) for x in path.read_text().splitlines()]
    out, seen, offset = [], set(), 0
    stop_ms = (time.time() - (days + 1) * 86400) * 1000
    async with httpx.AsyncClient(headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
                                 timeout=30) as client:
        while True:
            page = None
            for k in range(30):
                try:
                    r = await client.get(LIST_URL.format(offset=offset))
                except httpx.TransportError:
                    await asyncio.sleep(2 * (k + 1))
                    continue
                if r.status_code == 429 or r.status_code >= 500:
                    await asyncio.sleep(3.0 + min(k, 10))
                    continue
                page = r.json()
                break
            if not page:
                break
            for c in page:
                if c["mint"] in seen:
                    continue
                seen.add(c["mint"])
                out.append({"mint": c["mint"], "symbol": c.get("symbol", ""), "created_ms": c["created_timestamp"],
                            "boost_mode": c.get("boost_mode"), "quote_mint": c.get("quote_mint"),
                            "pool": c.get("pump_swap_pool") or c.get("pool_address"), "program": c.get("program")})
            offset += len(page)
            oldest = min(c["created_timestamp"] for c in page)
            print(f"listed {len(out)} (oldest created {time.strftime('%m-%d %H:%M', time.gmtime(oldest / 1000))})",
                  flush=True)
            if oldest < stop_ms:
                break
            await asyncio.sleep(1.5)
    path.write_text("".join(json.dumps(c) + "\n" for c in out))
    return out


async def fetch(api: PumpSwapApi, mint: str, g: float) -> tuple[list, bool]:
    for attempt in range(8):
        try:
            return await api.trades_between(mint, g - BEFORE_S, g + AFTER_S, PAGES)
        except ApiError as exc:
            if exc.status != 429 or attempt == 7:
                raise
            await asyncio.sleep(61)
    return [], False


async def fetch_candles(api: PumpSwapApi, mint: str, g: float) -> list[list]:
    """pump.fun's 1-second candles (SOL per token) from BEFORE_S before graduation to AFTER_S after: one request,
    no rate limit in practice, only seconds that traded. [[time, open, high, low, close, SOL volume], ...]"""
    rows = await api.get(f"/v2/coins/{mint}/candles", params={
        "interval": "1s", "currency": "SOL", "limit": 1000, "createdTs": int((g - BEFORE_S) * 1000),
        "beforeTs": int(g + AFTER_S)})
    out = []
    for x in rows or []:
        try:
            out.append([int(x["timestamp"]) / 1000] + [float(x[k]) for k in ("open", "high", "low", "close", "volume")])
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(out)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--days", type=float, default=7.0)
    ap.add_argument("--every", type=int, default=14, help="take every n-th listed coin (the list has ~1,000 a day)")
    ap.add_argument("--rate", type=float, default=1.0)
    ap.add_argument("--candles", action="store_true",
                    help="1-second candles instead of every trade (prices only, no wallets; ~100x faster)")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    coins = await list_coins(args.days, out / "list.jsonl")
    todo = coins[::args.every]
    print(f"{len(coins)} graduated coins listed; fetching {len(todo)}", flush=True)
    api = PumpSwapApi(rate_per_s=args.rate)
    now, n = time.time(), 0
    try:
        for c in todo:
            f = out / f"{c['mint']}.json"
            if f.exists():
                continue
            try:
                g = await api.graduated_at(c["mint"])
                if g is None or g > now - AFTER_S - 60 or g < now - args.days * 86400:
                    f.write_text(json.dumps({**c, "g": g, "skipped": "outside the window"}))
                    continue
                if args.candles:
                    data = {"candles": await fetch_candles(api, c["mint"], g)}
                else:
                    trades, complete = await fetch(api, c["mint"], g)
                    data = {"complete": complete, "trades": [t[:6] for t in trades]}
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({**c, "g": g, **data}))
            n += 1
            if n % 25 == 0:
                print(f"{n} saved", flush=True)
    finally:
        await api.close()
    print("done", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
