"""Which BOOST triggers graduate? Curve-trade features at the moment of the buy.

The BOOST trade (research/POSTMORTEM.md) wins when the coin graduates and the buyback lifts it (+90%),
and loses ~36% otherwise. Every extra 5% of trades that end in a BOOST sale is worth ~6 points a trade,
so predicting graduation at the trigger is the biggest lever left. This rebuilds, from pump.fun's
trade history, what the curve looked like just before each entry, then checks each feature, and a
model trained on the earlier half, against the later half.

  python research/boost_features_study.py --calls data/call_candles --grad data/calls_all/grad \
      --sol-prices sol_daily.json --cache data/boost_trades.jsonl download
  python research/boost_features_study.py ... analyze
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
import copy_trading_study  # noqa: E402
from boost_study import C, T, load_calls, trade  # noqa: E402
from copy_trading_study import HEADERS, TRADES_URL, _pace, _ts  # noqa: E402
from entry_features_study import load_sol  # noqa: E402

from memebot.constants import PUMP_GRADUATION_MCAP_SOL  # noqa: E402

MAX_PAGES = 10  # 1,000 curve trades before the entry; busier curves keep their most recent 1,000
SPLIT = datetime(2026, 8, 21, tzinfo=timezone.utc).timestamp()


def triggers(args) -> list[dict]:
    sol_at = load_sol(args.sol_prices)
    calls, grad = load_calls(Path(args.calls), Path(args.grad))
    out = []
    for c in calls:
        gp = PUMP_GRADUATION_MCAP_SOL * sol_at(c["t"]) / 1e9
        r = trade(c, grad.get(c["mint"]), gp)
        if r is None:
            continue
        cs = c["candles"]
        i = next(k for k, x in enumerate(cs[:-1]) if x[C] >= 0.6 * gp
                 and (grad.get(c["mint"]) is None or x[T] + 60 <= grad[c["mint"]]))
        r.update(mint=c["mint"], entry_t=cs[i + 1][T])
        out.append(r)
    return out


STATUS: dict[int, int] = defaultdict(int)


async def fetch(client, url: str) -> dict | None:
    """GET with even pacing; retries 429/5xx/network errors. None only when it keeps failing."""
    for k in range(12):
        await _pace()
        try:
            r = await client.get(url)
        except httpx.TransportError:
            STATUS[0] += 1
            await asyncio.sleep(1 + k)
            continue
        STATUS[r.status_code] += 1
        if r.status_code == 200:
            return r.json()
        await asyncio.sleep(min(10, 1 + k))
    return None


async def curve_trades_before(client, mint: str, before: float) -> tuple[list[list], bool] | None:
    """Bonding-curve trades before `before`, oldest first: (trades, reached the coin's first trade?),
    or None if the download failed."""
    cursor, out = f"9999999999999999999999-{int(before * 1000)}", []
    for _ in range(MAX_PAGES):
        d = await fetch(client, TRADES_URL.format(mint=mint, cursor=cursor))
        if d is None:
            return None
        if not d.get("trades"):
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


async def download(args) -> None:
    cache = Path(args.cache)
    done = {json.loads(x)["mint"] for x in cache.read_text().splitlines()} if cache.exists() else set()
    todo = [r for r in triggers(args) if r["mint"] not in done]
    random.Random(1).shuffle(todo)  # partial downloads still cover both halves of the period
    print(f"{len(done)} cached, {len(todo)} to download", flush=True)
    sem = asyncio.Semaphore(args.concurrency)
    n = 0
    async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
        async def one(r):
            nonlocal n
            async with sem:
                res = await curve_trades_before(client, r["mint"], r["entry_t"])
            if res is None:
                return  # not cached: the next run tries again
            trades, complete = res
            with cache.open("a") as f:
                f.write(json.dumps({"mint": r["mint"], "entry_t": r["entry_t"], "complete": complete,
                                    "trades": trades}) + "\n")
            n += 1
            if n % 25 == 0:
                print(f"downloaded {n}/{len(todo)}, HTTP status counts {dict(STATUS)}", flush=True)
        await asyncio.gather(*(one(r) for r in todo))


def features(trades: list[list], complete: bool, entry_t: float) -> dict:
    """What the curve looked like just before the entry."""
    tr = [t for t in trades if t[0] < entry_t]
    if not tr:
        return {}
    f: dict[str, float | None] = {"n_trades": len(tr)}
    buys, sells = [t for t in tr if t[2]], [t for t in tr if not t[2]]
    net = defaultdict(float)
    bought, sold = defaultdict(float), defaultdict(float)
    for _, w, is_buy, _, tok in tr:
        (bought if is_buy else sold)[w] += tok
        net[w] += tok if is_buy else -tok
    held = sorted((v for v in net.values() if v > 0), reverse=True)
    total = sum(held) or 1.0
    f["buyers"] = len(bought)
    f["top1_share"] = held[0] / total if held else 0.0
    f["top10_share"] = sum(held[:10]) / total
    f["flipper_share"] = (sum(t[3] for t in buys if sold[t[1]] >= 0.5 * bought[t[1]])
                          / (sum(t[3] for t in buys) or 1.0))
    f["churn_per_wallet"] = sum(t[3] for t in tr) / max(1, len(set(t[1] for t in tr)))
    f["avg_buy_sol"] = statistics.mean(t[3] for t in buys) if buys else 0.0
    last5 = [t for t in tr if t[0] >= entry_t - 300]
    last1 = [t for t in tr if t[0] >= entry_t - 60]
    f["vol_5m_sol"] = sum(t[3] for t in last5)
    f["vol_1m_sol"] = sum(t[3] for t in last1)
    f["net_5m_sol"] = sum(t[3] if t[2] else -t[3] for t in last5)
    f["buy_count_share_5m"] = sum(t[2] for t in last5) / len(last5) if last5 else None
    f["buyers_5m"] = len({t[1] for t in last5 if t[2]})
    f["big_buy_5m_sol"] = max((t[3] for t in last5 if t[2]), default=0.0)
    f["sell_share"] = sum(t[3] for t in sells) / (sum(t[3] for t in tr) or 1.0)
    if complete:
        start = tr[0][0]
        creator = tr[0][1]
        f["age_min"] = (entry_t - start) / 60
        f["launch_5s_share"] = (sum(t[3] for t in buys if t[0] <= start + 5) / (sum(t[3] for t in buys) or 1.0))
        f["creator_sold"] = sold[creator] / bought[creator] if bought[creator] else 0.0
        f["creator_holds"] = max(0.0, net[creator]) / total
    return f


def candle_features(c: dict, i: int, gp: float) -> dict:
    """The price chart up to the trigger candle `i` (1-minute USD candles from the call)."""
    cs = c["candles"]
    cl = [x[C] for x in cs[:i + 1]]
    usd = [x[5] * x[C] for x in cs[:i + 1]]
    rets = [math.log(b / a) for a, b in zip(cl[-11:-1], cl[-10:]) if a > 0 and b > 0]
    prev5 = usd[-6:-1]
    return {
        "chg_1m": (cl[-1] / cl[-2] - 1) * 100 if len(cl) > 1 and cl[-2] else None,
        "chg_3m": (cl[-1] / cl[-4] - 1) * 100 if len(cl) > 3 and cl[-4] else None,
        "vol_1m_k": usd[-1] / 1000,
        "vol_15m_k": sum(usd[-15:]) / 1000,
        "vol_accel": usd[-1] / (statistics.mean(prev5) or 1.0) if prev5 else None,
        "volatility_10m": statistics.pstdev(rets) * 100 if len(rets) >= 3 else None,
        "prior_high_frac": max(x[2] for x in cs[:i + 1]) / gp,
        "minutes_above_40pct": sum(1 for x in cs[:i + 1] if x[C] >= 0.4 * gp),
        "entry_frac": cs[i + 1][1] / gp,
        "weekday": datetime.fromtimestamp(cs[i][T], tz=timezone.utc).weekday(),
    }


def trigger_rows(args) -> list[dict]:
    """Every BOOST trade with candle features at the trigger."""
    sol_at = load_sol(args.sol_prices)
    calls, grad = load_calls(Path(args.calls), Path(args.grad))
    out = []
    for c in calls:
        gp = PUMP_GRADUATION_MCAP_SOL * sol_at(c["t"]) / 1e9
        g = grad.get(c["mint"])
        r = trade(c, g, gp)
        if r is None:
            continue
        cs = c["candles"]
        i = next(k for k, x in enumerate(cs[:-1]) if x[C] >= 0.6 * gp and (g is None or x[T] + 60 <= g))
        r.update(mint=c["mint"], entry_t=cs[i + 1][T], **candle_features(c, i, gp))
        out.append(r)
    return out


NOT_FEATURES = ("t", "exit_t", "reason", "graduated", "ret", "mint", "entry_t", "grad_after_min")


def report(rows: list[dict], keys: list[str]) -> None:
    rows.sort(key=lambda r: r["t"])
    early = [r for r in rows if r["t"] < SPLIT]
    late = [r for r in rows if r["t"] >= SPLIT]
    m = lambda xs: statistics.mean(xs) if xs else float("nan")  # noqa: E731
    boost = lambda rs: sum(r["reason"] == "boost" for r in rs) / len(rs) if rs else float("nan")  # noqa: E731
    print(f"{len(rows)} BOOST trades with curve trades before the entry ({len(early)} early, {len(late)} late)")
    print(f"  all: sold into BOOST {boost(early):.0%} / {boost(late):.0%}, avg {m([r['ret'] for r in early]):+.1f}% / "
          f"{m([r['ret'] for r in late]):+.1f}%\n")
    print("feature terciles (edges from the early half): sold into BOOST early/late, avg trade early/late")
    for k in keys:
        vals = sorted(r[k] for r in early if r.get(k) is not None)
        if len(vals) < 60:
            continue
        e1, e2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]
        print(f"  {k}")
        for name, lo, hi in (("low", -1e18, e1), ("mid", e1, e2), ("high", e2, 1e18)):
            a = [r for r in early if r.get(k) is not None and lo <= r[k] < hi]
            b = [r for r in late if r.get(k) is not None and lo <= r[k] < hi]
            print(f"    {name:4s} [{lo:>9.3g}, {hi:<9.3g})  BOOST {boost(a):4.0%} / {boost(b):4.0%}   "
                  f"avg {m([r['ret'] for r in a]):+6.1f}% ({len(a)}) / {m([r['ret'] for r in b]):+6.1f}% ({len(b)})")
    for train, test, label in ((early, late, "trained on the early half, late half ranked"),
                               (late, early, "trained on the late half, early half ranked")):
        fit_and_rank(train, test, keys, label)


def fit_and_rank(train, test, keys, label) -> None:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    m = lambda xs: statistics.mean(xs) if xs else float("nan")  # noqa: E731
    boost = lambda rs: sum(r["reason"] == "boost" for r in rs) / len(rs) if rs else float("nan")  # noqa: E731
    X = lambda rs: [[r.get(k) if r.get(k) is not None else float("nan") for k in keys] for r in rs]  # noqa: E731
    y = [int(r["reason"] == "boost") for r in train]
    models = {
        "logistic": make_pipeline(SimpleImputer(), StandardScaler(), LogisticRegression(max_iter=2000, C=0.3)),
        "gradient boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=150,
                                                            min_samples_leaf=40),
    }
    print(f"\nmodels {label} (target: sold into BOOST):")
    for name, model in models.items():
        model.fit(X(train), y)
        p = model.predict_proba(X(test))[:, 1]
        ranked = [r for _, r in sorted(zip(p, test), key=lambda z: -z[0])]
        k3 = len(ranked) // 3
        for label, part in (("top third", ranked[:k3]), ("middle", ranked[k3:2 * k3]), ("bottom third", ranked[2 * k3:])):
            print(f"  {name:18s} {label:12s} sold into BOOST {boost(part):4.0%}   avg {m([r['ret'] for r in part]):+6.1f}% "
                  f"({len(part)})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", required=True)
    ap.add_argument("--grad", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--pace", type=float, default=0.8,
                    help="seconds between requests (the trades endpoint allows ~1 a second per IP)")
    ap.add_argument("cmd", choices=["download", "analyze", "candles"])
    args = ap.parse_args()
    if args.cmd == "download":
        copy_trading_study._PACE_S = args.pace
        asyncio.run(download(args))
    elif args.cmd == "candles":
        analyze_candles(args)
    else:
        analyze(args)



def analyze(args) -> None:
    """Curve-trade features (from the download) plus the candle features."""
    by_mint = {r["mint"]: r for r in trigger_rows(args)}
    rows = []
    for line in Path(args.cache).read_text().splitlines():
        d = json.loads(line)
        r = by_mint.get(d["mint"])
        f = features(d["trades"], d["complete"], d["entry_t"]) if r else None
        if f:
            rows.append({**r, **f})
    report(rows, [k for k in rows[0] if k not in NOT_FEATURES])


def analyze_candles(args) -> None:
    """Candle features only: no download needed."""
    rows = trigger_rows(args)
    report(rows, [k for k in rows[0] if k not in NOT_FEATURES])


if __name__ == "__main__":
    main()
