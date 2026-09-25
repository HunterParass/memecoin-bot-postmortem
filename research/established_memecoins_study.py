"""Can a slow home bot trade *established* Solana memecoins profitably? A first look.

Fresh pump.fun graduations lose money before costs and pay ~6% a round trip (research/
REAL_DATA_RESULTS.md). Big memecoins are the opposite case: pool fees ~0.25-0.3%, Jupiter ~0.1%,
deep liquidity, less manipulation, and moves that play out over hours or days, so a 2-5 second
bot is not at a disadvantage. This downloads hourly candles for a fixed list of well-known
Solana memecoins (winners and fallen ones alike) and tests simple trend and dip rules against
buy-and-hold and random entries on the same coins, first half vs second half of the period.

  python research/established_memecoins_study.py --out data/established

Caveat: the list is picked today, so coins that died completely are under-represented. Compare
rules with buy-and-hold and random entries on the same coins, not with zero.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
from pathlib import Path

from memebot.data.geckoterminal import GeckoTerminal

COINS = {  # symbol: mint
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "WIF": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
    "POPCAT": "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr",
    "FARTCOIN": "9BB6NFEcjBCtnNLFko2FqVQBq8HHM13kCyYcdQbgpump",
    "PENGU": "2zMMhcVQEXDtdE6vsFS7S7D5oUodfJHE8vd1gnBouauv",
    "TRUMP": "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN",
    "MEW": "MEW1gQWJ3nEXg2qgERiKu7FAFj79PHvQVREQUzScPP5",
    "MOODENG": "ED5nyyWEzpPPiWimP8vYm7sD7TD3LAt3Q3gRTWHzPJBY",
    "GOAT": "CzLSujWBLFsSjncfkh59rUFqvafWcY5tzedWJSuypump",
    "PNUT": "2qEHjDLDLbuBgRYvsxhc5D6uDWAivNFZGan56P1tpump",
    "BOME": "ukHH6c7mMyiWCf1b9pnWe25TSpkDDt3H5pQZgZ74J82",
    "GIGA": "63LfDmNb3MQ8mw9MtZ2To9bEA2M71kZUUGq5tiJxcqj9",
    "USELESS": "Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk",
    "MICHI": "5mbK36SZ7J19An8jFochhQS4of8g6BwUjbeCSxBSoWdp",
    "CHILLGUY": "Df6yfrKC8kZE3KNkrHERKzAetSxbrWeniQfyJY4Jpump",
    "MELANIA": "FUAfBo2jgks6gB4Z4LfZkqSZgzNucisEHqnNebaRxM1P",
    "RETARDIO": "6ogzHhzdrQr9Pgv6hZ2MNze7UrzBMAFyBBWUYp1Fhitx",
    "ZEREBRO": "8x5VqbHA8D7NkD52uNuS5nnt3PwA8pLD34ymskeSo2Wn",
}
ROUND_TRIP_COST_PCT = 1.2   # pool ~0.3% + Jupiter ~0.1% a side, ~0.2% slippage a side, low-priority tx fees


async def download(out: Path, pages: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    gt = GeckoTerminal("https://api.geckoterminal.com/api/v2", rate_per_s=0.3, timeout_s=30)
    try:
        for sym, mint in COINS.items():
            path = out / f"{sym}.json"
            if path.exists():
                continue
            try:
                pools = await gt.token_pools(mint)
            except Exception as exc:
                print(f"skip {sym}: {exc}", flush=True)
                continue
            pools = [p for p in pools if p.reserve_usd]
            if not pools:
                print(f"skip {sym}: no pool", flush=True)
                continue
            pool = max(pools, key=lambda p: p.reserve_usd or 0)
            candles: dict[float, list[float]] = {}
            before = None
            for _ in range(pages):
                try:
                    page = await gt.ohlcv(pool.address, "hour", 1, before=before, limit=1000)
                except Exception as exc:
                    print(f"{sym}: page failed: {exc}", flush=True)
                    break
                if not page:
                    break
                for c in page:
                    candles[c[0]] = c
                before = int(page[0][0])
            rows = [candles[t] for t in sorted(candles)]
            path.write_text(json.dumps({"symbol": sym, "mint": mint, "pool": pool.address, "dex": pool.dex,
                                        "liquidity_usd": pool.reserve_usd, "candles": rows}))
            print(f"{sym}: {len(rows)} hourly candles, pool {pool.dex}, liquidity ${pool.reserve_usd:,.0f}", flush=True)
    finally:
        await gt.close()


def daily(candles: list[list[float]]) -> list[list[float]]:
    days: dict[int, list[float]] = {}
    for ts, o, h, lo, c, v in candles:
        d = int(ts // 86400)
        if d not in days:
            days[d] = [d * 86400.0, o, h, lo, c, v]
        else:
            x = days[d]
            x[2], x[3], x[4], x[5] = max(x[2], h), min(x[3], lo), c, x[5] + v
    return [days[d] for d in sorted(days)]


def trades_for(rule: str, d: list[list[float]], rng: random.Random) -> list[tuple[int, int]]:
    """(entry day index, exit day index) pairs; entries at the next day's open after a signal."""
    closes = [x[4] for x in d]
    out, i, n = [], 20, len(d)
    while i < n - 1:
        c = closes[i]
        sma20 = statistics.mean(closes[i - 19 : i + 1])
        hi20 = max(closes[i - 20 : i])
        hi7 = max(x[2] for x in d[i - 6 : i + 1])
        enter = {
            "trend (close > 20-day average)": c > sma20 and closes[i - 1] <= statistics.mean(closes[i - 20 : i]),
            "breakout (new 20-day high)": c > hi20,
            "dip (30% under 7-day high)": c < 0.7 * hi7,
            "random": rng.random() < 0.08,
        }[rule]
        if not enter:
            i += 1
            continue
        j = i + 1
        entry = d[j][1]
        while j < n - 1:
            cj = closes[j]
            if rule.startswith("trend") and cj < statistics.mean(closes[j - 19 : j + 1]):
                break
            if rule.startswith("breakout") and cj < min(closes[j - 10 : j]):
                break
            if rule.startswith("dip") and (cj >= entry * 1.2 or cj <= entry * 0.75 or j - i >= 7):
                break
            if rule == "random" and j - i >= 5:
                break
            j += 1
        out.append((i + 1, j + 1 if j + 1 < n else n - 1))
        i = j + 1
    return out


