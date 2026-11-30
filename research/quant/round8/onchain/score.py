"""The single scored run (PLAN sections 3-7). Writes results.json.
Usage: python -I score.py            (the scored run: Dec 2020 - Nov 2026, run once)
       python -I score.py --dry      (a debugging run on fit-period data only: Dec 2014 - Nov 2020, data cut at
                                      2020-11-30; writes to the scratch folder, not the repo)"""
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
NB = FZ["bootstrap"]["resamples"]
NR = FZ["random_timing"]["draws"]
X3 = FZ["v3_floor_dca"]["X"]
CHUNK = 1000


def r4(x):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), 4)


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
            "max_dd": r4(dd), "max_dd_dollars_on_2000": r4(dd * C.LUMP),
            "months_mostly_tbills": int((mon < 0.5).sum()), "months": len(mon),
            "share_days_in_btc": r4(p.mean()), "trades": trades, "trades_per_year": r4(trades / (T / 365.0))}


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
            "worst_paper_loss_pct_of_put_in": r4(loss[k] / contrib[k]) if contrib[k] > 0 else None,
            "share_value_in_btc_avg": r4(np.nanmean(np.where(V > 0, BV / np.where(V > 0, V, 1), np.nan)))}


def run_dca(kind, rb, rc, mvrv_prev, X=None, amount=C.DCA_AMOUNT):
    T = len(rb)
    return C.dca(rb, rc, C.buy_mask(T), C.dca_targets(kind, mvrv_prev, X=X, amount=amount), amount)


def lump_dca(rb, rc):
    """$2,000 in T-bills, moved into BTC in equal parts on each buy day (the same-money DCA null)."""
    T = len(rb)
    b = C.buy_mask(T)
    V, BV, F = C.dca(rb, rc, b, np.full(T, C.LUMP / b.sum()), 0.0, cash0=C.LUMP)
    r = C.twr(V, F, v0=C.LUMP)[0]
    return r, BV[0] / V[0]


# ---------------------------------------------------------------- the run

