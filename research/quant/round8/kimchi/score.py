"""The single scored run (PLAN.md sections 4-8): the premium described (variant 1), the frozen rules scored on
2022-12-01 .. 2026-11-25 (variants 2-4), the round trip (variant 5). Writes results.json. Usage: python -I score.py ROOT
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST = pd.Timestamp("2018-01-01", tz="UTC")
LAST = pd.Timestamp("2026-11-29", tz="UTC")  # last complete UTC day
PERIODS = {"fit 2018-01 to 2022-11": (FIRST, C.FIT_END - pd.Timedelta(days=1)),
           "scored 2022-12 to 2026-11": (C.SCORE_START, LAST), "all 2018-2026": (FIRST, LAST)}


def r4(x):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), 6)


# ---------- variant 1 ----------
def half_life_daily(P):
    """AR(1) on the daily premium minus its mean, over consecutive days both present."""
    full = P.reindex(pd.date_range(P.index.min(), P.index.max(), freq="D", tz="UTC"))
    x = full - P.mean()
    a, b = x.shift(1), x
    ok = a.notna() & b.notna()
    if ok.sum() < 30:
        return None, None
    phi = float((a[ok] * b[ok]).sum() / (a[ok] ** 2).sum())
    hl = float(np.log(0.5) / np.log(phi)) if 0 < phi < 1 else (0.0 if phi <= 0 else float("inf"))
    return phi, hl


def half_life_hourly(p):
    """AR(1) on the hourly premium minus its calendar month's mean, over consecutive hours."""
    x = p - p.groupby(p.index.to_period("M") if p.index.tz is None else p.index.tz_localize(None).to_period("M")).transform("mean")
    full = x.reindex(pd.date_range(x.index.min(), x.index.max(), freq="h", tz="UTC"))
    a, b = full.shift(1), full
    ok = a.notna() & b.notna()
    phi = float((a[ok] * b[ok]).sum() / (a[ok] ** 2).sum())
    hl = float(np.log(0.5) / np.log(phi)) if 0 < phi < 1 else None
    return phi, hl


def episodes(P, up=0.05, down=0.02):
    """After the daily premium first goes above `up`, the days until it is back below `down`."""
    out, start, peak = [], None, None
    for d, v in P.items():
        if start is None and v > up:
            start, peak = d, v
        elif start is not None:
            peak = max(peak, v)
            if v < down:
                out.append({"start": str(start.date()), "end": str(d.date()), "days": int((d - start).days), "peak": r4(peak)})
                start = None
    if start is not None:
        out.append({"start": str(start.date()), "end": None, "days": int((P.index.max() - start).days), "peak": r4(peak)})
    return out


def describe(P, p):
    res = {"by_year": {}, "by_period": {}, "first_day": str(P.index.min().date())}
    for y, g in P[(P.index >= FIRST) & (P.index <= LAST)].groupby(P[(P.index >= FIRST) & (P.index <= LAST)].index.year):
        hp = p[(p.index.year == y)]
        phi, hl = half_life_daily(g)
        res["by_year"][int(y)] = {"days": int(len(g)), "mean": r4(g.mean()), "median": r4(g.median()),
                                  "p5": r4(g.quantile(0.05)), "p95": r4(g.quantile(0.95)),
                                  "max": r4(g.max()), "max_day": str(g.idxmax().date()),
                                  "min": r4(g.min()), "min_day": str(g.idxmin().date()),
                                  "max_hour": r4(hp.max()), "max_hour_at": str(hp.idxmax()),
                                  "min_hour": r4(hp.min()), "min_hour_at": str(hp.idxmin()),
                                  "share_days_above_0": r4((g > 0).mean()), "half_life_days": r4(hl), "phi": r4(phi)}
    for name, (a, b) in PERIODS.items():
        g = P[(P.index >= a) & (P.index <= b)]
        if len(g) < 30:
            continue
        hp = p[(p.index >= a) & (p.index < b + pd.Timedelta(days=1))]
        phi, hl = half_life_daily(g)
        hphi, hhl = half_life_hourly(hp)
        res["by_period"][name] = {"days": int(len(g)), "mean": r4(g.mean()), "median": r4(g.median()),
                                  "p5": r4(g.quantile(0.05)), "p95": r4(g.quantile(0.95)),
                                  "max": r4(g.max()), "max_day": str(g.idxmax().date()),
                                  "min": r4(g.min()), "min_day": str(g.idxmin().date()),
                                  "share_days_above_2pct": r4((g > 0.02).mean()),
                                  "share_days_above_5pct": r4((g > 0.05).mean()),
                                  "share_days_below_0": r4((g < 0).mean()),
                                  "half_life_days": r4(hl), "phi_daily": r4(phi),
                                  "half_life_hours_within_month": r4(hhl), "phi_hourly": r4(hphi)}
    q = P[(P.index >= FIRST) & (P.index <= LAST)]
    qi = q.index.tz_localize(None).to_period("Q")
    res["by_quarter"] = {str(k): {"mean": r4(v.mean()), "max": r4(v.max()), "min": r4(v.min())} for k, v in q.groupby(qi)}
    mi = q.index.tz_localize(None).to_period("M")
    res["by_month_mean"] = {str(k): r4(v.mean()) for k, v in q.groupby(mi)}
    res["episodes_above_5pct"] = episodes(q)
    return res


