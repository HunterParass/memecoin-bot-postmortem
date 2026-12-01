"""The study (PLAN.md sections 4-10).

  python -I study.py --period fit       fit years: the decile relation by year, all 12 variants -> results_fit.json
  python -I study.py --freeze           the fit years' picks for T3-T5 -> frozen.json (commit before scoring)
  python -I study.py --period scored    scored years, once: the five tests, nulls, bar, all variants
  python -I study.py --context          context only: one-day delay, double costs, T2 on Mondays, comparisons
"""
import json
import sys
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import FIT_END, HERE, PERP_FEE, SPOT_FEE, START, slippage  # noqa: E402
from engine import (  # noqa: E402
    block_bootstrap,
    run_long,
    run_longshort,
    run_random_long,
    summary,
    swaps_of,
)
from prepare import DAY0, derived, load_panel  # noqa: E402

LS = (1, 3, 7)
FAMILIES = ("lo", "ls", "vs", "t30")
TESTS = {"T1": ("lo", 1), "T2": ("lo", 7)}  # T3-T5 come from frozen.json
SIMS = 1000
ALPHA = 0.05 / 5
SEED = 20261201


def idx_of(day):
    return (day - DAY0).days


# decision close date c = candle open date + 1 day: candle index of the first decision close
T0_FIT = idx_of(START - timedelta(days=1))
T1_FIT = idx_of(FIT_END - timedelta(days=1))
T0_SC = T1_FIT
T1_SC = idx_of(date(2026, 11, 30))


def vec_slip(med, forced=False):
    f = np.vectorize(lambda v: slippage(v, forced))
    return f(med)


class Data:
    def __init__(self):
        z = np.load(derived() / "univ.npz")
        self.P, self.R, self.med, self.seg = z["P"], z["R"], z["med"], z["seg"]
        self.top, self.top30, self.has = z["top"], z["top30"], z["has"]
        _, _, _, self.syms, self.bases = load_panel()
        self.T, self.n = self.P.shape
        self.btc = self.bases.index("BTC")
        self.sol = self.bases.index("SOL")
        slip = vec_slip(self.med)
        slip_f = vec_slip(self.med, True)
        self.cost_spot = SPOT_FEE + slip
        self.cost_spot_f = SPOT_FEE + slip_f
        self.cost_perp_fit = PERP_FEE + slip
        self.cost_perp_fit_f = PERP_FEE + slip_f
        self.past = {L: self._past(L) for L in LS}
        vol = self._vol30()
        with np.errstate(invalid="ignore", divide="ignore"):
            self.z = {L: np.log1p(self.past[L]) / (vol * np.sqrt(L)) for L in LS}

    def _past(self, L):
        out = np.full((self.T, self.n), np.nan)
        same = (self.seg[L:] == self.seg[:-L]) & (self.seg[L:] >= 0)
        with np.errstate(invalid="ignore", divide="ignore"):
            r = self.P[L:] / self.P[:-L] - 1
        out[L:] = np.where(same, r, np.nan)
        return out

    def _vol30(self):
        """Std of the last 30 daily log returns (candle to candle in the same segment), at least 20 of them."""
        lr = np.full((self.T, self.n), np.nan)
        same = (self.seg[1:] == self.seg[:-1]) & self.has[1:] & self.has[:-1]
        with np.errstate(invalid="ignore", divide="ignore"):
            x = np.log(self.P[1:] / self.P[:-1])
        lr[1:] = np.where(same, x, np.nan)
        v = np.nan_to_num(lr)
        c = (~np.isnan(lr)).astype(float)
        cs = np.cumsum(np.vstack([np.zeros((1, self.n)), v]), 0)
        cs2 = np.cumsum(np.vstack([np.zeros((1, self.n)), v * v]), 0)
        cc = np.cumsum(np.vstack([np.zeros((1, self.n)), c]), 0)
        out = np.full((self.T, self.n), np.nan)
        for d in range(29, self.T):
            k = cc[d + 1] - cc[d - 29]
            s = cs[d + 1] - cs[d - 29]
            s2 = cs2[d + 1] - cs2[d - 29]
            with np.errstate(invalid="ignore", divide="ignore"):
                var = (s2 - s * s / k) / (k - 1)
            out[d] = np.where(k >= 20, np.sqrt(np.maximum(var, 0)), np.nan)
        return out


