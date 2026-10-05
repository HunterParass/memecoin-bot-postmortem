"""Beyond BOOST: what every kind of graduated pump.fun coin does in the 24 hours after graduating (Oct 5).

Our bot only trades the BOOST window: buy on the curve at 85%+, sell 300 s after graduation. Everything after that
was last measured on summer data (POSTMORTEM: coins bought 7-90 min after graduation lost -51% in 6 h on
average). This looks at October's coins again, every kind, with 1-minute prices for 24 hours after graduation:

  segments   standard curve with the BOOST buyback (what our bot trades), Mayhem coins (no buyback; pump.fun's AI
             agent trades them for their first 24 h), coins paired with USDC or another quote, and one-buy launches
             (created and graduated within a minute)
  entries    5 min, 10 min, 30 min, 1 h, 6 h after graduation (after the BOOST is over), and the simple filters a
             trader might use there: only coins still above / far below the graduation price
  horizons   held 1 h, 6 h, until 24 h after graduation

Returns are price ratios from the 1-minute closes (a coin with no trades keeps its last price), before and after a
3.5% round trip (PumpSwap 1.25% a side plus network fees and some slippage at ~0.05 SOL). Averages, medians, the
share that doubled, and the average without the best 2% (one 50x coin can make an average).

  python research/market_map_study.py --list data/sandwich/list.jsonl --out data/market_map
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import statistics as st
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402

SOL_MINT = "11111111111111111111111111111111"
DAY = 86400
ENTRIES = (300, 600, 1800, 3600, 6 * 3600)
HOLDS = (3600, 6 * 3600, None)          # None: until 24 h after graduation
COST = 0.035


async def download(coins: list[dict], out: Path, rate: float) -> None:
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    now, n = time.time(), 0
    try:
        for c in coins:
            f = out / f"{c['mint']}.json"
            if f.exists():
                continue
            try:
                g = await api.graduated_at(c["mint"])
                if g is None or g > now - 3600:
                    continue                               # too fresh for even the 1 h numbers; try again later
                # pump.fun returns the newest `limit` candles before beforeTs (createdTs doesn't page), so page
                # backwards until the window's start
                seen, before = {}, int(min(g + DAY, now))
                for _ in range(4):
                    page = await api.get(f"/v2/coins/{c['mint']}/candles", params={
                        "interval": "1m", "currency": "SOL", "limit": 1000, "createdTs": int((g - 120) * 1000),
                        "beforeTs": before})
                    page = [[int(x["timestamp"]) / 1000, float(x["close"])] for x in page or []]
                    seen.update((t, [t, p]) for t, p in page)
                    if len(page) < 1000 or min(t for t, _ in page) <= g - 120:
                        break
                    before = int(min(t for t, _ in page))
                rows = list(seen.values())
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({**c, "g": g, "fetched": now, "candles": sorted(rows)}))
            n += 1
            if n % 100 == 0:
                print(f"{n} saved", flush=True)
    finally:
        await api.close()


def segment(d: dict) -> str:
    if (d.get("quote_mint") or SOL_MINT) != SOL_MINT:
        return "other quote (USDC, ...)"
    if d.get("boost_mode") == "NONE":
        return "Mayhem (no buyback)"
    if d["g"] - d["created_ms"] / 1000 < 60:
        return "one-buy launch (BOOST)"
    return "BOOST (what our bot trades)"


class Path_:
    def __init__(self, d: dict):
        self.g = d["g"]
        self.ts = [t for t, _ in d["candles"]]
        self.px = [p for _, p in d["candles"]]
        self.end = min(d["g"] + DAY, d["fetched"])
        curve = [p for t, p in d["candles"] if t < self.g]
        self.gp = curve[-1] if curve else (self.px[0] if self.px else None)

    def at(self, t: float) -> float | None:
        if t > self.end:
            return None
        i = bisect.bisect_right(self.ts, t) - 1
        return self.px[i] if i >= 0 else None


def summary(xs: list[float]) -> str:
    if len(xs) < 5:
        return f"{len(xs)} trades"
    xs = sorted(xs)
    trim = xs[:max(1, int(len(xs) * 0.98))]
    net = [x * (1 - COST) - 1 for x in xs]
    return (f"{len(xs):4d} trades: avg {st.mean(xs) - 1:+7.1%} gross, {st.mean(net):+7.1%} net, median "
            f"{st.median(xs) - 1:+6.1%}, without the best 2% {st.mean(trim) * (1 - COST) - 1:+6.1%} net, "
            f"2x+ {sum(x >= 2 for x in xs) / len(xs):4.0%}")


def analyse(out: Path) -> None:
    files = [json.loads(f.read_text()) for f in out.glob("*.json")]
    files = [d for d in files if d.get("candles")]
    by_seg: dict[str, list[Path_]] = {}
    for d in files:
        p = Path_(d)
        if p.gp:
            by_seg.setdefault(segment(d), []).append(p)
    print(f"{len(files)} graduated coins with 1-minute prices; prices are x the graduation price (last curve close)")
    for seg, paths in sorted(by_seg.items(), key=lambda kv: -len(kv[1])):
        print(f"\n== {seg}: {len(paths)} coins")
        marks = (300, 1800, 3600, 6 * 3600, DAY)
        cells = []
        for m in marks:
            xs = [p.at(p.g + m) / p.gp for p in paths if p.at(p.g + m)]
            if xs:
                cells.append(f"+{m // 60 if m < 3600 else m // 3600}{'m' if m < 3600 else 'h'} median "
                             f"{st.median(xs):.2f} ({len(xs)})")
        print("   the price after graduation: " + ", ".join(cells))
        for e in ENTRIES:
            for h in HOLDS:
                rets = {"all": [], "above grad. price": [], "under 0.3x": []}
                for p in paths:
                    a = p.at(p.g + e)
                    b = p.at(p.g + e + h) if h else p.at(p.g + DAY)
                    if not a or not b or (h is None and e >= DAY):
                        continue
                    r = b / a
                    rets["all"].append(r)
                    rel = a / p.gp
                    if rel >= 1.0:
                        rets["above grad. price"].append(r)
                    elif rel < 0.3:
                        rets["under 0.3x"].append(r)
                hold = f"{h // 3600} h" if h else "to 24 h"
                start = f"{e // 60} min" if e < 3600 else f"{e // 3600} h"
                for k, xs in rets.items():
                    if len(xs) >= 20:
                        print(f"   buy at +{start:>6}, hold {hold:>7}, {k:>17}: {summary(xs)}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True, help="list.jsonl from research/boost_week_download.py")
    ap.add_argument("--out", required=True)
    ap.add_argument("--rate", type=float, default=2.0)
    ap.add_argument("--analyse", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if not args.analyse:
        coins = [json.loads(x) for x in Path(args.list).read_text().splitlines()]
        await download(coins, out, args.rate)
    analyse(out)


if __name__ == "__main__":
    asyncio.run(main())
