"""Which way of buying at 85% survives the spike-and-crash coins? (Sept 29)

Once the never-graduated coins whose downloads had missed their spike were re-fetched, buying at first
sight of 85% lost money in two of three periods: many coins spike to 85% for a few seconds on bundled buys
and collapse, and a first-sight buyer lands in the crash. The candle studies, which bought only after a
1-minute candle CLOSED at 85%, never had this problem, because a spike rarely survives to the minute's
close. This compares entry rules the live bot can run, on every buyable coin's trades (the climbs from
research/fast_grads_download.py), never-graduated coins weighted to their real share, each coin once:

  first sight          buy `react` s after the first trade at 85%+ (the bot today, buy_confirm_s 0)
  second look +S <X    as first sight, but skip if the price S s after the decision is below X
  wait N s             buy at the first trade in range N s after first sight (buy_confirm_s N)
  held N s             buy only if every trade for N s after first sight stayed at 85%+
  minute close         buy at the end of the first clock minute that closes at 85%+ (the candle rule)
  check at +N s        look N s after first sight and then once a minute; buy at the first look at 85%+

A coin a rule skips counts as 0, so a rule that also skips winners pays for it. All sell 300 s after
graduation or after 2 hours on the curve; fills `react` s after the decision, capped at 97%.

  python research/entry_rules_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from first_sight_study import CAP, REACT  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net  # noqa: E402

C = 4   # candle close


def price_at(times: list, prices: list, t: float) -> float:
    return prices[max(0, bisect.bisect_right(times, t) - 1)]


def fill_after(times, prices, t, end, react, cap=CAP):
    """The fill of a buy decided at `t` (the price `react` s later), or None past the cap or graduation."""
    if end is not None and t + react >= end:
        return None
    f = price_at(times, prices, t + react)
    return f if f <= cap + 0.02 else None


def first_in_range(times, prices, t0, end, cap=CAP):
    """The first trade time at or after t0 priced 85%..cap, before graduation."""
    i = bisect.bisect_left(times, t0)
    for k in range(max(0, i - 1), len(times)):
        t = max(times[k], t0)
        if end is not None and t >= end:
            return None
        if 0.85 <= prices[k] <= cap:
            return t
    return None


def rule_fill(rule: tuple, times, prices, t85, g, react):
    """Fill price under `rule`, None if the rule never buys, 0.0 if it saw the coin and chose to skip it."""
    kind = rule[0]
    t = first_in_range(times, prices, t85, g)
    if t is None:
        return None
    if kind == "first":
        return fill_after(times, prices, t, g, react)
    if kind == "look":
        _, at, floor = rule
        if price_at(times, prices, t + at) < floor:
            return 0.0
        return fill_after(times, prices, t, g, react)
    if kind == "wait":
        t2 = first_in_range(times, prices, t + rule[1], g)
        return 0.0 if t2 is None else fill_after(times, prices, t2, g, react)
    if kind == "held":
        n = rule[1]
        i, j = bisect.bisect_left(times, t), bisect.bisect_right(times, t + n)
        if g is not None and t + n >= g:
            return 0.0
        if any(p < 0.85 for p in prices[i:j]):
            return 0.0
        return fill_after(times, prices, t + n, g, react)
    if kind in ("minute", "check"):
        # minute: the end of the minute it first traded at 85%+; check: N s after first sight. Then every
        # 60 s until the price is at 85%+ at a check (buy), or the coin graduates or an hour passes (skip).
        m = (int(t) // 60 + 1) * 60 if kind == "minute" else t + rule[1]
        while g is None or m < g:
            if m > times[-1]:
                return 0.0   # the download ends before a minute closed at 85%+
            p = price_at(times, prices, m)
            if p >= 0.85:
                return fill_after(times, prices, m, g, react) if p <= CAP else 0.0
            m += 60
            if m > t + 3600:
                return 0.0
        return 0.0
    raise ValueError(rule)


RULES = [("first",), ("look", 2, 0.80), ("look", 2, 0.85), ("look", 4, 0.85),
         ("wait", 15), ("wait", 30), ("held", 5), ("held", 10), ("held", 20), ("minute",),
         ("check", 15), ("check", 30), ("check", 45), ("check", 60)]


def name(rule: tuple) -> str:
    return {"first": "first sight", "minute": "minute close"}.get(rule[0]) or (
        f"second look +{rule[1]} s <{rule[2]:.0%}" if rule[0] == "look"
        else f"check at +{rule[1]} s, then each minute" if rule[0] == "check" else f"{rule[0]} {rule[1]} s")


def collect(args) -> tuple[list, dict]:
    """(coins, weights): per buyable coin (period, graduated, {rule: net % / 0.0 skipped / None}, 85% time), and
    the weight of each (period, graduated) class."""
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    population: dict[tuple, int] = defaultdict(int)
    downloaded: dict[tuple, int] = defaultdict(int)
    dropped: dict[str, int] = defaultdict(int)   # why coins were left out (Ideas #190: never silently)
    coins = []   # (period, graduated, {rule: net % or 0 for a skip})
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        key = (period, g is not None)
        population[key] += 1
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            dropped["not downloaded yet (weighted up)"] += 1
            continue
        data = json.loads(cf.read_text())
        if g is None and not covers_touch(data, cs):
            dropped["never graduated, download misses the crossing (weighted up)"] += 1
            continue
        downloaded[key] += 1
        tr = [x for x in data["trades"] if x[4] > 0 and (g is None or x[0] < g)]
        if not tr:
            dropped["created and graduated at once (never buyable)"] += 1
            continue
        times = [x[0] for x in tr]
        prices = [x[3] / x[4] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            dropped["trades never at 85%" if i85 is None else "crossing before the downloaded trades"] += 1
            continue
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = statistics.median(ratios) if ratios else 1.0
        t85 = times[i85]
        exit_px = candle_price(cs, g + 300) if g is not None else candle_price(cs, t85 + 7200) or cs[-1][C]
        if exit_px is None:
            dropped["no price for the sale"] += 1
            continue
        res = {}
        for rule in RULES:
            f = rule_fill(rule, times, prices, t85, g, args.react)
            res[rule] = None if f is None else 0.0 if f == 0.0 else net(f, exit_px * k, g is not None)
        if res[("first",)] is None:
            dropped["graduated within the reaction time (never buyable)"] += 1
            continue
        coins.append((period, g is not None, res, t85))
    collect.dropped = dict(dropped)
    return coins, {key: population[key] / max(1, downloaded[key]) for key in population}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    ap.add_argument("--react", type=float, default=REACT)
    args = ap.parse_args()
    coins, weight = collect(args)
    print(f"{len(coins)} buyable coins; left out: " + ", ".join(f"{n} {why}" for why, n in sorted(
        collect.dropped.items(), key=lambda x: -x[1])))
    print("per buyable coin (a skip counts 0), never-graduated coins at their real share; [share of coins bought]")
    rng = random.Random(1)
    for p in ("H1", "H2", "F"):
        sel = [c for c in coins if c[0] == p]
        if not sel:
            continue
        w = [weight[(p, c[1])] for c in sel]
        lost = sum(x for c, x in zip(sel, w) if not c[1]) / sum(w)
        print(f"== {p}: {len(sel)} coins ({sum(not c[1] for c in sel)} never graduated, {lost:.0%} of the real mix)")
        for rule in RULES:
            vals = [c[2][rule] if c[2][rule] is not None else 0.0 for c in sel]
            avg = sum(v * x for v, x in zip(vals, w)) / sum(w)
            bought = sum(x for c, x in zip(sel, w) if c[2][rule] not in (None, 0.0)) / sum(w)
            boots = []
            for _ in range(500):
                idx = [rng.randrange(len(sel)) for _ in sel]
                boots.append(sum(vals[i] * w[i] for i in idx) / sum(w[i] for i in idx))
            boots.sort()
            per_trade = avg / bought if bought else float("nan")
            print(f"   {name(rule):34s} {avg:+6.1f}% a coin (90%: {boots[25]:+.1f} to {boots[474]:+.1f}) "
                  f"[bought {bought:4.0%}: {per_trade:+.1f}% a trade]")


if __name__ == "__main__":
    main()
