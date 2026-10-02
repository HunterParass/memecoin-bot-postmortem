"""Is the BOOST edge wearing off as more traders farm it? (Oct 2, Ideas #214)

pump.fun's BOOST (default for every graduating coin since July 2026, no end date announced) is public
knowledge: write-ups describe bots buying the end of the curve to sell into the buyback. If the crowd grows,
the climb to 85% should get busier and the profit per coin should fall. Weekly, from the BOOST's start:

  the graduation share of every coin that touched 85%
  the median price 300 s after graduation vs the graduation price (the buyback net of the farmers' selling)
  today's rule (research/coin_types_study.py): buys, graduated share, graduates' and all trades' average
  the climb from 75% to 85%: buyers, seconds, average buy (crowding)
  the average/median price at 60 ... 600 s after graduation, and the share at 2x (called coins only: the
  forward test's raw post-graduation candles are scaled differently)

  python research/boost_decay_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json
"""
import argparse, json, statistics as st, sys, collections, datetime as dt
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from realtime_entry_study import coins_touching_85, candle_price
from coin_types_study import collect

ap = argparse.ArgumentParser()
for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem"):
    ap.add_argument(a)
args = ap.parse_args()
may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
wk = lambda t: dt.datetime.utcfromtimestamp(t).strftime("%G-W%V")
pop = collections.defaultdict(list)       # week -> price at +300 s / graduation price, every graduated 85% toucher
grad = collections.defaultdict(lambda: [0, 0])
t_of = {}
for period, mint, cs, g, _ in coins_touching_85(args, may):
    t85 = next((x[0] for x in cs if x[2] >= 0.85), cs[0][0] if cs else None)
    if t85 is None: continue
    t_of[mint] = t85
    w = wk(t85)
    grad[w][0] += 1
    if g is not None:
        grad[w][1] += 1
        p0, p300 = candle_price(cs, g + 1), candle_price(cs, g + 300)
        if p0 and p300:
            pop[w].append((p300 / p0 - 1) * 100)
rows, weight, _ = collect(args)
keep = [r for r in rows if not (r[3].get("climb_seen") and r[3].get("climb_avg_buy", 1e9) < 0.3)]
rule = collections.defaultdict(list)
for r in keep:
    if r[4] in t_of: rule[wk(t_of[r[4]])].append((r[1], r[2]))
print("week      | 85% touchers graduated | pop: +300 s vs graduation (median, n) | today's rule: n, graduated, graduates' avg, all avg")
for w in sorted(set(grad) | set(rule)):
    gt = grad[w]; p = pop[w]; ru = rule[w]
    gr = [x for g_, x in ru if g_]
    print(f"{w}  | {gt[1]:4}/{gt[0]:4} = {gt[1]/gt[0] if gt[0] else 0:4.0%}        | {st.median(p) if p else float('nan'):+6.1f}% ({len(p):3})"
          f"                   | {len(ru):3}, {len(gr)/len(ru) if ru else 0:4.0%}, {st.mean(gr) if gr else float('nan'):+6.1f}%, {st.mean([x for _, x in ru]) if ru else float('nan'):+6.1f}%")

print("\ncrowding: the climb from 75% to 85% of the graduation price, weekly medians over today's rule's buys")
feat = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows:
    if r[4] in t_of:
        w = wk(t_of[r[4]])
        for k in ("climb_buyers", "climb_s", "climb_avg_buy"):
            v = r[3].get(k)
            if v is not None: feat[w][k].append(v)
print("week      | buyers | seconds | avg buy SOL")
for w in sorted(feat):
    f = feat[w]
    m = lambda k: st.median(f[k]) if f[k] else float("nan")
    print(f"{w}  | {m('climb_buyers'):6.0f} | {m('climb_s'):7.0f} | {m('climb_avg_buy'):11.2f}   (n {len(f['climb_buyers'])})")

T = (60, 120, 180, 240, 300, 360, 480, 600)
by = {p: {t: [] for t in T} for p in ("H1", "H2")}
for period, mint, cs, g, _ in coins_touching_85(args, may):
    if g is None or period not in by:
        continue
    px = {t: candle_price(cs, g + t) for t in T}
    if any(v is None for v in px.values()):
        continue
    for t in T:
        by[period][t].append((px[t] - 1.0) * 100)
print("\nprice after graduation vs the graduation price (called coins), average / median / share at 2x+:")
for p, d in by.items():
    n = len(d[60])
    if n:
        print(f"  {p} n {n}: " + "  ".join(f"{t}s {st.mean(d[t]):+.1f}/{st.median(d[t]):+.1f}/{sum(x >= 100 for x in d[t]) / n:.0%}"
                                        for t in T))
