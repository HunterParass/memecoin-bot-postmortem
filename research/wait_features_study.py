"""What the 30 s wait at 85% shows before the bot buys (Ideas #183).

`strategies.boost.buy_confirm_s` makes the bot watch a coin for 30 s after it reaches 85% of the graduation
price. Those seconds are information no candle study had: how much buying and selling, whether the price
slipped back, whether someone dumped. For every coin whose crossing is in the downloaded trades
(research/fast_grads_download.py) and that the 30 s rule buys (7 s reaction), at the decision:

  wait_trades, wait_buyers      trades and distinct buyers during the wait
  wait_sell_share               share of the wait's SOL volume that was selling (%)
  wait_net_sol                  buying minus selling SOL during the wait
  wait_big_sell                 the largest single sell during the wait (SOL)
  wait_from_peak                price at the decision below the wait's high (%)
  wait_below_85                 share of the wait's trades priced under 85% (%)

Each is split into thirds per period (coins that never graduated weighted to their real share, as the
download fetched them all first) and compared on the bot's return and graduation. A feature only counts
if it points the same way in every period.

  python research/wait_features_study.py --forward data/fwd --climbs data/climb_trades \\
      --calls data/call_candles --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from realtime_entry_study import GP, candle_price, coins_touching_85, first_buy, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
WAIT, REACT, CAP = 30.0, 7.0, 0.97


def features(tr: list, prices: list, t85: float, t_dec: float) -> dict:
    w = [(x, p) for x, p in zip(tr, prices) if t85 <= x[TS] < t_dec]
    buy = sum(x[SOL] for x, _ in w if x[BUY])
    sell = sum(x[SOL] for x, _ in w if not x[BUY])
    hi = max((p for _, p in w), default=0.85)
    last = w[-1][1] if w else 0.85
    return {"wait_trades": len(w), "wait_buyers": len({x[WALLET] for x, _ in w if x[BUY]}),
            "wait_sell_share": sell / (buy + sell) * 100 if buy + sell else 0.0,
            "wait_net_sol": buy - sell,
            "wait_big_sell": max((x[SOL] for x, _ in w if not x[BUY]), default=0.0),
            "wait_from_peak": (1 - last / hi) * 100 if hi else 0.0,
            "wait_below_85": sum(p < 0.85 for _, p in w) / len(w) * 100 if w else 0.0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    population: dict[tuple, int] = defaultdict(int)
    downloaded: dict[tuple, int] = defaultdict(int)
    rows = []
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        population[(period, g is not None)] += 1
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            continue
        downloaded[(period, g is not None)] += 1
        tr = [x for x in json.loads(cf.read_text())["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)]
        if not tr:
            continue
        times = [x[TS] for x in tr]
        prices = [x[SOL] / x[TOK] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            continue
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = statistics.median(ratios) if ratios else 1.0
        t85 = times[i85]
        if g is None and times[-1] < t85 + WAIT + 60:
            continue   # the download ends too soon after the crossing to tell
        exit_px = candle_price(cs, g + 300) if g is not None else candle_price(cs, t85 + 7200) or cs[-1][4]
        fill = first_buy(times, prices, t85 + WAIT, g, CAP, REACT)
        if exit_px is None or fill is None:
            continue
        i_dec = bisect.bisect_left(times, t85 + WAIT)
        while i_dec < len(times) and not 0.85 <= prices[i_dec] <= CAP:
            i_dec += 1   # the first trade in range after the wait: when the bot decides
        t_dec = times[i_dec] if i_dec < len(times) else t85 + WAIT
        rows.append((period, g is not None, net(fill, exit_px * k, g is not None), features(tr, prices, t85, t_dec)))
    periods = [p for p in ("H1", "H2", "F") if any(r[0] == p for r in rows)]
    weight = {key: population[key] / max(1, downloaded[key]) for key in population}
    print(f"{len(rows)} coins bought by the 30 s rule: " + ", ".join(
        f"{p} {sum(r[0] == p for r in rows)} ({sum(not r[1] for r in rows if r[0] == p)} never graduated)" for p in periods))
    for p in periods:
        sel = [r for r in rows if r[0] == p]
        w = [weight[(p, r[1])] for r in sel]
        print(f"  {p}: the 30 s rule makes {sum(r[2] * x for r, x in zip(sel, w)) / sum(w):+.1f}% a trade at the real mix")
    for key in rows[0][3] if rows else []:
        cells, signs = [], []
        for p in periods:
            sel = sorted((r for r in rows if r[0] == p), key=lambda r: r[3][key])
            if len(sel) < 12:
                continue
            n = len(sel) // 3
            lo, hi = sel[:n], sel[-n:]
            wt = lambda s: [weight[(p, r[1])] for r in s]   # noqa: E731
            avg = lambda s: sum(r[2] * x for r, x in zip(s, wt(s))) / sum(wt(s))   # noqa: E731
            grd = lambda s: sum(r[1] * x for r, x in zip(s, wt(s))) / sum(wt(s))   # noqa: E731
            signs.append((avg(hi) > avg(lo)) - (avg(hi) < avg(lo)))
            cells.append(f"{p} <= {lo[-1][3][key]:.3g}: grad {grd(lo):.0%} avg {avg(lo):+.0f}% | >= {hi[0][3][key]:.3g}: "
                         f"grad {grd(hi):.0%} avg {avg(hi):+.0f}%")
        same = len(set(signs)) == 1 and len(signs) == len(periods) >= 2
        print(f"{key:16} {'SAME WAY ' if same else '         '}" + "  ||  ".join(cells))


if __name__ == "__main__":
    main()
