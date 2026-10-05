"""How often do sandwich bots hit buys and sales of our size on BOOST coins? (Oct 5, Ideas #235)

Paper can't be sandwiched, and research/COSTS.md could only quote Solana-wide numbers (28M attacks in 3 years).
pump.fun's trade history gives every trade's slot and its place inside the slot, so the sandwiches on our own
kind of coin can be counted: for the graduated coins of the last ~day (with the buyback, paired with SOL: what
the scanner trades), every trade

  - in the 90 s before graduation (the curve, where our rule buys at 85%+), and
  - from 280 to 320 s after graduation (PumpSwap, where it sells at 300 s),

then, by trade size: the share of buys (sales) caught in a same-slot sandwich and what the bot took from them
(execution/sandwich.py). Our trades are ~0.04 SOL in paper, 0.01-0.03 SOL if real money starts small.

  python research/sandwich_study.py --out data/sandwich --rate 0.5          # download (resumes), then the tables
  python research/sandwich_study.py --out data/sandwich --analyse
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics as st
import sys
import time
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from boost_week_download import list_coins  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.execution.sandwich import Trade, find_sandwiches  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

SOL_MINT = "11111111111111111111111111111111"
WINDOWS = {"buy": (-90.0, 0.0), "sell": (280.0, 320.0)}     # seconds from graduation
SIZES = (0.0, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0, float("inf"))


async def fetch(api: PumpSwapApi, mint: str, since: float, before: float, pages: int):
    for attempt in range(8):
        try:
            return await api.trades_detail(mint, since, before, pages)
        except ApiError as exc:
            if exc.status != 429 or attempt == 7:
                raise
            await asyncio.sleep(61)
    return [], False


async def download(out: Path, rate: float, limit: int) -> None:
    coins = await list_coins(1.0, out / "list.jsonl")
    todo = [c for c in coins if c.get("boost_mode") != "NONE" and (c.get("quote_mint") or SOL_MINT) == SOL_MINT]
    print(f"{len(coins)} graduated coins listed, {len(todo)} SOL pairs with the buyback; fetching up to {limit}",
          flush=True)
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8     # wait as long as pump.fun asks (Retry-After ~26 s)
    now, n = time.time(), 0
    try:
        for c in todo[:limit]:
            f = out / f"{c['mint']}.json"
            if f.exists():
                continue
            try:
                g = await api.graduated_at(c["mint"])
                if g is None or g > now - 400:
                    f.write_text(json.dumps({**c, "g": g, "skipped": "not graduated long enough ago"}))
                    continue
                data = {}
                for side, (a, b) in WINDOWS.items():
                    trades, complete = await fetch(api, c["mint"], g + a, g + b, 12 if side == "buy" else 6)
                    data[side] = {"complete": complete, "trades": [asdict(t) for t in trades]}
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({**c, "g": g, **data}))
            n += 1
            if n % 25 == 0:
                print(f"{n} saved", flush=True)
    finally:
        await api.close()


def bucket(sol: float) -> int:
    return max(i for i, lo in enumerate(SIZES[:-1]) if sol >= lo)


def label(i: int) -> str:
    lo, hi = SIZES[i], SIZES[i + 1]
    return f"{lo:g}+ SOL" if hi == float("inf") else f"{lo:g}-{hi:g} SOL"


def analyse(out: Path) -> None:
    files = [json.loads(f.read_text()) for f in out.glob("*.json") if f.name != "list.jsonl"]
    files = [d for d in files if not d.get("skipped") and "buy" in d]
    print(f"{len(files)} BOOST coins (graduated, with the buyback, paired with SOL), "
          f"{sum(d['buy']['complete'] for d in files)} with the whole 90 s before graduation")
    for side, word in (("buy", "buys on the curve, the 90 s before graduation"),
                       ("sell", "sales on PumpSwap, 280-320 s after graduation")):
        n_by, hit_by, loss_by = defaultdict(int), defaultdict(int), defaultdict(list)
        coins_hit, bots, profit, spans = 0, defaultdict(int), 0.0, []
        for d in files:
            trades = [Trade(**t) for t in d[side]["trades"]]
            sws = [s for s in find_sandwiches(trades) if s.side_buy == (side == "buy")]
            coins_hit += bool(sws)
            caught = {}
            for s in sws:
                bots[s.bot] += 1
                spans.append(s.span)
                profit += s.profit_sol
                for v in s.victims:
                    caught[(v.slot, v.idx)] = s.loss_pct(v)
            bots_here = {s.bot for s in sws}
            for t in trades:
                if t.is_buy != (side == "buy") or t.wallet in bots_here and (t.slot, t.idx) not in caught:
                    continue
                b = bucket(t.sol)
                n_by[b] += 1
                if (t.slot, t.idx) in caught:
                    hit_by[b] += 1
                    loss_by[b].append(caught[(t.slot, t.idx)])
        total = sum(n_by.values())
        print(f"\n{word}: {total:,} trades, {sum(hit_by.values()):,} sandwiched on {coins_hit} of {len(files)} coins "
              f"by {len(bots)} bot wallets (top 3: {sorted(bots.values(), reverse=True)[:3]}), bots made "
              f"{profit:+.2f} SOL"
              + (f"; {sum(x <= 5 for x in spans)} of {len(spans)} tight bundles (the bot's two legs 5 or fewer "
                 f"transactions apart), the rest same-block flips" if spans else ""))
        for b in sorted(n_by):
            losses = loss_by[b]
            extra = (f", the bot took {st.mean(losses):.1f}% of the trade on average (median "
                     f"{st.median(losses):.1f}%, worst {max(losses):.1f}%)") if losses else ""
            print(f"   {label(b):>12}: {n_by[b]:6,} trades, {hit_by[b] / n_by[b]:6.1%} sandwiched{extra}")
        ours = [x for b in (1, 2) for x in loss_by[b]]
        n_ours = n_by[1] + n_by[2]
        if n_ours:
            print(f"   our size (0.01-0.1 SOL): expected cost {sum(ours) / n_ours:.2f}% a trade "
                  f"({len(ours)} of {n_ours:,} hit)")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--rate", type=float, default=0.5)
    ap.add_argument("--limit", type=int, default=250, help="coins to fetch")
    ap.add_argument("--analyse", action="store_true", help="only print the tables from what's downloaded")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if not args.analyse:
        await download(out, args.rate, args.limit)
    analyse(out)


if __name__ == "__main__":
    asyncio.run(main())