def evaluate(folder: Path) -> None:
    coins = {p.stem: json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))}
    rules = ["trend (close > 20-day average)", "breakout (new 20-day high)", "dip (30% under 7-day high)", "random"]
    print(f"\n{len(coins)} coins, daily rules on hourly data, {ROUND_TRIP_COST_PCT}% round-trip cost")
    for half in ("first half", "second half", "all"):
        print(f"-- {half}")
        bh = []
        results: dict[str, list[float]] = {r: [] for r in rules}
        for sym, j in coins.items():
            d = daily(j["candles"])
            if len(d) < 60:
                continue
            mid = len(d) // 2
            d = d[:mid] if half == "first half" else d[mid - 20:] if half == "second half" else d
            bh.append((d[-1][4] / d[20][1] - 1) * 100)
            rng = random.Random(sym)
            for r in rules:
                for a, b in trades_for(r, d, rng):
                    results[r].append((d[b][1] / d[a][1] - 1) * 100 - ROUND_TRIP_COST_PCT)
        print(f"  buy and hold (per coin): avg {statistics.mean(bh):+6.1f}%  median {statistics.median(bh):+6.1f}%")
        for r in rules:
            v = results[r]
            if v:
                print(f"  {r:32s} {len(v):4d} trades  avg {statistics.mean(v):+6.1f}%  median {statistics.median(v):+6.1f}%"
                      f"  win {sum(x > 0 for x in v) / len(v):4.0%}  sum {sum(v):+7.0f}%")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--pages", type=int, default=3, help="1,000 hourly candles (~41 days) per page")
    args = ap.parse_args()
    asyncio.run(download(Path(args.out), args.pages))
    evaluate(Path(args.out))


if __name__ == "__main__":
    main()
