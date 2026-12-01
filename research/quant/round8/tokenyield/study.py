"""Step 6: the five tests, the nulls and the bootstrap (PLAN.md sections 3-9).

  python -I study.py --period fit      # reported only; nothing is tuned on it
  python -I study.py --period scored   # run once, after frozen.json is committed
Writes results_<period>.json, picks_<period>.csv and signals_<period>.csv next to this script.
"""
import argparse
import csv
import json
import sys
from datetime import date, timedelta

import numpy as np
from scipy.stats import rankdata, spearmanr

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE, SCRATCH  # noqa: E402
from engine import (  # noqa: E402
    FEE,
    block_boot_mean_p,
    block_boot_sharpe_p,
    max_drawdown,
    random_picks,
    run_portfolio,
    sharpe,
    slip_of,
    weekly_marks,
)

P = np.load(SCRATCH / "work" / "panel.npz")
META = json.loads((SCRATCH / "work" / "meta.json").read_text())
D0 = date.fromisoformat(META["d0"])
D1 = date.fromisoformat(META["d1"])
C, V, SEG, HR, FEE_HAVE, SUP, MAXS, REDENOM = (P[k] for k in ("C", "V", "SEG", "HR", "FEE_HAVE", "SUP", "MAXS",
                                                              "REDENOM"))
BTC, SOL = P["BTC"], P["SOL"]
NTOK, NDAY = C.shape
SYM = [t["symbol"] for t in META["tokens"]]
SCORED = (date(2024, 12, 1), date(2026, 11, 1))
FIT_END = date(2024, 11, 1)
TESTS = ["T1", "T2", "T3", "T4", "T5"]
N_OF = {"T1": 5, "T2": 10, "T3": 5, "T4": 5, "T5": 5}


def di(d):
    return (d - D0).days


def month_starts(a, b):
    out, d = [], a
    while d <= b:
        out.append(d)
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


# --- per-token helpers -------------------------------------------------------------------------------------------
SEG_START, SEG_END = {}, {}
for k in range(NTOK):
    for s in range(int(SEG[k].max()) + 1):
        idx = np.where(SEG[k] == s)[0]
        SEG_START[(k, s)], SEG_END[(k, s)] = int(idx[0]), int(idx[-1])
FEE_FIRST = np.array([int(np.argmax(FEE_HAVE[k])) if FEE_HAVE[k].any() else 10**9 for k in range(NTOK)])


_last = np.where(~np.isnan(C), np.arange(NDAY)[None, :], -1)
_last = np.maximum.accumulate(_last, axis=1)
CF = np.where(_last >= 0, np.take_along_axis(C, np.maximum(_last, 0), axis=1), np.nan)  # last close so far


def ffill_close(k, i):
    """The close on day i, or the last close before it (callers cap i at the segment's last day)."""
    return CF[k, i]


def med_vol(k, r):
    return float(np.median(V[k, max(0, r - 29):r + 1]))


def pool_at(T):
    """PLAN.md section 3.6, with the trade at the close of day T-1 (index r)."""
    t = di(T)
    r = t - 1
    out = []
    for k in range(NTOK):
        if np.isnan(C[k, r]) or SEG[k, r] < 0:
            continue
        if SEG_START[(k, int(SEG[k, r]))] > r - 89:
            continue
        if SEG_START[(k, int(SEG[k, r]))] < REDENOM[k]:  # Amendment A2: only after the last redenomination
            continue
        if med_vol(k, r) < 1e6:
            continue
        if FEE_FIRST[k] > t - 92 or not FEE_HAVE[k, t - 30:t].any():
            continue
        if not (SUP[k, t - 91] > 0 and SUP[k, r] > 0):
            continue
        out.append(k)
    return out


