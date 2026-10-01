"""When to sell after graduation, at one-second resolution (Oct 1, Ideas #210).

The BOOST is 17.585 SOL of virtual SOL in each graduated coin's PumpSwap pool plus a buyback: one wallet (a
different one per coin) buys ~17.58 SOL of the coin in ~30 chunks over roughly the first 5.5 minutes. The bot
sells 300 s after graduation, chosen on 1-minute candles. With every trade from graduation to +7 minutes
(research/post_grad_download.py) and the entry from the climb (research/coin_types_study.py's look at +15 s,
small-buy climbs skipped), this replays each graduated coin's sale

  at a fixed time after graduation (150 ... 400 s)
  when the buyback has bought a share of its 17.585 SOL (50 / 75 / 90 / 100%: the bot can count it live)
  at the best price of the 7 minutes (hindsight: the ceiling, not a rule)

A sale fills at the median price of the trades within a second of the decision (the last trade before it if
none), 2 s after it, at each trade's post-trade price.

  python research/exit_timing_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json --post data/post_grad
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
from coin_types_study import PERIODS, check_decision  # noqa: E402
from realtime_entry_study import GP, coins_touching_85, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK, PRICE = range(6)
BOOST_SOL = 17.585
DELAY = 2.0
FIXED = (150, 180, 210, 240, 270, 285, 300, 315, 330, 360, 400)
BUYBACK_SHARES = (0.5, 0.75, 0.9, 1.0)


def buyback(trades: list, g: float) -> list[tuple[float, float]] | None:
    """[(time, cumulative SOL)] of the coin's buyback wallet: the wallet with the most buys in the first 400 s,
    no sells, and 15-19 SOL bought in all."""
    by: dict[str, list] = defaultdict(list)
    sells: set[str] = set()
    for t in trades:
        if g <= t[TS] <= g + 400:
            (by[t[WALLET]].append((t[TS], t[SOL])) if t[BUY] else sells.add(t[WALLET]))
    cands = [(len(v), w) for w, v in by.items() if w not in sells and 15.0 <= sum(s for _, s in v) <= 19.0]
    if not cands:
        return None
    w = max(cands)[1]
    out, tot = [], 0.0
    for ts, s in sorted(by[w]):
        tot += s
        out.append((ts, tot))
    return out


def price_near(times: list, prices: list, x: float) -> float | None:
    window = prices[bisect.bisect_left(times, x - 1.0):bisect.bisect_right(times, x + 1.0)]
    if window:
        return statistics.median(window)
    i = bisect.bisect_right(times, x) - 1
    return prices[i] if i >= 0 else None


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem", "--post"):
        ap.add_argument(a)
    ap.add_argument("--skip", type=float, default=0.3, help="small-buy climb cut (SOL)")
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    rows = []   # (period, {rule: net %})
    dropped: dict[str, int] = defaultdict(int)
    found_buyback = 0
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        if g is None:
            continue
        pf = Path(args.post) / f"{mint}.json"
        cf = Path(args.climbs) / f"{mint}.json"
        if not pf.exists() or not cf.exists():
            continue
        climb = sorted((x for x in json.loads(cf.read_text())["trades"] if x[TOK] > 0 and x[TS] < g), key=lambda x: x[TS])
        if not climb:
            continue
        times = [x[TS] for x in climb]
        prices = [x[SOL] / x[TOK] / GP for x in climb]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            continue
        dec = check_decision(times, prices, times[i85], g)
        if dec is None:
            dropped["the rule doesn't buy it"] += 1
            continue
        # the small-buy skip (Ideas #203), as coin_types_study measures it
        below = [i for i in range(i85) if prices[i] < 0.75]
        if below and args.skip:
            buys = [x for x in climb[below[-1] + 1:i85 + 1] if x[BUY]]
            if buys and sum(x[SOL] for x in buys) / len(buys) < args.skip:
                dropped["small-buy climb: skipped"] += 1
                continue
        _, fill, _ = dec
        post = json.loads(pf.read_text())
        tr = sorted((t for t in post["trades"] if len(t) > 5 and t[PRICE] and t[TS] >= g - 5), key=lambda t: t[TS])
        if len(tr) < 3:
            dropped["no trades after graduation"] += 1
            continue
        if not post.get("complete"):
            dropped["download doesn't reach back to graduation"] += 1
            continue
        pt = [t[TS] for t in tr]
        pp = [t[PRICE] / GP for t in tr]
        res = {}
        for s in FIXED:
            px = price_near(pt, pp, g + s + DELAY)
            if px is not None:
                res[f"at {s} s"] = net(fill, px, True)
        bb = buyback(tr, g)
        if bb:
            found_buyback += 1
            total = bb[-1][1]
            for share in BUYBACK_SHARES:
                t_hit = next(ts for ts, cum in bb if cum >= share * min(total, BOOST_SOL) - 1e-6)
                px = price_near(pt, pp, t_hit + DELAY)
                if px is not None:
                    res[f"buyback {share:.0%} done"] = net(fill, px, True)
            res["buyback end, then 30 s"] = net(fill, price_near(pt, pp, bb[-1][0] + 30 + DELAY), True)
        after = [p for t, p in zip(pt, pp) if g <= t <= g + 420]
        if after:
            res["hindsight best price"] = net(fill, max(after), True)
        rows.append((period, res))
    print(f"{len(rows)} graduated coins bought by today's rule with trades after graduation; buyback wallet found on "
          f"{found_buyback}; left out: " + ", ".join(f"{n} {w}" for w, n in dropped.items()))
    rules = [f"at {s} s" for s in FIXED] + [f"buyback {s:.0%} done" for s in BUYBACK_SHARES] + \
        ["buyback end, then 30 s", "hindsight best price"]
    print("average net % a trade (graduated coins only; coins without the rule's data left out), and the paired "
          "difference to 'at 300 s':")
    for rule in rules:
        cells = []
        for p in PERIODS:
            both = [(r[rule], r["at 300 s"]) for per, r in rows if per == p and rule in r and "at 300 s" in r]
            if not both:
                continue
            a = statistics.mean(x for x, _ in both)
            d = [x - y for x, y in both]
            se = statistics.stdev(d) / len(d) ** 0.5 if len(d) > 1 else float("nan")
            cells.append(f"{p} {a:+6.1f}% ({statistics.mean(d):+5.1f} ±{2 * se:4.1f}, n {len(both)})")
        print(f"  {rule:24} " + " | ".join(cells))


if __name__ == "__main__":
    main()