# ---------- variants 2-3 ----------
def scored_days():
    return pd.date_range(C.SCORE_START, periods=C.SCORE_DAYS, freq="D", tz="UTC")


def rule_block(P_signal, r_all, kind, x, with_tests=True):
    days = scored_days()
    r = r_all.reindex(days)
    assert r.notna().all(), "missing rule-day returns in the scored period"
    pos = C.positions(P_signal, days, kind, x)
    net = C.strategy_returns(pos, r.values, start_pos=0.0)
    hold = C.strategy_returns(np.ones(len(days)), r.values, start_pos=0.0)
    wr, wh = C.weekly(net), C.weekly(hold)
    years = len(wr) / 52
    sw = C.switches(pos, 0.0)

    def stats(w, d, p):
        return {"cagr": r4(C.cagr(w, 52)), "sharpe": r4(C.sharpe(w, 52)), "max_dd": r4(C.max_drawdown(d)),
                "end_2000": round(float(2000 * np.prod(1 + w)), 0), "time_in": r4(np.mean(p)),
                "switches": C.switches(p, 0.0), "round_trips_a_year": r4((C.switches(p, 0.0) / 2) / years)}

    out = {"rule": stats(wr, net, pos), "hold": stats(wh, hold, np.ones(len(days)))}
    out["rule"]["max_dd_usd_on_2000"] = round(out["rule"]["max_dd"] * 2000, 0)
    out["hold"]["max_dd_usd_on_2000"] = round(out["hold"]["max_dd"] * 2000, 0)
    out["out_spells"] = [(str(days[i].date()), n) for i, n in _out_spell_starts(pos)][:40]
    if with_tests:
        out["boot"] = C.boot_p(wr, wh)
        out["rand"] = C.random_timing_p(pos, r.values, C.cagr(wr, 52), C.sharpe(wr, 52), start_pos=0.0) if sw > 0 else None
        b, rd = out["boot"], out["rand"]
        out["passes"] = bool(sw > 0 and b["d_cagr"] > 0 and b["d_sharpe"] > 0 and b["p_cagr"] < 0.01 and b["p_sharpe"] < 0.01
                             and rd is not None and rd["p_cagr"] < 0.01 and rd["p_sharpe"] < 0.01)
    return out


def _out_spell_starts(pos):
    i, res = 0, []
    for v, n in C.spells(pos):
        if v != 1.0:
            res.append((i, n))
        i += n
    return res


