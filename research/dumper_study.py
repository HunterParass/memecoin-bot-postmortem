"""Who crashes the coins that touch 85% and never graduate, and can we see them coming? (Oct 3, Ideas #218)

  A. census: every coin that touched 85% and never graduated, the crash (first trade at or under 60% of the
     graduation price after the touch) and its dumper (the biggest seller within 10 s of it): when it bought,
     how much it sold, whether the same wallets dump again, and whether they also buy coins that graduate
  B. at our buy decision (today's rule, small-buy climbs skipped), the dumper's bag as the bot could see it:
     the biggest net position bought in the last 30 / 60 / 120 s, fresh wallets holding 1+ SOL, the trade that
     crossed 85%, the last 15 s of selling, how busy the last minute was; AUC for not graduating per period

  python research/dumper_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json --crashes data/crash_trades
"""
import argparse, json, statistics as st, sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net
TS, WALLET, BUY, SOL, TOK = range(5)
ap = argparse.ArgumentParser()
for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem", "--crashes"):
    ap.add_argument(a)
args = ap.parse_args()
may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
coins = []
for period, mint, cs, g, _ in coins_touching_85(args, may):
    cf = Path(args.climbs) / f"{mint}.json"
    if not cf.exists(): continue
    d = json.loads(cf.read_text())
    if g is None and not covers_touch(d, cs): continue
    tr = [x[:5] for x in d["trades"] if x[TOK] > 0]
    xf = Path(args.crashes) / f"{mint}.json"
    if g is None and xf.exists():
        seen = {(round(x[TS]), x[WALLET], round(x[SOL], 6)) for x in tr}
        tr += [x[:5] for x in json.loads(xf.read_text())["trades"] if x[TOK] > 0 and (round(x[TS]), x[WALLET], round(x[SOL], 6)) not in seen]
    tr = sorted((x for x in tr if g is None or x[TS] < g), key=lambda x: x[TS])
    pr = [x[SOL] / x[TOK] / GP for x in tr]
    i85 = next((i for i, p in enumerate(pr) if p >= 0.85), None)
    if i85 is None: continue
    t85 = tr[i85][TS]
    crash = None
    if g is None:   # the first trade after the touch at or below 60% of the graduation price (~30% under an 85-90% entry)
        crash = next((i for i in range(i85, len(tr)) if pr[i] <= 0.60), None)
    dumper = None
    if crash is not None:
        tc = tr[crash][TS]
        sold = collections.defaultdict(float)
        for x in tr:
            if not x[BUY] and abs(x[TS] - tc) <= 10:
                sold[x[WALLET]] += x[SOL]
        if sold:
            w = max(sold, key=sold.get)
            buys = [x for x in tr if x[WALLET] == w and x[BUY] and x[TS] <= tc]
            dumper = {"wallet": w, "dump_sol": sold[w], "crash_ts": tc, "t85": t85,
                      "first_buy_vs_t85": (buys[0][TS] - t85) if buys else None,
                      "bought_sol": sum(x[SOL] for x in buys), "n_buys": len(buys),
                      "crash_vs_t85": tc - t85, "seen_from": tr[0][TS]}
    coins.append({"period": period, "mint": mint, "grad": g is not None, "t85": t85, "crashed": crash is not None,
                  "dumper": dumper, "trades": tr, "i85": i85, "g": g})
ng = [c for c in coins if not c["grad"]]
cr = [c for c in ng if c["dumper"]]
print(f"{len(coins)} coins touched 85% with trades; {len(ng)} never graduated; {len(cr)} crashed below 60% inside the data with a dumper found")
D = [c["dumper"] for c in cr]
fb = [d["first_buy_vs_t85"] for d in D if d["first_buy_vs_t85"] is not None]
print(f"  crash: {st.median(d['crash_vs_t85'] for d in D):.0f} s after the first touch of 85% (median); "
      f"dumper sold {st.median(d['dump_sol'] for d in D):.1f} SOL (median) within 10 s")
print(f"  dumper's first buy in our data: {len(fb)} of {len(D)} bought inside the window; median {st.median(fb):.0f} s vs the touch; "
      f"bought within 2 min before the touch {sum(-120 <= x <= 0 for x in fb)}, after the touch {sum(x > 0 for x in fb)}; "
      f"in one buy {sum(d['n_buys'] == 1 for d in D)}")
cnt = collections.Counter(d["wallet"] for d in D)
rep = {w: n for w, n in cnt.items() if n >= 2}
print(f"  distinct dumpers {len(cnt)}; dumped on 2+ coins: {len(rep)} wallets covering {sum(rep.values())} of {len(D)} crashes; "
      f"top: {sorted(rep.values(), reverse=True)[:10]}")
# do dumpers appear as buyers on coins that graduated (i.e., are they also normal farmers)?
dumpers = set(cnt)
on_grads = collections.Counter()
for c in coins:
    if c["grad"]:
        ws = {x[WALLET] for x in c["trades"] if x[BUY]}
        for w in ws & dumpers: on_grads[w] += 1
