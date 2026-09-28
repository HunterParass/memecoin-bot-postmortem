"""Every trade (wallet, side, SOL, tokens) of each coin the BOOST rule bought at 85%, from launch on.

Coins: the called coins (Jul 21 - Sep 25, periods H1/H2 as in research/boost_sweep.py) and the forward test
(every new coin, period F) whose 1-minute candles closed at 85% of the graduation price at least a minute
before graduating. Trades run up to the graduation (older downloads: 480 s past it), or 2 hours after the
entry for coins that never graduated. pump.fun's trade API pages backwards 100 trades at a time (about 20
pages a minute from one IP); the cache is resumable.

  python research/full_trades_download.py --calls data/call_candles --grad data/calls_all/grad \\
      --sol-prices sol_daily.json --forward data/fwd --out data/full_trades
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from entry_features_study import load_sol  # noqa: E402

from memebot.constants import PUMP_GRADUATION_MCAP_SOL as GRAD_SOL  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402

BOOST_START = 1784592000.0   # 2026-07-21
SPLIT = 1787270400.0         # 2026-08-21
ENTRY = 0.85
PAGES = [0]
T, O, H, L, C = range(5)


def entry_of(cs: list, g: float | None) -> tuple[float, float] | None:
    """(entry time, entry price as a share of the graduation price) under the bot's rule, from candles
    already divided by the graduation price."""
    i = next((k for k, x in enumerate(cs[:-1]) if x[C] >= ENTRY and (g is None or x[T] + 60 <= g)), None)
    if i is None or not 0 < cs[i + 1][O] <= 1.05:
        return None
    return cs[i + 1][T], cs[i + 1][O]


def coins(calls: Path, grad: Path, sol_prices: str, forward: Path) -> list[dict]:
    sol_at = load_sol(sol_prices)
    gtime = {}
    for f in grad.glob("*.json"):
        d = json.loads(f.read_text())
        gtime[d["base_mint"]] = d["created_at"]
    out, seen = [], set()
    for f in sorted(calls.glob("*.json")):
        c = json.loads(f.read_text())
        if c["mint"] in seen or not c["candles"] or c["t"] < BOOST_START:
            continue
        seen.add(c["mint"])
        gp = GRAD_SOL * sol_at(c["t"]) / 1e9
        cs = [(x[0], x[1] / gp, x[2] / gp, x[3] / gp, x[4] / gp) for x in c["candles"]]
        g = gtime.get(c["mint"])
        e = entry_of(cs, g)
        if e:
            out.append({"mint": c["mint"], "period": "H1" if c["t"] < SPLIT else "H2", "g": g,
                        "entry_t": e[0], "entry_frac": e[1]})
    gp = GRAD_SOL / 1e9
    for f in (forward / "fwd_cache").glob("*.json"):
        d = json.loads(f.read_text())
        cs = [(x[0], x[1] / gp, x[2] / gp, x[3] / gp, x[4] / gp) for x in d.get("cs") or []]
        e = entry_of(cs, d.get("g")) if cs else None
        if e:
            out.append({"mint": f.stem, "period": "F", "g": d.get("g"), "entry_t": e[0], "entry_frac": e[1]})
    return out


async def fetch(api: PumpSwapApi, mint: str, before_s: float, pages: int) -> tuple[list[list], bool]:
    """Like PumpSwapApi.trades_between back to the first trade, but a rate limit ("wait 60 s") waits and
    retries the same page instead of losing the pages already read."""
    from datetime import datetime

    from memebot.utils.http import ApiError

    cursor, out = f"9999999999999999999999-{int(before_s * 1000)}", []
    for _ in range(pages):
        for attempt in range(8):
            try:
                d = await api.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
                break
            except ApiError as exc:
                if exc.status != 429 or attempt == 7:
                    raise
                print(f"  rate limited on {mint[:8]} page {len(out) // 100}: waiting a minute", flush=True)
                await asyncio.sleep(61)
        PAGES[0] += 1
        rows = (d or {}).get("trades") or []
        for t in rows:
            try:
                ts = datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00")).timestamp()
                out.append([ts, t["userAddress"], t["type"] == "buy", float(t["amountSol"]), float(t["baseAmount"])])
            except (KeyError, TypeError, ValueError):
                continue
        page = (d or {}).get("pagination") or {}
        if not rows or not page.get("hasMore"):
            return out[::-1], d is not None
        cursor = page["nextCursor"]
    return out[::-1], False


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", required=True)
    ap.add_argument("--grad", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--forward", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rate", type=float, default=0.5)
    ap.add_argument("--pages", type=int, default=80)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    todo = coins(Path(args.calls), Path(args.grad), args.sol_prices, Path(args.forward))
    random.Random(7).shuffle(todo)
    # the forward coins first, then the coins that never graduated (few, and what an exit alarm must catch),
    # then the rest of the history in random order
    todo.sort(key=lambda c: (c["period"] != "F", c["g"] is not None))
    print(f"{len(todo)} coins bought at 85%: " + ", ".join(f"{p} {sum(c['period'] == p for c in todo)}"
                                                          for p in ("H1", "H2", "F")), flush=True)
    api = PumpSwapApi(rate_per_s=args.rate)
    done = 0
    t0 = time.time()
    try:
        for c in todo * 3:   # coins skipped after a rate limit come round again
            f = out / f"{c['mint']}.json"
            if f.exists():
                continue
            # graduated coins: up to graduation (an exit alarm can only fire before it; the BOOST sale's
            # price comes from the candles); the rest: the 2 hours the bot would hold them on the curve
            end = c["g"] + 5 if c["g"] else c["entry_t"] + 7260
            try:
                trades, complete = await fetch(api, c["mint"], end, args.pages)
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({**c, "end": end, "complete": complete,
                                     "trades": trades}))
            done += 1
            if done % 5 == 0:
                print(f"{done} saved, {PAGES[0]} pages in {time.time() - t0:.0f} s", flush=True)
    finally:
        await api.close()
    print("done", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