def signals(T, pool):
    t = di(T)
    r = t - 1
    sig = {}
    for k in pool:
        mcap = C[k, r] * SUP[k, r]
        fdv = C[k, r] * max(MAXS[k] if MAXS[k] == MAXS[k] else 0.0, SUP[k, r])
        h90 = HR[k, t - 92:t - 2].sum()
        h30 = HR[k, t - 32:t - 2].sum()
        s365 = max(t - 367, FEE_FIRST[k])
        h365 = HR[k, s365:t - 2].sum() * 365.0 / (t - 2 - s365)
        s0 = SUP[k, r - 365] if r - 365 >= 0 else np.nan
        if s0 > 0:
            g = SUP[k, r] / s0 - 1
        else:
            f = int(np.argmax(SUP[k] > 0))
            g = (SUP[k, r] / SUP[k, f]) ** (365.0 / (r - f)) - 1
        sig[k] = {"y90": h90 * 365 / 90 / mcap, "y90f": h90 * 365 / 90 / fdv, "y30": h30 * 365 / 30 / mcap,
                  "y365": h365 / mcap, "g": g, "net": g - h365 / mcap, "mcap": mcap, "fdv": fdv}
    return sig


def choose(sig, pool, test, n_override=None):
    n = n_override or N_OF.get(test, 5)
    cap = min(n, max(1, len(pool) // 2))
    order = sorted(pool)  # deterministic tie-break: panel order (alphabetical by pair)
    if test in ("T1", "T2", "T3", "Y30", "Y365"):
        key = {"T1": "y90", "T2": "y90", "T3": "y90f", "Y30": "y30", "Y365": "y365"}[test]
        pos = [k for k in order if sig[k][key] > 0]
        pos.sort(key=lambda k: -sig[k][key])
        return pos[:cap]
    if test == "T4":
        return sorted(order, key=lambda k: sig[k]["net"])[:cap]
    if test == "T5":
        y = rankdata([sig[k]["y90"] for k in order]) / len(order)
        g = rankdata([-sig[k]["g"] for k in order]) / len(order)
        sc = (y + g) / 2
        idx = sorted(range(len(order)), key=lambda i: -sc[i])
        return [order[i] for i in idx[:cap]]
    raise ValueError(test)


def build_months(starts, end_close, lag=0):
    months = []
    for m, T in enumerate(starts):
        r = di(T) - 1 + lag
        rn = (di(starts[m + 1]) - 1 + lag) if m + 1 < len(starts) else end_close
        rn = min(rn, NDAY - 1)
        pool = pool_at(T)
        sig = signals(T, pool)
        rel, sold = {}, {}
        n = rn - r
        for k in pool:
            base = ffill_close(k, r)
            s = int(SEG[k, di(T) - 1])
            e = SEG_END[(k, s)]
            path = np.array([ffill_close(k, min(i, e)) for i in range(r + 1, rn + 1)]) / base
            rel[k] = path
            if e < rn:
                sold[k] = max(0, e - (r + 1))
        slip = {}
        for k in range(NTOK):
            if not np.isnan(ffill_close(k, r)):
                slip[k] = slip_of(med_vol(k, r))
        slip_end = {k: slip_of(med_vol(k, rn)) for k in pool}
        months.append({"T": T, "r": r, "rn": rn, "ndays": n, "pool": pool, "sig": sig, "rel": rel,
                       "sold_at": sold, "slip": slip, "slip_end": slip_end})
    return months


def hold_series(close, r0, r1, side_cost=FEE + 0.0005):
    v = close[r0:r1 + 1] / close[r0] * (1 - side_cost)
    v = np.concatenate([[1.0], v[1:]])
    v[-1] *= (1 - side_cost)
    return v


def stats(vals, start):
    """vals[j] is the value at the close of day start + j (vals[0]: before the first purchase)."""
    days = len(vals) - 1
    wk = weekly_marks(vals)
    lr = np.diff(np.log(wk))
    sr = np.diff(wk) / wk[:-1]
    years = {}
    for y in range(start.year, (start + timedelta(days=days)).year + 1):
        a = max(0, (date(y - 1, 12, 31) - start).days)  # Dec 31's close
        b = min(days, (date(y, 12, 31) - start).days)
        if b > a:
            years[y] = round(float(vals[b] / vals[a] - 1), 4)
    return {"end_value": float(vals[-1]), "dollars_2000": round(2000 * float(vals[-1]), 0),
            "yearly": float(vals[-1] ** (365.0 / days) - 1), "sharpe": sharpe(sr), "max_dd": max_drawdown(vals),
            "weeks": len(lr), "calendar": years}, lr, sr


def compare(lr_a, sr_a, lr_b, sr_b):
    p_ret, d = block_boot_mean_p(lr_a - lr_b)
    p_sh, ds = block_boot_sharpe_p(sr_a, sr_b)
    return {"mean_weekly_log_gap": d, "p_return": p_ret, "sharpe_gap": ds, "p_sharpe": p_sh}


def run(period, nrand):
    if period == "scored":
        starts = month_starts(*SCORED)
        end_close = di(D1)
    else:
        cand = month_starts(date(2019, 4, 1), FIT_END)
        first = None
        for T in cand:
            pool = pool_at(T)
            sig = signals(T, pool)
            if len(pool) >= 10 and sum(sig[k]["y90"] > 0 for k in pool) >= 5:
                first = T
                break
        starts = month_starts(first, FIT_END)
        end_close = di(date(2024, 12, 1)) - 1
    months = build_months(starts, end_close)
    r0 = months[0]["r"]
    res = {"period": period, "first_month": str(starts[0]), "last_month": str(starts[-1]),
           "n_months": len(months), "pool_sizes": [len(m["pool"]) for m in months],
           "positive_y90": [sum(m["sig"][k]["y90"] > 0 for k in m["pool"]) for m in months], "rules": {}}
    btc = hold_series(BTC, r0, end_close)
    sol = hold_series(SOL, r0, end_close)
    s_btc, lr_btc, sr_btc = stats(btc, starts[0] - timedelta(days=1))
    s_sol, _, _ = stats(sol, starts[0] - timedelta(days=1))
    res["BTC"], res["SOL"] = s_btc, s_sol
    basket_picks = [m["pool"] for m in months]
    bv, bcost, bturn = run_portfolio(months, basket_picks)
    s_b, lr_b, sr_b = stats(bv, starts[0] - timedelta(days=1))
    s_b.update({"cost_total": bcost, "turnover": bturn})
    res["basket"] = s_b
    rows_picks = []
    variants = {t: (t, None) for t in TESTS}
    variants.update({"T1_y30": ("Y30", 5), "T1_y365": ("Y365", 5), "T3_top10": ("T3", 10),
                     "T4_top10": ("T4", 10), "T5_top10": ("T5", 10)})
    rng = np.random.default_rng(20261201)
    for name, (test, n) in variants.items():
        picks = [choose(m["sig"], m["pool"], test, n) for m in months]
        vals, cost, turn = run_portfolio(months, picks)
        s, lr, sr = stats(vals, starts[0] - timedelta(days=1))
        s.update({"cost_total": cost, "turnover": turn, "held_mean": float(np.mean([len(p) for p in picks])),
                  "months_short": int(sum(len(p) < (n or N_OF[test]) for p in picks)),
                  "months_cash": int(sum(len(p) == 0 for p in picks))})
        s["vs_btc"] = compare(lr, sr, lr_btc, sr_btc)
        s["vs_basket"] = compare(lr, sr, lr_b, sr_b)
        if name in TESTS:
            for m, p in zip(months, picks):
                rows_picks.append([str(m["T"]), name, " ".join(SYM[k] for k in p)])
            ends, rlr = [], []
            for _ in range(nrand):
                rp = random_picks(months, picks, rng)
                rv, _, _ = run_portfolio(months, rp)
                ends.append(rv[-1])
                rlr.append(np.diff(np.log(weekly_marks(rv))))
            ends = np.array(ends)
            mean_rlr = np.mean(rlr, axis=0)
            p_c, d_c = block_boot_mean_p(lr - mean_rlr)
            s["vs_random"] = {"uncentred_share_at_least_as_good": float(np.mean(ends >= vals[-1])),
                              "random_median_end": float(np.median(ends)), "p_centred": p_c,
                              "mean_weekly_log_gap": d_c}
            # robustness (context): double costs; generous income (trading one day later is below)
            s["double_costs_end"] = float(run_portfolio(months, picks, cost_mult=2.0)[0][-1])
            inc = [{k: max(0.0, m["sig"][k]["y90"]) * m["ndays"] / 365.0 for k in p} for m, p in zip(months, picks)]
            s["generous_income_end"] = float(run_portfolio(months, picks, income=inc)[0][-1])
            p_ok = (s["vs_btc"]["p_return"] < 0.01 and s["vs_btc"]["p_sharpe"] < 0.01
                    and s["vs_basket"]["p_return"] < 0.01 and s["vs_basket"]["p_sharpe"] < 0.01
                    and s["vs_random"]["uncentred_share_at_least_as_good"] < 0.01 and p_c < 0.01)
            s["passes"] = bool(p_ok)
        res["rules"][name] = s
    # trade one day later (context): same picks, prices one close later
    ml = build_months(starts, end_close, lag=1)
    res["lag1_end"] = {}
    for t in TESTS:
        picks = [[k for k in choose(m["sig"], m["pool"], t) if k in ml[i]["rel"]] for i, m in enumerate(months)]
        res["lag1_end"][t] = float(run_portfolio(ml, picks)[0][-1])
    # the factor's spread (context): top 5 by 90-day yield minus the pool's zero-yield tokens; rank correlation
    spread = []
    for m in months:
        top = choose(m["sig"], m["pool"], "T1")
        zero = [k for k in m["pool"] if m["sig"][k]["y90"] <= 0]
        ret = {k: (m["rel"][k][m["sold_at"][k]] if k in m["sold_at"] else m["rel"][k][-1]) - 1 for k in m["pool"]}
        rt = float(np.mean([ret[k] for k in top])) if top else np.nan
        rz = float(np.mean([ret[k] for k in zero])) if zero else np.nan
        ic = spearmanr([m["sig"][k]["y90"] for k in m["pool"]], [ret[k] for k in m["pool"]])[0] \
            if len(m["pool"]) > 3 else np.nan
        spread.append({"month": str(m["T"]), "top5": rt, "zero_yield": rz, "spread": rt - rz,
                       "ic": float(ic), "n_pool": len(m["pool"]), "n_zero": len(zero)})
    sp = np.array([s["spread"] for s in spread], float)
    ic = np.array([s["ic"] for s in spread], float)
    res["spread"] = {"months": spread, "mean_spread": float(np.nanmean(sp)),
                     "share_positive": float(np.nanmean(sp[~np.isnan(sp)] > 0)),
                     "mean_ic": float(np.nanmean(ic)), "share_ic_positive": float(np.nanmean(ic[~np.isnan(ic)] > 0))}
    # signals table with each token's month return (gross), for the yield table and the factor charts
    rows_sig = []
    for m in months:
        for k in m["pool"]:
            s = m["sig"][k]
            ret = (m["rel"][k][m["sold_at"][k]] if k in m["sold_at"] else m["rel"][k][-1]) - 1
            rows_sig.append([str(m["T"]), SYM[k]] + [round(float(s[x]), 6) for x in
                                                    ("y90", "y90f", "y30", "y365", "g", "net")]
                            + [round(float(s["mcap"]) / 1e6, 1), round(float(ret), 4)])
    with open(HERE / f"signals_{period}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["month", "symbol", "y90", "y90_fdv", "y30", "y365", "supply_growth", "net_supply_growth",
                    "mcap_musd", "next_month_return_gross"])
        w.writerows(rows_sig)
    with open(HERE / f"picks_{period}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["month", "test", "held"])
        w.writerows(rows_picks)
    (HERE / f"results_{period}.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({k: res["rules"][k]["end_value"] for k in res["rules"]}, indent=0))
    print("basket", res["basket"]["end_value"], "BTC", res["BTC"]["end_value"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", choices=["fit", "scored"], required=True)
    ap.add_argument("--nrand", type=int, default=1000)
    a = ap.parse_args()
    run(a.period, a.nrand)