print(f"  dumpers that also bought climbs of coins that graduated: {len(on_grads)} of {len(dumpers)}, on {sum(on_grads.values())} graduate climbs")


# ---- B. the dumper's bag at our buy decision ----
from coin_types_study import check_decision, features
C = 4
rows = []
for period, mint, cs, g, _ in coins_touching_85(args, may):
    cf = Path(args.climbs) / f"{mint}.json"
    if not cf.exists(): continue
    data = json.loads(cf.read_text())
    if g is None and not covers_touch(data, cs): continue
    tr = sorted((x[:5] for x in data["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)), key=lambda x: x[TS])
    if not tr: continue
    times = [x[TS] for x in tr]; prices = [x[SOL] / x[TOK] / GP for x in tr]
    i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
    if not i85: continue
    dec = check_decision(times, prices, times[i85], g)
    if dec is None: continue
    t_dec, fill, late = dec
    fe = features(tr, prices, i85, t_dec, late)
    if fe.get("climb_seen") and fe.get("climb_avg_buy", 1e9) < 0.3: continue
    ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
    k = st.median(ratios) if ratios else 1.0
    t_buy = t_dec + 7
    grad = g is not None and g - t_buy <= 7200
    if grad:
        px = candle_price(cs, g + 300)
        if px is None: continue
        final = net(fill, px * k, True)
    else:
        px = candle_price(cs, t_buy + 7200) or [x for x in cs if x[0] <= t_buy + 7200][-1][C]
        final = net(fill, px * k, False)
    t85 = times[i85]
    seen = [x for x in tr if x[TS] <= t_dec]
    def bags(since):
        b, s, first = collections.defaultdict(float), collections.defaultdict(float), {}
        for x in seen:
            first.setdefault(x[WALLET], x[TS])
            if x[TS] >= since:
                (b if x[BUY] else s)[x[WALLET]] += x[SOL]
        net_ = {w: b[w] - s.get(w, 0.0) for w in b}
        return net_, first
    f = {}
    for win in (30, 60, 120):
        n_, first = bags(t_dec - win)
        top = max(n_.values(), default=0.0)
        vol = sum(x[SOL] for x in seen if x[TS] >= t_dec - win)
        f[f"bag_{win}s_sol"] = top
        f[f"bag_{win}s_share"] = top / vol if vol else 0.0
        fresh = [w for w, v in n_.items() if v >= 1.0 and first[w] >= t_dec - win]
        f[f"fresh_wallets_1sol_{win}s"] = len(fresh)
    # the trade that first crossed 85%: its size, and whether its wallet still holds at our decision
    cross = tr[i85]
    f["cross_buy_sol"] = cross[SOL] if cross[BUY] else 0.0
    sold_after = sum(x[SOL] for x in seen if x[WALLET] == cross[WALLET] and not x[BUY] and x[TS] > cross[TS])
    f["cross_wallet_still_holds"] = float(cross[BUY] and sold_after < 0.5 * cross[SOL])
    f["biggest_buy_120s"] = max((x[SOL] for x in seen if x[BUY] and x[TS] >= t_dec - 120), default=0.0)
    last15 = [x for x in seen if x[TS] >= t_dec - 15]
    v15 = sum(x[SOL] for x in last15)
    f["sell_share_15s"] = sum(x[SOL] for x in last15 if not x[BUY]) / v15 if v15 else 0.0
    f["trades_60s"] = sum(1 for x in seen if x[TS] >= t_dec - 60)
    f["buyers_60s"] = len({x[WALLET] for x in seen if x[BUY] and x[TS] >= t_dec - 60})
    f["climb_avg_buy"] = fe.get("climb_avg_buy")
    f["climb_top1_pct"] = fe.get("climb_top1_pct")
    rows.append({"period": period, "mint": mint, "grad": grad, "final": final, "f": f})
print(len(rows), "rule buys,", sum(not r["grad"] for r in rows), "never graduated")
def auc(pos, neg):
    if not pos or not neg: return float("nan")
    return sum((p > n) + 0.5 * (p == n) for p in pos for n in neg) / (len(pos) * len(neg))
print("AUC for NOT graduating (0.5 = no signal; >0.5: higher value -> more losers), H1 / H2 / F; and medians losers vs graduates")
for k_ in rows[0]["f"]:
    cells = []
    for p in ("H1", "H2", "F"):
        sel = [r for r in rows if r["period"] == p and r["f"].get(k_) is not None]
        cells.append(f"{auc([r['f'][k_] for r in sel if not r['grad']], [r['f'][k_] for r in sel if r['grad']]):.2f}")
    allr = [r for r in rows if r["f"].get(k_) is not None]
    lo_ = [r["f"][k_] for r in allr if not r["grad"]]; hi_ = [r["f"][k_] for r in allr if r["grad"]]
    if not lo_ or not hi_: continue
    ml, mg = st.median(lo_), st.median(hi_)
    print(f"  {k_:26} {' / '.join(cells)}   median: losers {ml:.2f}, graduates {mg:.2f}")
