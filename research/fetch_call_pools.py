"""Download real 1-minute candles for tokens from the public calls dataset.

For each sampled token: its pump.fun bonding-curve pool (candles from the call time) and, if
it graduated, its PumpSwap pool (candles from the moment the pool opened). Both are saved
in the backtester's format, so `memebot backtest --compare --dir <out>/graduated` runs every
entry rule on real graduations, losers included.

  python research/fetch_call_pools.py --calls calls.jsonl --out data/calls --n 300
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
from pathlib import Path

from memebot.backtest.candles import PoolHistory
from memebot.data.geckoterminal import GeckoTerminal

GRADUATED_DEXES = {"pumpswap", "pump-swap", "pumpfun-amm", "pump-amm"}
CURVE_DEXES = {"pump-fun", "pumpfun"}


async def fetch(calls: list[dict], out: Path, rps: float, graduated_only: bool = False) -> None:
    gt = GeckoTerminal("https://api.geckoterminal.com/api/v2", rate_per_s=rps, timeout_s=20)
    (out / "graduated").mkdir(parents=True, exist_ok=True)
    (out / "curve").mkdir(parents=True, exist_ok=True)
    done_path = out / "done.txt"
    done = set(done_path.read_text().split()) if done_path.exists() else set()
    stats = {"tokens": 0, "graduated": 0, "curve": 0, "errors": 0}
    try:
        for c in calls:
            mint = c["mint"]
            if mint in done:
                continue
            try:
                pools = await gt.token_pools(mint)
                for p in pools:
                    dex = (p.dex or "").lower()
                    if dex in GRADUATED_DEXES and p.created_at:
                        target = out / "graduated" / f"{p.address}.json"
                        if not target.exists():
                            candles = await gt.ohlcv(p.address, "minute", 1, before=int(p.created_at + 1000 * 60), limit=1000)
                            if len(candles) >= 30:
                                PoolHistory(p.address, p.name, mint, p.created_at, p.reserve_usd, candles, "pumpswap").save(target)
                                stats["graduated"] += 1
                    elif dex in CURVE_DEXES and not graduated_only:
                        target = out / "curve" / f"{mint}.json"
                        if not target.exists():
                            candles = await gt.ohlcv(p.address, "minute", 1, before=int(c["t"] + 1000 * 60), limit=1000)
                            if len(candles) >= 10:
                                ph = PoolHistory(p.address, p.name, mint, p.created_at, p.reserve_usd, candles, dex)
                                d = ph.__dict__ | {"call_ts": c["t"], "call_mc": c["mc"], "call_peak": c["peak"]}
                                target.write_text(json.dumps(d))
                                stats["curve"] += 1
                done.add(mint)
                stats["tokens"] += 1
                with done_path.open("a") as f:
                    f.write(mint + "\n")
            except Exception as exc:
                stats["errors"] += 1
                print(f"skip {mint[:8]}: {str(exc)[:120]}", flush=True)
            if stats["tokens"] % 10 == 0:
                print(f"progress {stats}", flush=True)
    finally:
        await gt.close()
    print(f"done {stats}", flush=True)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--calls", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--n", type=int, default=300)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--rps", type=float, default=0.25)
    p.add_argument("--min-peak-mcap", type=float, default=0.0,
                   help="only tokens whose peak market cap reached this (USD). Biases any backtest toward "
                        "tokens that went up: prefer fetch_pump_graduations.py --calls, which keeps every graduation")
    p.add_argument("--graduated-only", action="store_true", help="skip bonding-curve candles")
    a = p.parse_args()
    calls = [json.loads(x) for x in a.calls.read_text().splitlines() if x.strip()]
    calls = [c for c in calls if c["mc"] * c["peak"] >= a.min_peak_mcap]
    random.Random(a.seed).shuffle(calls)
    print(f"{len(calls)} calls match; fetching {min(a.n, len(calls))}", flush=True)
    asyncio.run(fetch(calls[: a.n], a.out, a.rps, a.graduated_only))


if __name__ == "__main__":
    main()
