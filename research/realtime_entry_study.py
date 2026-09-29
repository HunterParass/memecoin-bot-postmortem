"""Buy the moment a coin crosses 85% instead of after a 1-minute candle closes there (Ideas #182).

Every candle study bought at the open of the minute after a candle closed at 85% of the graduation price,
and only coins still on the curve a minute later. In the forward test two-thirds of the coins that passed
85% graduated faster than that, so the studies never saw them. This replays a buy `L` seconds after the
first trade at 85% (the curve price at that moment, skipped if the coin has graduated or passed 97% by
then), and the bot's exits: sell 300 s after graduation (candle-interpolated, as research/boost_sweep.py),
or after 2 hours on the curve. Coins that touched 85% and never graduated are bought at 85% and priced
from their candles. Forward coins only (every new coin, none picked).

  python research/realtime_entry_study.py --forward data/fwd --climbs data/climb_trades [--mayhem mayhem.json] \\
      [--calls data/call_candles --grad data/calls_all/grad --sol-prices sol_daily.json]
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import boost_sweep as bs  # noqa: E402

GP = bs.GRAD_SOL / 1e9
T, O, H, L, C = range(5)
COSTS = bs.COSTS


def net(e: float, px: float, amm: bool) -> float:
    side = COSTS.sell_amm_pct if amm else COSTS.sell_curve_pct
    return (px / e * (1 - COSTS.buy_pct / 100) * (1 - side / 100) - COSTS.fixed_pct / 100 - 1) * 100


def candle_price(cs: list, t: float) -> float | None:
    for x in cs:
        if x[T] <= t < x[T] + 60:
            return x[O] + (x[C] - x[O]) * (t - x[T]) / 60
    return None


def first_buy(times: list, prices: list, t0: float, end: float | None, cap: float, react: float):
    """Fill price of a buy decided at the first trade at or after t0 priced 85%..cap (landing `react` s later
    at the price then), or None if none before `end` (graduation)."""
    i = bisect.bisect_left(times, t0)
    for k in range(max(0, i - 1), len(times)):
        t = max(times[k], t0)
        if end is not None and t + react >= end:
            return None
        if 0.85 <= prices[k] <= cap:
            fill = prices[bisect.bisect_right(times, t + react) - 1]
            return fill if fill <= cap + 0.02 else None
    return None


def wait_rows(grads: list, losers: list, react: float = 3.0, caps=(0.97,)) -> None:
    """Buy only once the coin has been at 85%+ for `wait` seconds without graduating: at the first moment
    after that when it trades between 85% and `cap`. The fast pushes through graduation are skipped."""
    for cap in caps:
        for wait in (0.0, 15.0, 30.0, 45.0, 60.0, 90.0, 120.0):
            got, lost, unknown = [], [], 0
            for mint, in_rule, times, prices, t85, g, exit_px in grads:
                fill = first_buy(times, prices, t85 + wait, g, cap, react)
                if fill is not None:
                    got.append(net(fill, exit_px, True))
            for mint, in_rule, times, prices, t85, exit_px in losers:
                if times[-1] < t85 + wait:
                    unknown += 1   # not in the downloaded trades (fetched to 2 minutes after touching 85%)
                    continue
                fill = first_buy(times, prices, t85 + wait, None, cap, react)
                if fill is not None:
                    lost.append(net(fill, exit_px, False))
            allr = got + lost
            if not allr:
                continue
            print(f"cap {cap:.2f}, wait {wait:4.0f}s: bought {len(got)} that graduated (avg {statistics.mean(got or [0]):+.1f}%, "
                  f"median {statistics.median(got or [0]):+.1f}%) and {len(lost)} that didn't"
                  f"{f' (+{unknown} unknown)' if unknown else ''}; all {statistics.mean(allr):+.1f}% a trade, "
                  f"median {statistics.median(allr):+.1f}%", flush=True)


def covers_touch(data: dict, cs: list) -> bool:
    """Does a never-graduated coin's download reach back to the minute its candles first touched 85%? A spike
    to 85% on a busy coin can take hundreds of trades; a single page ending after the minute misses the
    crossing, and the coin would then look like it never reached 85% (a real loser dropped from the mix)."""
    if data.get("touch_covered"):
        return True
    touch = next((x[0] for x in cs if x[2] >= 0.85), None)
    first = min((x[0] for x in data.get("trades") or []), default=None)
    return touch is not None and first is not None and first < touch


def compare_waits(coins: list, waits=(15.0, 30.0, 45.0, 60.0), react: float = 3.0, cap: float = 0.97,
                  weights: dict | None = None) -> None:
    """First sight (buy `react` s after the first trade at 85%) against waiting `wait` s at 85% and buying at the
    first trade in range after that, on the coins whose crossing is inside the downloaded trades. A coin that
    trades above 85% for the whole download (100+ trades) lingers: both rules buy it about the same way, so it
    is left out of the difference. Each row: what the wait changes, per coin and in total."""
    for wait in waits:
        diffs, classes, skipped_w, skipped_l, n = [], [], [], [], 0
        for mint, times, prices, t85, g, exit_px, amm in coins:
            first = first_buy(times, prices, t85, g, cap, react)
            if first is None:
                continue   # a first-sight buyer couldn't get it either (graduated, or past the cap)
            n += 1
            a = net(first, exit_px, amm)
            fill = first_buy(times, prices, t85 + wait, g, cap, react)
            if fill is None and g is None and times[-1] < t85 + wait + 60:
                continue   # the download ends too soon to tell what the wait would have done
            b = net(fill, exit_px, amm) if fill is not None else 0.0
            diffs.append(b - a)
            classes.append(g is not None)
            if fill is None:
                (skipped_w if g is not None else skipped_l).append(a)
        if not diffs:
            continue
        if weights:
            # the download fetched coins that never graduated first: weigh each class by its real share
            per = {}
            for cls in (True, False):
                d = [x for x, c in zip(diffs, classes) if c == cls]
                per[cls] = (statistics.mean(d) if d else 0.0, len(d))
            w_g, w_l = weights[True] * per[True][1], weights[False] * per[False][1]
            real = (w_g * per[True][0] + w_l * per[False][0]) / max(w_g + w_l, 1e-9)
            print(f"   wait {wait:3.0f}s: {real:+5.1f} points a coin at the real mix (graduated {per[True][0]:+.1f} "
                  f"on {per[True][1]}, never graduated {per[False][0]:+.1f} on {per[False][1]})", flush=True)
            continue
        print(f"   wait {wait:3.0f}s vs first sight on {len(diffs)} coins: {statistics.mean(diffs):+5.1f} points a coin "
              f"(sum {sum(diffs):+.0f}); skipped {len(skipped_w)} that graduated (first sight made "
              f"{statistics.mean(skipped_w or [0]):+.1f}% on them) and {len(skipped_l)} that didn't "
              f"({statistics.mean(skipped_l or [0]):+.1f}%)", flush=True)


def coins_touching_85(args, may: dict) -> list[tuple]:
    """(period, mint, candles as a share of the graduation price, graduation time, in the candle rule) for every
    coin whose price touched 85% on the curve: the called coins (H1/H2) and the forward test (F)."""
    from entry_features_study import load_sol

    out = []
    if args.calls:
        sol_at = load_sol(args.sol_prices)
        gtime = {}
        for f in Path(args.grad).glob("*.json"):
            d = json.loads(f.read_text())
            gtime[d["base_mint"]] = d["created_at"]
        seen = set()
        for f in sorted(Path(args.calls).glob("*.json")):
            c = json.loads(f.read_text())
            if c["mint"] in seen or not c["candles"] or c["t"] < bs.BOOST_START:
                continue
            seen.add(c["mint"])
            gp = bs.GRAD_SOL * sol_at(c["t"]) / 1e9
            cs = [(x[0], x[1] / gp, x[2] / gp, x[3] / gp, x[4] / gp) for x in c["candles"]]
            out.append(("H1" if c["t"] < bs.SPLIT else "H2", c["mint"], cs, gtime.get(c["mint"])))
    for f in (Path(args.forward) / "fwd_cache").glob("*.json"):
        if may.get(f.stem, {}).get("mayhem"):
            continue
        d = json.loads(f.read_text())
        out.append(("F", f.stem, [(x[0], x[1] / GP, x[2] / GP, x[3] / GP, x[4] / GP) for x in d.get("cs") or []],
                    d.get("g")))
    rows = []
    for period, mint, cs, g in out:
        pre = [x for x in cs if g is None or x[T] < g]
        if not pre or max(x[H] for x in pre) < 0.85:
            continue
        in_rule = any(x[C] >= 0.85 and (g is None or x[T] + 60 <= g) for x in cs[:-1])
        rows.append((period, mint, cs, g, in_rule))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    ap.add_argument("--react", type=float, default=3.0)
    ap.add_argument("--full", action="store_true", help="also the absolute results by wait (needs full climbs)")
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    by_period: dict[str, tuple[list, list]] = {}
    instant = 0
    population: dict[tuple, int] = {}
    downloaded: dict[tuple, int] = {}
    for period, mint, cs, g, in_rule in coins_touching_85(args, may):
        key = (period, g is not None)
        population[key] = population.get(key, 0) + 1
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            continue
        data = json.loads(cf.read_text())
        if g is None and not covers_touch(data, cs):
            continue   # the crossing isn't in the download: counted as not downloaded (weighted up) instead
        downloaded[key] = downloaded.get(key, 0) + 1
        tr = [x for x in data["trades"] if x[4] > 0 and (g is None or x[0] < g)]
        if not tr:
            instant += 1   # created and graduated at once: never buyable on the curve
            continue
        times = [x[0] for x in tr]
        prices = [x[3] / x[4] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if i85 is None or i85 == 0:
            continue   # never at 85% in these trades, or already above it when they start (a lingerer)
        # candles for the history are in USD over a daily SOL price: scale them to the trades' SOL prices
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = statistics.median(ratios) if ratios else 1.0
        grads, losers = by_period.setdefault(period, ([], []))
        if g is None:
            exit_px = (candle_price(cs, times[i85] + 7200) or cs[-1][C]) * k
            losers.append((mint, in_rule, times, prices, times[i85], exit_px))
        else:
            exit_px = candle_price(cs, g + 300)
            if exit_px is not None:
                grads.append((mint, in_rule, times, prices, times[i85], g, exit_px * k))
    print(f"coins with climb trades: " + ", ".join(f"{p} {len(v[0])} graduated + {len(v[1])} never"
                                                  for p, v in sorted(by_period.items()))
          + f"; {instant} were created and graduated at once (never buyable)")
    for p, (grads, losers) in sorted(by_period.items()):
        print(f"== {p}")
        coins = ([(m, tm, pr, t85, g, ex, True) for m, _, tm, pr, t85, g, ex in grads]
                 + [(m, tm, pr, t85, None, ex, False) for m, _, tm, pr, t85, ex in losers])
        compare_waits(coins, react=args.react)
        weights = {cls: population.get((p, cls), 0) / max(1, downloaded.get((p, cls), 0)) for cls in (True, False)}
        print(f"   ...reweighted (downloaded {downloaded.get((p, True), 0)}/{population.get((p, True), 0)} graduated, "
              f"{downloaded.get((p, False), 0)}/{population.get((p, False), 0)} never graduated):")
        compare_waits(coins, react=args.react, weights=weights)
        if args.full:
            wait_rows(grads, losers, args.react)


if __name__ == "__main__":
    main()