def next_week(P, px, a, b, B=5000, block=28, seed=3):
    """BTC's next 7-day return (01:00 d+1 to 01:00 d+8) by the day's premium, for signal days d in [a, b]."""
    fwd = px.shift(-8) / px.shift(-1) - 1
    days = pd.date_range(a, b, freq="D", tz="UTC")
    Pf = P.reindex(pd.date_range(P.index.min(), b, freq="D", tz="UTC"))
    pct95 = Pf.shift(1).rolling(365, min_periods=300).quantile(0.95)
    df = pd.DataFrame({"P": Pf.reindex(days), "dP7": (Pf - Pf.shift(7)).reindex(days), "top": (Pf > pct95).reindex(days),
                       "fwd": fwd.reindex(days)}).dropna(subset=["P", "fwd"])
    n = len(df)
    rng = np.random.default_rng(seed)
    idx = C.block_indices(n, B, block, rng)
    fw, Pv, top, disc = df["fwd"].values, df["P"].values, df["top"].fillna(False).values.astype(bool), (df["P"].values < 0)
    dP = df["dP7"].values

    def stat(ix):
        f, t, dsc = fw[ix], top[ix], disc[ix]
        m_all = f.mean()
        m_top = f[t].mean() if t.any() else np.nan
        m_disc = f[dsc].mean() if dsc.any() else np.nan
        return m_all, m_top, m_disc

    base = stat(np.arange(n))
    boots = np.array([stat(ix) for ix in idx])
    ci = lambda col: [r4(np.nanpercentile(col, 2.5)), r4(np.nanpercentile(col, 97.5))]  # noqa: E731
    ok = ~np.isnan(dP)
    corr_P = float(np.corrcoef(Pv, fw)[0, 1])
    corr_dP = float(np.corrcoef(dP[ok], fw[ok])[0, 1])
    corr_boot = np.array([np.corrcoef(Pv[ix], fw[ix])[0, 1] for ix in idx[:2000]])
    return {"days": n, "mean_all": r4(base[0]), "mean_all_ci95": ci(boots[:, 0]),
            "n_top5": int(top.sum()), "mean_after_top5": r4(base[1]), "mean_after_top5_ci95": ci(boots[:, 1]),
            "top5_minus_all": r4(base[1] - base[0]), "top5_minus_all_ci95": ci(boots[:, 1] - boots[:, 0]),
            "n_discount": int(disc.sum()), "mean_after_discount": r4(base[2]), "mean_after_discount_ci95": ci(boots[:, 2]),
            "discount_minus_all": r4(base[2] - base[0]), "discount_minus_all_ci95": ci(boots[:, 2] - boots[:, 0]),
            "corr_premium_next_week": r4(corr_P), "corr_premium_ci95": ci(corr_boot),
            "corr_7day_change_next_week": r4(corr_dP)}


# ---------- variant 4 ----------
def random_picks(E, R, rule_cagr, rule_sharpe, B=10000, seed=4, cost=C.COST_BINANCE):
    rng = np.random.default_rng(seed)
    Rn = R.values
    elig = (~np.isnan(E.values)) & (~np.isnan(Rn))
    n = len(R)
    picks = np.empty((B, n), int)
    for t in range(n):
        cols = np.flatnonzero(elig[t])
        picks[:, t] = cols[rng.integers(0, len(cols), B)]
    r = Rn[np.arange(n)[None, :], picks]
    sw = np.concatenate([np.ones((B, 1), bool), picks[:, 1:] != picks[:, :-1]], axis=1)
    k = np.where(sw, (1 - cost) ** 2, 1.0)
    k[:, 0] = 1 - cost
    w = k * (1 + r) - 1
    cg = np.prod(1 + w, axis=1) ** (52 / n) - 1
    sd = w.std(axis=1, ddof=1)
    sh = w.mean(axis=1) / sd * np.sqrt(52)
    return {"p_cagr": float((1 + np.sum(cg >= rule_cagr - 1e-12)) / (B + 1)),
            "p_sharpe": float((1 + np.sum(sh >= rule_sharpe - 1e-12)) / (B + 1)),
            "rand_cagr_median": r4(np.median(cg)), "rand_sharpe_median": r4(np.median(sh))}


