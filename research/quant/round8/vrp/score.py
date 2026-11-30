"""The scored periods, computed once with the frozen choices (PLAN.md sections 3-8): CBOE indexes and the VIX rule
on 2016 - Nov 2026 cycles, ETFs from inception, crypto on all usable Deribit history. Writes results.json.
Run: python -I score.py"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c  # noqa: E402

FROZEN = json.load(open(os.path.join(c.HERE, "frozen.json")))
X = FROZEN["vix_rule_X"]
days = c.trading_days()
rolls_all = c.roll_dates(days)
rolls = rolls_all[(rolls_all >= c.SCORE_START) & (rolls_all <= c.END)]
A, B = rolls[0], rolls[-1]
rf_d = c.rf_daily(days)
out = {"frozen": FROZEN, "period_cboe": [str(A.date()), str(B.date())], "cboe": {}, "vix_rule": {}, "vrp": {},
       "etf": {}, "crypto": {}, "min_account": {}, "verdicts": {}}
bench_cache = {t: c.bench_daily(t) for t in ("SPY", "QQQ", "IWM")}


def by_year(daily, a, b):
    """Calendar-year returns of a daily series inside (a, b] (the first and last years are partial)."""
    x = c.window(daily, a, b)
    return {str(y): float(np.prod(1 + g.values) - 1) for y, g in x.groupby(x.index.year)}


def scored(strat_d, bench_d, grid, a=None, b=None, seed=0, block=c.BLOCK, tests=True):
    tab = c.table(strat_d, bench_d, rf_d, grid)
    a = a or tab.index[0]
    b = b or grid[grid > tab.index[-1]][0]
    yrs = c.years_between(a, b)
    ppy = len(tab) / yrs
    res = {"strategy": c.summary(tab["strat"], tab["rf"], c.window(strat_d, a, b), a, b, ppy),
           "benchmark": c.summary(tab["bench"], tab["rf"], c.window(bench_d, a, b), a, b, ppy),
           "tbills_cagr": c.cagr(tab["rf"], yrs)}
    if tests:
        w = c.mix_weight(tab["strat"], tab["bench"], tab["rf"])
        res["tests"] = c.boot_tests(tab["strat"], tab["bench"], tab["rf"], ppy, w, seed=seed, block=block)
        mix = w * tab["bench"] + (1 - w) * tab["rf"]
        res["mix"] = {"w": w, "cagr": c.cagr(mix, yrs), "vol": float(mix.std(ddof=1) * np.sqrt(ppy)),
                      "max_dd_months": c.max_dd(mix), "end_value_2000": 2000 * float(np.prod(1 + mix))}
    return res, tab, ppy


# ---------------------------------------------------------------- 1. CBOE indexes, 2016 - Nov 2026
for i, (sym, (bt, cost, what)) in enumerate(c.CBOE.items()):
    s_d = c.cboe_daily(sym)
    res, tab, ppy = scored(s_d, bench_cache[bt], rolls, A, B, seed=100 + i)
    res.update({"what": what, "benchmark_fund": bt, "cost_per_year": cost})
    sens = {}
    for mult in (0.0, 2.0):
        r2, t2, _ = scored(c.cboe_daily(sym, cost_mult=mult), bench_cache[bt], rolls, A, B, seed=100 + i,
                           tests=sym in ("PUT", "BXM"))
        sens[f"cost_x{mult:g}"] = {"cagr": r2["strategy"]["cagr"], "sharpe": r2["strategy"]["sharpe"],
                                   "tests": r2.get("tests")}
    if sym in ("PUT", "BXM"):
        r3, _, _ = scored(s_d, bench_cache[bt], rolls, A, B, seed=100 + i, block=3)
        sens["block3"] = r3["tests"]
        lvl = c.load_cboe(sym)
        gross = c.grid_returns(c.net_daily(lvl, 0.0), rolls)
        sens["gross_cagr"] = c.cagr(gross.values, c.years_between(A, B))
    res["sensitivity"] = sens
    # 2008 lies in the fit period: its drawdown is shown from the full history (descriptive)
    res["dd_2008_full_history"] = {"strategy": c.window_dd(s_d, *c.DD_WINDOWS["2008"]),
                                   "benchmark": c.window_dd(bench_cache[bt], *c.DD_WINDOWS["2008"])}
    res["by_year"] = {"strategy": by_year(s_d, A, B), "benchmark": by_year(bench_cache[bt], A, B)}
    out["cboe"][sym] = res
    s, b = res["strategy"], res["benchmark"]
    print(f"{sym:5s} CAGR {s['cagr']:+.3f} vs {b['cagr']:+.3f} (mix {res['mix']['cagr']:+.3f}, w {res['mix']['w']:.2f})"
          f"  Sharpe {s['sharpe']:.2f} vs {b['sharpe']:.2f}  maxDD {s['max_dd']:.2f} vs {b['max_dd']:.2f}"
          f"  P_ret {res['tests']['p_return']:.4f} P_sh {res['tests']['p_sharpe']:.4f}")

# PUT sold at the bid (PWT) vs PUT at the VWAP, both gross: the market's own measure of the cost of selling at the bid
put_g = c.grid_returns(c.net_daily(c.load_cboe("PUT"), 0.0), rolls)
pwt_g = c.grid_returns(c.net_daily(c.load_cboe("PWT"), 0.0), rolls)
yrs = c.years_between(A, B)
out["cboe_bid_vs_vwap"] = {"put_gross_cagr": c.cagr(put_g, yrs), "pwt_gross_cagr": c.cagr(pwt_g, yrs),
                           "gap_per_year": c.cagr(put_g, yrs) - c.cagr(pwt_g, yrs),
                           "gap_per_cycle_mean": float((put_g - pwt_g).mean())}

# ---------------------------------------------------------------- 2. the VIX rule on PUT (frozen X), 2016 - Nov 2026
vix, spx = c.load_cboe("VIX"), c.load_cboe("SPX")
put_d = c.cboe_daily("PUT")
spy_d = bench_cache["SPY"]
rolls_ext = rolls_all[(rolls_all >= A) & (rolls_all <= c.END)]
for x in c.X_GRID:
    cyc = c.vix_rule_cycles(put_d, rf_d, rolls_ext, vix, spx, x)
    spy_g = c.grid_returns(spy_d, rolls_ext).reindex(cyc.index)
    ppy = len(cyc) / yrs
    rule_daily = c.vix_rule_daily(put_d, rf_d, cyc, rolls_ext)
    w = c.mix_weight(cyc["rule"], spy_g, cyc["rf"])
    t = c.boot_tests(cyc["rule"], spy_g, cyc["rf"], ppy, w, seed=300 + x)
    d_put, p_put = c.boot_sharpe_vs(cyc["rule"], cyc["put"], cyc["rf"], ppy, seed=400 + x)
    p_rand = c.random_timing_p(cyc["state"].values, cyc["put"].values, cyc["rf"].values, cyc["rf"].values, ppy,
                               seed=500 + x)
    mix = w * spy_g + (1 - w) * cyc["rf"]
    out["vix_rule"][str(x)] = {
        "frozen": x == X, "cycles": len(cyc), "time_in": float(cyc["state"].mean()),
        "cycles_in": int(cyc["state"].sum()),
        "switches_per_year": float(np.abs(np.diff(cyc["state"])).sum() / yrs),
        "strategy": c.summary(cyc["rule"], cyc["rf"], rule_daily, A, B, ppy),
        "tests_vs_spy": t, "mix_cagr": c.cagr(mix, yrs), "d_sharpe_vs_put": d_put, "p_sharpe_vs_put": p_put,
        "p_rand": p_rand, "by_year": by_year(rule_daily, A, B),
        "in_cycles": [str(d.date()) for d in cyc.index[cyc["state"] == 1]]}
    r = out["vix_rule"][str(x)]
    print(f"VIX rule X={x}{' (frozen)' if x == X else ''}: in {r['time_in']:.2f} CAGR {r['strategy']['cagr']:+.3f}"
          f" Sharpe {r['strategy']['sharpe']:.2f}  vs SPY P_ret {t['p_return']:.4f} P_sh {t['p_sharpe']:.4f}"
          f"  vs PUT dSh {d_put:+.2f} P {p_put:.4f}  P_rand {p_rand:.4f}")

# ---------------------------------------------------------------- 3. the variance risk premium itself
rv_next = c.realized_vol_next(spx)
rv_past = c.realized_vol_past(spx)
for name, lo, hi in (("1990-2015", "1990-01-01", "2015-12-31"), ("2016-2026", "2016-01-01", "2026-11-27")):
    rr = rolls_all[(rolls_all >= lo) & (rolls_all <= hi)]
    v = vix.reindex(rr)
    rn = rv_next.reindex(rr)
    ok = v.notna() & rn.notna()
    gap = (v - rn)[ok]
    var_gap = ((v ** 2 - rn ** 2) / 100.0)[ok]
    out["vrp"][name] = {"months": int(ok.sum()), "vix_mean": float(v[ok].mean()), "rv_next_mean": float(rn[ok].mean()),
                        "gap_mean": float(gap.mean()), "gap_median": float(gap.median()),
                        "share_vix_above": float((gap > 0).mean()), "gap_worst": float(gap.min()),
                        "gap_worst_date": str(gap.idxmin().date()), "variance_gap_mean": float(var_gap.mean()),
                        "vix_minus_past_rv_mean": float((v - rv_past.reindex(rr))[ok].mean())}
    print("VRP", name, {k: round(val, 2) if isinstance(val, float) else val for k, val in out["vrp"][name].items()})

# ---------------------------------------------------------------- 4. ETFs from inception (calendar months)
me = c.month_ends(days)
for i, (etf, bt) in enumerate(c.ETFS.items()):
    df = c.load_yahoo(etf)
    e_d = c.tr_returns(df)
    grid = me[me >= df.index[0]]
    res, tab, ppy = scored(e_d, bench_cache[bt], grid, seed=200 + i)
    # the yearly distribution yield (what most tax systems tax every year), full calendar years only
    yy = []
    for y in range(df.index[0].year + 1, 2026):
        d = df[df.index.year == y]
        yy.append(float(d["div"].sum() / d["close"].mean()))
    res["distribution_yield_mean"] = float(np.mean(yy)) if yy else None
    res["benchmark_fund"] = bt
    a0, b0 = pd.Timestamp(res["strategy"]["start"]), pd.Timestamp(res["strategy"]["end"])
    res["by_year"] = {"strategy": by_year(e_d, a0, b0), "benchmark": by_year(bench_cache[bt], a0, b0)}
    out["etf"][etf] = res
    s, b = res["strategy"], res["benchmark"]
    print(f"{etf:5s} {s['start']}..{s['end']} CAGR {s['cagr']:+.3f} vs {b['cagr']:+.3f} (mix {res['mix']['cagr']:+.3f})"
          f"  Sharpe {s['sharpe']:.2f} vs {b['sharpe']:.2f}  maxDD {s['max_dd']:.2f} vs {b['max_dd']:.2f}"
          f"  P_ret {res['tests']['p_return']:.4f} P_sh {res['tests']['p_sharpe']:.4f}"
          f"  yield {res['distribution_yield_mean']}")

# the fund against the index it tracks, over the fund's life (what a buyer keeps of the index)
for etf, idx in (("XYLD", "BXM"), ("QYLD", "BXN"), ("RYLD", "BXR")):
    df = c.load_yahoo(etf)
    e_d = c.tr_returns(df)
    grid = me[me >= df.index[0]]
    i_g = c.grid_returns(c.net_daily(c.load_cboe(idx), 0.0), grid)
    e_g = c.grid_returns(e_d, grid)
    yy = c.years_between(grid[0], grid[-1])
    out["etf"][etf]["vs_index"] = {"index": idx, "index_gross_cagr": c.cagr(i_g, yy), "fund_cagr": c.cagr(e_g, yy),
                                   "gap_per_year": c.cagr(e_g, yy) - c.cagr(i_g, yy)}


# ---------------------------------------------------------------- 5. crypto (Deribit), all usable history
def crypto(cur, typ, m):
    deliv = c.load_delivery(cur)
    files = sorted(glob.glob(os.path.join(c.RAW, "deribit_trades", f"*_{cur}-*-{typ}.json")))
    by_sale = {}
    for f in files:
        d = json.load(open(f))
        by_sale.setdefault(d["sale"], []).append(d)
    rows = []
    for sale in sorted(by_sale):
        cands = by_sale[sale]
        s0, expiry = cands[0]["s0"], cands[0]["expiry"]
        s1 = deliv.get(pd.Timestamp(expiry))
        if s1 is None:
            print(cur, sale, "no settlement price at", expiry)
            continue
        tgt = m * s0
        cands = [x for x in cands if abs(x["strike"] / tgt - 1) <= 0.05]
        sign = -1 if typ == "C" else 1   # ties: the higher strike for calls, the lower for puts
        cands.sort(key=lambda x: (abs(x["strike"] - tgt), sign * x["strike"]))
        t0 = pd.Timestamp(sale + " 08:00", tz="UTC").value // 10**6
        pick = None
        for x in cands:
            p4 = [t["price"] for t in x["trades"] if t0 <= t["timestamp"] < t0 + 4 * 3600_000]
            p24 = [t["price"] for t in x["trades"] if t0 <= t["timestamp"] < t0 + 24 * 3600_000]
            if len(p4) >= 3:
                pick = (x, float(np.median(p4)), len(p4), "4h")
            elif len(p24) >= 3:
                pick = (x, float(np.median(p24)), len(p24), "24h")
            if pick:
                break
        hold = s1 / s0 - 1
        row = {"sale": sale, "expiry": expiry, "s0": s0, "s1": s1, "hold": hold, "written": pick is not None}
        if pick:
            x, px, ntr, win = pick
            k = x["strike"]
            iv = [t["iv"] for t in x["trades"] if t0 <= t["timestamp"] < t0 + (4 if win == "4h" else 24) * 3600_000]
            p = max(px - 0.0005, 0.0)
            fee = min(0.0003, 0.125 * p)
            prem = p - fee
            if typ == "C":
                pay = max(s1 - k, 0.0) / s1
                dfee = min(0.00015, 0.125 * pay) if pay > 0 else 0.0
                ret = s1 / s0 * (1 + prem - pay - dfee) - 1
            else:
                pay_usd = max(k - s1, 0.0)
                dfee_usd = min(0.00015, 0.125 * pay_usd / s1) * s1 if pay_usd > 0 else 0.0
                ret = (prem * s0 - pay_usd - dfee_usd) / k   # T-bill interest on the collateral is added below
            row.update({"strike": k, "moneyness": k / s0, "price_coin": px, "premium_net_coin": prem,
                        "premium_usd_pct": prem * s0 / s0 if typ == "C" else prem * s0 / k, "trades": ntr,
                        "window": win, "iv_median": float(np.median(iv)) if iv else None,
                        "exercised": (s1 > k) if typ == "C" else (s1 < k), "ret_option_leg": ret})
        rows.append(row)
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["sale"])
    breaks = int((df["expiry"].iloc[:-1].values != df["sale"].iloc[1:].values).sum())
    rf_lvl = (1 + rf_d).cumprod()
    df["rf"] = [float(rf_lvl.asof(pd.Timestamp(e)) / rf_lvl.asof(pd.Timestamp(s)) - 1)
                for s, e in zip(df["sale"], df["expiry"])]
    grid = pd.DatetimeIndex(list(df["date"]) + [pd.Timestamp(df["expiry"].iloc[-1])])
    if typ == "C":
        df["strat"] = np.where(df["written"], df.get("ret_option_leg"), df["hold"])
    else:   # the put seller holds dollars in T-bills when not writing
        df["strat"] = np.where(df["written"], df.get("ret_option_leg") + df["rf"], df["rf"])
    df["strat"] = df["strat"].astype(float)
    a, b = grid[0], grid[-1]
    yrs_c = c.years_between(a, b)
    ppy = len(df) / yrs_c
    res = {"cycles": len(df), "written": int(df["written"].sum()), "breaks_in_chain": breaks,
           "strategy": c.summary(df["strat"].values, df["rf"].values, None, a, b, ppy),
           "benchmark": c.summary(df["hold"].values, df["rf"].values, None, a, b, ppy),
           "tbills_cagr": c.cagr(df["rf"], yrs_c)}
    w = c.mix_weight(df["strat"], df["hold"], df["rf"])
    res["tests"] = c.boot_tests(df["strat"].values, df["hold"].values, df["rf"].values, ppy, w,
                                seed=600 + int(m * 100) + (0 if typ == "C" else 7))
    mix = w * df["hold"] + (1 - w) * df["rf"]
    res["mix"] = {"w": w, "cagr": c.cagr(mix, yrs_c), "end_value_2000": 2000 * float(np.prod(1 + mix))}
    wr = df[df["written"]]
    res["premium"] = {"mean_pct_of_notional": float(wr["premium_usd_pct"].mean()),
                      "median_iv": float(np.nanmedian(wr["iv_median"].astype(float))),
                      "share_exercised": float(wr["exercised"].mean()),
                      "mean_moneyness": float(wr["moneyness"].mean())}
    by_year = df.groupby(df["date"].dt.year).apply(
        lambda g: pd.Series({"strat": float(np.prod(1 + g["strat"]) - 1), "hold": float(np.prod(1 + g["hold"]) - 1)}))
    res["by_year"] = {str(k): v for k, v in by_year.to_dict(orient="index").items()}
    res["cycles_detail"] = df.drop(columns=["date"]).replace({np.nan: None}).to_dict(orient="records")
    return res


for cur, typ, m, name in (("BTC", "C", 1.10, "BTC_CC_10OTM"), ("BTC", "C", 1.00, "BTC_CC_ATM"),
                          ("ETH", "C", 1.10, "ETH_CC_10OTM"), ("BTC", "P", 1.00, "BTC_CSP_ATM")):
    r = crypto(cur, typ, m)
    out["crypto"][name] = r
    s, b = r["strategy"], r["benchmark"]
    print(f"{name}: {s['start']}..{s['end']} n={r['cycles']} written {r['written']}  CAGR {s['cagr']:+.3f} vs "
          f"{b['cagr']:+.3f} (mix {r['mix']['cagr']:+.3f})  Sharpe {s['sharpe']:.2f} vs {b['sharpe']:.2f}  "
          f"maxDD(m) {s['max_dd']:.2f} vs {b['max_dd']:.2f}  P_ret {r['tests']['p_return']:.4f} "
          f"P_sh {r['tests']['p_sharpe']:.4f}  prem {r['premium']['mean_pct_of_notional']:.4f}")

# DVOL against BTC's realized volatility over the next 30 days, at each monthly expiry
for cur in ("BTC", "ETH"):
    dv = c.load_dvol(cur)
    deliv = c.load_delivery(cur)
    deliv = deliv[deliv.index >= "2021-01-01"]
    lr = np.log(deliv).diff()
    gaps = []
    exp = [pd.Timestamp(x["sale"]) for x in out["crypto"][f"{cur}_CC_10OTM"]["cycles_detail"]]
    for d in exp:
        if d < dv.index[0] + pd.Timedelta(days=1):
            continue
        v = dv[dv.index < d]   # the daily candle of the day before: its close is known at 00:00 UTC of the sale day
        nxt = lr[(lr.index > d) & (lr.index <= d + pd.Timedelta(days=30))]
        if len(v) and len(nxt) == 30:
            gaps.append((d, v.iloc[-1], float(np.sqrt((nxt ** 2).sum() * 365 / 30) * 100)))
    g = pd.DataFrame(gaps, columns=["date", "dvol", "rv_next"]).set_index("date")
    gg = g["dvol"] - g["rv_next"]
    out["vrp"][f"{cur}_dvol"] = {"months": len(g), "from": str(g.index[0].date()), "to": str(g.index[-1].date()),
                                 "dvol_mean": float(g["dvol"].mean()), "rv_next_mean": float(g["rv_next"].mean()),
                                 "gap_mean": float(gg.mean()), "gap_median": float(gg.median()),
                                 "share_dvol_above": float((gg > 0).mean()), "gap_worst": float(gg.min())}
    print("DVOL", cur, {k: round(val, 2) if isinstance(val, float) else val
                        for k, val in out["vrp"][f"{cur}_dvol"].items()})

# ---------------------------------------------------------------- 6. what each route needs (prices on Nov 27, 2026)
spx_last = float(spx.iloc[-1])
ma = {"SPX option (100 x index)": 100 * spx_last, "XSP option (100 x index / 10)": 10 * spx_last}
for t in ("SPY", "QQQ", "IWM"):
    ma[f"{t} option (100 shares)"] = 100 * float(c.load_yahoo(t)["close"].iloc[-1])
for cur in ("BTC", "ETH"):
    inst = c.load_instruments(cur)
    recent = [x for x in inst if int(x["expiration_ms"]) >= 1767225600000]   # expiries in 2026
    mins = sorted({float(x["min_trade_amount"]) for x in recent if x["min_trade_amount"]})
    px = float(c.load_delivery(cur)[c.load_delivery(cur).index <= c.END].iloc[-1])
    ma[f"Deribit {cur} option (minimum {mins[0]:g} {cur})"] = mins[0] * px
for etf in c.ETFS:
    ma[f"{etf} (one share)"] = float(c.load_yahoo(etf)["close"].iloc[-1])
out["min_account"] = ma
print(json.dumps(ma, indent=1))

# ---------------------------------------------------------------- verdicts (PLAN.md section 7)


def verdict(tests, extra=True, safer=False):
    if tests["p_return"] < c.LEVEL and tests["p_sharpe"] < c.LEVEL and tests["d_return"] > 0 and extra:
        return "better"
    return "safer for less" if safer else "no evidence"


def safer(res):
    return res["strategy"]["vol"] < res["benchmark"]["vol"] and res["strategy"]["max_dd"] > res["benchmark"]["max_dd"]


vr = out["vix_rule"][str(X)]
out["verdicts"] = {
    "1 PUT vs SPY": verdict(out["cboe"]["PUT"]["tests"], safer=safer(out["cboe"]["PUT"])),
    "2 BXM vs SPY": verdict(out["cboe"]["BXM"]["tests"], safer=safer(out["cboe"]["BXM"])),
    "3a VIX rule vs SPY": verdict(vr["tests_vs_spy"], extra=vr["p_rand"] < c.LEVEL and vr["cycles_in"] > 0,
                                  safer=vr["strategy"]["max_dd"] > out["cboe"]["PUT"]["benchmark"]["max_dd"]
                                  and vr["strategy"]["vol"] < out["cboe"]["PUT"]["benchmark"]["vol"]),
    "3b VIX rule improves PUT": ("better" if vr["p_sharpe_vs_put"] < c.LEVEL and vr["p_rand"] < c.LEVEL
                                 and vr["d_sharpe_vs_put"] > 0 and vr["cycles_in"] > 0 else "no evidence"),
    "4 JEPI vs SPY": verdict(out["etf"]["JEPI"]["tests"], safer=safer(out["etf"]["JEPI"])),
    "5 BTC covered call vs BTC": verdict(out["crypto"]["BTC_CC_10OTM"]["tests"],
                                         safer=safer(out["crypto"]["BTC_CC_10OTM"])),
}
print(json.dumps(out["verdicts"], indent=1))


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


with open(os.path.join(c.HERE, "results.json"), "w") as f:
    json.dump(clean(out), f, indent=1)
