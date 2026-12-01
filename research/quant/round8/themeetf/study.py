"""The four tests and the context numbers for one set of launches (fit or scored), PLAN.md sections 4-6."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from core import (  # noqa: E402
    COST_FUND,
    add_months,
    boot_launch_months,
    boot_series,
    calendar_series,
    group_members,
    launches,
    month_range,
    null_draws,
    null_mean_gaps,
    runup,
)

K = 4
ALPHA = 0.05 / K
BORROW = 0.03


def hold_table(P, recs, months, cost=COST_FUND):
    """Per-launch hold results for finished holds: gap = SPY - fund (positive = the fund lost)."""
    out = []
    for r in recs:
        h = P.hold(r["j"], months, cost)
        if h is None:
            continue
        f, s = h
        out.append(dict(r, fund=f, spy=s, gap=s - f))
    return out


def per_launch_test(P, spec, broad, months, lo, hi, n=10000, calendar=None):
    """Per-launch P, null position and calendar-time P for one hold (T1-T3 style)."""
    rows = hold_table(P, spec, months)
    brows = hold_table(P, broad, months)
    if not rows:
        return {"n": 0}
    gaps = np.array([r["gap"] for r in rows])
    p_launch, _ = boot_launch_months(gaps, [r["month"] for r in rows], lo // 100, hi // 100, block=12, n=n)
    bym = {}
    for i, r in enumerate(brows):
        bym.setdefault(r["month"], []).append(i)
    pools = null_draws(rows, bym)
    nm, used = null_mean_gaps(pools, [r["gap"] for r in brows], n=n)
    pos = float(np.mean(nm >= gaps.mean()))
    res = {"n": len(rows), "mean_fund": float(np.mean([r["fund"] for r in rows])),
           "median_fund": float(np.median([r["fund"] for r in rows])),
           "mean_spy": float(np.mean([r["spy"] for r in rows])), "mean_gap": float(gaps.mean()),
           "median_gap": float(np.median(gaps)), "share_beat_spy": float(np.mean(gaps < 0)),
           "p_launch": p_launch, "null_mean_gap": float(nm.mean()), "null_used": used, "null_position": pos,
           "broad_n": len(brows), "broad_mean_gap": float(np.mean([r["gap"] for r in brows])) if brows else None,
           "closed_in_sample": int(sum(r["closed"] for r in rows))}
    if calendar:
        mlo, mhi = calendar
        _, x, cnt = calendar_series(P, spec, months, mlo, mhi)
        pc, _ = boot_series(x, n=n)
        res.update(cal_mean_month=float(x.mean()), cal_p=pc, cal_months=len(x),
                   cal_avg_positions=float(cnt[cnt > 0].mean()) if (cnt > 0).any() else 0.0)
        res["passes"] = bool(res["mean_gap"] > 0 and p_launch < ALPHA and res["cal_mean_month"] > 0 and pc < ALPHA
                             and pos < ALPHA)
    return res


def short_rule(P, spec, broad, mlo, mhi, borrow=BORROW, n=10000, seed=20261201, cost=COST_FUND):
    """T4: short every specialized ETF in months 1-36 after its launch month, long SPY; and its broad-launch null."""
    months, x, cnt = calendar_series(P, spec, 36, mlo, mhi, borrow=borrow, cost=cost)
    pc, _ = boot_series(x, n=n)
    # null: the same portfolio from broad launches drawn by launch month, 10,000 draws, built by matrix sums
    bym = {}
    for i, r in enumerate(broad):
        bym.setdefault(r["month"], []).append(i)
    pools = null_draws(spec, bym)
    pos_m = {m: i for i, m in enumerate(months)}
    C = np.zeros((len(broad), len(months)))
    Opn = np.zeros((len(broad), len(months)))
    for i, r in enumerate(broad):
        ms, fr, sr = P.month_rets(r["j"])
        ms, fr, sr = ms[:36], fr[:36], sr[:36]
        for k, (m, f, s) in enumerate(zip(ms, fr, sr)):
            if m in pos_m:
                c = (cost if k == 0 else 0.0) + (cost if k == len(ms) - 1 else 0.0)
                C[i, pos_m[m]] += (s - f) - c
                Opn[i, pos_m[m]] += 1
    rng = np.random.default_rng(seed)
    use = [p for p in pools if p]
    nm = np.zeros(n)
    for start in range(0, n, 500):
        m_ = min(500, n - start)
        cnt_draw = np.zeros((m_, len(broad)))
        for p in use:
            pick = np.array(p)[rng.integers(0, len(p), size=m_)]
            np.add.at(cnt_draw, (np.arange(m_), pick), 1)
        tot, oc = cnt_draw @ C, cnt_draw @ Opn
        xx = np.where(oc > 0, tot / np.maximum(oc, 1) - borrow / 12, 0.0)
        nm[start:start + m_] = xx.mean(1)
    pos = float(np.mean(nm >= x.mean()))
    wealth = 2000 * np.cumprod(1 + x)
    peak = np.maximum.accumulate(wealth)
    return {"months": len(x), "mean_month": float(x.mean()), "p": pc, "null_mean_month": float(nm.mean()),
            "null_position": pos, "avg_positions": float(cnt[cnt > 0].mean()) if (cnt > 0).any() else 0.0,
            "end_2000": float(wealth[-1]), "worst_fall": float((wealth / peak - 1).min()),
            "passes": bool(x.mean() > 0 and pc < ALPHA and pos < ALPHA), "series": [float(v) for v in x],
            "month_list": months}


def path(P, recs, kmax=60):
    """Event-time mean of (fund value / SPY value) at month-ends 1..kmax after the launch month (finished only)."""
    out = {}
    for k in (1, 3, 6, 12, 24, 36, 48, 60):
        if k > kmax:
            continue
        xs = []
        for r in recs:
            j = r["j"]
            a = P.first[j]
            ends = P.me_idx[P.me_idx >= a]
            if len(ends) <= k:
                continue
            i = ends[k]
            xs.append((P.value_at(j, i) / P.tr[j, a]) / (P.spy[i] / P.spy[a]) - 1)
        if xs:
            out[k] = {"n": len(xs), "mean": float(np.mean(xs)), "median": float(np.median(xs))}
    return out


def evaluate(P, lo, hi, mlo, x_runup=None, n=10000, scored=False):
    """All four tests plus context for launches with first close in [lo, hi]."""
    recs = launches(P, lo, hi)
    spec = [r for r in recs if r["kind"] == "specialized"]
    broad = [r for r in recs if r["kind"] == "broad"]
    members = group_members(P)
    for r in spec:
        r["runup"], r["runup_n"] = runup(P, r, members)
    mhi = int(P.month[-1])
    res = {"launches": {"specialized": len(spec), "broad": len(broad),
                        "thematic": sum(r["why"] == "thematic" for r in spec),
                        "sector": sum(r["why"] == "sector" for r in spec),
                        "closed_spec": sum(r["closed"] for r in spec), "closed_broad": sum(r["closed"] for r in broad)}}
    by_year = {}
    for r in recs:
        y = r["day"] // 10000
        key = r["why"] if r["kind"] == "specialized" else "broad"
        by_year.setdefault(y, {}).setdefault(key, 0)
        by_year[y][key] += 1
    res["by_year"] = by_year
    cal1 = (add_months(mlo, 0), mhi)
    res["T1"] = per_launch_test(P, spec, broad, 12, lo, hi, n=n, calendar=cal1)
    res["T2"] = per_launch_test(P, spec, broad, 36, lo, hi, n=n, calendar=cal1)
    known = [r["runup"] for r in spec if r["runup"] is not None]
    res["runup_known"], res["runup_unknown"] = len(known), len(spec) - len(known)
    if x_runup is None:
        x_runup = float(np.percentile(known, 67)) if known else None
        res["X_fitted"] = x_runup
    hot = [r for r in spec if r["runup"] is not None and r["runup"] >= x_runup]
    res["X"] = x_runup
    hot_months = {r["month"] for r in hot}
    res["T3"] = per_launch_test(P, hot, [b for b in broad], 12, lo, hi, n=n, calendar=cal1)
    res["T3"]["hot_launch_months"] = len(hot_months)
    res["T4"] = short_rule(P, spec, broad, mlo, mhi, n=n)
    # context (no verdict)
    ctx = {}
    for m in (12, 36, 60):
        for name, sub in (("specialized", spec), ("thematic", [r for r in spec if r["why"] == "thematic"]),
                          ("sector", [r for r in spec if r["why"] == "sector"]), ("broad", broad)):
            rows = hold_table(P, sub, m)
            if not rows:
                continue
            g = np.array([r["gap"] for r in rows])
            f = np.array([r["fund"] for r in rows])
            s = np.array([r["spy"] for r in rows])
            ctx[f"{name}_{m}"] = {"n": len(rows), "mean_fund": float(f.mean()), "median_fund": float(np.median(f)),
                                  "mean_spy": float(s.mean()), "mean_gap": float(g.mean()),
                                  "median_gap": float(np.median(g)), "share_beat_spy": float(np.mean(g < 0)),
                                  "dollars_mean": float(2000 * (1 + f.mean())),
                                  "dollars_median": float(2000 * (1 + np.median(f))),
                                  "dollars_spy": float(2000 * (1 + s.mean())),
                                  "share_lost_money": float(np.mean(f < 0)),
                                  "share_lost_half": float(np.mean(f <= -0.5))}
    for m in (12, 36):
        rows = hold_table(P, spec, m, cost=2 * COST_FUND)
        if rows:
            ctx[f"specialized_{m}_cost_x2_gap"] = float(np.mean([r["gap"] for r in rows]))
    for b in (0.005, 0.10):
        t = short_rule(P, spec, broad, mlo, mhi, borrow=b, n=2000)
        ctx[f"T4_borrow_{b}"] = {k: t[k] for k in ("mean_month", "p", "end_2000", "null_position")}
    ctx["path_specialized"] = path(P, spec)
    ctx["path_thematic"] = path(P, [r for r in spec if r["why"] == "thematic"])
    ctx["path_broad"] = path(P, broad)
    res["context"] = ctx
    res["spec_list"] = [{k: r[k] for k in ("sym", "group", "why", "day", "closed", "runup", "runup_n")} for r in spec]
    return res


def months_between(lo, hi):
    return month_range(lo, hi)
