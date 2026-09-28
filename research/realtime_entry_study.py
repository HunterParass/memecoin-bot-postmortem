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
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    by_period: dict[str, tuple[list, list]] = {}
    instant = 0
    for period, mint, cs, g, in_rule in coins_touching_85(args, may):
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            continue
        tr = [x for x in json.loads(cf.read_text())["trades"] if x[4] > 0 and (g is None or x[0] < g)]
        if not tr:
            instant += 1   # created and graduated at once: never buyable on the curve
            continue
        times = [x[0] for x in tr]
        prices = [x[3] / x[4] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if i85 is None:
            continue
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
        wait_rows(grads, losers, args.react)


if __name__ == "__main__":
    main()