def main(dry=False):
    t0 = time.time()
    if dry:
        s_start, s_end, d_end = pd.Timestamp("2014-11-30"), pd.Timestamp("2020-11-30"), C.FIT_END
        out_path = os.path.join(C.RAW, "dry", "results_dry.json")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        nb, nr = 400, 400
    else:
        s_start, s_end, d_end = C.SCORE_START, C.SCORE_END, C.SCORE_END
        out_path = os.path.join(C.HERE, "results.json")
        nb, nr = NB, NR
    cm = C.load_cm("btc").loc[:d_end]
    sg = C.signals(cm, end=d_end)
    cal = sg.index
    rb_all = sg["price"].pct_change().fillna(0.0)
    rc_all = C.bill_returns(cal)
    mvrv_prev_all = sg["mvrv"].shift(C.LAG_TRADE)

    states = {
        "v1_mvrv_bands": C.state_machine(sg["mvrv"], 1.0, 3.5),
        "v1_alt_sell_3.7": C.state_machine(sg["mvrv"], 1.0, 3.7),
        "v4_puell_bands": C.state_machine(sg["puell"], 0.5, 4.0),
    }
    pos_all = {k: C.position_from_state(v) for k, v in states.items()}
    for m in [18, 12, 24]:
        key = "v5_halving" if m == 18 else f"v5_alt_{m}m"
        pos_all[key] = C.position_from_state(C.halving_state(cal, m), lag=0)

    sc = (cal > s_start) & (cal <= s_end)
    dates = cal[sc]
    T = int(sc.sum())
    rb, rc, mp = rb_all[sc].values, rc_all[sc].values, mvrv_prev_all[sc].values
    res = {"run": "dry (fit-period data only)" if dry else "scored", "started_utc": pd.Timestamp.now("UTC").isoformat(),
           "period": [str(dates[0].date()), str(dates[-1].date())], "days": T}

    # ---- lump-sum rules on $2,000
    hold_r = C.lump_returns(np.ones(T), rb, rc)
    dcal_r, dcal_frac = lump_dca(rb, rc)
    lump = {"hold_btc": lump_stats(hold_r, rc, np.ones(T), dates)}
    lump["dca_same_money"] = lump_stats(dcal_r, rc, dcal_frac, dates, trades=int(C.buy_mask(T).sum()))
    lump["tbills_only"] = lump_stats(rc.copy(), rc, np.zeros(T), dates)
    rule_r, rule_p = {}, {}
    for k, p in pos_all.items():
        pp = p[sc].values.astype(float)
        rule_p[k] = pp
        rule_r[k] = C.lump_returns(pp, rb, rc)
        lump[k] = lump_stats(rule_r[k], rc, pp, dates)
        ch = np.flatnonzero(np.diff(np.concatenate([[0], pp])) != 0)
        lump[k]["switches"] = [{"date": str(dates[i].date()), "to": "BTC" if pp[i] == 1 else "T-bills",
                                "close_before": r4(sg["price"].loc[:dates[i]].iloc[-2]),
                                "mvrv_known": r4(sg["mvrv"].loc[:dates[i]].iloc[-3]),
                                "puell_known": r4(sg["puell"].loc[:dates[i]].iloc[-3])} for i in ch]
    # the $2,000 version of variant 3 (wait for the floor, then hold): no verdict
    # state: has any MVRV from the last one known at the start (day s_start - 1) on been below X? The same timing
    # as the lump rules (metrics up to t-2 set day t)
    st3 = ((sg["mvrv"] < X3) & (cal >= s_start - pd.Timedelta(days=1))).astype(int).cummax()
    p3 = C.position_from_state(st3)[sc].values.astype(float)
    rule_r["v3_lump_wait_then_hold"] = C.lump_returns(p3, rb, rc)
    rule_p["v3_lump_wait_then_hold"] = p3
    lump["v3_lump_wait_then_hold"] = lump_stats(rule_r["v3_lump_wait_then_hold"], rc, p3, dates)
    res["lump"] = lump

    # ---- DCA rules on $100 a week
    Vp, BVp, Fp = run_dca("plain", rb, rc, mp)
    dres = {"plain_dca": dca_stats(Vp, BVp, Fp, rc)}
    raw = {"plain_dca": (Vp[0, -1], float(C.sharpe(C.twr(Vp, Fp)[0], rc)))}
    dres["plain_dca"]["buys"] = int(C.buy_mask(T).sum())
    dca_runs = {"v2_scaled_dca": ("scaled", None), "v3_floor_dca": ("floor", X3),
                "v3_alt_X_1.0": ("floor", 1.0), "v3_alt_X_1.2": ("floor", 1.2)}
    for k, (kind, X) in dca_runs.items():
        V, BV, F = run_dca(kind, rb, rc, mp, X=X)
        dres[k] = dca_stats(V, BV, F, rc)
        raw[k] = (V[0, -1], float(C.sharpe(C.twr(V, F)[0], rc)))
        b = C.buy_mask(T)
        tg = C.dca_targets(kind, mp, X=X)[b]
        dres[k]["weeks_buying"] = int((tg > 0).sum())
        if kind == "scaled":
            dres[k]["weeks_by_multiplier"] = {str(m): int((C.mult_v2(mp[b]) == m).sum()) for m in [3, 2, 1, 0.5, 0]}
    res["dca"] = dres

    # ---- the bar: block bootstrap over months (paired), 10,000 resamples
    rng = np.random.default_rng(FZ["bootstrap"]["seed"])
    blocks = C.month_blocks(dates, rng, nb, FZ["bootstrap"]["block_months"])
    tests = {}
    lump_tested = ["v1_mvrv_bands", "v4_puell_bands", "v5_halving"]
    lump_shown = ["v1_alt_sell_3.7", "v5_alt_12m", "v5_alt_24m", "v3_lump_wait_then_hold"]
    star = {k: {"cagr_vs_hold": [], "sharpe_vs_hold": [], "cagr_vs_dca": [], "sharpe_vs_dca": []}
            for k in lump_tested + lump_shown}
    for ix in blocks:
        f = rc[ix]
        ch, sh = C.cagr(hold_r[ix]), C.sharpe(hold_r[ix], f)
        cd, sd = C.cagr(dcal_r[ix]), C.sharpe(dcal_r[ix], f)
        for k in star:
            x = rule_r[k][ix]
            c, s = C.cagr(x), C.sharpe(x, f)
            star[k]["cagr_vs_hold"].append(c - ch)
            star[k]["sharpe_vs_hold"].append(s - sh)
            star[k]["cagr_vs_dca"].append(c - cd)
            star[k]["sharpe_vs_dca"].append(s - sd)
    for k in star:
        obs = {"cagr_vs_hold": C.cagr(rule_r[k]) - C.cagr(hold_r),
               "sharpe_vs_hold": C.sharpe(rule_r[k], rc) - C.sharpe(hold_r, rc),
               "cagr_vs_dca": C.cagr(rule_r[k]) - C.cagr(dcal_r),
               "sharpe_vs_dca": C.sharpe(rule_r[k], rc) - C.sharpe(dcal_r, rc)}
        tests[k] = {m: {"diff": r4(obs[m]), "p_boot": r4(C.p_boot(obs[m], np.array(star[k][m]))),
                        "ci90": [r4(np.quantile(star[k][m], 0.05)), r4(np.quantile(star[k][m], 0.95))]}
                    for m in obs}

    # DCA rules: re-run on each resampled path, padded to equal length (padding days: no return, no buy, NaN)
    Lmax = max(len(ix) for ix in blocks)
    dca_tested = ["v2_scaled_dca", "v3_floor_dca"]
    dstar = {k: {"logratio_vs_plain": [], "sharpe_vs_plain": []} for k in dca_tested + ["v3_alt_X_1.0",
                                                                                     "v3_alt_X_1.2"]}
    for c0 in range(0, nb, CHUNK):
        bl = blocks[c0:c0 + CHUNK]
        n = len(bl)
        RB, RC, MP = np.zeros((n, Lmax)), np.zeros((n, Lmax)), np.full((n, Lmax), np.nan)
        valid = np.zeros((n, Lmax), dtype=bool)
        BUY = np.zeros((n, Lmax), dtype=bool)
        for i, ix in enumerate(bl):
            L = len(ix)
            RB[i, :L], RC[i, :L], MP[i, :L], valid[i, :L] = rb[ix], rc[ix], mp[ix], True
            BUY[i, :L] = C.buy_mask(L)
        Vq, _, Fq = C.dca(RB, RC, BUY, np.full((n, Lmax), C.DCA_AMOUNT), C.DCA_AMOUNT)
        wq = C.twr(Vq, Fq)
        wq[~valid] = np.nan
        rcq = np.where(valid, RC, np.nan)
        endq = np.array([Vq[i, len(bl[i]) - 1] for i in range(n)])
        shq = C.sharpe(wq, rcq, axis=1)
        for k in dstar:
            kind, X = dca_runs[k]
            Vk, _, Fk = C.dca(RB, RC, BUY, C.dca_targets(kind, MP, X=X), C.DCA_AMOUNT)
            wk = C.twr(Vk, Fk)
            wk[~valid] = np.nan
            endk = np.array([Vk[i, len(bl[i]) - 1] for i in range(n)])
            dstar[k]["logratio_vs_plain"] += list(np.log(endk / endq))
            dstar[k]["sharpe_vs_plain"] += list(C.sharpe(wk, rcq, axis=1) - shq)
    for k in dstar:
        obs = {"logratio_vs_plain": np.log(raw[k][0] / raw["plain_dca"][0]),
               "sharpe_vs_plain": raw[k][1] - raw["plain_dca"][1]}
        tests[k] = {m: {"diff": r4(obs[m]), "p_boot": r4(C.p_boot(obs[m], np.array(dstar[k][m]))),
                        "ci90": [r4(np.nanquantile(dstar[k][m], 0.05)), r4(np.nanquantile(dstar[k][m], 0.95))]}
                    for m in obs}

    # ---- random timing, 10,000 draws
    rng = np.random.default_rng(FZ["random_timing"]["seed"])
    for k in lump_tested + lump_shown:
        pp = rule_p[k]
        cg, sh = [], []
        for c0 in range(0, nr, CHUNK):
            R = C.random_binary(rng, pp, min(CHUNK, nr - c0)).astype(float)
            rr = C.lump_returns(R, rb, rc)
            cg += list(C.cagr(rr, axis=1))
            sh += list(C.sharpe(rr, rc, axis=1))
        tests[k]["random"] = {"p_cagr": r4(C.p_rand(C.cagr(rule_r[k]), cg)),
                              "p_sharpe": r4(C.p_rand(C.sharpe(rule_r[k], rc), sh)),
                              "median_cagr": r4(np.median(cg)), "median_sharpe": r4(np.nanmedian(sh)),
                              "spells": len(C.spells(list(pp.astype(int))))}
    b = C.buy_mask(T)
    for k in dstar:
        kind, X = dca_runs[k]
        tg_w = C.dca_targets(kind, mp, X=X)[b]
        ev, sh = [], []
        for c0 in range(0, nr, CHUNK):
            n = min(CHUNK, nr - c0)
            if kind == "scaled":
                Wm = C.random_levels(rng, tg_w / C.DCA_AMOUNT, n) * C.DCA_AMOUNT
            else:
                Wm = np.where(C.random_binary(rng, np.isinf(tg_w).astype(int), n) == 1, np.inf, 0.0)
            TG = np.zeros((n, T))
            TG[:, b] = Wm
            V, _, F = C.dca(np.broadcast_to(rb, (n, T)), np.broadcast_to(rc, (n, T)), b, TG, C.DCA_AMOUNT)
            ev += list(V[:, -1])
            sh += list(C.sharpe(C.twr(V, F), rc, axis=1))
        tests[k]["random"] = {"p_end_value": r4(C.p_rand(raw[k][0], ev)),
                              "p_sharpe": r4(C.p_rand(raw[k][1], sh)),
                              "median_end_value": r4(np.median(ev)), "median_sharpe": r4(np.nanmedian(sh)),
                              "spells": len(C.spells(list(tg_w)))}

    # ---- verdicts
    a = FZ["alpha_each"]
    for k in lump_tested + dca_tested:
        t = tests[k]
        if k in lump_tested:
            boot = [t[m]["diff"] > 0 and t[m]["p_boot"] < a for m in
                    ["cagr_vs_hold", "sharpe_vs_hold", "cagr_vs_dca", "sharpe_vs_dca"]]
            rnd = [t["random"]["p_cagr"] < a, t["random"]["p_sharpe"] < a]
        else:
            boot = [t[m]["diff"] > 0 and t[m]["p_boot"] < a for m in ["logratio_vs_plain", "sharpe_vs_plain"]]
            rnd = [t["random"]["p_end_value"] < a, t["random"]["p_sharpe"] < a]
        t["passes"] = bool(all(boot) and all(rnd))
    res["tests"] = tests
    res["verdict_count"] = {"passed": sum(tests[k]["passes"] for k in lump_tested + dca_tested), "k": 5}

    # ---- descriptive: cycles, fit period, signals at tops and bottoms, SOL
    res["cycles"] = cycles(sg, cal, rb_all, rc_all, mvrv_prev_all, pos_all, d_end)
    res["fit_period_in_sample"] = window_compare(cal, rb_all, rc_all, mvrv_prev_all, pos_all,
                                                 pd.Timestamp("2010-12-31"), C.FIT_END)
    res["signals_at_turns"] = turns(sg, d_end)
    if not dry:
        sol = C.load_cm("sol")["PriceUSD"].reindex(cal).loc[:d_end]
        rs = sol.pct_change()[sc].values
        rs_full = C.lump_returns(np.ones(T), rs, rc)
        res["sol"] = {"cagr": r4(C.cagr(rs_full)), "end_value": r4(C.LUMP * np.prod(1 + rs_full)),
                      "max_dd": r4(C.max_dd(np.concatenate([[1], np.cumprod(1 + rs_full)]))),
                      "staked_5pct_cagr_approx": r4((1 + C.cagr(rs_full)) * 1.05 - 1),
                      "staked_5pct_end_value_approx": r4(C.LUMP * np.prod(1 + rs_full) * 1.05 ** (T / 365))}
        # best days: how much of holding's gain sat in a few days (context)
        srt = np.sort(rb)[::-1]
        res["btc_best_days"] = {str(n): r4(np.expm1((np.sum(np.log1p(rb)) - np.sum(np.log1p(srt[:n]))) * 365 / T))
                                for n in [5, 10, 20]}
    res["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w") as f:
        json.dump(res, f, indent=1)
    print(f"wrote {out_path} in {res['seconds']} s; passed {res['verdict_count']}")