# ---------- variant 5 ----------
def round_trip(coin, p, bn_close, P):
    T = C.TRANSFER_H[coin]
    b = bn_close.reindex(p.index)
    c_small = 0.025 + C.WFEE[coin] * b / 2000
    c_large = 0.0125 + C.WFEE[coin] * b / 100000
    full_idx = pd.date_range(p.index.min(), p.index.max(), freq="h", tz="UTC")
    pf = p.reindex(full_idx)
    bf = bn_close.reindex(full_idx)
    p_arr = pf.shift(-T).reindex(p.index)
    b_arr = bf.shift(-T).reindex(p.index)
    cap = (b_arr / b) * (1 + p_arr) - 1 - c_small
    cap_rev = (b_arr / b) / (1 + p) - 1 - c_small
    trig = p > c_small
    trig_rev = p < -c_small
    bd = b.groupby(b.index.floor("D")).mean()
    cd_small = (0.025 + C.WFEE[coin] * bd / 2000).reindex(P.index)
    cd_large = (0.0125 + C.WFEE[coin] * bd / 100000).reindex(P.index)
    res = {"transfer_hours": T, "withdrawal_fee_coins": C.WFEE[coin], "by_period": {}, "by_year": {}}

    def block(a, z):
        m = (p.index >= a) & (p.index < z + pd.Timedelta(days=1))
        md = (P.index >= a) & (P.index <= z)
        tr, trr = trig[m], trig_rev[m]
        c, cr = cap[m][tr].dropna(), cap_rev[m][trr].dropna()
        still = ((p_arr[m] > c_small[m]) & tr).sum()
        # One $2,000 trip at a time, at most one every 72 hours (the bank leg takes 1-3 days).
        usd, last, trips = 0.0, None, 0
        for t, v in c.items():
            if last is None or (t - last) >= pd.Timedelta(hours=72):
                usd += 2000 * v
                last, trips = t, trips + 1
        yrs = max(md.sum() / 365.25, 1e-9)
        return {"days": int(md.sum()), "cost_small_median": r4(c_small[m].median()),
                "share_days_above_cost_2000": r4((P[md] > cd_small[md]).mean()),
                "share_days_above_cost_large": r4((P[md] > cd_large[md]).mean()),
                "share_days_below_minus_cost_2000": r4((P[md] < -cd_small[md]).mean()),
                "share_hours_above_cost_2000": r4(tr.mean()),
                "share_triggered_still_above_on_arrival": r4(still / tr.sum()) if tr.sum() else None,
                "mean_capture_triggered": r4(c.mean()) if len(c) else None,
                "median_capture_triggered": r4(c.median()) if len(c) else None,
                "share_triggered_capture_positive": r4((c > 0).mean()) if len(c) else None,
                "reverse_share_hours": r4(trr.mean()), "reverse_mean_capture": r4(cr.mean()) if len(cr) else None,
                "trips_one_per_72h": trips, "usd_on_2000_total": round(usd, 0), "usd_on_2000_a_year": round(usd / yrs, 0)}

    for name, (a, z) in PERIODS.items():
        res["by_period"][name] = block(a, z)
    for y in range(2018, 2027):
        a = pd.Timestamp(f"{y}-01-01", tz="UTC")
        z = min(pd.Timestamp(f"{y}-12-31", tz="UTC"), LAST)
        if p[(p.index >= a) & (p.index <= z)].size:
            res["by_year"][y] = block(a, z)
    return res


