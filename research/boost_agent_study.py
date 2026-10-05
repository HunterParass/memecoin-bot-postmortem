"""Anatomy of pump.fun's BOOST buyback agent (Oct 5, Ideas #246).

The BOOST cliff (research/boost_cliff_study.py) comes a median 361 s after graduation, and in BULLISH one wallet
bought every ~12 s until 4 s before the dump. Is the buyback a fixed schedule (so the cliff is predictable), and
is it one wallet for every coin? For a sample of BOOST coins from the cliff study, every trade from graduation to
+420 s; the agent = the wallet that bought the most SOL there in 8+ separate buys and never sold. Per coin: its
buys, total SOL, spacing, first and last buy, and the cliff second.

  python research/boost_agent_study.py --cliff data/cliff --out data/agent --n 10
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics as st
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.execution.sandwich import Trade  # noqa: E402


def cliff_second(d: dict) -> float | None:
    cs, g = d["candles"], d["g"]
    curve = [c for c in cs if c[0] < g]
    if not curve:
        return None
    gp = curve[-1][2]
    for t, low, c in cs:
        if t >= g and c / gp < 0.3:
            return t - g
    return None


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cliff", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=10)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    picks = []
    for f in sorted(Path(args.cliff).glob("*.json")):
        d = json.loads(f.read_text())
        if d.get("boost_mode") == "NONE" or d["g"] - d["created_ms"] / 1000 < 60 or not d["candles"]:
            continue
        picks.append((d, cliff_second(d)))
    # half with a clean cliff, half without, spread over the day
    with_c = [p for p in picks if p[1] is not None][:: max(1, len(picks) // args.n)][: args.n // 2]
    without = [p for p in picks if p[1] is None][:: max(1, len(picks) // args.n)][: args.n - len(with_c)]
    api = PumpSwapApi(rate_per_s=0.5)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    try:
        for d, _ in with_c + without:
            f = out / f"{d['mint']}.json"
            if f.exists():
                continue
            trades, complete = await api.trades_detail(d["mint"], d["g"], d["g"] + 420, 25)
            f.write_text(json.dumps({"mint": d["mint"], "symbol": d.get("symbol"), "g": d["g"], "complete": complete,
                                     "cliff": cliff_second(d), "trades": [asdict(t) for t in trades]}))
            print(f"{d.get('symbol')}: {len(trades)} trades, complete {complete}", flush=True)
    finally:
        await api.close()

    agents = defaultdict(int)
    print()
    for f in sorted(out.glob("*.json")):
        d = json.loads(f.read_text())
        trades = [Trade(**t) for t in d["trades"]]
        g = d["g"]
        by = defaultdict(list)
        sold = set()
        for t in trades:
            if t.is_buy:
                by[t.wallet].append(t)
            else:
                sold.add(t.wallet)
        cands = [(sum(x.sol for x in v), w, v) for w, v in by.items() if len(v) >= 8 and w not in sold]
        if not cands:
            print(f"{d['symbol']:>10}: no agent-like wallet ({len(trades)} trades, complete {d['complete']})")
            continue
        total, w, buys = max(cands)
        agents[w] += 1
        times = sorted(b.ts - g for b in buys)
        gaps = [b - a for a, b in zip(times, times[1:])]
        sizes = [b.sol for b in sorted(buys, key=lambda b: b.ts)]
        cl = d["cliff"]
        print(f"{d['symbol']:>10}: agent {w[:6]}.. {len(buys)} buys, {total:.2f} SOL, first {times[0]:.0f} s, last "
              f"{times[-1]:.0f} s, spacing median {st.median(gaps):.1f} s (min {min(gaps):.0f}, max {max(gaps):.0f}), "
              f"size {min(sizes):.2f}-{max(sizes):.2f} SOL; cliff "
              + (f"{cl:.0f} s ({cl - times[-1]:+.0f} s after its last buy)" if cl is not None else "none (faded/held)")
              + ("" if d["complete"] else " [trades cut off]"))
    print(f"\nagent wallets: {len(agents)} distinct across {sum(agents.values())} coins: "
          + ", ".join(f"{w[:6]}.. x{n}" for w, n in sorted(agents.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    asyncio.run(main())
