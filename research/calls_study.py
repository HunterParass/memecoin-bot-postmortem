"""Following Telegram calls: does buying when a channel calls a pump.fun token make money?

The public calls dataset has 8,023 calls (token, time, market cap at the call, channel id). For each
one this downloads pump.fun's 1-minute candles from the call onward, then simulates buying 1 or 5
minutes after the call with realistic costs and simple exits, and checks whether some channels are
worth following: channels are scored on the earlier calls and followed on the later ones.

  python research/calls_study.py --calls calls.jsonl --out data/call_candles

The calls are mostly on bonding-curve tokens, so this is also a test of buying on the curve (#7).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

import httpx

CANDLES_URL = ("https://swap-api.pump.fun/v2/coins/{mint}/candles?interval=1m&currency=USD&limit=1000"
               "&createdTs={created_ms}&beforeTs={before_s}")
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
HOLD_H = 6.0
# per side on the bonding curve: pump.fun fee ~1.25% + ~2% slippage; plus two ~0.0005 SOL network fees on 0.07 SOL
SIDE_PCT, SIZE_SOL, TX_SOL = 3.25, 0.07, 0.0005


async def download(calls: list[dict], out: Path, concurrency: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(concurrency)
    done = {p.stem for p in out.glob("*.json")}
    todo = [c for c in calls if f"{c['mint']}_{int(c['t'])}" not in done]
    stats: dict[str, int] = defaultdict(int)
    async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
        async def one(c: dict) -> None:
            url = CANDLES_URL.format(mint=c["mint"], created_ms=int(c["t"] * 1000), before_s=int(c["t"] + HOLD_H * 3600))
            async with sem:
                rows = None
                for k in range(15):
                    try:
                        r = await client.get(url)
                    except httpx.TransportError:
                        await asyncio.sleep(1 + k)
                        continue
                    if r.status_code in (429, 500, 502, 503):
                        await asyncio.sleep(1 + k)
                        continue
                    rows = r.json() if r.status_code == 200 else []
                    break
            if rows is None:
                stats["failed"] += 1
                return
            candles = [[int(x["timestamp"]) // 1000, float(x["open"]), float(x["high"]), float(x["low"]),
                        float(x["close"]), float(x["volume"])] for x in rows if int(x["timestamp"]) // 1000 >= c["t"] - 60]
            (out / f"{c['mint']}_{int(c['t'])}.json").write_text(json.dumps({**c, "candles": candles}))
            stats["ok" if candles else "empty"] += 1
            if sum(stats.values()) % 500 == 0:
                print(f"progress {sum(stats.values())}/{len(todo)} {dict(stats)}", flush=True)
        await asyncio.gather(*(one(c) for c in todo))
    print(f"downloaded {dict(stats)}", flush=True)


def simulate(c: list[list[float]], call_ts: float, delay_min: int, stop: float, tp: float) -> float | None:
    """Buy at the open of the first candle starting `delay_min`+ minutes after the call; sell at -stop%
    or +tp% (checked candle by candle, the stop first when both are touched) or at the last close
    within HOLD_H hours. Net return in %."""
    after = [x for x in c if x[0] >= call_ts + delay_min * 60 and x[0] <= call_ts + HOLD_H * 3600]
    if not after or after[0][1] <= 0:
        return None
    entry = after[0][1]
    exit_px = after[-1][4]
    for x in after:
        if x[3] <= entry * (1 - stop / 100):
            exit_px = entry * (1 - stop / 100)
            break
        if x[2] >= entry * (1 + tp / 100):
            exit_px = entry * (1 + tp / 100)
            break
    side = SIDE_PCT / 100
    net = exit_px / entry * (1 - side) ** 2 - 2 * TX_SOL / SIZE_SOL
    return (net - 1) * 100


def summarize(name: str, v: list[float]) -> None:
    if not v:
        print(f"  {name:48s}     0")
        return
    s = sorted(v)
    k = max(1, len(s) // 50)
    trim = s[k:-k] if len(s) > 2 * k else s
    print(f"  {name:48s} {len(v):5d}  avg {statistics.mean(v):+7.1f}%  trimmed {statistics.mean(trim):+7.1f}%"
          f"  median {statistics.median(v):+6.1f}%  win {sum(x > 0 for x in v) / len(v):4.0%}")


def analyze(out: Path) -> None:
    calls = [json.loads(p.read_text()) for p in out.glob("*.json")]
    calls = [c for c in calls if c["candles"]]
    calls.sort(key=lambda c: c["t"])
    cut = int(len(calls) * 0.6)
    early, late = calls[:cut], calls[cut:]
    print(f"{len(calls)} calls with candles; learn on {len(early)}, test on {len(late)}")
    print("\n#2 follow every call (stop / take-profit, 6-hour limit, curve fees + slippage)")
    for delay in (1, 5):
        for stop, tp in ((30, 100), (50, 100), (30, 50), (90, 1000)):
            v = [r for c in calls if (r := simulate(c["candles"], c["t"], delay, stop, tp)) is not None]
            summarize(f"buy {delay} min after the call, stop {stop}%, target +{tp}%", v)
    print("\n   by market cap at the call (buy 1 min after, stop 30, target +100)")
    for lo, hi in ((0, 7_000), (7_000, 15_000), (15_000, 40_000), (40_000, 1e12)):
        v = [r for c in calls if lo <= c["mc"] < hi and (r := simulate(c["candles"], c["t"], 1, 30, 100)) is not None]
        summarize(f"called at ${lo:,.0f}-{hi:,.0f}" if hi < 1e12 else f"called above ${lo:,.0f}", v)
    print("\n#3 channels: scored on the earlier 60% of calls, followed on the later 40%")
    by_ch: dict[int, list[float]] = defaultdict(list)
    for c in early:
        r = simulate(c["candles"], c["t"], 1, 30, 100)
        if r is not None:
            by_ch[c.get("tg")].append(r)
    good = {ch for ch, v in by_ch.items() if len(v) >= 20 and statistics.mean(v) > 0 and statistics.median(v) > -30}
    ranked = sorted(((statistics.mean(v), ch) for ch, v in by_ch.items() if len(v) >= 20), reverse=True)
    top5 = {ch for _, ch in ranked[:5]}
    print(f"  {len(by_ch)} channels in the early calls; {len(good)} with 20+ calls and a positive average")
    for name, chans in (("channels positive in the early calls", good), ("the 5 best early channels", top5),
                        ("all channels", None)):
        v = [r for c in late if (chans is None or c.get("tg") in chans)
             and (r := simulate(c["candles"], c["t"], 1, 30, 100)) is not None]
        summarize(f"later calls: {name}", v)
    rng = random.Random(3)
    v = []
    for c in late:
        cs = c["candles"]
        if len(cs) > 10:
            j = rng.randint(0, len(cs) - 5)
            r = simulate(cs, cs[j][0] + 60, 0, 30, 100)
            if r is not None:
                v.append(r)
    summarize("later calls: a random minute instead of the call", v)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls")
    ap.add_argument("--out", required=True)
    ap.add_argument("--concurrency", type=int, default=8)
    args = ap.parse_args()
    if args.calls:
        calls = [json.loads(x) for x in Path(args.calls).read_text().splitlines() if x.strip()]
        asyncio.run(download(calls, Path(args.out), args.concurrency))
    analyze(Path(args.out))


if __name__ == "__main__":
    main()
