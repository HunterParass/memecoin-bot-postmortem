"""Trades of graduated coins from graduation to 7 minutes after, for second-level exit studies (Oct 1).

pump.fun's BOOST is 17.585 SOL of virtual SOL in each graduated coin's PumpSwap pool plus a buyback: one wallet
buys ~17.58 SOL of the coin in ~30 chunks over the first ~5.5 minutes. The bot sells 300 s after graduation;
that was chosen on 1-minute candles, which can't time a sale inside the buyback. This saves every trade from
graduation - 5 s to graduation + 420 s for the coins today's rule buys (research/coin_types_study.py), one file
per coin, so research/exit_timing_study.py can replay sales at one-second resolution.

  python research/post_grad_download.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json --out data/post_grad [--reverse]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).parent))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

AFTER_S = 420.0
PAGES = 25   # busy coins trade 1,000+ times in these minutes; pages run backwards from the end


async def fetch(api: PumpSwapApi, mint: str, g: float) -> tuple[list, bool]:
    for attempt in range(8):
        try:
            return await api.trades_between(mint, g - 5, g + AFTER_S, PAGES)
        except ApiError as exc:
            if exc.status != 429 or attempt == 7:
                raise
            await asyncio.sleep(61)
    return [], False


async def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem", "--out"):
        ap.add_argument(a)
    ap.add_argument("--rate", type=float, default=0.45)
    ap.add_argument("--reverse", action="store_true")
    args = ap.parse_args()
    from coin_types_study import collect
    from realtime_entry_study import coins_touching_85

    rows, _, _ = collect(args)
    bought = {r[4] for r in rows if r[1]}
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    todo = [(mint, g) for _, mint, _, g, _ in coins_touching_85(args, may) if mint in bought and g is not None]
    if args.reverse:
        todo.reverse()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"{len(todo)} graduated coins the rule buys", flush=True)
    api = PumpSwapApi(rate_per_s=args.rate)
    n = 0
    try:
        for mint, g in todo:
            f = out / f"{mint}.json"
            if f.exists():
                continue
            try:
                trades, complete = await fetch(api, mint, g)
            except Exception as exc:
                print(f"{mint[:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({"mint": mint, "g": g, "complete": complete,
                                     "trades": [t[:6] for t in trades]}))
            n += 1
            if n % 25 == 0:
                print(f"{n} saved", flush=True)
    finally:
        await api.close()
    print("done", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