def deciles(signal, univ):
    """Bottom and top decile masks (round(n/10), at least 3), and the pool (universe coins with a signal)."""
    T, n = signal.shape
    bot = np.zeros((T, n), bool)
    topm = np.zeros((T, n), bool)
    pool = univ & np.isfinite(signal)
    for d in range(T):
        idx = np.flatnonzero(pool[d])
        m = len(idx)
        if m < 10:
            continue
        k = max(3, int(np.floor(m / 10 + 0.5)))
        order = idx[np.argsort(signal[d, idx], kind="stable")]
        bot[d, order[:k]] = True
        topm[d, order[-k:]] = True
    return bot, topm, pool


def variant_inputs(D, fam, L):
    sig = D.z[L] if fam == "vs" else D.past[L]
    univ = D.top30 if fam == "t30" else D.top
    return sig, univ


def mondays(t0):
    return lambda t: [0] if (DAY0 + timedelta(days=t)).weekday() == 6 else []  # candle Sunday: close Monday 00:00


def basket(D, univ, t0, t1, cost, cost_f, gross=False):
    c = cost * 0 if gross else cost
    cf = cost_f * 0 if gross else cost_f
    return run_long(lambda t: univ[t], 1, D.R, D.has, c, cf, t0, t1, schedule=mondays(t0))


def hold(D, i, t0, t1):
    lr = np.log1p(D.R[t0:t1, i])
    lr[0] += np.log(1 - D.cost_spot[t0, i])
    return lr


def yearly_table(log, t0):
    out = defaultdict(float)
    for k, x in enumerate(log):
        out[(DAY0 + timedelta(days=t0 + k + 1)).year] += x
    return {y: float(np.expm1(v)) for y, v in sorted(out.items())}


def stats(res, t0):
    s = summary(res["log"] if res["log"].ndim == 1 else res["log"][0])
    for k in ("cost", "turnover", "funding"):
        if k in res:
            v = res[k] if res[k].ndim == 1 else res[k][0]
            s[f"{k}_per_day"] = float(np.mean(v))
            s[f"{k}_per_year"] = float(np.mean(v) * 365)
    if "held" in res:
        s["coins_held_median"] = float(np.median(res["held"]))
    s["by_year"] = yearly_table(res["log"] if res["log"].ndim == 1 else res["log"][0], t0)
    return s


def run_variant(D, fam, L, t0, t1, perp=None, gross=False, delay=0, cost_mult=1.0, monday=False):
    sig, univ = variant_inputs(D, fam, L)
    if fam == "ls" and perp is not None:
        univ = univ & perp["ok"]
    bot, topm, pool = deciles(sig, univ)
    if delay:
        bot = np.vstack([np.zeros((delay, D.n), bool), bot[:-delay]]) & D.has
        topm = np.vstack([np.zeros((delay, D.n), bool), topm[:-delay]]) & D.has
    H = L
    if fam == "ls":
        if perp is None:
            R, F, tr, c, cf = D.R, np.zeros_like(D.R), D.has, D.cost_perp_fit, D.cost_perp_fit_f
        else:
            R, F, tr, c, cf = perp["R"], perp["F"], perp["has"], perp["cost"], perp["cost_f"]
        if gross:
            c, cf, F = c * 0, cf * 0, F * 0
        c, cf = c * cost_mult, cf * cost_mult
        res = run_longshort(lambda t: bot[t], lambda t: topm[t], H, R, F, tr, c, cf, t0, t1)
        return res, (bot, topm, pool)
    c, cf = (D.cost_spot * 0, D.cost_spot_f * 0) if gross else (D.cost_spot, D.cost_spot_f)
    c, cf = c * cost_mult, cf * cost_mult
    if monday:
        res = run_long(lambda t: bot[t], 1, D.R, D.has, c, cf, t0, t1, schedule=mondays(t0))
    else:
        res = run_long(lambda t: bot[t], H, D.R, D.has, c, cf, t0, t1)
    return res, (bot, topm, pool)