def window_compare(cal, rb_all, rc_all, mp_all, pos_all, start, end):
    w = (cal > start) & (cal <= end)
    if w.sum() < 30:
        return None
    dates = cal[w]
    rb, rc, mp = rb_all[w].values, rc_all[w].values, mp_all[w].values
    T = len(rb)
    out = {"period": [str(dates[0].date()), str(dates[-1].date())]}
    out["hold_btc"] = lump_stats(C.lump_returns(np.ones(T), rb, rc), rc, np.ones(T), dates)
    dr, frac = lump_dca(rb, rc)
    out["dca_same_money"] = lump_stats(dr, rc, frac, dates, trades=int(C.buy_mask(T).sum()))
    for k in ["v1_mvrv_bands", "v1_alt_sell_3.7", "v4_puell_bands", "v5_halving"]:
        pp = pos_all[k][w].values.astype(float)
        out[k] = lump_stats(C.lump_returns(pp, rb, rc), rc, pp, dates)
    Vp, BVp, Fp = run_dca("plain", rb, rc, mp)
    out["plain_dca"] = dca_stats(Vp, BVp, Fp, rc)
    for k, kind, X in [("v2_scaled_dca", "scaled", None), ("v3_floor_dca", "floor", X3)]:
        V, BV, F = run_dca(kind, rb, rc, mp, X=X)
        out[k] = dca_stats(V, BV, F, rc)
    return out


