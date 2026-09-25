"""Which graduated tokens are worth buying, and when? A time-split search on real candles.

For every graduated pool and every entry minute (5, 7, 10, 15, 20, 30, 45, 60, 90 after the pool
opened) this builds the features the bot could see at that moment, simulates the trade with the
bot's real exits and costs, and then asks which features separate good entries from bad ones.
Everything is learned on the earlier pools and checked on the later ones, so a pattern only counts
if it holds on data it was not found on.

  python research/entry_features_study.py --dir data/calls_all/grad --sol-prices sol_daily.json

`--sol-prices` is CoinGecko's /coins/solana/market_chart?vs_currency=usd&days=120&interval=daily
response; it turns pump.fun's fixed graduation market cap (411 SOL) into dollars for each day.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

from memebot.backtest.candles import C, H, L, O, TS, V, PoolHistory, _simulate_trade
from memebot.config import Config
from memebot.constants import PUMP_GRADUATION_MCAP_SOL
from memebot.risk.costs import CostModel

ENTRY_MINUTES = (5, 7, 10, 15, 20, 30, 45, 60, 90)
SIZE_SOL = 0.07   # the 0.8 SOL bankroll's typical trade


def load_sol(path: str):
    rows = json.loads(Path(path).read_text())["prices"]
    ts = [t / 1000 for t, _ in rows]

    def at(t: float) -> float:
        i = min(max(bisect.bisect_right(ts, t) - 1, 0), len(rows) - 1)
        return rows[i][1]
    return at


def features(c, i, opened, grad_usd, extra) -> dict[str, float]:
    w = c[: i + 1]
    first, close = c[0][O], c[i][C]
    peak = max(x[H] for x in w)
    low = min(x[L] for x in w)
    mins = (c[i][TS] + 60 - opened) / 60
    vol = sum(x[V] for x in w)
    last5 = [x for x in w if x[TS] > c[i][TS] - 300]
    prev5 = [x for x in w if c[i][TS] - 600 < x[TS] <= c[i][TS] - 300]
    ref5 = prev5[-1][C] if prev5 else first
    rng = [(x[H] - x[L]) / x[C] for x in w[-10:] if x[C] > 0]
    hour = datetime.fromtimestamp(c[i][TS], tz=timezone.utc).hour
    return {
        "mins": mins,
        "x_grad": close * 1e9 / grad_usd,
        "vs_first": close / first,
        "vs_peak": close / peak,
        "low_vs_first": low / first,
        "peak_vs_first": peak / first,
        "log_vol": math.log10(1 + vol),
        "log_vol5": math.log10(1 + sum(x[V] for x in last5)),
        "vol5_share": sum(x[V] for x in last5) / vol if vol else 0.0,
        "active": len(w) / max(1.0, mins),
        "ret5": close / ref5 - 1 if ref5 else 0.0,
        "green5": sum(x[C] > x[O] for x in last5) / len(last5) if last5 else 0.0,
        "range10": statistics.mean(rng) if rng else 0.0,
        "hour_sin": math.sin(2 * math.pi * hour / 24),
        "hour_cos": math.cos(2 * math.pi * hour / 24),
        "curve_min": (extra.get("curve_seconds") or float("nan")) / 60,
    }


def build(pool_dir: str, sol_at) -> list[dict]:
    cfg = Config()
    exits, costs = cfg.exits_for("migration"), CostModel(cfg.execution)
    rows = []
    for f in sorted(Path(pool_dir).glob("*.json")):
        extra = json.loads(f.read_text())
        ph = PoolHistory.load(f)
        c = ph.candles
        if not ph.created_at or len(c) < 3 or c[0][TS] - ph.created_at > 120:
            continue
        grad_usd = PUMP_GRADUATION_MCAP_SOL * sol_at(ph.created_at)
        if c[0][O] * 1e9 < 0.3 * grad_usd:   # odd units (other quote currency or supply)
            continue
        for m in ENTRY_MINUTES:
            # the last candle that closed by minute m; enter at the next candle's open
            idx = [k for k, x in enumerate(c) if x[TS] + 60 <= ph.created_at + m * 60]
            if not idx or idx[-1] + 1 >= len(c):
                continue
            i = idx[-1]
            if c[i][TS] + 60 < ph.created_at + (m - 3) * 60:
                continue  # nothing traded in the last 3 minutes: no live price to act on
            tr = _simulate_trade(c, i + 1, exits, costs, SIZE_SOL, sol_at(ph.created_at), ph.liquidity_usd,
                                 "migration", dex_id="pumpswap")
            if tr is None:
                continue
            rows.append({"pool": ph.pool, "opened": ph.created_at, "entry_min": m, "ret": tr.ret_pct,
                         **features(c, i, ph.created_at, grad_usd, extra)})
    return rows


def buckets(train, test, feat, edges):
    print(f"\n{feat}: bucket | train n, avg | test n, avg")
    for lo, hi in zip(edges, edges[1:]):
        tr = [r["ret"] for r in train if lo <= r[feat] < hi]
        te = [r["ret"] for r in test if lo <= r[feat] < hi]
        if len(tr) + len(te) < 20:
            continue
        print(f"  [{lo:g}, {hi:g})  {len(tr):5d} {statistics.mean(tr) if tr else float('nan'):+6.1f}% | "
              f"{len(te):5d} {statistics.mean(te) if te else float('nan'):+6.1f}%")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, nargs="+")
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--split", help="UTC date: pools that opened before it train, after it test (default: median)")
    args = ap.parse_args()
    sol_at = load_sol(args.sol_prices)
    rows = [r for d in args.dir for r in build(d, sol_at)]
    opened = sorted({r["opened"] for r in rows})
    cut = (datetime.fromisoformat(args.split).replace(tzinfo=timezone.utc).timestamp() if args.split
           else opened[len(opened) // 2])
    train = [r for r in rows if r["opened"] < cut]
    test = [r for r in rows if r["opened"] >= cut]
    print(f"{len(opened)} pools, {len(rows)} possible entries; train before "
          f"{datetime.fromtimestamp(cut, tz=timezone.utc):%Y-%m-%d} ({len(train)}), test after ({len(test)})")
    print(f"every entry: train avg {statistics.mean(r['ret'] for r in train):+.1f}%, "
          f"test avg {statistics.mean(r['ret'] for r in test):+.1f}%")
    buckets(train, test, "entry_min", [0, 6, 8, 12, 17, 25, 40, 50, 75, 100])
    buckets(train, test, "x_grad", [0, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 5, 1e9])
    buckets(train, test, "vs_peak", [0, 0.3, 0.5, 0.7, 0.85, 1.01])
    buckets(train, test, "low_vs_first", [0, 0.3, 0.5, 0.7, 0.85, 1.01])
    buckets(train, test, "peak_vs_first", [0, 1.2, 1.5, 2, 3, 5, 1e9])
    buckets(train, test, "log_vol", [0, 4, 4.5, 5, 5.5, 6, 10])
    buckets(train, test, "vol5_share", [0, 0.02, 0.05, 0.1, 0.2, 0.5, 1.01])
    buckets(train, test, "active", [0, 0.3, 0.5, 0.7, 0.9, 1.01])
    buckets(train, test, "ret5", [-1, -0.2, -0.05, 0, 0.05, 0.2, 100])
    buckets(train, test, "green5", [0, 0.2, 0.4, 0.6, 0.8, 1.01])
    buckets(train, test, "range10", [0, 0.05, 0.1, 0.2, 0.4, 100])
    buckets(train, test, "curve_min", [0, 1, 5, 15, 60, 240, 1e9])

    try:
        from sklearn.ensemble import HistGradientBoostingRegressor
    except ImportError:
        print("\n(scikit-learn not installed: skipping the model)")
        return
    names = [k for k in rows[0] if k not in ("pool", "opened", "ret", "entry_min")]
    X = [[r[n] for n in names] for r in train]
    y = [max(-60.0, min(200.0, r["ret"])) for r in train]  # clip the rare huge winners so they don't dominate
    model = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=40,
                                          random_state=0).fit(X, y)
    pred = model.predict([[r[n] for n in names] for r in test])
    ranked = sorted(zip(pred, (r["ret"] for r in test)), key=lambda t: -t[0])
    print("\nModel trained on the early pools, test pools ranked by predicted return:")
    for share in (0.05, 0.1, 0.2, 0.5, 1.0):
        top = ranked[: max(1, int(len(ranked) * share))]
        print(f"  top {share:4.0%}: {len(top):5d} entries, avg actual {statistics.mean(t[1] for t in top):+6.1f}%, "
              f"win {sum(t[1] > 0 for t in top) / len(top):.0%}")


if __name__ == "__main__":
    main()
