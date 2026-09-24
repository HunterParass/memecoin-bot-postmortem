"""Deeper checks on the real-candle replay (research/REAL_DATA_RESULTS.md, "Candle replay").

Runs on a folder of graduated pools in the backtester's format, e.g. from
research/fetch_call_pools.py or `memebot fetch-history --source new_pools`:

  python research/candle_replay_study.py --dir data/calls/graduated

Prints: how sure we can be about the migration rule's edge (bootstrap + split halves), exit
variants checked on two halves, the survivor rule's path after entry, results by hour, and
whether the "fell 60%+ early" filter helps.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import random
import statistics

from memebot.backtest.candles import C, L, O, TS, V, MigrationRule, backtest_pools, load_dir
from memebot.config import Config, TakeProfitLevel


def avg(x: list[float]) -> float:
    return sum(x) / len(x) if x else float("nan")


def run(pools, cfg: Config | None = None, rule=None, size: float = 0.25):
    r = backtest_pools(pools, cfg or Config(), rule or MigrationRule(min_minutes=7), size_sol=size, strategy="migration")
    return [t.ret_pct for t in r.trades], [t.ret_pct for t in r.baseline_trades], r


def bootstrap(rets, base, n=3000, seed=0):
    rng = random.Random(seed)
    edges, avgs = [], []
    for _ in range(n):
        a = [rng.choice(rets) for _ in rets]
        b = [rng.choice(base) for _ in base]
        edges.append(avg(a) - avg(b))
        avgs.append(avg(a))
    edges.sort()
    avgs.sort()
    lo, hi = int(0.05 * n), int(0.95 * n)
    return (edges[lo], edges[hi]), (avgs[lo], avgs[hi]), sum(e > 0 for e in edges) / n


def halves(pools, seed=42):
    ps = pools[:]
    random.Random(seed).shuffle(ps)
    return ps[: len(ps) // 2], ps[len(ps) // 2:]


def with_exits(**upd) -> Config:
    cfg = Config()
    mig = dict(cfg.exit_overrides.migration)
    mig.update(upd)
    cfg.exit_overrides.migration = mig
    return cfg


def fell_early(ph, minutes=7, drop=0.6) -> bool:
    c = ph.candles
    return min(x[L] for x in c if x[TS] - ph.created_at < minutes * 60) < c[0][O] * (1 - drop)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    pools = [p for p in load_dir(args.dir) if p.created_at and p.candles and p.candles[0][TS] - p.created_at <= 120]
    print(f"{len(pools)} pools with candles from the opening")

    print("\n== Migration rule: how sure are we?")
    for name, rule in (("min 7", MigrationRule(min_minutes=7)), ("min 4", MigrationRule(min_minutes=4))):
        rets, base, r = run(pools, rule=rule)
        edge_ci, avg_ci, p = bootstrap(rets, base)
        exits = collections.Counter(t.exit_reason.split(" (")[0] for t in r.trades)
        top = sorted(rets)[-max(1, len(rets) // 10):]
        print(f"{name}: {len(rets)} trades, avg {avg(rets):+.1f}% (90% range {avg_ci[0]:+.1f}..{avg_ci[1]:+.1f}), "
              f"median {statistics.median(rets):+.1f}%, edge vs random {avg(rets) - avg(base):+.1f} "
              f"(90% range {edge_ci[0]:+.1f}..{edge_ci[1]:+.1f}, chance above 0: {p:.0%})")
        print(f"   exits {dict(exits.most_common(3))}, median hold {statistics.median(t.hold_minutes for t in r.trades):.0f} min, "
              f"top 10% of trades = {sum(top) / sum(x for x in rets if x > 0):.0%} of all gains")
    rets, base, _ = run(pools, size=0.07)
    print(f"at 0.07 SOL per trade (0.8 SOL bankroll): avg {avg(rets):+.1f}%, edge {avg(rets) - avg(base):+.1f}")
    for s in range(5):
        a, b = halves(pools, s)
        (ra, ba, _), (rb, bb, _) = run(a), run(b)
        print(f"   split {s}: half A avg {avg(ra):+.1f} edge {avg(ra) - avg(ba):+.1f} | "
              f"half B avg {avg(rb):+.1f} edge {avg(rb) - avg(bb):+.1f}")

    print("\n== Exit variants (half A | half B | all)")
    A, B = halves(pools)
    variants = {
        "current (stop 22)": {},
        "stop 15": {"stop_loss_pct": 15.0},
        "stop 30": {"stop_loss_pct": 30.0},
        "stop 40": {"stop_loss_pct": 40.0},
        "trail activate 25": {"trailing_activate_pct": 25.0},
        "trail activate 60": {"trailing_activate_pct": 60.0},
        "trail distance 15": {"trailing_distance_pct": 15.0},
        "trail distance 35": {"trailing_distance_pct": 35.0},
        "TP half at +50%": {"take_profits": [TakeProfitLevel(gain_pct=50, sell_fraction=0.5),
                                             TakeProfitLevel(gain_pct=300, sell_fraction=0.25)]},
        "time stop 15 min": {"time_stop_minutes": 15.0},
    }
    for name, upd in variants.items():
        cfg = with_exits(**upd)
        out = []
        for part in (A, B, pools):
            r, b, _ = run(part, cfg)
            out.append(f"{avg(r):+5.1f} (edge {avg(r) - avg(b):+5.1f})")
        print(f"  {name:20s} " + " | ".join(out))

    print("\n== Survivor rule (#62): price after the minute-20 entry, no stops")
    after = collections.defaultdict(list)
    n = 0
    for ph in pools:
        c, cr = ph.candles, ph.created_at
        window = [x for x in c if x[TS] - cr < 20 * 60]
        at = [x for x in c if 19 * 60 <= x[TS] - cr < 20 * 60]
        first = c[0][O]
        if not at or min(x[L] for x in window) < first * 0.78 or at[0][C] > first * 3 or sum(x[V] for x in window) < 5000:
            continue
        n += 1
        entry = at[0][C]
        for h in (10, 30, 60, 120):
            later = [x for x in c if x[TS] - cr >= (20 + h) * 60]
            if later:
                after[h].append(later[0][C] / entry - 1)
    print(f"{n} pools qualified")
    for h, v in after.items():
        print(f"   +{h} min: median {statistics.median(v):+.0%}, higher than entry {sum(x > 0 for x in v) / len(v):.0%}")

    print("\n== Migration (min 7) by UTC hour of graduation")
    buckets = collections.defaultdict(list)
    for ph in pools:
        rets, _, _ = run([ph])
        h = datetime.datetime.fromtimestamp(ph.created_at, datetime.UTC).hour
        buckets["00-06" if h < 6 else "06-14" if h < 14 else "14-18" if h < 18 else "18-24"] += rets
    for b in sorted(buckets):
        v = buckets[b]
        print(f"   {b} UTC: {len(v)} trades, avg {avg(v):+.1f}%, win rate {sum(x > 0 for x in v) / len(v):.0%}")

    print("\n== Tokens that fell 60%+ in their first 7 minutes, then passed the migration rule")
    deep, rest = [], []
    for ph in pools:
        rets, _, _ = run([ph])
        (deep if fell_early(ph) else rest).extend(rets)
    for name, v in (("fell 60%+ early", deep), ("did not", rest)):
        v = sorted(v)
        print(f"   {name}: {len(v)} trades, avg {avg(v):+.1f}%, median {statistics.median(v):+.1f}%, "
              f"win rate {sum(x > 0 for x in v) / len(v):.0%}, avg without the best 3 {avg(v[:-3]):+.1f}%")
    for s in range(5):
        parts = []
        for part in halves(pools, s):
            v = [x for ph in part if fell_early(ph) for x in run([ph])[0]]
            parts.append(f"{len(v)} trades avg {avg(v):+.1f}%")
        print(f"   split {s}: " + " | ".join(parts))


if __name__ == "__main__":
    main()