def main(root):
    frozen = json.load(open(os.path.join(HERE, "frozen.json")))
    cache = {}
    cache["BTC"] = C.binance_hourly(root, "BTCUSDT")
    for coin in ["ETH", "XRP", "SOL"]:
        cache[coin] = C.binance_hourly(root, f"{coin}USDT")
    ph, P = {}, {}
    for coin in C.COINS:
        ph[coin] = C.hourly_premium(root, coin, cache)
        P[coin] = C.daily_premium(ph[coin])
    ph["USDT"] = C.usdt_premium(root, cache)
    P["USDT"] = C.daily_premium(ph["USDT"])
    res = {"frozen": frozen, "v1": {}, "v5": {}}

    # Variant 1
    for k in ["BTC", "ETH", "XRP", "SOL", "USDT"]:
        res["v1"][k] = describe(P[k], ph[k])
    both = pd.concat([P[c] for c in C.COINS], axis=1, keys=C.COINS).dropna()
    res["v1"]["corr_daily_premia"] = {f"{a}-{b}": r4(both[a].corr(both[b])) for i, a in enumerate(C.COINS) for b in C.COINS[i + 1:]}

    # Variant 2: BTC
    f2 = frozen["v2_btc_rule"]
    px_btc = C.rule_day_prices(cache["BTC"])
    r_btc = C.day_returns(px_btc)
    res["v2"] = rule_block(P["BTC"], r_btc, f2["kind"], f2["x"])
    res["v2"]["other_candidates_no_verdict"] = {f"{k} {x}": rule_block(P["BTC"], r_btc, k, x, with_tests=False)["rule"]
                                                for k, x in C.CANDIDATES}
    res["v2"]["next_week_fit"] = next_week(P["BTC"], px_btc, FIRST, C.FIT_END - pd.Timedelta(days=9))
    res["v2"]["next_week_scored"] = next_week(P["BTC"], px_btc, C.SCORE_START - pd.Timedelta(days=1),
                                              C.SCORE_START + pd.Timedelta(days=C.SCORE_DAYS - 9))

    # Variant 3: SOL
    px_sol = C.rule_day_prices(cache["SOL"])
    r_sol = C.day_returns(px_sol)
    res["v3"] = rule_block(P["SOL"], r_sol, f2["kind"], f2["x"])
    res["v3"]["keyed_to_btc_premium_no_verdict"] = rule_block(P["BTC"], r_sol, f2["kind"], f2["x"], with_tests=False)["rule"]
    years = C.SCORE_DAYS / 7 / 52
    res["v3"]["staked_SOL_end_2000_at_5pct"] = round(res["v3"]["hold"]["end_2000"] * 1.05 ** years, 0)

    # Variant 4: the alt pick
    th = pd.date_range(C.SCORE_START, periods=C.SCORE_DAYS // 7, freq="7D", tz="UTC")
    E = C.alt_week_table(P, th)
    pxa = {c: C.rule_day_prices(C.binance_frame(root, c, cache)) for c in ["ETH", "XRP", "SOL"]}
    R = C.weekly_alt_returns(pxa, th)
    assert R[["ETH", "XRP", "SOL"]].notna().all().all()
    E = E.where(R.notna())
    direction = frozen["v4_alt_pick"]["direction"]
    other = "highest" if direction == "lowest" else "lowest"
    pick = {"lowest": [E.loc[t].idxmin() for t in th], "highest": [E.loc[t].idxmax() for t in th]}
    w = C.pick_returns(pick[direction], R)
    w_other = C.pick_returns(pick[other], R)
    ew = C.equal_weight_returns(E, R)
    btc_days = scored_days()
    w_btc = C.weekly(C.strategy_returns(np.ones(C.SCORE_DAYS), r_btc.reindex(btc_days).values, start_pos=0.0))

    def st(x):
        return {"cagr": r4(C.cagr(x, 52)), "sharpe": r4(C.sharpe(x, 52)), "max_dd_weekly": r4(C.max_drawdown(x)),
                "end_2000": round(float(2000 * np.prod(1 + x)), 0)}

    res["v4"] = {"direction": direction, "rule": st(w), "equal_weight": st(ew), "other_direction_no_verdict": st(w_other),
                 "hold_BTC": st(w_btc), "weeks": int(len(th)),
                 "picks": pd.Series(pick[direction]).value_counts().to_dict(),
                 "switch_weeks": int(sum(a != b for a, b in zip(pick[direction][1:], pick[direction][:-1]))),
                 "boot": C.boot_p(w, ew)}
    res["v4"]["rand"] = random_picks(E, R, C.cagr(w, 52), C.sharpe(w, 52))
    b, rd = res["v4"]["boot"], res["v4"]["rand"]
    res["v4"]["passes"] = bool(b["d_cagr"] > 0 and b["d_sharpe"] > 0 and b["p_cagr"] < 0.01 and b["p_sharpe"] < 0.01
                               and rd["p_cagr"] < 0.01 and rd["p_sharpe"] < 0.01)
    res["v4"]["excess_premium_mean"] = {c: r4(E[c].mean()) for c in E.columns}

    # Variant 5
    for coin in C.COINS:
        bn_close = C.binance_usdt_close(root, coin, cache)
        res["v5"][coin] = round_trip(coin, ph[coin], bn_close, P[coin])
    res["v5"]["costs"] = {"trade_binance": C.COST_BINANCE, "trade_upbit": C.COST_UPBIT, "fx_spread": C.FX_SPREAD,
                          "wire_usd": C.WIRE_USD, "usd_to_usdt": C.USD_TO_USDT,
                          "round_trip_2000_before_withdrawal_fee": 0.025, "round_trip_large_before_withdrawal_fee": 0.0125}

    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(res, f, indent=1, default=lambda o: o.item() if isinstance(o, np.generic) else str(o))
    print("v2 passes", res["v2"]["passes"], "v3 passes", res["v3"]["passes"], "v4 passes", res["v4"]["passes"])


if __name__ == "__main__":
    main(sys.argv[1])
