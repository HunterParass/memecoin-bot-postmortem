"""Does how a token behaved on the bonding curve predict what it does after graduation?

The bot sees a token's whole bonding-curve life before it graduates (PumpPortal trades, the tape),
so curve behaviour is something a live entry rule could use. For every graduated pool saved by
research/fetch_pump_graduations.py this downloads the pre-graduation candles from pump.fun,
computes curve features, and checks them against the post-graduation outcome of a standard entry
(the migration rule's timing, the bot's exits and costs). Learned on the earlier pools, checked on
the later ones.

  python research/curve_features_study.py --dir data/calls_all/grad --sol-prices sol_daily.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

from memebot.backtest.candles import H, L, O, TS, V, MigrationRule, PoolHistory, _simulate_trade
from memebot.config import Config
from memebot.constants import PUMP_GRADUATION_MCAP_SOL
from memebot.risk.costs import CostModel

CANDLES_URL = ("https://swap-api.pump.fun/v2/coins/{mint}/candles?interval=1m&currency=USD&limit=1000"
               "&createdTs={created_ms}&beforeTs={before_s}")
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
MAX_PAGES = 4  # up to ~4,000 trading minutes of curve history


async def curve_candles(client, mint: str, opened: float) -> list[list[float]]:
    out: dict[int, list[float]] = {}
    before = int(opened // 60) * 60  # everything strictly before the minute the pool opened
    for _ in range(MAX_PAGES):
        for k in range(20):
            r = await client.get(CANDLES_URL.format(mint=mint, created_ms=int(opened * 1000), before_s=before))
            if r.status_code != 429 and r.status_code < 500:
                break
            await asyncio.sleep(2 + k)
        if r.status_code != 200:
            break
        page = r.json()
        if not page:
            break
        for c in page:
            ts = int(c["timestamp"]) // 1000
            if ts < before:
                out[ts] = [float(ts), float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"]),
                           float(c["volume"])]
        if len(page) < 1000:
            break
        before = int(page[0]["timestamp"]) // 1000
    return [out[t] for t in sorted(out)]


def curve_features(cc: list[list[float]], opened: float) -> dict[str, float]:
    if not cc:
        return {}
    start = cc[0][TS]
    dur = max(1.0, (opened - start) / 60)
    vol = sum(x[V] for x in cc)
    last10 = sum(x[V] for x in cc if x[TS] >= opened - 600)
    first_min = cc[0][V]
    peak = cc[0][H]
    dd = 0.0
    for x in cc:
        peak = max(peak, x[H])
        dd = max(dd, 1 - x[L] / peak)
    return {
        "curve_log_min": math.log10(dur),
        "curve_active": len(cc) / dur,
        "curve_log_vol": math.log10(1 + vol),
        "curve_last10_share": last10 / vol if vol else 0.0,
        "curve_first_min_share": first_min / vol if vol else 0.0,
        "curve_max_dd": dd,
    }


async def fetch_all(files: list[Path], cache: Path, concurrency: int) -> dict[str, dict]:
    have = {}
    if cache.exists():
        for line in cache.read_text().splitlines():
            d = json.loads(line)
            have[d["pool"]] = d
    todo = [f for f in files if f.stem not in have]
    sem = asyncio.Semaphore(concurrency)
    async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
        async def one(f: Path):
            ph = PoolHistory.load(f)
            async with sem:
                try:
                    cc = await curve_candles(client, ph.base_mint, ph.created_at)
                except Exception as exc:
                    print(f"error {f.stem[:8]}: {exc}", flush=True)
                    return
            row = {"pool": f.stem, **curve_features(cc, ph.created_at)}
            have[f.stem] = row
            with cache.open("a") as out:
                out.write(json.dumps(row) + "\n")
            if len(have) % 250 == 0:
                print(f"curve history for {len(have)} pools", flush=True)
        await asyncio.gather(*(one(f) for f in todo))
    return have


def outcome(ph: PoolHistory, cfg: Config, costs: CostModel, sol_price: float) -> float | None:
    """Return of the first migration-rule (min 7) entry, or None if the rule never fires."""
    rule = MigrationRule(min_minutes=7)
    c = ph.candles
    if len(c) < 8 or not rule.prepare(ph):
        return None
    streak = 0
    for i in range(rule.lookback_long, len(c) - 1):
        streak = streak + 1 if rule.signal(c, i) else 0
        if streak >= rule.confirmations:
            tr = _simulate_trade(c, i + 1, cfg.exits_for("migration"), costs, 0.07, sol_price, ph.liquidity_usd,
                                 "migration", dex_id="pumpswap")
            return tr.ret_pct if tr else None
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--concurrency", type=int, default=8)
    args = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).parent))
    from entry_features_study import load_sol

    sol_at = load_sol(args.sol_prices)
    files = sorted(Path(args.dir).glob("*.json"))
    cache = Path(args.dir).parent / (Path(args.dir).name + "_curve.jsonl")
    feats = asyncio.run(fetch_all(files, cache, args.concurrency))
    cfg = Config()
    costs = CostModel(cfg.execution)
    rows = []
    for f in files:
        fe = feats.get(f.stem)
        if not fe or "curve_log_min" not in fe:
            continue
        ph = PoolHistory.load(f)
        if not ph.created_at or not ph.candles or ph.candles[0][TS] - ph.created_at > 120:
            continue
        grad_usd = PUMP_GRADUATION_MCAP_SOL * sol_at(ph.created_at)
        if ph.candles[0][O] * 1e9 < 0.3 * grad_usd:
            continue
        ret = outcome(ph, cfg, costs, sol_at(ph.created_at))
        if ret is None:
            continue
        rows.append({"opened": ph.created_at, "ret": ret, **{k: v for k, v in fe.items() if k != "pool"}})
    opened = sorted(r["opened"] for r in rows)
    cut = opened[len(opened) // 2]
    train = [r for r in rows if r["opened"] < cut]
    test = [r for r in rows if r["opened"] >= cut]
    print(f"{len(rows)} migration trades with curve history; train before "
          f"{datetime.fromtimestamp(cut, tz=timezone.utc):%Y-%m-%d} ({len(train)}), test after ({len(test)})")
    print(f"all: train {statistics.mean(r['ret'] for r in train):+.1f}%, test {statistics.mean(r['ret'] for r in test):+.1f}%")
    edges = {
        "curve_log_min": [0, 0.5, 1, 1.5, 2, 2.5, 3, 9],
        "curve_active": [0, 0.2, 0.4, 0.6, 0.8, 1.01],
        "curve_log_vol": [0, 4.5, 5, 5.25, 5.5, 5.75, 6, 9],
        "curve_last10_share": [0, 0.1, 0.2, 0.3, 0.5, 0.7, 1.01],
        "curve_first_min_share": [0, 0.01, 0.03, 0.1, 0.3, 1.01],
        "curve_max_dd": [0, 0.2, 0.4, 0.6, 0.8, 1.01],
    }
    for feat, e in edges.items():
        print(f"\n{feat}: bucket | train n, avg | test n, avg")
        for lo, hi in zip(e, e[1:]):
            tr = [r["ret"] for r in train if lo <= r[feat] < hi]
            te = [r["ret"] for r in test if lo <= r[feat] < hi]
            if len(tr) + len(te) >= 20:
                print(f"  [{lo:g}, {hi:g})  {len(tr):5d} {statistics.mean(tr) if tr else float('nan'):+6.1f}% | "
                      f"{len(te):5d} {statistics.mean(te) if te else float('nan'):+6.1f}%")


if __name__ == "__main__":
    main()
