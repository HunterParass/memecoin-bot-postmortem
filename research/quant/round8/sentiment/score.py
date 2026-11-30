"""The single scored run (PLAN sections 3-7). Writes results.json.
Usage: python -I score.py         (the scored run: Fear & Greed Dec 2021 - Nov 2026, v4/v5 Dec 2020 - Nov 2026; once)
       python -I score.py --dry   (debugging on fit-period data only: Fear & Greed data cut at 2021-11-30 with a pretend
                                   window Dec 2019 - Nov 2021; v4/v5 data cut at 2020-11-30 with a pretend window
                                   Dec 2014 - Nov 2020; 400 resamples; writes to the scratch folder, not the repo)"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import common as C  # noqa: E402

with open(os.path.join(C.HERE, "frozen.json")) as _f:
    FZ = json.load(_f)
FNG_LAG, CM_LAG, BILLS = FZ["fng_lag_days"], FZ["cm_lag_days"], FZ["tbills"]
X5 = FZ["v5_s2f"]["X"]
X_GRID = [1.5, 2.0, 3.0, 4.0]
CHUNK = 1000


def r4(x):
    if x is None:
        return None
    x = float(x)
    return round(x, 4) if np.isfinite(x) else None


# ---------------------------------------------------------------- building blocks

def lump_stats(r, rc, pos, dates, start_value=C.LUMP, trades=None):
    v = start_value * np.cumprod(1 + r)
    dd = C.max_dd(np.concatenate([[start_value], v]))
    T = len(r)
    p = np.asarray(pos, dtype=float)
    mon = pd.Series(p, index=dates).groupby(pd.PeriodIndex(dates, freq="M")).mean()
    if trades is None:
        trades = float(np.abs(np.diff(np.concatenate([[0.0], p]))).sum())
    return {"end_value": r4(v[-1]), "cagr": r4(C.cagr(r)), "sharpe": r4(C.sharpe(r, rc)),
            "max_dd": r4(dd), "max_dd_dollars_on_2000": r4(dd * start_value),
            "months_mostly_tbills": int((mon < 0.5).sum()), "months": len(mon),
            "share_days_in_coin": r4(p.mean()), "trades": trades, "trades_per_year": r4(trades / (T / 365.0))}


def irr(flows, value_end, T):
    """Money-weighted yearly return: flows[t] put in at day t, value_end at day T-1."""
    t = np.flatnonzero(flows)
    f = flows[t]

    def npv(y):
        return value_end - np.sum(f * (1 + y) ** ((T - 1 - t) / 365.0))
    lo, hi = -0.99, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def dca_stats(V, BV, F, rc):
    V, BV, F = V[0], BV[0], F[0]
    w = C.twr(V[None], F[None])[0]
    idx = np.cumprod(np.where(np.isnan(w), 1.0, 1 + w))
    contrib = np.cumsum(F)
    loss = V - contrib
    k = int(np.argmin(loss))
    T = len(V)
    return {"end_value": r4(V[-1]), "put_in": r4(contrib[-1]), "coins_value_end": r4(BV[-1]),
            "cash_end": r4(V[-1] - BV[-1]), "money_weighted_yearly": r4(irr(F, V[-1], T)),
            "twr_cagr": r4(C.cagr(w[~np.isnan(w)])), "sharpe_twr": r4(C.sharpe(w, rc)),
            "twr_max_dd": r4(C.max_dd(idx)), "worst_paper_loss_dollars": r4(loss[k]),
            "worst_paper_loss_date_index": k,
            "worst_paper_loss_pct_of_put_in": r4(loss[k] / contrib[k]) if contrib[k] > 0 else None,
            "avg_share_in_coin": r4(np.nanmean(np.where(V > 0, BV / np.where(V > 0, V, 1), np.nan)))}


def lump_dca(rb, rc):
    """$2,000 in T-bills, moved into the coin in equal parts on each buy day (the same-money DCA null)."""
    T = len(rb)
    b = C.buy_mask(T)
    V, BV, F = C.dca(rb, rc, b, np.full(T, C.LUMP / b.sum()), 0.0, cash0=C.LUMP)
    r = C.twr(V, F, v0=C.LUMP)[0]
    return r, BV[0] / V[0]


def switches(pp, dates, price, extra):
    ch = np.flatnonzero(np.diff(np.concatenate([[0], pp])) != 0)
    out = []
    for i in ch:
        d_dec = dates[i] - pd.Timedelta(days=1)  # decided at the close of the day before
        row = {"return_day": str(dates[i].date()), "decided_at_close_of": str(d_dec.date()),
               "to": "coin" if pp[i] == 1 else "T-bills", "close": r4(price.get(d_dec, np.nan))}
        for k, s in extra.items():
            row[k] = r4(s.get(d_dec, np.nan))
        out.append(row)
    return out


def boot_tests(blocks, rc, series, pairs):
    """pairs: {name: (rule_key, [bench_keys])}; series: key -> daily return array (NaN allowed).
    Returns {name: {metric_vs_bench: {diff, p_boot, ci90}}}."""
    keys = sorted({k for r, bs in pairs.values() for k in [r] + bs})
    obs_c = {k: C.cagr(series[k][~np.isnan(series[k])]) for k in keys}
    obs_s = {k: float(C.sharpe(series[k], rc)) for k in keys}
    star = {n: {} for n in pairs}
    for ix in blocks:
        f = rc[ix]
        c = {k: C.cagr(series[k][ix][~np.isnan(series[k][ix])]) for k in keys}
        s = {k: float(C.sharpe(series[k][ix], f)) for k in keys}
        for n, (r, bs) in pairs.items():
            for b in bs:
                star[n].setdefault(f"cagr_vs_{b}", []).append(c[r] - c[b])
                star[n].setdefault(f"sharpe_vs_{b}", []).append(s[r] - s[b])
    out = {}
    for n, (r, bs) in pairs.items():
        out[n] = {}
        for b in bs:
            for m, o in [(f"cagr_vs_{b}", obs_c[r] - obs_c[b]), (f"sharpe_vs_{b}", obs_s[r] - obs_s[b])]:
                st = np.array(star[n][m], dtype=float)
                out[n][m] = {"diff": r4(o), "p_boot": r4(C.p_boot(o, st)),
                             "ci90": [r4(np.nanquantile(st, 0.05)), r4(np.nanquantile(st, 0.95))]}
    return out


def random_lump(rng, pp, rb, rc, obs_r, nr):
    cg, sh = [], []
    for c0 in range(0, nr, CHUNK):
        R = C.random_binary(rng, pp, min(CHUNK, nr - c0)).astype(float)
        rr = C.lump_returns(R, rb, rc)
        cg += list(C.cagr(rr, axis=1))
        sh += list(C.sharpe(rr, rc, axis=1))
    return {"p_cagr": r4(C.p_rand(C.cagr(obs_r), cg)), "p_sharpe": r4(C.p_rand(C.sharpe(obs_r, rc), sh)),
            "median_cagr": r4(np.median(cg)), "median_sharpe": r4(np.nanmedian(sh)),
            "spells": len(C.spells(list(pp.astype(int))))}


# ---------------------------------------------------------------- the run

def main(dry=False):
    t0 = time.time()
    if dry:
        fg_end, hr_end = C.FG_FIT[1], C.HR_FIT[1]
        fg_win = (pd.Timestamp("2019-11-30"), fg_end)
        hr_win = (pd.Timestamp("2014-11-30"), hr_end)
        out_path = os.path.join(C.RAW, "dry", "results_dry.json")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        nb = nr = 400
    else:
        fg_end = hr_end = C.DATA_END
        fg_win, hr_win = C.FG_SCORE, C.HR_SCORE
        out_path = os.path.join(C.HERE, "results.json")
        nb, nr = FZ["bootstrap"]["resamples"], FZ["random_timing"]["draws"]

    # ---- series (each cut at its data end first)
    bf_hr = C.btc_frame(end=hr_end)
    bf_fg = C.btc_frame(end=fg_end)
    cal_hr, cal_fg = bf_hr.index, bf_fg.index
    fng = C.load_fng().loc[:fg_end]
    fg = C.fng_daily(cal_fg, fng)
    sol = C.load_binance("SOLUSDT")["close"].loc[:fg_end]
    sol = sol.reindex(cal_fg.union(sol.index)).reindex(cal_fg)
    sol = sol.where(cal_fg >= sol.first_valid_index()).ffill()
    rc_fg_all = C.bill_returns(cal_fg, use=BILLS)
    rc_hr_all = C.bill_returns(cal_hr, use=BILLS)
    rb_fg_all = bf_fg["price"].pct_change().fillna(0.0)
    rs_fg_all = sol.pct_change()
    rb_hr_all = bf_hr["price"].pct_change().fillna(0.0)

    # ---- states (decided at each close) and positions (over the next day's return)
    fgk = C.fng_known(fg["value"], FNG_LAG)
    labk = fg["label"].shift(FNG_LAG)
    st_fg = {"v1_fng_bands": C.state_machine(fgk, C.FG_LO, C.FG_HI),
             "v1_alt_lag_plus_1": C.state_machine(C.fng_known(fg["value"], FNG_LAG + 1), C.FG_LO, C.FG_HI),
             # the API's class: integer values < 26 are "Extreme Fear" (Amendments)
             "v1_alt_class_le_25": C.state_machine(fgk, C.FG_LO + 1, C.FG_HI)}
    st_hr, hr_events = C.hash_ribbon_state(bf_hr["hr30"], bf_hr["hr60"], bf_hr["price"], cm_lag=CM_LAG)
    dev = C.s2f_deviation(bf_hr["price"], bf_hr["model_price"], cm_lag=CM_LAG)
    sts_hr = {"v4_hash_ribbons": st_hr, "v4_alt_hold_365d": C.hold_after_buys(hr_events, cal_hr, 365),
              "v5_s2f": C.state_machine(dev, 1.0, X5)}
    for x in X_GRID:
        if x != X5:
            sts_hr[f"v5_alt_X_{x}"] = C.state_machine(dev, 1.0, x)
    pos_fg = {k: C.position_from_state(v) for k, v in st_fg.items()}
    pos_hr = {k: C.position_from_state(v) for k, v in sts_hr.items()}

    res = {"run": "dry (fit-period data only)" if dry else "scored",
           "started_utc": pd.Timestamp.now("UTC").isoformat(), "lags": {"fng": FNG_LAG, "cm": CM_LAG},
           "tbills": BILLS}

    # ================================================================ Fear & Greed window
    sc = (cal_fg > fg_win[0]) & (cal_fg <= fg_win[1])
    dates = cal_fg[sc]
    T = int(sc.sum())
    rb, rc, rs = rb_fg_all[sc].values, rc_fg_all[sc].values, rs_fg_all[sc].values
    sol_ok = ~np.isnan(rs)
    res["fng_window"] = {"period": [str(dates[0].date()), str(dates[-1].date())], "days": T,
                         "sol_days": int(sol_ok.sum())}
    if not sol_ok.all():  # dry run: SOL starts inside the window
        rs = np.where(sol_ok, rs, 0.0)
    ser, lump = {}, {}
    ser["hold_btc"] = C.lump_returns(np.ones(T), rb, rc)
    ser["dca_btc"], frac_b = lump_dca(rb, rc)
    ser["hold_sol"] = C.lump_returns(np.ones(T), rs, rc)
    ser["dca_sol"], frac_s = lump_dca(rs, rc)
    lump["hold_btc"] = lump_stats(ser["hold_btc"], rc, np.ones(T), dates)
    lump["dca_btc_same_money"] = lump_stats(ser["dca_btc"], rc, frac_b, dates, trades=int(C.buy_mask(T).sum()))
    lump["hold_sol"] = lump_stats(ser["hold_sol"], rc, np.ones(T), dates)
    lump["dca_sol_same_money"] = lump_stats(ser["dca_sol"], rc, frac_s, dates, trades=int(C.buy_mask(T).sum()))
    lump["tbills_only"] = lump_stats(rc.copy(), rc, np.zeros(T), dates)
    lump["staked_sol_approx"] = {"end_value": r4(C.LUMP * np.prod(1 + ser["hold_sol"]) * 1.05 ** (T / 365)),
                                 "cagr": r4((1 + C.cagr(ser["hold_sol"])) * 1.05 - 1)}
    pp_fg = {}
    for k, p in pos_fg.items():
        pp = p[sc].values.astype(float)
        pp_fg[k] = pp
        ser[k] = C.lump_returns(pp, rb, rc)
        lump[k] = lump_stats(ser[k], rc, pp, dates)
        lump[k]["switches"] = switches(pp, dates, bf_fg["price"], {"fng_known": fgk})
        ks = k.replace("v1", "v3")
        ser[ks] = C.lump_returns(pp, rs, rc)
        lump[ks] = lump_stats(ser[ks], rc, pp, dates)
        lump[ks]["switches"] = switches(pp, dates, sol, {"fng_known": fgk})
    res["fng_lump"] = lump

    # ---- v2: tiered DCA, $100 a week
    b = C.buy_mask(T)
    lab_w = labk[sc].values
    mult = np.where(b, C.tier_mult([x if isinstance(x, str) else "Neutral" for x in lab_w]), 0.0)
    n_unknown = int(sum(1 for x in lab_w[b] if not isinstance(x, str)))
    Vp, BVp, Fp = C.dca(rb, rc, b, np.full(T, C.DCA_AMOUNT), C.DCA_AMOUNT)
    Vt, BVt, Ft = C.dca(rb, rc, b, mult * C.DCA_AMOUNT, C.DCA_AMOUNT)
    sell = np.where(b & (lab_w == "Extreme Greed"), 0.05, 0.0)
    Va, BVa, Fa = C.dca(rb, rc, b, mult * C.DCA_AMOUNT, C.DCA_AMOUNT, sell_frac=sell)
    ser["plain_dca_twr"] = C.twr(Vp, Fp)[0]
    ser["v2_tiered_dca_twr"] = C.twr(Vt, Ft)[0]
    ser["v2_alt_sell_twr"] = C.twr(Va, Fa)[0]
    dres = {"plain_dca": dca_stats(Vp, BVp, Fp, rc), "v2_tiered_dca": dca_stats(Vt, BVt, Ft, rc),
            "v2_alt_sell_5pct_in_extreme_greed": dca_stats(Va, BVa, Fa, rc)}
    for k in dres:
        dres[k]["worst_paper_loss_date"] = str(dates[dres[k].pop("worst_paper_loss_date_index")].date())
    dres["v2_tiered_dca"]["weeks_by_label"] = {lb: int((lab_w[b] == lb).sum()) for lb in C.TIER}
    dres["v2_tiered_dca"]["weeks_label_unknown"] = n_unknown
    dres["buys"] = int(b.sum())
    res["fng_dca"] = dres

    # ---- the bar: paired block bootstrap over months
    rng = np.random.default_rng(FZ["bootstrap"]["seed"])
    blocks = C.month_blocks(dates, rng, nb, FZ["bootstrap"]["block_months"])
    pairs = {"v1_fng_bands": ("v1_fng_bands", ["hold_btc", "dca_btc"]),
             "v1_alt_lag_plus_1": ("v1_alt_lag_plus_1", ["hold_btc", "dca_btc"]),
             "v3_fng_bands_sol": ("v3_fng_bands", ["hold_sol", "dca_sol"]),
             "v3_alt_lag_plus_1": ("v3_alt_lag_plus_1", ["hold_sol", "dca_sol"]),
             "v1_alt_class_le_25": ("v1_alt_class_le_25", ["hold_btc", "dca_btc"]),
             "v3_alt_class_le_25": ("v3_alt_class_le_25", ["hold_sol", "dca_sol"]),
             "v2_tiered_dca": ("v2_tiered_dca_twr", ["plain_dca_twr"]),
             "v2_alt_sell": ("v2_alt_sell_twr", ["plain_dca_twr"])}
    tests = boot_tests(blocks, rc, ser, pairs)

    # ---- random timing
    rng = np.random.default_rng(FZ["random_timing"]["seed"])
    tests["v1_fng_bands"]["random"] = random_lump(rng, pp_fg["v1_fng_bands"], rb, rc, ser["v1_fng_bands"], nr)
    tests["v1_alt_lag_plus_1"]["random"] = random_lump(rng, pp_fg["v1_alt_lag_plus_1"], rb, rc,
                                                       ser["v1_alt_lag_plus_1"], nr)
    tests["v3_fng_bands_sol"]["random"] = random_lump(rng, pp_fg["v1_fng_bands"], rs, rc, ser["v3_fng_bands"], nr)
    tests["v3_alt_lag_plus_1"]["random"] = random_lump(rng, pp_fg["v1_alt_lag_plus_1"], rs, rc,
                                                       ser["v3_alt_lag_plus_1"], nr)
    mw = mult[b]
    ev, sh = [], []
    for c0 in range(0, nr, CHUNK):
        n = min(CHUNK, nr - c0)
        TG = np.zeros((n, T))
        TG[:, b] = C.random_levels(rng, mw, n) * C.DCA_AMOUNT
        V, _, F = C.dca(np.broadcast_to(rb, (n, T)), np.broadcast_to(rc, (n, T)), b, TG, C.DCA_AMOUNT)
        ev += list(V[:, -1])
        sh += list(C.sharpe(C.twr(V, F), rc, axis=1))
    sh_t = float(C.sharpe(ser["v2_tiered_dca_twr"], rc))
    tests["v2_tiered_dca"]["random"] = {"p_end_value": r4(C.p_rand(Vt[0, -1], ev)), "p_sharpe": r4(C.p_rand(sh_t, sh)),
                                        "median_end_value": r4(np.median(ev)), "median_sharpe": r4(np.nanmedian(sh)),
                                        "spells": len(C.spells(list(mw)))}
    tests["v2_tiered_dca"]["end_value_vs_plain"] = r4(Vt[0, -1] - Vp[0, -1])
    tests["v1_alt_class_le_25"]["random"] = random_lump(rng, pp_fg["v1_alt_class_le_25"], rb, rc,
                                                        ser["v1_alt_class_le_25"], nr)
    tests["v3_alt_class_le_25"]["random"] = random_lump(rng, pp_fg["v1_alt_class_le_25"], rs, rc,
                                                        ser["v3_alt_class_le_25"], nr)

    # ================================================================ Hash Ribbons / S2F window
    sh_ = (cal_hr > hr_win[0]) & (cal_hr <= hr_win[1])
    dh = cal_hr[sh_]
    Th = int(sh_.sum())
    rbh, rch = rb_hr_all[sh_].values, rc_hr_all[sh_].values
    serh, lh = {}, {}
    serh["hold_btc"] = C.lump_returns(np.ones(Th), rbh, rch)
    serh["dca_btc"], frac_h = lump_dca(rbh, rch)
    lh["hold_btc"] = lump_stats(serh["hold_btc"], rch, np.ones(Th), dh)
    lh["dca_btc_same_money"] = lump_stats(serh["dca_btc"], rch, frac_h, dh, trades=int(C.buy_mask(Th).sum()))
    lh["tbills_only"] = lump_stats(rch.copy(), rch, np.zeros(Th), dh)
    pp_hr = {}
    hr_cap_known = (bf_hr["hr30"] < bf_hr["hr60"]).astype(float).shift(CM_LAG)
    for k, p in pos_hr.items():
        pp = p[sh_].values.astype(float)
        pp_hr[k] = pp
        serh[k] = C.lump_returns(pp, rbh, rch)
        lh[k] = lump_stats(serh[k], rch, pp, dh)
        lh[k]["switches"] = switches(pp, dh, bf_hr["price"], {"s2f_deviation": dev, "hr_capitulation_known":
                                                               hr_cap_known})
    res["hr_window"] = {"period": [str(dh[0].date()), str(dh[-1].date())], "days": Th}
    res["hr_lump"] = lh
    rng = np.random.default_rng(FZ["bootstrap"]["seed"] + 1)
    blocks_h = C.month_blocks(dh, rng, nb, FZ["bootstrap"]["block_months"])
    pairs_h = {k: (k, ["hold_btc", "dca_btc"]) for k in pos_hr}
    tests.update(boot_tests(blocks_h, rch, serh, pairs_h))
    rng = np.random.default_rng(FZ["random_timing"]["seed"] + 1)
    for k in pos_hr:
        tests[k]["random"] = random_lump(rng, pp_hr[k], rbh, rch, serh[k], nr)

    # ---- verdicts (k = 5)
    a = FZ["alpha_each"]
    tested = {"v1_fng_bands": ["hold_btc", "dca_btc"], "v3_fng_bands_sol": ["hold_sol", "dca_sol"],
              "v4_hash_ribbons": ["hold_btc", "dca_btc"], "v5_s2f": ["hold_btc", "dca_btc"]}
    for k, bs in tested.items():
        t = tests[k]
        boot = [t[f"{m}_vs_{bn}"]["diff"] is not None and t[f"{m}_vs_{bn}"]["diff"] > 0
                and t[f"{m}_vs_{bn}"]["p_boot"] < a for m in ["cagr", "sharpe"] for bn in bs]
        rnd = [t["random"]["p_cagr"] < a, t["random"]["p_sharpe"] < a]
        t["passes"] = bool(all(boot) and all(rnd))
    t = tests["v2_tiered_dca"]
    boot = [t[m]["diff"] is not None and t[m]["diff"] > 0 and t[m]["p_boot"] < a
            for m in ["cagr_vs_plain_dca_twr", "sharpe_vs_plain_dca_twr"]]
    t["passes"] = bool(all(boot) and t["end_value_vs_plain"] > 0 and t["random"]["p_end_value"] < a
                       and t["random"]["p_sharpe"] < a)
    res["tests"] = tests
    verdict_keys = ["v1_fng_bands", "v2_tiered_dca", "v3_fng_bands_sol", "v4_hash_ribbons", "v5_s2f"]
    res["verdict_count"] = {"passed": sum(tests[k]["passes"] for k in verdict_keys), "k": 5,
                            "passed_names": [k for k in verdict_keys if tests[k]["passes"]]}

    # ================================================================ descriptive
    res["fng_in_sample"] = fng_in_sample(cal_fg, rb_fg_all, rs_fg_all, rc_fg_all, pos_fg, labk, dry)
    res["hr_in_sample"] = window_compare(cal_hr, rb_hr_all, rc_hr_all, pos_hr, pd.Timestamp("2011-12-31"), C.HR_FIT[1])
    res["cycles"] = {}
    for name, a0, b0 in C.CYCLES:
        a0, b0 = pd.Timestamp(a0), min(pd.Timestamp(b0), hr_end)
        if a0 < hr_end:
            res["cycles"][name] = window_compare(cal_hr, rb_hr_all, rc_hr_all, pos_hr, a0, b0)
    res["turns"] = turns(bf_hr, fg, fgk, st_fg, sts_hr, dev, hr_cap_known, hr_end)
    res["sol_turns"] = sol_turns(sol, fg, fgk, st_fg["v1_fng_bands"])
    res["s2f_by_year"] = s2f_by_year(bf_hr, dev)
    res["fng_by_year"] = {str(y): {lb: int((g == lb).sum()) for lb in C.TIER}
                          for y, g in fng["label"].groupby(fng.index.year)}
    res["hr_events"] = [{"date": str(d.date()), "event": e, "close": r4(bf_hr["price"].get(d, np.nan))}
                        for d, e in hr_events if d >= pd.Timestamp("2012-01-01")]
    srt = np.sort(rbh)[::-1]
    res["btc_hr_window_without_best_days_cagr"] = {
        str(n): r4(np.expm1((np.sum(np.log1p(rbh)) - np.sum(np.log1p(srt[:n]))) * 365 / Th)) for n in [5, 10, 20]}
    res["prices"] = {"btc_start_fng": r4(bf_fg["price"].get(fg_win[0])), "btc_end": r4(bf_fg["price"].get(fg_win[1])),
                     "btc_start_hr": r4(bf_hr["price"].get(hr_win[0])), "sol_start_fng": r4(sol.get(fg_win[0])),
                     "sol_end": r4(sol.get(fg_win[1])),
                     "s2f_model_price_end": r4(bf_hr["model_price"].get(hr_end)),
                     "s2f_deviation_end": r4(dev.get(hr_end)), "fng_known_end": r4(fgk.get(fg_end))}
    res["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w") as f:
        json.dump(res, f, indent=1)
    print(f"wrote {out_path} in {res['seconds']} s; passed {res['verdict_count']}")


def window_compare(cal, rb_all, rc_all, pos_all, start, end, coin="btc"):
    w = (cal > start) & (cal <= end)
    if w.sum() < 30:
        return None
    dates = cal[w]
    rb, rc = rb_all[w].values, rc_all[w].values
    T = len(rb)
    out = {"period": [str(dates[0].date()), str(dates[-1].date())]}
    out[f"hold_{coin}"] = lump_stats(C.lump_returns(np.ones(T), rb, rc), rc, np.ones(T), dates)
    dr, frac = lump_dca(rb, rc)
    out["dca_same_money"] = lump_stats(dr, rc, frac, dates, trades=int(C.buy_mask(T).sum()))
    for k, p in pos_all.items():
        pp = p[w].values.astype(float)
        out[k] = lump_stats(C.lump_returns(pp, rb, rc), rc, pp, dates)
    return out


def fng_in_sample(cal, rb_all, rs_all, rc_all, pos_fg, labk, dry):
    """Fit period (Feb 2018 - Nov 2021; SOL from Aug 2020), in-sample, descriptive."""
    out = {}
    s0 = pd.Timestamp("2018-02-01")
    out["btc"] = window_compare(cal, rb_all, rc_all, pos_fg, s0, C.FG_FIT[1])
    w = (cal > s0) & (cal <= C.FG_FIT[1])
    rb, rc = rb_all[w].values, rc_all[w].values
    T = len(rb)
    b = C.buy_mask(T)
    lab = labk[w].values
    mult = np.where(b, C.tier_mult([x if isinstance(x, str) else "Neutral" for x in lab]), 0.0)
    Vp, BVp, Fp = C.dca(rb, rc, b, np.full(T, C.DCA_AMOUNT), C.DCA_AMOUNT)
    Vt, BVt, Ft = C.dca(rb, rc, b, mult * C.DCA_AMOUNT, C.DCA_AMOUNT)
    out["btc_dca"] = {"plain_dca": dca_stats(Vp, BVp, Fp, rc), "v2_tiered_dca": dca_stats(Vt, BVt, Ft, rc)}
    for k in out["btc_dca"].values():
        k.pop("worst_paper_loss_date_index")
    ss = pd.Timestamp("2020-08-12")
    out["sol"] = window_compare(cal, rs_all.fillna(0.0), rc_all, pos_fg, ss, C.FG_FIT[1], coin="sol")
    return out


def turns(bf, fg, fgk, st_fg, sts_hr, dev, cap_known, d_end):
    """Each halving cycle's top (highest close from the halving to 24 months after) and bottom (lowest close from that
    top to the next halving, or to the end), with every signal on those days (as known at that close)."""
    p = bf["price"]
    fg7 = fg["value"].rolling(7, min_periods=1).mean()
    out = {}
    bounds = [(h, C.HALVINGS[i + 1] if i + 1 < len(C.HALVINGS) else d_end) for i, h in enumerate(C.HALVINGS)]
    for i, (a, b) in enumerate(bounds):
        if a >= d_end:
            continue
        b = min(b, d_end)
        top = p.loc[a:min(a + pd.DateOffset(months=24), d_end)].idxmax()
        bot = p.loc[top:b].idxmin()

        def at(d):
            row = {"date": str(d.date()), "close": r4(p[d]), "fng": r4(fg["value"].get(d)),
                   "fng_label": fg["label"].get(d) if isinstance(fg["label"].get(d), str) else None,
                   "fng_7d_avg": r4(fg7.get(d)), "s2f_model_price": r4(bf["model_price"].get(d)),
                   "s2f_deviation_known": r4(dev.get(d)), "hr_capitulation_known": r4(cap_known.get(d))}
            for k, s in list(st_fg.items())[:1] + list(sts_hr.items())[:3]:
                row[f"state_{k}"] = int(s.get(d, 0))
            return row
        out[f"C{i + 1}"] = {"span": [str(a.date()), str(b.date())], "top": at(top), "bottom": at(bot)}
    return out


def sol_turns(sol, fg, fgk, st):
    s = sol.dropna()
    top = s.idxmax()
    bot = s.loc[top:].idxmin()
    bot_before = s.loc[:top].idxmin()
    fg7 = fg["value"].rolling(7, min_periods=1).mean()

    def at(d):
        return {"date": str(d.date()), "close": r4(s[d]), "fng": r4(fg["value"].get(d)), "fng_7d_avg": r4(fg7.get(d)),
                "state_v1_v3": int(st.get(d, 0))}
    return {"low_before_top": at(bot_before), "top": at(top), "low_after_top": at(bot)}


def s2f_by_year(bf, dev):
    out = {}
    d = dev.dropna()
    d = d[d.index >= pd.Timestamp("2011-01-01")]
    nl = (bf["price"] / bf["model_price_nolost"].shift(CM_LAG)).dropna()
    for y, g in d.groupby(d.index.year):
        ye = bf.loc[str(y)].iloc[-1]
        out[str(y)] = {"median_dev": r4(g.median()), "min_dev": r4(g.min()), "max_dev": r4(g.max()),
                       "share_days_below_model": r4((g < 1).mean()),
                       "model_price_year_end": r4(ye["model_price"]), "close_year_end": r4(ye["price"]),
                       "median_dev_without_lost_coin_correction": r4(nl.loc[str(y)].median())}
    return out


if __name__ == "__main__":
    np.seterr(all="ignore")
    main(dry="--dry" in sys.argv)
