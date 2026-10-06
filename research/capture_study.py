"""How many of the coins our rule could buy does the BOOST scanner actually see? (Oct 6, Ideas #249)

More trades at the same edge means more jackpots, so capture matters. The bot's scanner polls pump.fun's 100 most
recently traded curve coins every 5 s and watches any standard-curve coin it sees at 60%+ of the graduation market
cap. Live, for `--minutes`:

  A  the bot's scan: /coins sorted by last trade, 100 coins, every 5 s (the same call and the same standard-curve
     and 60% checks as memebot.strategy.boost.BoostScanner)
  B  a second scan: /coins sorted by market cap, 100 coins, every 30 s (the coins nearest graduation, whether or
     not they traded in the last seconds)
  G  every graduation, from PumpPortal's migration feed (what the bot also receives)

Then, for each graduation: was it catchable (a standard SOL curve with the buyback that climbed: on the curve 60 s+
before graduating, not a one-buy launch, not Mayhem), and did A, B or either see it at 60%+ before it graduated?

  python research/capture_study.py --minutes 45 --out data/capture.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.constants import PUMP_GRADUATION_MCAP_SOL  # noqa: E402
from memebot.data.pumpfun import PumpFunApi, PumpSwapApi  # noqa: E402
from memebot.data.pumpportal import PumpMigration, PumpPortalStream  # noqa: E402
from memebot.strategy.boost import standard_curve  # noqa: E402

SOL_MINT = "11111111111111111111111111111111"


def note(seen: dict, coins: list[dict], now: float) -> None:
    for c in coins:
        m = c.get("mint")
        if not m or c.get("complete") or not standard_curve(c):
            continue
        frac = float(c.get("market_cap") or 0) / PUMP_GRADUATION_MCAP_SOL
        if frac >= 0.60 and m not in seen:
            seen[m] = (now, frac)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=45)
    ap.add_argument("--out", default="data/capture.json")
    args = ap.parse_args()
    api = PumpFunApi(rate_per_s=0.5)
    seen_a: dict[str, tuple] = {}
    seen_b: dict[str, tuple] = {}
    grads: dict[str, float] = {}

    async def on_event(ev):
        if isinstance(ev, PumpMigration):
            grads.setdefault(ev.mint, ev.ts)

    stream = PumpPortalStream("wss://pumpportal.fun/api/data", new_tokens=False, migrations=True)
    task = asyncio.create_task(stream.run(on_event))
    end = time.time() + args.minutes * 60
    last_b = 0.0
    polls = {"a": 0, "a_ok": 0, "b": 0, "b_ok": 0}
    try:
        while time.time() < end:
            now = time.time()
            polls["a"] += 1
            try:
                note(seen_a, await api.recently_traded(100), now)
                polls["a_ok"] += 1
            except Exception:
                pass
            if now - last_b >= 30:
                last_b = now
                polls["b"] += 1
                try:
                    d = await api.get("/coins", params={"offset": 0, "limit": 100, "sort": "market_cap",
                                                        "order": "DESC", "includeNsfw": "true", "complete": "false"})
                    note(seen_b, d if isinstance(d, list) else (d or {}).get("coins") or [], now)
                    polls["b_ok"] += 1
                except Exception:
                    pass
            await asyncio.sleep(max(0.0, 5.0 - (time.time() - now)))
        print(f"{len(grads)} graduations in {args.minutes:.0f} min; A saw {len(seen_a)} coins at 60%+, B {len(seen_b)}; "
              f"polls that worked: A {polls['a_ok']}/{polls['a']}, B {polls['b_ok']}/{polls['b']} (pump.fun rate-limits "
              f"shared addresses; misses from failed polls aren't the bot's)", flush=True)
    finally:
        stream.stop()
        task.cancel()
    # which graduations were catchable: coin info for each (created, quote, boost mode, curve)
    swap = PumpSwapApi(rate_per_s=2.0)
    rows = []
    await asyncio.sleep(20)                      # let the rate limit cool down
    for m, g in grads.items():
        try:
            c = await api.coin(m) or {}
        except Exception as exc:
            print(m[:8], exc, flush=True)
            c = {}
        created = (c.get("created_timestamp") or 0) / 1000
        rows.append({"mint": m, "g": g, "symbol": c.get("symbol"), "created": created,
                     "quote": c.get("quote_mint") or SOL_MINT, "boost_mode": c.get("boost_mode"),
                     "a": seen_a.get(m), "b": seen_b.get(m)})
    await api.close()
    await swap.close()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(rows))
    report(rows)


def report(rows: list[dict]) -> None:
    def catchable(r):
        return (r["quote"] == SOL_MINT and r["boost_mode"] != "NONE" and r["created"]
                and r["g"] - r["created"] >= 60)
    cat = [r for r in rows if catchable(r)]
    before = lambda s, r: s is not None and s[0] <= r["g"]  # noqa: E731
    a = sum(before(r["a"], r) for r in cat)
    b = sum(before(r["b"], r) for r in cat)
    either = sum(before(r["a"], r) or before(r["b"], r) for r in cat)
    print(f"\n{len(rows)} graduations; catchable (SOL pair, buyback, on the curve 60 s+): {len(cat)}")
    if cat:
        print(f"   seen at 60%+ before graduating: by the bot's scan (A) {a} ({a / len(cat):.0%}), by the market-cap "
              f"scan (B) {b} ({b / len(cat):.0%}), by either {either} ({either / len(cat):.0%})")
        lead = [r["g"] - r["a"][0] for r in cat if before(r["a"], r)]
        if lead:
            lead.sort()
            print(f"   A saw them a median {lead[len(lead) // 2]:.0f} s before graduation")
        missed = [r for r in cat if not before(r["a"], r)]
        if missed:
            print(f"   missed by A: {len(missed)}, of which B saw {sum(before(r['b'], r) for r in missed)}; "
                  f"median time on the curve {sorted(r['g'] - r['created'] for r in missed)[len(missed) // 2] / 60:.1f} min")


if __name__ == "__main__":
    asyncio.run(main())
