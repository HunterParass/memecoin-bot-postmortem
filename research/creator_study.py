"""Does a creator's launch history predict how their graduated coin does after graduation?

The bot's reputation check marks serial launchers and creators whose earlier coins died. This tests
that idea on real data: for every graduated coin whose creator wallet research/trap_signals_study.py
found (the opening buyer on the curve), it asks pump.fun for that wallet's other launches and splits
the migration rule's trades by how many coins the creator had launched before, and how many of those
graduated.

  python research/creator_study.py --dir data/calls_all/grad --sol-prices sol_daily.json

pump.fun's coin list endpoint rate-limits hard, so lookups are slow (one every few seconds) and cached.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from curve_features_study import outcome  # noqa: E402
from entry_features_study import load_sol  # noqa: E402

from memebot.backtest.candles import TS, PoolHistory, _simulate_trade  # noqa: E402
from memebot.config import Config  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402

URL = "https://frontend-api-v3.pump.fun/coins?creator={creator}&limit=200&offset=0&includeNsfw=true"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def fetch_creators(creators: list[str], cache: Path, pause_s: float) -> dict[str, list[dict]]:
    have: dict[str, list[dict]] = {}
    if cache.exists():
        for line in cache.read_text().splitlines():
            d = json.loads(line)
            have[d["creator"]] = d["coins"]
    todo = [c for c in creators if c and c not in have]
    with httpx.Client(headers=HEADERS, timeout=30) as client:
        for i, cr in enumerate(todo):
            coins = None
            for k in range(12):
                try:
                    r = client.get(URL.format(creator=cr))
                except httpx.TransportError:
                    time.sleep(3)
                    continue
                if r.status_code == 200:
                    d = r.json()
                    rows = d.get("coins", d) if isinstance(d, dict) else d
                    coins = [{"mint": c.get("mint"), "created": (c.get("created_timestamp") or 0) / 1000,
                              "complete": bool(c.get("complete"))} for c in rows or []]
                    break
                time.sleep(pause_s * (k + 1))
            if coins is None:
                continue
            have[cr] = coins
            with cache.open("a") as f:
                f.write(json.dumps({"creator": cr, "coins": coins}) + "\n")
            if (i + 1) % 25 == 0:
                print(f"creators looked up: {i + 1}/{len(todo)}", flush=True)
            time.sleep(pause_s)
    return have


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--pause", type=float, default=3.0)
    ap.add_argument("--no-download", action="store_true")
    ap.add_argument("--outcome", choices=["migration", "minute7"], default="minute7",
                    help="the migration rule's trade, or a buy at minute 7 for every coin (more samples)")
    args = ap.parse_args()
    pool_dir = Path(args.dir)
    traps = {}
    for line in (pool_dir.parent / (pool_dir.name + "_traps.jsonl")).read_text().splitlines():
        d = json.loads(line)
        if d.get("creator"):
            traps[d["pool"]] = d
    cache = pool_dir.parent / (pool_dir.name + "_creators.jsonl")
    creators = sorted({d["creator"] for d in traps.values()})
    hist = ({json.loads(x)["creator"]: json.loads(x)["coins"] for x in cache.read_text().splitlines()}
            if args.no_download and cache.exists() else fetch_creators(creators, cache, args.pause))
    sol_at = load_sol(args.sol_prices)
    cfg = Config()
    costs = CostModel(cfg.execution)
    rows = []
    for pool, d in traps.items():
        coins = hist.get(d["creator"])
        f = pool_dir / f"{pool}.json"
        if coins is None or not f.exists():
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
        if ret is None:
            continue
        before = [c for c in coins if c["created"] < ph.created_at - 3600 and c["mint"] != ph.base_mint]
        rows.append({"opened": ph.created_at, "ret": ret, "prior": len(before),
                     "prior_grad": sum(c["complete"] for c in before)})
    rows.sort(key=lambda r: r["opened"])
    half = len(rows) // 2
    print(f"{len(rows)} trades ({args.outcome}) with a known creator history")
    groups = {
        "first coin (no earlier launches)": lambda r: r["prior"] == 0,
        "1-4 earlier launches": lambda r: 1 <= r["prior"] <= 4,
        "5-19 earlier launches": lambda r: 5 <= r["prior"] <= 19,
        "20+ earlier launches (serial)": lambda r: r["prior"] >= 20,
        "an earlier coin graduated": lambda r: r["prior_grad"] > 0,
        "earlier coins, none graduated": lambda r: r["prior"] > 0 and r["prior_grad"] == 0,
    }
    for name, f in groups.items():
        e = [r["ret"] for r in rows[:half] if f(r)]
        la = [r["ret"] for r in rows[half:] if f(r)]
        print(f"  {name:34s} early n={len(e):4d} {statistics.mean(e) if e else float('nan'):+6.1f}% | "
              f"late n={len(la):4d} {statistics.mean(la) if la else float('nan'):+6.1f}%")


if __name__ == "__main__":
    main()