def decile_relation(D, fam, L, t0, t1):
    """Average next-L-day return of each decile minus the universe average, by year; bottom-minus-top spread."""
    sig, univ = variant_inputs(D, fam, L)
    pool = univ & np.isfinite(sig)
    G = np.log1p(D.R)
    cg = np.vstack([np.zeros((1, D.n)), np.cumsum(G, 0)])
    rows = defaultdict(list)
    spread = []
    for d in range(t0, t1 - L + 1):
        idx = np.flatnonzero(pool[d])
        m = len(idx)
        if m < 10:
            continue
        fwd = np.expm1(cg[d + L, idx] - cg[d, idx])
        ranks = np.argsort(np.argsort(sig[d, idx], kind="stable"), kind="stable")
        dec = (ranks * 10) // m
        avg = fwd.mean()
        rel = np.array([fwd[dec == k].mean() - avg for k in range(10)])
        y = (DAY0 + timedelta(days=d + 1)).year
        rows[y].append(rel)
        spread.append(rel[0] - rel[9])
    by_year = {y: [float(x) for x in np.mean(v, 0)] for y, v in sorted(rows.items())}
    allm = np.mean([r for v in rows.values() for r in v], 0)
    sp = np.array(spread)
    p, unc, _ = block_bootstrap(sp)
    p_mom, _, _ = block_bootstrap(-sp)
    return {"by_year": by_year, "all": [float(x) for x in allm],
            "spread_bottom_minus_top_by_year": {y: float(np.mean(v, 0)[0] - np.mean(v, 0)[9]) for y, v in rows.items()},
            "spread_mean": float(sp.mean()), "p_reversal": p, "p_momentum": p_mom, "days": len(sp)}


def compare(a, b):
    p, unc, _ = block_bootstrap(np.asarray(a) - np.asarray(b))
    return {"p": p, "uncentred_not_ahead": unc, "diff_per_year": float(np.mean(np.asarray(a) - np.asarray(b)) * 365)}


def tbill_log(t0, t1):
    import csv

    from common import scratch
    rates = {}
    for y in range(2019, 2027):
        f = scratch() / "treasury" / f"bills-{y}.csv"
        if not f.exists():
            continue
        rd = csv.DictReader(open(f, encoding="utf-8"))
        key = next(k for k in rd.fieldnames if "13 WEEKS COUPON" in k.upper())
        for r in rd:
            mm, dd, yy = r["Date"].split("/")
            if r[key]:
                rates[date(int(yy), int(mm), int(dd))] = float(r[key]) / 100
    out = []
    last = None
    for d in range(t0, t1):
        day = DAY0 + timedelta(days=d + 1)
        for back in range(0, 10):
            if day - timedelta(days=back) in rates:
                last = rates[day - timedelta(days=back)]
                break
        out.append(np.log1p(last / 365))
    return np.array(out)


def period_bounds(period):
    return (T0_FIT, T1_FIT) if period == "fit" else (T0_SC, T1_SC)


def cmd_fit():
    D = Data()
    t0, t1 = period_bounds("fit")
    out = {"period": [str(DAY0 + timedelta(days=t0 + 1)), str(DAY0 + timedelta(days=t1 + 1))], "days": t1 - t0}
    sizes = D.top[t0:t1].sum(1)
    out["universe_size"] = {"min": int(sizes.min()), "median": float(np.median(sizes)), "max": int(sizes.max())}
    out["relation"] = {f"{fam}_L{L}": decile_relation(D, fam, L, t0, t1) for fam in ("lo", "t30", "vs") for L in LS}
    bk = basket(D, D.top, t0, t1, D.cost_spot, D.cost_spot_f)
    bk30 = basket(D, D.top30, t0, t1, D.cost_spot, D.cost_spot_f)
    btc = hold(D, D.btc, t0, t1)
    out["benchmarks"] = {"basket_top100": stats(bk, t0), "basket_top30": stats(bk30, t0),
                         "btc": summary(btc) | {"by_year": yearly_table(btc, t0)}}
    out["variants"] = {}
    for fam in FAMILIES:
        for L in LS:
            res, _ = run_variant(D, fam, L, t0, t1)
            g, _ = run_variant(D, fam, L, t0, t1, gross=True)
            s = stats(res, t0)
            s["gross"] = summary(g["log"] if g["log"].ndim == 1 else g["log"][0])
            s["mean_daily_log"] = float((res["log"] if res["log"].ndim == 1 else res["log"][0]).mean())
            lg = res["log"] if res["log"].ndim == 1 else res["log"][0]
            if fam != "ls":
                s["vs_basket"] = compare(lg, (bk30 if fam == "t30" else bk)["log"])
                s["vs_btc"] = compare(lg, btc)
            out["variants"][f"{fam}_L{L}"] = s
            print(fam, L, round(s["yearly"], 4), round(s["gross"]["yearly"], 4), flush=True)
    (HERE / "results_fit.json").write_text(json.dumps(out, indent=1))


