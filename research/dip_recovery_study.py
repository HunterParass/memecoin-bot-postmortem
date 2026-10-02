"""After our buy: how deep do coins dip, how many come back, and can a crash be told from a dip? (Oct 2, #216)

Today's rule (research/coin_types_study.py) on every buyable climb, followed on 1-minute candles from the buy to
graduation or the 2-hour limit:

  A. the deepest dip below our buy price, and what those coins did in the end
  B. coins that fell X% below our buy: how many came back to our buy price / near their earlier peak
  C. how the coins that never graduated fell (one step or a staircase)
  D. a "dead coin" exit: sell once the price has closed X% below our buy for N minutes in a row, vs no stop,
     paired per trade, per period, with 3 / 8 / 15% slippage on the sale

  python research/dip_recovery_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json
"""
import argparse, json, statistics as st, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net
from coin_types_study import check_decision, features
TS, WALLET, BUY, SOL, TOK = range(5); T, O, H, L, C = range(5)
ap = argparse.ArgumentParser()
for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem"):
    ap.add_argument(a)
args = ap.parse_args()
may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
out = []
for period, mint, cs, g, _ in coins_touching_85(args, may):
    cf = Path(args.climbs) / f"{mint}.json"
    if not cf.exists(): continue
    data = json.loads(cf.read_text())
    if g is None and not covers_touch(data, cs): continue
    tr = sorted((x for x in data["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)), key=lambda x: x[TS])
    if not tr: continue
    times = [x[TS] for x in tr]; prices = [x[SOL] / x[TOK] / GP for x in tr]
    i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
    if not i85: continue
    dec = check_decision(times, prices, times[i85], g)
    if dec is None: continue
    t_dec, fill, lt = dec
    fe = features(tr, prices, i85, t_dec, lt)
    if fe.get("climb_seen") and fe.get("climb_avg_buy", 1e9) < 0.3: continue
    ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
    k = st.median(ratios) if ratios else 1.0
    t_buy = t_dec + 7
    grad_in_time = g is not None and g - t_buy <= 7200
    end = g if grad_in_time else t_buy + 7200
    path = [((x[T] - t_buy) / 60, x[L] * k / fill - 1, x[H] * k / fill - 1, x[C] * k / fill - 1)
            for x in cs if t_buy - 60 < x[T] < end]   # minutes after the buy; low/high/close vs our fill
    if grad_in_time:
        px = candle_price(cs, g + 300); final = net(fill, px * k, True) if px else None
    else:
        px = candle_price(cs, t_buy + 7200) or [x for x in cs if x[T] <= t_buy + 7200][-1][C]
        final = net(fill, px * k, False)
    if final is None: continue
    out.append({"period": period, "grad": grad_in_time, "final": final, "path": path, "fill": fill})
M, LO, HI, CL = range(4)
for o in out:
    p = o["path"]
    o["min"] = min((x[LO] for x in p), default=0.0)
print(f"{len(out)} trades, {sum(o['grad'] for o in out)} graduated within 2 h\n")
print("A. deepest dip below our buy price before graduation / the 2 h limit:")
for lo, hi in ((0, -0.1), (-0.1, -0.2), (-0.2, -0.3), (-0.3, -0.5), (-0.5, -0.7), (-0.7, -1.01)):
    sel = [o for o in out if hi < o["min"] <= lo] if lo < 0 else [o for o in out if o["min"] > -0.1]
    if not sel: continue
    print(f"  {abs(lo)*100:3.0f}-{abs(hi)*100:3.0f}% down: {len(sel):3} trades, {sum(o['grad'] for o in sel)/len(sel):4.0%} graduated, "
          f"avg final {st.mean(o['final'] for o in sel):+6.1f}%")

print("\nB. coins that fell at least X% below our buy: how many came back afterwards")
for X in (0.1, 0.2, 0.3, 0.4, 0.5, 0.7):
    sel = []
    for o in out:
        p = o["path"]
        i = next((j for j, x in enumerate(p) if x[LO] <= -X), None)
        if i is None: continue
        peak_before = max([0.0] + [x[HI] for x in p[:i]])
        after = p[i:]
        back_buy = any(x[HI] >= 0 for x in after[1:]) or o["grad"]
        back_peak = any(x[HI] >= peak_before - 0.05 for x in after[1:]) or (o["grad"] and peak_before <= 0.11)
        sel.append((back_buy, back_peak, o["grad"], o["final"]))
    if sel:
        n = len(sel)
        print(f"  down {X*100:3.0f}%+: {n:3} trades; back to our buy price {sum(s[0] for s in sel)/n:4.0%}, back near the earlier peak "
              f"{sum(s[1] for s in sel)/n:4.0%}, graduated {sum(s[2] for s in sel)/n:4.0%}, avg final {st.mean(s[3] for s in sel):+6.1f}%")

print("\nC. the 56 that never graduated: how they fell")
bad = [o for o in out if not o["grad"]]
def first_below(p, X):
    return next((x[M] for x in p if x[LO] <= -X), None)
t50 = [first_below(o["path"], 0.5) for o in bad]
drops = []
for o in bad:
    p = o["path"]; prev = 0.0; big = 0.0
    for x in p:
        big = max(big, prev - x[LO]); prev = x[CL]
    drops.append(big)
print(f"  reached -50%: {sum(t is not None for t in t50)} of {len(bad)}; minutes from the buy (median) {st.median([t for t in t50 if t is not None]):.0f}, "
      f"within 5 min {sum(t is not None and t <= 5 for t in t50)}, within 30 min {sum(t is not None and t <= 30 for t in t50)}")
print(f"  biggest one-minute drop (share of our buy price): median {st.median(drops)*100:.0f}%, one-minute drop of 40%+ in {sum(d >= 0.4 for d in drops)} of {len(bad)}")
g20 = []
for o in bad:
    a, b = first_below(o["path"], 0.2), first_below(o["path"], 0.5)
    if a is not None and b is not None: g20.append(b - a)
print(f"  minutes from -20% to -50%: median {st.median(g20):.0f}; same minute (one step) in {sum(x <= 1 for x in g20)} of {len(g20)}")
good = [o for o in out if o["grad"]]
print(f"  for comparison, graduated coins: reached -20% {sum(first_below(o['path'], 0.2) is not None for o in good)} of {len(good)}, "
      f"-50% {sum(first_below(o['path'], 0.5) is not None for o in good)}")


def dead_exit(o, X, N, slip):
    streak = 0
    for x in o["path"]:
        streak = streak + 1 if x[CL] <= -X else 0
        if streak >= N:
            return net(1.0, 1 + x[CL] - slip, False), True
    return o["final"], False


print("\nD. dead-coin exit: paired gain vs no stop, points a trade (+- 2 SE), H1 / H2 / F, by slippage on the sale")
for X, N in ((0.3, 1), (0.3, 2), (0.3, 3), (0.5, 2)):
    for slip in (0.03, 0.08, 0.15):
        cells = []
        for p in ("H1", "H2", "F"):
            d = [dead_exit(o, X, N, slip)[0] - o["final"] for o in out if o["period"] == p]
            cells.append(f"{st.mean(d):+5.1f} (+-{2 * st.stdev(d) / len(d) ** 0.5:3.1f})")
        sold = [o for o in out if dead_exit(o, X, N, slip)[1]]
        print(f"  closed below -{X * 100:.0f}% for {N} min, slippage {slip * 100:2.0f}%: " + " / ".join(cells)
              + f"   sells {len(sold)}, of which {sum(o['grad'] for o in sold)} would have graduated")