def cycles(sg, cal, rb_all, rc_all, mp_all, pos_all, d_end):
    out = {}
    for name, a, b in C.CYCLES:
        a, b = pd.Timestamp(a), min(pd.Timestamp(b), d_end)
        if a >= d_end:
            continue
        out[name] = window_compare(cal, rb_all, rc_all, mp_all, pos_all, a, b)
    return out


def turns(sg, d_end):
    """Each cycle's top (highest close from the halving to 24 months after; C0: before the first halving) and
    bottom (lowest close from that top to the next halving, or to the end), with every signal on those days;
    plus each cycle's highest and lowest MVRV, Z-score and Puell, and the days beyond the quoted levels."""
    p = sg["price"]
    out = {}
    bounds = [(pd.Timestamp("2010-07-18"), C.HALVINGS[0])] + [
        (h, C.HALVINGS[i + 1] if i + 1 < len(C.HALVINGS) else d_end) for i, h in enumerate(C.HALVINGS)]
    for i, (a, b) in enumerate(bounds):
        if a >= d_end:
            continue
        b = min(b, d_end)
        top_win = p.loc[a:b] if i == 0 else p.loc[a:min(a + pd.DateOffset(months=24), d_end)]
        top = top_win.idxmax()
        bot = p.loc[top:b].idxmin()
        # C0's extremes and level counts from 2011 on: in 2010 the realized cap is tiny (MVRV starts near 146)
        cyc = sg.loc[max(a, pd.Timestamp("2011-01-01")):b]

        def at(d):
            row = sg.loc[d]
            return {"date": str(d.date()), "price": r4(row["price"]), "mvrv": r4(row["mvrv"]),
                    "z": r4(row["z"]), "nupl": r4(row["nupl"]), "puell": r4(row["puell"]),
                    "realized_price": r4(row["rp"])}
        ext = {}
        for c in ["mvrv", "z", "puell"]:
            s = cyc[c].dropna()
            if len(s):
                ext[c] = {"max": r4(s.max()), "max_date": str(s.idxmax().date()),
                          "min": r4(s.min()), "min_date": str(s.idxmin().date())}
        levels = {"mvrv_ge_3.5": int((cyc["mvrv"] >= 3.5).sum()), "mvrv_ge_3.7": int((cyc["mvrv"] >= 3.7).sum()),
                  "nupl_ge_0.75": int((cyc["nupl"] >= 0.75).sum()), "z_ge_7": int((cyc["z"] >= 7).sum()),
                  "puell_ge_4": int((cyc["puell"] >= 4).sum()), "mvrv_lt_1": int((cyc["mvrv"] < 1).sum()),
                  "mvrv_lt_1.1": int((cyc["mvrv"] < 1.1).sum()), "puell_lt_0.5": int((cyc["puell"] < 0.5).sum()),
                  "days": len(cyc)}
        out[f"C{i}"] = {"span": [str(a.date()), str(b.date())], "top": at(top), "bottom": at(bot),
                        "extremes": ext, "days_beyond_quoted_levels": levels}
    return out


if __name__ == "__main__":
    np.seterr(all="ignore")
    main(dry="--dry" in sys.argv)