def cmd_freeze():
    fit = json.loads((HERE / "results_fit.json").read_text())
    frozen = {"T1": {"family": "lo", "L": 1}, "T2": {"family": "lo", "L": 7}}
    for t, fam in (("T3", "ls"), ("T4", "vs"), ("T5", "t30")):
        best = max(LS, key=lambda L: fit["variants"][f"{fam}_L{L}"]["mean_daily_log"])
        frozen[t] = {"family": fam, "L": best,
                     "fit_mean_daily_log": {L: fit["variants"][f"{fam}_L{L}"]["mean_daily_log"] for L in LS}}
    frozen["rule"] = "T3-T5: the horizon with the highest mean daily log return after costs on the fit years"
    (HERE / "frozen.json").write_text(json.dumps(frozen, indent=1))
    print(json.dumps(frozen, indent=1))


def perp_inputs(D):
    z = np.load(derived() / "perp.npz")
    close, qvol, has, F = z["close"], z["qvol"], z["has"], z["fund"]
    T, n = close.shape
    # forward-fill perp prices over gaps of up to 7 days; returns never across a longer gap
    P = np.full((T, n), np.nan)
    last = np.full(n, np.nan)
    lastd = np.full(n, -10**9)
    for d in range(T):
        last = np.where(has[d], close[d], last)
        lastd = np.where(has[d], d, lastd)
        P[d] = np.where(d - lastd <= 7, last, np.nan)
    R = np.zeros((T, n))
    with np.errstate(invalid="ignore", divide="ignore"):
        r = P[1:] / P[:-1] - 1
    R[:-1] = np.where(np.isfinite(r), r, 0.0)
    med = np.zeros((T, n))
    for d in range(T):
        lo = max(0, d - 29)
        med[d] = np.median(np.vstack([qvol[lo:d + 1], np.zeros((30 - (d + 1 - lo), n))]), axis=0)
    seven = np.zeros((T, n), bool)
    hc = np.vstack([np.zeros((1, n)), np.cumsum(has, 0)])
    seven[6:] = (hc[7:] - hc[:-7]) >= 7
    ok = has & seven
    return {"R": R, "F": F, "has": has, "ok": ok, "cost": PERP_FEE + vec_slip(med),
            "cost_f": PERP_FEE + vec_slip(med, True), "med": med}


def last_perp_day():
    info = json.loads((HERE / "perp_plan_counts.json").read_text())
    y, m = map(int, info["last_month_with_klines_and_funding"].split("-"))
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return idx_of(nxt - timedelta(days=1))  # candle of the month's last day (closes at the next month's 00:00)


def random_test(D, fam, L, t0, t1, strat_log, sel, perp=None):
    bot, topm, pool = sel
    H = L
    cols = np.flatnonzero(pool[t0:t1].any(0) | bot[t0:t1].any(0))
    sub = lambda a: a[:, cols]  # noqa: E731
    pool_s = sub(pool)
    if fam == "ls":
        swl = swaps_of(lambda t: bot[t, cols], H, t0, t1)
        sws = swaps_of(lambda t: topm[t, cols], H, t0, t1)
        r = run_longshort(None, None, H, sub(perp["R"]), sub(perp["F"]), sub(perp["has"]), sub(perp["cost"]),
                          sub(perp["cost_f"]), t0, t1, S=SIMS, rand=(swl, sws, lambda t: pool_s[t]), seed=SEED)
        logs = r["log"]
    else:
        sw = swaps_of(lambda t: bot[t, cols], H, t0, t1)
        logs = run_random_long(sw, lambda t: pool_s[t], H, sub(D.R), sub(D.has), sub(D.cost_spot),
                               sub(D.cost_spot_f), t0, t1, S=SIMS, seed=SEED)
    fin = logs.sum(1)
    me = float(strat_log.sum())
    return {"p_random": float((1 + np.sum(fin >= me)) / (SIMS + 1)), "share_random_at_least_as_good":
            float(np.mean(fin >= me)), "random_median_usd_2000": float(2000 * np.exp(np.median(fin))),
            "random_p5_p95_usd_2000": [float(2000 * np.exp(np.percentile(fin, 5))),
                                        float(2000 * np.exp(np.percentile(fin, 95)))],
            "vs_random_mean": compare(strat_log, logs.mean(0))}


