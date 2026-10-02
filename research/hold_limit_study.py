"""Hold coins that haven't graduated longer than 2 h? (Oct 2, Ideas #215) Today's rule on every buyable climb: a coin
not graduated within the limit is sold at the curve price then (the last trade's price if it stopped trading).

  python research/hold_limit_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json
"""
import argparse, json, statistics as st, sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net
from coin_types_study import check_decision, features, PERIODS
TS, WALLET, BUY, SOL, TOK = range(5); C = 4
ap = argparse.ArgumentParser()
for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem"):
    ap.add_argument(a)
args = ap.parse_args()
may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
LIMITS = (0.5, 1, 2, 4, 6, 12, 24)
res = collections.defaultdict(lambda: collections.defaultdict(list))   # period -> limit -> nets
late = collections.defaultdict(list); span = []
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
    span.append((cs[-1][0] - t_dec) / 3600)
    def curve_px(t):
        px = candle_price(cs, t)
        if px is None:
            before = [x for x in cs if x[0] <= t]
            px = before[-1][C] if before else None
        return px
    if g is not None and g - t_dec > 7200:
        late[period].append((g - t_dec) / 3600)
    for L in LIMITS:
        if g is not None and g - t_dec <= L * 3600:
            px = candle_price(cs, g + 300)
            if px is None: break
            res[period][L].append(net(fill, px * k, True))
        else:
            px = curve_px(t_dec + L * 3600)
            if px is None: break
            res[period][L].append(net(fill, px * k, False))
print(f"candles reach {st.median(span):.1f} h past the buy (median); coins graduating more than 2 h after the buy: "
      + ", ".join(f"{p} {len(v)} (median {st.median(v):.1f} h)" for p, v in late.items() if v))
print("average net % a trade by how long the bot waits for graduation (a coin not graduated by then is sold):")
for p in PERIODS:
    print(f"  {p}: " + "  ".join(f"{L:g} h {st.mean(res[p][L]):+6.1f}% (n {len(res[p][L])})" for L in LIMITS if res[p][L]))
