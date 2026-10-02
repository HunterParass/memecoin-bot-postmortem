"""Trades of the coins that touched 85% and never graduated, from the touch to 20 minutes after (Oct 2, #217).

research/fast_grads_download.py saved these coins' trades only to ~2 minutes past their first trade at 85%, which
covers the crash itself for most of them but not what comes after. This saves every trade from the first one at 85%
to 20 minutes later, one file per coin, for a second-by-second look at crashes (research/crash_seconds_study.py).

  python research/crash_trades_download.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json --out data/crash_trades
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

AFTER_S = 1200.0
PAGES = 30
TS, WALLET, BUY, SOL, TOK = range(5)


async def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem", "--out"):
        ap.add_argument(a)
    ap.add_argument("--rate", type=float, default=1.0)
    ap.add_argument("--only-rule", action="store_true", help="only the coins today's rule buys (first)")
    args = ap.parse_args()
    from realtime_entry_study import GP, coins_touching_85, covers_touch

    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    todo = []
    for _, mint, cs, g, _ in coins_touching_85(args, may):
        cf = Path(args.climbs) / f"{mint}.json"
        if g is not None or not cf.exists():
            continue
        d = json.loads(cf.read_text())
        if not covers_touch(d, cs):
            continue
        tr = sorted((x for x in d["trades"] if x[TOK] > 0), key=lambda x: x[TS])
        t85 = next((x[TS] for x in tr if x[SOL] / x[TOK] / GP >= 0.85), None)
        if t85 is None:
            continue
        if args.only_rule:
            from coin_types_study import check_decision

            times = [x[TS] for x in tr]
            prices = [x[SOL] / x[TOK] / GP for x in tr]
            if check_decision(times, prices, t85, None) is None:
                continue
        todo.append((mint, t85))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"{len(todo)} never-graduated coins that touched 85%", flush=True)
    api = PumpSwapApi(rate_per_s=args.rate)
    n = 0
    try:
        for mint, t85 in todo:
            f = out / f"{mint}.json"
            if f.exists():
                continue
            for attempt in range(6):
                try:
                    trades, complete = await api.trades_between(mint, t85 - 1, t85 + AFTER_S, PAGES)
                    break
                except ApiError as exc:
                    if exc.status != 429 or attempt == 5:
                        print(f"{mint[:8]}: {exc}", flush=True)
                        trades = None
                        break
                    print(f"{mint[:8]}: rate limited, waiting a minute", flush=True)
                    await asyncio.sleep(61)
                except Exception as exc:
                    print(f"{mint[:8]}: {exc}", flush=True)
                    trades = None
                    break
            if trades is None:
                continue
            f.write_text(json.dumps({"mint": mint, "t85": t85, "complete": complete, "trades": trades}))
            n += 1
            if n % 25 == 0:
                print(f"{n} saved", flush=True)
    finally:
        await api.close()
    print("done", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