def cmd_scored():
    D = Data()
    frozen = json.loads((HERE / "frozen.json").read_text())
    t0, t1 = period_bounds("scored")
    t1p = min(t1, last_perp_day())
    perp = perp_inputs(D)
    out = {"period": [str(DAY0 + timedelta(days=t0 + 1)), str(DAY0 + timedelta(days=t1 + 1))], "days": t1 - t0,
           "t3_period": [str(DAY0 + timedelta(days=t0 + 1)), str(DAY0 + timedelta(days=t1p + 1))]}
    sizes = D.top[t0:t1].sum(1)
    out["universe_size"] = {"min": int(sizes.min()), "median": float(np.median(sizes)), "max": int(sizes.max())}
    ps = (D.top[t0:t1p] & perp["ok"][t0:t1p]).sum(1)
    out["perp_universe_size"] = {"min": int(ps.min()), "median": float(np.median(ps)), "max": int(ps.max())}
    bk = basket(D, D.top, t0, t1, D.cost_spot, D.cost_spot_f)
    bk30 = basket(D, D.top30, t0, t1, D.cost_spot, D.cost_spot_f)
    btc = hold(D, D.btc, t0, t1)
    tb = tbill_log(t0, t1)
    out["benchmarks"] = {"basket_top100": stats(bk, t0), "basket_top30": stats(bk30, t0),
                         "basket_top100_gross": summary(basket(D, D.top, t0, t1, D.cost_spot, D.cost_spot_f,
                                                               gross=True)["log"]),
                         "btc": summary(btc) | {"by_year": yearly_table(btc, t0)},
                         "tbills": summary(tb), "btc_t3_period": summary(btc[:t1p - t0]),
                         "basket_top100_t3_period": summary(bk["log"][:t1p - t0]),
                         "tbills_t3_period": summary(tb[:t1p - t0])}
    out["variants"] = {}
    for fam in FAMILIES:
        for L in LS:
            te = t1p if fam == "ls" else t1
            res, sel = run_variant(D, fam, L, t0, te, perp=perp if fam == "ls" else None)
            g, _ = run_variant(D, fam, L, t0, te, perp=perp if fam == "ls" else None, gross=True)
            lg = res["log"] if res["log"].ndim == 1 else res["log"][0]
            s = stats(res, t0)
            s["gross"] = summary(g["log"] if g["log"].ndim == 1 else g["log"][0])
            if fam == "ls":
                s["vs_tbills"] = compare(lg, tb[:te - t0])
                s["vs_btc"] = compare(lg, btc[:te - t0])
                s["vs_basket"] = compare(lg, bk["log"][:te - t0])
            else:
                s["vs_basket"] = compare(lg, (bk30 if fam == "t30" else bk)["log"])
                s["vs_btc"] = compare(lg, btc)
            out["variants"][f"{fam}_L{L}"] = s
            print(fam, L, round(s["yearly"], 4), flush=True)
    out["tests"] = {}
    for t in ("T1", "T2", "T3", "T4", "T5"):
        fam, L = frozen[t]["family"], frozen[t]["L"]
        te = t1p if fam == "ls" else t1
        res, sel = run_variant(D, fam, L, t0, te, perp=perp if fam == "ls" else None)
        lg = res["log"] if res["log"].ndim == 1 else res["log"][0]
        rt = random_test(D, fam, L, t0, te, lg, sel, perp=perp if fam == "ls" else None)
        v = out["variants"][f"{fam}_L{L}"]
        if fam == "ls":
            passed = v["vs_tbills"]["p"] < ALPHA and rt["p_random"] < ALPHA
        else:
            passed = v["vs_basket"]["p"] < ALPHA and v["vs_btc"]["p"] < ALPHA and rt["p_random"] < ALPHA
        out["tests"][t] = {"variant": f"{fam}_L{L}", "random": rt, "passes": bool(passed)}
        print(t, fam, L, rt["p_random"], passed, flush=True)
    out["relation"] = {f"{fam}_L{L}": decile_relation(D, fam, L, t0, t1) for fam in ("lo", "t30", "vs") for L in LS}
    (HERE / "results_scored.json").write_text(json.dumps(out, indent=1))


