"""What a BOOST trade really costs (Oct 3, Ideas #218, research/COSTS.md).

  A. buy slippage: the price 1-7 s after today's rule's buy decision vs at it (median of the trades within a
     second), on every history buy; and how many buys a tighter slippage limit would refuse
  B. the same trades (and the live shadow export, if given) re-scored under cost models from the book's own
     (8.2% a round trip at 0.07 SOL) down to fee-free routing, measured slippage and 0.0001 SOL priority fees

  python research/costs_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json --crashes data/crash_trades \\
      [--live research/shadow_oct2.csv]
"""

import argparse
import bisect
import copy
import csv
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import boost_sweep as bs  # noqa: E402
import crash_seconds_study as css  # noqa: E402
from memebot.config import Config  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy.boost import SideCosts  # noqa: E402
from realtime_entry_study import GP  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)


def px_near(ts, ps, x, w=1.0):
    win = ps[bisect.bisect_left(ts, x - w):bisect.bisect_right(ts, x + w)]
    if win:
        return st.median(win)
    i = bisect.bisect_right(ts, x) - 1
    return ps[i] if i >= 0 else None


def model(size, router="auto", prio=None, buy_slip=None, sell_slip=None):
    cfg = Config()
    cfg.execution.router = router
    if prio is not None:
        cfg.execution.priority_fee_sol = prio
    c = copy.copy(SideCosts.from_model(CostModel(cfg.execution), size, 150.0, prio))
    if buy_slip is not None:
        c.buy_pct += buy_slip - 2.0
        c.sell_curve_pct += buy_slip - 2.0
    if sell_slip is not None:
        c.sell_amm_pct += sell_slip - 1.0
    return c


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem", "--crashes", "--live"):
        ap.add_argument(a)
    args = ap.parse_args()
    coins = css.load(args)
    print(f"A. {len(coins)} buys: price after our decision vs at it, %")
    moves = {d: [] for d in (1, 2, 3, 5, 7)}
    for c in coins:
        tr = c["trades"]
        ts, ps = [x[TS] for x in tr], [x[SOL] / x[TOK] / GP for x in tr]
        t_dec = c["t_buy"] - 7
        p0 = px_near(ts, ps, t_dec, 0.5)
        if not p0:
            continue
        for d in moves:
            p = px_near(ts, ps, t_dec + d, 0.5 if d <= 2 else 1.0)
            if p:
                moves[d].append((p / p0 - 1) * 100)
    for d, v in moves.items():
        v = sorted(v)
        print(f"  +{d} s: mean {st.mean(v):+.2f}, median {st.median(v):+.2f}, 10th {v[len(v) // 10]:+.2f}, "
              f"90th {v[9 * len(v) // 10]:+.2f}")
        if d in (1, 2):
            print("    a slippage limit would refuse: " + ", ".join(f"{t}% {sum(x > t for x in v) / len(v):.1%}"
                                                              for t in (2, 3, 5, 8, 10, 15)))
    base = bs.COSTS
    scen = {
        "research / book model (0.07 SOL)": base,
        "paper size 0.04 SOL, today's routes": model(0.04, prio=0.0002),
        " + measured slippage (0.5% buy / 1% sell)": model(0.04, prio=0.0002, buy_slip=0.5, sell_slip=1.0),
        " + fee-free routing (Jupiter build)": model(0.04, "build", prio=0.0002, buy_slip=0.5, sell_slip=1.0),
        " + 0.0001 SOL priority fee": model(0.04, "build", prio=0.0001, buy_slip=0.5, sell_slip=1.0),
        " + 0.1 SOL trades": model(0.1, "build", prio=0.0001, buy_slip=0.5, sell_slip=1.0),
    }
    live = []
    if args.live:
        live = [r for r in csv.DictReader(open(args.live, encoding="utf-8"))
                if r["bought_by_rule"] == "True" and r["closed"] == "True" and r["ret_pct"]]
    book = SideCosts.from_model(CostModel(Config().execution), 0.07, 150.0, Config().strategies.boost.priority_fee_sol)
    print("\nB. average net a trade: history H1 / H2 / F" + (" | live: average, typical, without the best 3" if live else ""))
    for name, c in scen.items():
        h = [st.mean(c.renet(base, x["final"], x["grad"]) for x in coins if x["period"] == p) for p in ("H1", "H2", "F")]
        line = f"  {name:42} {c.round_trip_pct:4.1f}%: {h[0]:+5.1f} / {h[1]:+5.1f} / {h[2]:+5.1f}"
        if live:
            lv = sorted(c.renet(book, float(r["ret_pct"]), r["graduated"] == "True") for r in live)
            line += f" | {st.mean(lv):+5.1f}%, {st.median(lv):+5.1f}%, {st.mean(lv[:-3]):+5.1f}%"
        print(line)


if __name__ == "__main__":
    main()
