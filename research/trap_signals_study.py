"""Do "trap" signals seen before graduation predict what a graduated coin does next?

The candle replays can't test the bot's safety checks, because they only have prices. pump.fun's trade
history has every wallet's buys and sells, so several of those checks can be rebuilt as they stood at
the moment of graduation:

  top-buyer concentration  how much of the net supply bought on the curve the top 1 / 10 wallets hold
  launch bundles           share of curve buying done in the first 5 seconds (bundles, snipers)
  creator selling          did the opening buyer (normally the creator) sell half+ before graduation
  flippers                 share of buy volume from wallets that already sold most of it again
  buyer breadth            number of different buying wallets
  wash-like churn          buy+sell volume per unique wallet
  final rush               share of curve volume in its last 5 minutes

Each is checked against the post-graduation outcome of the migration rule (wait 7 minutes, bot exits,
real fees) on graduated pools saved by research/fetch_pump_graduations.py, learned on the earlier half
and checked on the later half.

  python research/trap_signals_study.py --dir data/calls_all/grad --sol-prices sol_daily.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from copy_trading_study import HEADERS, TRADES_URL, _ts, get  # noqa: E402
from curve_features_study import outcome  # noqa: E402
from entry_features_study import load_sol  # noqa: E402

from memebot.backtest.candles import TS, PoolHistory, _simulate_trade  # noqa: E402
from memebot.config import Config  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402

MAX_PAGES = 30  # 3,000 curve trades; busier curves are skipped (their launch trades would be cut off)


async def curve_trades(client, mint: str, graduated: float) -> tuple[list[list], bool]:
    """Every bonding-curve trade before graduation, oldest first, in chain order (the API returns them
    newest first, ordered by slot and index, so the list is simply reversed). (trades, complete?)"""
    cursor, out = f"9999999999999999999999-{int(graduated * 1000)}", []
    for _ in range(MAX_PAGES):
        d = await get(client, TRADES_URL.format(mint=mint, cursor=cursor))
        if not d or not d.get("trades"):
            return out[::-1], True
        for t in d["trades"]:
            if t.get("program") == "pump":
                out.append([_ts(t["timestamp"]), t["userAddress"], t["type"] == "buy", float(t["amountSol"]),
                            float(t["baseAmount"])])
        page = d.get("pagination") or {}
        if not page.get("hasMore"):
            return out[::-1], True
        cursor = page["nextCursor"]
    return out[::-1], False


def features(trades: list[list]) -> dict[str, float]:
    if len(trades) < 10:
        return {}
    start, end = trades[0][0], trades[-1][0]
    creator = next(t[1] for t in trades if t[2]) if any(t[2] for t in trades) else ""  # the opening buy
    buy_sol = sum(t[3] for t in trades if t[2])
    net: dict[str, float] = defaultdict(float)
    bought: dict[str, float] = defaultdict(float)
    sold: dict[str, float] = defaultdict(float)
    vol: dict[str, float] = defaultdict(float)
    for ts, w, is_buy, sol, amt in trades:
        vol[w] += sol
        if is_buy:
            net[w] += amt
            bought[w] += sol
        else:
            net[w] -= amt
            sold[w] += sol
    holders = sorted((v for v in net.values() if v > 0), reverse=True)
    held = sum(holders) or 1.0
    early = sum(t[3] for t in trades if t[2] and t[0] - start <= 5)
    flip = sum(b for w, b in bought.items() if sold[w] >= 0.5 * b)
    last5 = sum(t[3] for t in trades if t[0] >= end - 300)
    total = sum(t[3] for t in trades) or 1.0
    buyers = [w for w, b in bought.items() if b > 0]
    return {
        "creator": creator,
        "top1_share": holders[0] / held if holders else 0.0,
        "top10_share": sum(holders[:10]) / held if holders else 0.0,
        "launch_5s_share": early / buy_sol if buy_sol else 0.0,
        "creator_sold": float(sold[creator] > 0.5 * bought[creator]) if bought[creator] else 0.0,
        "flipper_share": flip / buy_sol if buy_sol else 0.0,
        "buyers": float(len(buyers)),
        "churn_per_wallet": total / max(1, len(vol)),
        "last5min_share": last5 / total,
        "curve_minutes": (end - start) / 60,
    }


async def build(pool_dir: Path, cache: Path, concurrency: int) -> dict[str, dict]:
    have: dict[str, dict] = {}
    if cache.exists():
        for line in cache.read_text().splitlines():
            d = json.loads(line)
            have[d["pool"]] = d
    files = [f for f in sorted(pool_dir.glob("*.json")) if f.stem not in have]
    sem = asyncio.Semaphore(concurrency)
    async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
        async def one(f: Path):
            ph = PoolHistory.load(f)
            async with sem:
                try:
                    trades, complete = await curve_trades(client, ph.base_mint, ph.created_at)
                except Exception as exc:
                    print(f"error {f.stem[:8]}: {exc}", flush=True)
                    return
            row = {"pool": f.stem, "complete": complete, **features(trades)}
            have[f.stem] = row
            with cache.open("a") as out:
                out.write(json.dumps(row) + "\n")
            if len(have) % 200 == 0:
                print(f"curve trades for {len(have)} pools", flush=True)
        await asyncio.gather(*(one(f) for f in files))
    return have


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--no-download", action="store_true", help="analyze what's already downloaded")
    ap.add_argument("--outcome", choices=["migration", "minute7"], default="migration",
                    help="the migration rule's trade, or a buy at minute 7 for every coin")
    args = ap.parse_args()
    pool_dir = Path(args.dir)
    cache = pool_dir.parent / (pool_dir.name + "_traps.jsonl")
    if args.no_download:
        feats = {d["pool"]: d for d in map(json.loads, cache.read_text().splitlines())}
    else:
        feats = asyncio.run(build(pool_dir, cache, args.concurrency))
    sol_at = load_sol(args.sol_prices)
    cfg = Config()
    costs = CostModel(cfg.execution)
    rows = []
    for f in sorted(pool_dir.glob("*.json")):
        fe = feats.get(f.stem)
        if not fe or not fe.get("complete") or "top1_share" not in fe:
            continue
        ph = PoolHistory.load(f)
        if not ph.created_at or not ph.candles or ph.candles[0][TS] - ph.created_at > 120:
            continue
        if args.outcome == "migration":
            ret = outcome(ph, cfg, costs, sol_at(ph.created_at))
        else:  # every coin: buy at minute 7 after graduation, bot exits and fees
            i = next((k for k, x in enumerate(ph.candles) if x[TS] >= ph.created_at + 420), None)
            tr = None if i is None else _simulate_trade(ph.candles, i, cfg.exits_for("migration"), costs, 0.07,
                                                         sol_at(ph.created_at), ph.liquidity_usd, "migration",
                                                         dex_id="pumpswap")
            ret = tr.ret_pct if tr else None
        if ret is not None:
            rows.append({"opened": ph.created_at, "ret": ret, **fe})
    rows.sort(key=lambda r: r["opened"])
    half = len(rows) // 2
    train, test = rows[:half], rows[half:]
    cut = datetime.fromtimestamp(rows[half]["opened"], tz=timezone.utc) if rows else None
    print(f"{len(rows)} trades ({args.outcome}) with a full curve history; split {cut:%Y-%m-%d}")
    print(f"all: train {statistics.mean(r['ret'] for r in train):+.1f}%, test {statistics.mean(r['ret'] for r in test):+.1f}%")
    edges = {
        "top1_share": [0, 0.03, 0.05, 0.08, 0.12, 0.2, 1.01],
        "top10_share": [0, 0.2, 0.3, 0.4, 0.5, 0.65, 1.01],
        "launch_5s_share": [0, 0.01, 0.05, 0.1, 0.2, 0.4, 1.01],
        "creator_sold": [0, 0.5, 1.01],
        "flipper_share": [0, 0.3, 0.45, 0.6, 0.75, 1.01],
        "buyers": [0, 100, 200, 350, 600, 1e9],
        "churn_per_wallet": [0, 0.5, 1, 2, 4, 1e9],
        "last5min_share": [0, 0.1, 0.25, 0.5, 0.75, 1.01],
        "curve_minutes": [0, 2, 10, 30, 120, 1e9],
    }
    for feat, e in edges.items():
        print(f"\n{feat}: bucket | train n, avg | test n, avg")
        for lo, hi in zip(e, e[1:]):
            tr = [r["ret"] for r in train if lo <= r[feat] < hi]
            te = [r["ret"] for r in test if lo <= r[feat] < hi]
            if len(tr) + len(te) >= 30:
                print(f"  [{lo:g}, {hi:g})  {len(tr):5d} {statistics.mean(tr) if tr else float('nan'):+6.1f}% | "
                      f"{len(te):5d} {statistics.mean(te) if te else float('nan'):+6.1f}%")


if __name__ == "__main__":
    main()