def cmd_context():
    """Context only (no verdict): one-day delay, double costs, T2 on Mondays; SOL, SPY, T-bills; one continuous
    run 2020-2026 of the long-only tests by calendar year."""
    D = Data()
    frozen = json.loads((HERE / "frozen.json").read_text())
    t0, t1 = period_bounds("scored")
    t1p = min(t1, last_perp_day())
    perp = perp_inputs(D)
    out = {"delay_1_day": {}, "double_costs": {}}
    for t in ("T1", "T2", "T3", "T4", "T5"):
        fam, L = frozen[t]["family"], frozen[t]["L"]
        te = t1p if fam == "ls" else t1
        pp = perp if fam == "ls" else None
        r1, _ = run_variant(D, fam, L, t0, te, perp=pp, delay=1)
        r2, _ = run_variant(D, fam, L, t0, te, perp=pp, cost_mult=2.0)
        out["delay_1_day"][t] = summary(r1["log"] if r1["log"].ndim == 1 else r1["log"][0])
        out["double_costs"][t] = summary(r2["log"] if r2["log"].ndim == 1 else r2["log"][0])
    m, _ = run_variant(D, "lo", 7, t0, t1, monday=True)
    out["T2_mondays_one_cohort"] = stats(m, t0)
    sol = hold(D, D.sol, t0, t1)
    out["sol"] = summary(sol) | {"by_year": yearly_table(sol, t0)}
    out["sol_staked_5pct"] = summary(sol + np.log1p(0.05) / 365)
    out["tbills"] = summary(tbill_log(t0, t1))
    out["spy"] = spy_summary(t0, t1)
    # one continuous run 2020-2026 for the long-only tests (context; calendar years)
    full = {}
    for t in ("T1", "T2", "T4", "T5"):
        fam, L = frozen[t]["family"], frozen[t]["L"]
        r, _ = run_variant(D, fam, L, T0_FIT, t1)
        full[t] = yearly_table(r["log"], T0_FIT)
    full["basket_top100"] = yearly_table(basket(D, D.top, T0_FIT, t1, D.cost_spot, D.cost_spot_f)["log"], T0_FIT)
    full["btc"] = yearly_table(hold(D, D.btc, T0_FIT, t1), T0_FIT)
    out["calendar_years_2020_2026"] = full
    (HERE / "results_context.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "calendar_years_2020_2026"}, indent=0)[:3000])


def spy_summary(t0, t1):
    """SPY total return over the scored period: Nasdaq's daily closes plus stockanalysis.com's dividends, each
    added back on its ex-dividend date (Yahoo refused this network on Dec 1, 2026)."""
    from common import scratch
    d = scratch() / "nasdaq_spy"
    rows = json.loads((d / "history.json").read_text())["data"]["tradesTable"]["rows"]
    divs = defaultdict(float)
    for x in json.loads((d / "dividends.json").read_text())["data"]["history"]:
        divs[date.fromisoformat(x["dt"])] += float(x["amt"].replace("$", ""))
    a, b = DAY0 + timedelta(days=t0 + 1), DAY0 + timedelta(days=t1 + 1)
    pts = []
    for r in rows:
        mm, dd, yy = r["date"].split("/")
        day = date(int(yy), int(mm), int(dd))
        pts.append((day, float(r["close"].replace(",", "")), divs.get(day, 0.0)))
    pts.sort()
    first = max(p for p in pts if p[0] < a)  # last close before the period
    seq = [p for p in pts if a <= p[0] < b]
    tr = 1.0
    prev = first[1]
    for d, c, dv in seq:
        tr *= (c + dv) / prev
        prev = c
    years = (b - a).days / 365.0
    return {"total_return_with_dividends": tr - 1, "yearly": tr ** (1 / years) - 1, "usd_2000": 2000 * tr,
            "from": str(first[0]), "to": str(seq[-1][0])}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:2] == ["--period", "fit"]:
        cmd_fit()
    elif a[:1] == ["--freeze"]:
        cmd_freeze()
    elif a[:2] == ["--period", "scored"]:
        cmd_scored()
    elif a[:1] == ["--context"]:
        cmd_context()
    else:
        raise SystemExit(__doc__)
