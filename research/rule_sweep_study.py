"""Every setting of today's BOOST rule, tuned out of sample (Sept 30, Ideas #206).

Today's rule: first sight of 85% of the graduation price, look again 15 s later and then once a minute, buy if
the price is 85%..97% at a look (fill 7 s later), skip climbs to 85% made of small buys (average under 0.3 SOL),
sell 300 s after graduation or after 2 hours on the curve. Each setting was chosen on its own, some on older
data. This replays every buyable coin (the complete climbs, research/fast_grads_download.py) under every
combination of

  level   the buy level (80 / 85 / 90%)
  look    seconds from first sight to the look (5 / 10 / 15 / 20 / 30)
  cap     the most it pays (93 / 95 / 97 / 99%)
  exit    seconds after graduation it sells (240 / 300 / 360)
  stop    how long it holds a coin that hasn't graduated (30 / 60 / 120 min)
  skip    the small-buy climb cut (0 = off, 0.3 SOL)

and, for each period in turn, picks the combination that did best on the other two periods (by the average per
coin, a coin it doesn't buy counting 0, without each period's single best coin so one 10x can't pick it), then
scores that pick on the held-out period next to today's settings.

  python research/rule_sweep_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import itertools
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from coin_types_study import PERIODS, features  # noqa: E402
from first_sight_study import REACT  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
C = 4
GRID = {"level": (0.80, 0.85, 0.90), "look": (5, 10, 15, 20, 30), "cap": (0.93, 0.95, 0.97, 0.99),
        "exit": (240, 300, 360), "stop": (1800, 3600, 7200), "skip": (0.0, 0.3)}
TODAY = {"level": 0.85, "look": 15, "cap": 0.97, "exit": 300, "stop": 7200, "skip": 0.3}


def load(args) -> tuple[list[dict], dict]:
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    population, downloaded = defaultdict(int), defaultdict(int)
    coins = []
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        key = (period, g is not None)
        population[key] += 1
        f = Path(args.climbs) / f"{mint}.json"
        if not f.exists():
            continue
        data = json.loads(f.read_text())
        if g is None and not covers_touch(data, cs):
            continue
        downloaded[key] += 1
        tr = sorted((x for x in data["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)), key=lambda x: x[TS])
        if len(tr) < 2:
            continue
        times = [x[TS] for x in tr]
        prices = [x[SOL] / x[TOK] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            continue
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = statistics.median(ratios) if ratios else 1.0
        feats = features(tr, prices, i85, times[i85], 0)
        coins.append({"period": period, "graduated": g is not None, "g": g, "cs": cs, "k": k, "times": times,
                      "prices": prices, "avg_buy": feats.get("climb_avg_buy"), "mint": mint})
    weight = {key: population[key] / max(1, downloaded[key]) for key in population}
    return coins, weight


def replay(c: dict, level: float, look: float, cap: float, exit_s: float, stop_s: float, skip: float) -> float | None:
    """Net % of one coin under one setting; 0.0 if the rule saw it and passed, None if it never saw it."""
    times, prices, g = c["times"], c["prices"], c["g"]
    first = next((t for t, p in zip(times, prices) if level <= p <= cap), None)
    if first is None:
        return None
    if skip and c["avg_buy"] is not None and c["avg_buy"] < skip:
        return 0.0

    def at(x: float) -> float:
        return prices[max(0, bisect.bisect_right(times, x) - 1)]

    m = first + look
    while (g is None or m < g) and m <= first + 3600 and m <= times[-1]:
        p = at(m)
        if p >= level:
            if p > cap or (g is not None and m + REACT >= g):
                return 0.0
            fill = at(m + REACT)
            if fill > cap + 0.02:
                return 0.0
            t_buy = m + REACT
            cs, k = c["cs"], c["k"]
            if g is not None and g <= t_buy + stop_s:
                px = candle_price(cs, g + exit_s)
                return None if px is None else net(fill, px * k, True)
            px = candle_price(cs, t_buy + stop_s) or cs[-1][C]
            return net(fill, px * k, False)
        m += 60.0
    return 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    args = ap.parse_args()
    coins, weight = load(args)
    names = list(GRID)
    combos = list(itertools.product(*GRID.values()))
    print(f"{len(coins)} coins, {len(combos)} settings")
    # per combo and period: (avg per coin, avg per coin without the period's best coin, trades)
    res: dict[tuple, dict] = {}
    for combo in combos:
        s = dict(zip(names, combo))
        per = {}
        for p in PERIODS:
            vals, ws = [], []
            for c in coins:
                if c["period"] != p:
                    continue
                r = replay(c, s["level"], s["look"], s["cap"], s["exit"], s["stop"], s["skip"])
                vals.append(r or 0.0)
                ws.append(weight[(p, c["graduated"])])
            tot = sum(ws)
            avg = sum(v * w for v, w in zip(vals, ws)) / tot
            b = max(range(len(vals)), key=lambda i: vals[i])
            rest = (avg * tot - vals[b] * ws[b]) / (tot - ws[b])
            per[p] = (avg, rest, sum(1 for v in vals if v))
        res[combo] = per
    today = tuple(TODAY[n] for n in names)

    def fmt(combo):
        return ", ".join(f"{n} {v:g}" for n, v in zip(names, combo))

    print("today's settings: " + " | ".join(f"{p} {res[today][p][0]:+.1f}% a coin (w/o best {res[today][p][1]:+.1f}%, "
                                            f"{res[today][p][2]} trades)" for p in PERIODS))
    print("\none setting at a time, the rest as today (avg a coin per period; w/o best coin in brackets):")
    for i, n in enumerate(names):
        for v in GRID[n]:
            combo = today[:i] + (v,) + today[i + 1:]
            mark = " <- today" if v == TODAY[n] else ""
            print(f"  {n:5} {v:<6g} " + " | ".join(f"{p} {res[combo][p][0]:+6.1f} ({res[combo][p][1]:+6.1f})" for p in PERIODS)
                  + mark)
    print("\npicked on two periods (by their average without each one's best coin), scored on the third:")
    for test in PERIODS:
        train = [p for p in PERIODS if p != test]
        best = max(combos, key=lambda c: sum(res[c][p][1] for p in train))
        print(f"  {test}: pick [{fmt(best)}] -> {res[best][test][0]:+.1f}% a coin (w/o best {res[best][test][1]:+.1f}%) "
              f"vs today {res[today][test][0]:+.1f}% ({res[today][test][1]:+.1f}%)")
    print("\nthe 10 settings with the best worst period (w/o best coin):")
    ranked = sorted(combos, key=lambda c: -min(res[c][p][1] for p in PERIODS))
    for combo in ranked[:10]:
        print(f"  [{fmt(combo)}] " + " | ".join(f"{p} {res[combo][p][0]:+.1f} ({res[combo][p][1]:+.1f})" for p in PERIODS))
    rank_today = ranked.index(today) + 1
    print(f"  today's settings rank {rank_today} of {len(combos)} on that measure")


if __name__ == "__main__":
    main()
