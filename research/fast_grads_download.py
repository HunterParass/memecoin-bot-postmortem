"""Trades of forward-test coins around their climb from ~75% to graduation (Ideas #182).

The candle studies only bought coins whose 1-minute candle closed at 85% at least a minute before they
graduated. Most coins that pass 85% graduate faster than that, so those studies never saw them. For every
forward coin whose price touched 85% on the curve, this saves its trades from graduation (or, for coins that
never graduated, one page ending with the minute they touched 85% and one 90 s later) back to where the price was below 75% of the
graduation price (a few pages), to replay a buy the moment it crosses 85%.

  python research/fast_grads_download.py --forward data/fwd --out data/climb_trades [--mayhem mayhem.json] \\
      [--calls data/call_candles --grad data/calls_all/grad --sol-prices sol_daily.json]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.constants import PUMP_GRADUATION_MCAP_SOL as GRAD_SOL  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

GP = GRAD_SOL / 1e9


async def climb(api: PumpSwapApi, mint: str, end: float, pages: int = 8) -> tuple[list, bool]:
    cursor, out = f"9999999999999999999999-{int(end * 1000)}", []
    for _ in range(pages):
        for attempt in range(8):
            try:
                d = await api.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
                break
            except ApiError as exc:
                if exc.status != 429 or attempt == 7:
                    raise
                await asyncio.sleep(61)
        rows = (d or {}).get("trades") or []
        for t in rows:
            try:
                ts = datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00")).timestamp()
                out.append([ts, t["userAddress"], t["type"] == "buy", float(t["amountSol"]), float(t["baseAmount"])])
            except (KeyError, TypeError, ValueError):
                continue
        page = (d or {}).get("pagination") or {}
        low = [x for x in out if x[4] > 0 and x[3] / x[4] < 0.75 * GP]
        if not rows or not page.get("hasMore") or len(low) >= 5:
            return out[::-1], True
        cursor = page["nextCursor"]
    return out[::-1], False


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--calls", help="also the called coins (history): their candles folder")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--out", required=True)
    ap.add_argument("--mayhem")
    ap.add_argument("--rate", type=float, default=0.45)
    ap.add_argument("--reverse", action="store_true", help="work from the end of the list (a second worker)")
    ap.add_argument("--pages", type=int, default=8,
                    help="pages per coin (1: only the last 100 trades before graduation, enough to time a fast "
                         "push; a coin above 85% for all of them is a slow graduator)")
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    todo = []
    if args.calls:   # the called coins (history): candles in USD, graduation times from the grad folder
        sys.path.insert(0, str(Path(__file__).parent))
        from entry_features_study import load_sol

        sol_at = load_sol(args.sol_prices)
        gtime = {json.loads(f.read_text())["base_mint"]: json.loads(f.read_text())["created_at"]
                 for f in Path(args.grad).glob("*.json")}
        seen = set()
        for f in sorted(Path(args.calls).glob("*.json")):
            c = json.loads(f.read_text())
            if c["mint"] in seen or not c["candles"] or c["t"] < 1784592000:
                continue
            seen.add(c["mint"])
            gp = GRAD_SOL * sol_at(c["t"]) / 1e9
            g = gtime.get(c["mint"])
            touch = next((x[0] for x in c["candles"] if (g is None or x[0] < g) and x[2] >= 0.85 * gp), None)
            if touch is not None:
                todo.append((c["mint"], g if g is not None else touch + 60, g is not None))
        import random

        random.Random(11).shuffle(todo)   # a partial download is still a fair sample of both months
        todo.sort(key=lambda x: x[2])   # the coins that never graduated first: they decide the question
    for f in (Path(args.forward) / "fwd_cache").glob("*.json"):
        d = json.loads(f.read_text())
        cs, g = d.get("cs") or [], d.get("g")
        if may.get(f.stem, {}).get("mayhem") or not cs:
            continue
        touch = next((x[0] for x in cs if (g is None or x[0] < g) and x[2] >= 0.85 * GP), None)
        if touch is not None:
            # graduated: back from graduation; never graduated: around the minute it touched 85% (later, the
            # pages hold only the crash after the peak)
            todo.insert(0, (f.stem, g if g is not None else touch + 60, g is not None))
    print(f"{len(todo)} coins touched 85% on the curve", flush=True)
    if args.reverse:
        todo.reverse()
    api = PumpSwapApi(rate_per_s=args.rate)
    n = 0
    try:
        for mint, end, graduated in todo:
            f = out / f"{mint}.json"
            if f.exists():
                continue
            try:
                if graduated:
                    trades, ok = await climb(api, mint, end + 5, args.pages)
                else:
                    # a coin that never graduated: a page ending just after the minute it touched 85% (the
                    # crossing), and one 90 s later (what a buyer waiting there would see)
                    a, ok = await climb(api, mint, end, 1)
                    b, _ = await climb(api, mint, end + 90, 1)
                    trades = sorted({(x[0], x[1], x[2], x[3], x[4]) for x in a + b})
                    trades = [list(x) for x in trades]
            except Exception as exc:
                print(f"{mint[:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({"mint": mint, "end": end, "complete": ok, "trades": trades}))
            n += 1
            if n % 10 == 0:
                print(f"{n} saved", flush=True)
    finally:
        await api.close()
    print("done", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
