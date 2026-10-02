"""Crashes second by second: how fast should a dead coin be sold, and does the dumper give a warning? (Oct 2, #217)

Today's rule (research/coin_types_study.py) on every buyable climb. Prices are every trade's own price, to the
second: graduated coins from their complete climbs (research/fast_grads_download.py), coins that never graduated
from the touch of 85% to 20 minutes later (research/crash_trades_download.py).

  A. a "dead coin" exit: sell once the price has stayed X% below our fill for S seconds (a trade back above resets
     it), 1 s reaction, 2% slippage on the sale; paired gain vs today's rule per period, and how many coins that
     went on to graduate it sells
  B. the dumper: in each crash (the first trade 30%+ below our fill), the wallet that sold the most within 10 s of
     it. Had it sold before (a warning)? When did it buy? And how often do the same kind of wallets (the biggest
     buyers of the last 2 minutes before our buy) sell part of their bag on coins that graduate?

  python research/crash_seconds_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json --crashes data/crash_trades
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from coin_types_study import check_decision, features  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
C = 4
REACT, SLIP = 1.0, 0.02
RULES = [(x, s) for x in (0.3, 0.4, 0.5) for s in (0, 5, 15, 30, 60, 120)]


def load(args) -> list[dict]:
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    out = []
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            continue
        data = json.loads(cf.read_text())
        if g is None and not covers_touch(data, cs):
            continue
        tr = sorted((x for x in data["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)), key=lambda x: x[TS])
        if not tr:
            continue
        times = [x[TS] for x in tr]
        prices = [x[SOL] / x[TOK] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            continue
        dec = check_decision(times, prices, times[i85], g)
        if dec is None:
            continue
        t_dec, fill, late = dec
        fe = features(tr, prices, i85, t_dec, late)
        if fe.get("climb_seen") and fe.get("climb_avg_buy", 1e9) < 0.3:
            continue
        t_buy = t_dec + 7
        grad = g is not None and g - t_buy <= 7200
        if not grad:
            xf = Path(args.crashes) / f"{mint}.json"
            if not xf.exists():
                continue
            extra = json.loads(xf.read_text())["trades"]
            seen = {(round(x[TS]), x[WALLET], round(x[SOL], 6)) for x in tr}
            tr = sorted(tr + [x[:5] for x in extra if x[TOK] > 0 and (round(x[TS]), x[WALLET], round(x[SOL], 6)) not in seen],
                        key=lambda x: x[TS])
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = st.median(ratios) if ratios else 1.0
        if grad:
            px = candle_price(cs, g + 300)
            if px is None:
                continue
            final = net(fill, px * k, True)
        else:
            px = candle_price(cs, t_buy + 7200) or [x for x in cs if x[0] <= t_buy + 7200][-1][C]
            final = net(fill, px * k, False)
        out.append({"period": period, "mint": mint, "grad": grad, "final": final, "fill": fill, "t_buy": t_buy,
                    "end": g if grad else t_buy + 7200, "trades": tr})
    return out


def dead_exit(c: dict, X: float, S: float) -> tuple[float, bool]:
    after = [x for x in c["trades"] if c["t_buy"] <= x[TS] < c["end"]]
    rel = [x[SOL] / x[TOK] / GP / c["fill"] - 1 for x in after]
    ts = [x[TS] for x in after]
    since = None
    for t, r in zip(ts, rel):
        if r <= -X:
            since = t if since is None else since
            if t - since >= S:
                j = bisect.bisect_left(ts, t + REACT)
                if j >= len(ts):
                    return c["final"], False   # no trade after it in the data: keep today's result
                return net(1.0, 1 + rel[j] - SLIP, False), True
        else:
            since = None
    if since is not None and ts and ts[-1] - since < S:
        return c["final"], False
    return c["final"], False


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem", "--crashes"):
        ap.add_argument(a)
    args = ap.parse_args()
    coins = load(args)
    print(f"{len(coins)} trades of today's rule, {sum(c['grad'] for c in coins)} graduated within 2 h")
    dips_table(coins)
    print("\nA. dead-coin exit, paired gain vs today's rule (points a trade, +- 2 SE), H1 / H2 / F:")
    for X, S in RULES:
        cells, sold, sold_g = [], 0, 0
        for p in ("H1", "H2", "F"):
            d = []
            for c in coins:
                if c["period"] != p:
                    continue
                v, hit = dead_exit(c, X, S)
                d.append(v - c["final"])
                sold += hit
                sold_g += hit and c["grad"]
            if len(d) > 1:
                cells.append(f"{st.mean(d):+5.1f} (+-{2 * st.stdev(d) / len(d) ** 0.5:3.1f})")
        print(f"  {X * 100:.0f}% below for {S:3.0f} s: " + " / ".join(cells) + f"   sells {sold}, {sold_g} of them graduates")

    print("\nB. the dumper in each crash (the first trade 30%+ below our fill):")
    rows = []
    for c in coins:
        tr = c["trades"]
        after = [x for x in tr if c["t_buy"] <= x[TS] < c["end"]]
        crash = next((x for x in after if x[SOL] / x[TOK] / GP / c["fill"] - 1 <= -0.3), None)
        if crash is None:
            continue
        window = [x for x in after if abs(x[TS] - crash[TS]) <= 10 and not x[BUY]]
        sold = defaultdict(float)
        for x in window:
            sold[x[WALLET]] += x[SOL]
        if not sold:
            continue
        w = max(sold, key=sold.get)
        bought = [x for x in tr if x[WALLET] == w and x[BUY]]
        first_buy = min((x[TS] for x in bought), default=None)
        early_sells = [x for x in after if x[WALLET] == w and not x[BUY] and x[TS] < crash[TS] - 2]
        rows.append({"grad": c["grad"], "warn_s": (crash[TS] - early_sells[0][TS]) if early_sells else None,
                     "bought_before_buy_s": (c["t_buy"] - first_buy) if first_buy else None,
                     "dump_sol": sold[w], "bought_sol": sum(x[SOL] for x in bought)})
    for label, sel in (("never graduated", [r for r in rows if not r["grad"]]),
                       ("graduated anyway", [r for r in rows if r["grad"]])):
        if not sel:
            continue
        warned = [r for r in sel if r["warn_s"] is not None]
        bb = [r["bought_before_buy_s"] for r in sel if r["bought_before_buy_s"] is not None]
        print(f"  {label}: {len(sel)} crashes; the dumper had sold before (a warning) in {len(warned)}"
              + (f" ({st.median(r['warn_s'] for r in warned):.0f} s before the crash, median)" if warned else "")
              + f"; it first bought {st.median(bb) / 60:.1f} min before our buy (median), "
              f"{sum(0 <= b <= 120 for b in bb)} within 2 min; dumped {st.median(r['dump_sol'] for r in sel):.1f} SOL "
              f"(median) of {st.median(r['bought_sol'] for r in sel):.1f} bought")



def deepest(c: dict) -> float:
    rel = [x[SOL] / x[TOK] / GP / c["fill"] - 1 for x in c["trades"] if c["t_buy"] <= x[TS] < c["end"]]
    return min(rel, default=0.0)


def dips_table(coins: list[dict]) -> None:
    print("\nC. the deepest trade below our fill before graduation / the 2-hour limit (every trade's own price):")
    for lo, hi in ((0.0, 0.05), (0.05, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 0.5), (0.5, 0.7), (0.7, 1.01)):
        sel = [c for c in coins if lo <= -deepest(c) < hi]
        if sel:
            print(f"  {lo * 100:3.0f}-{hi * 100:3.0f}% down: {len(sel):3} trades, {sum(c['grad'] for c in sel) / len(sel):4.0%} "
                  f"graduated, avg final {st.mean(c['final'] for c in sel):+6.1f}%")
    print("  coins that fell X%+ below our fill: how many traded back at our fill afterwards, and graduated")
    for X in (0.1, 0.2, 0.3, 0.5):
        sel = []
        for c in coins:
            after = [x for x in c["trades"] if c["t_buy"] <= x[TS] < c["end"]]
            rel = [x[SOL] / x[TOK] / GP / c["fill"] - 1 for x in after]
            i = next((j for j, r in enumerate(rel) if r <= -X), None)
            if i is not None:
                sel.append((any(r >= 0 for r in rel[i:]) or c["grad"], c["grad"]))
        if sel:
            print(f"    down {X * 100:3.0f}%+: {len(sel):3} trades, back at our fill {sum(a for a, _ in sel) / len(sel):4.0%}, "
                  f"graduated {sum(g for _, g in sel) / len(sel):4.0%}")


if __name__ == "__main__":
    main()
