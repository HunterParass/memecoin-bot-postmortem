"""The five frozen tests, their nulls and the bootstrap (PLAN.md sections 5-9).

  python -I study.py --load              parse the downloads into cached panels (scratch)
  python -I study.py --period fit        fit listings: every option, written to results_fit.json
  python -I study.py --freeze            picks the hold for tests 3-5 from results_fit.json -> frozen.json
  python -I study.py --period score      scored listings, once, with frozen.json -> results_scored.json
  python -I study.py --paths             the average 60-day path of new listings (spot and perp; context)
"""
import argparse
import csv
import glob
import json
import pickle
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import FUNDING_LAST_DAY, HERE, MMR, SCRATCH, slippage  # noqa: E402
from engine import Perp, short_trade, week_slice  # noqa: E402
from prepare import load_perp, load_spot  # noqa: E402

WORK = SCRATCH / "work"
SEED = 20261130
B = 10_000
EXCLUDED_FROM_SUPPLY = {"burned"}  # DefiLlama section category left out of supply (as in round 7)


# ---------------------------------------------------------------- loading
def cmd_load():
    ent = [r for r in csv.DictReader(open(HERE / "listings_entry.csv", encoding="utf-8")) if r["perp"]]
    lp = {}
    for s in sorted({r["perp"] for r in ent}):
        k, fu = load_perp(SCRATCH / "um_listing", s)
        if k is not None:
            lp[s] = (k, fu)
    npp = {}
    for s in sorted({p.rsplit("-1d-", 1)[0] for p in
                     (x.split("/")[-1] for x in glob.glob(str(SCRATCH / "um_null" / "*-1d-*.zip")))}):
        k, fu = load_perp(SCRATCH / "um_null", s)
        if k is not None:
            npp[s] = (k, fu)
    pickle.dump({"listing": lp, "null": npp}, open(WORK / "perps.pkl", "wb"))
    print(len(lp), "listing perps,", len(npp), "null perps")


def tbill_daily():
    """Daily T-bill rate (13-week coupon equivalent, %, last published value), indexed by date."""
    vals = {}
    for f in sorted((SCRATCH / "treasury").glob("bills-*.csv")):
        df = pd.read_csv(f)
        col = [c for c in df.columns if "13" in c and "COUPON" in c.upper()][0]
        for d, v in zip(pd.to_datetime(df["Date"]).dt.date, pd.to_numeric(df[col], errors="coerce")):
            if v == v:
                vals[d] = v
    s = pd.Series(vals).sort_index()
    idx = [date(2019, 1, 1) + timedelta(days=i) for i in range((date(2026, 12, 31) - date(2019, 1, 1)).days)]
    s = s.reindex(s.index.union(idx)).ffill().shift(1)  # the rate known the day before
    return s.reindex(idx)


def tbill_return(tb, a: date, b: date):
    """Simple T-bill return over the calendar days after a, up to and including b."""
    if b <= a:
        return 0.0
    days = [a + timedelta(days=i) for i in range(1, (b - a).days + 1)]
    return float(np.nansum(tb.reindex(days).to_numpy()) / 100 / 365)


# ---------------------------------------------------------------- unlocks (variant 3)
def supply_series(d):
    """Daily total unlocked supply (sum over documented sections, forward-filled). Same logic as round 7's
    events.py (research/quant/round7/unlocks/events.py), copied here so the two studies stay independent."""
    label_cat = {}
    for cat, labels in (d.get("categories") or {}).items():
        for lab in labels:
            label_cat[lab] = cat
    per_section = []
    for sec in (d.get("documentedData") or {}).get("data", []) or []:
        if label_cat.get(sec.get("label")) in EXCLUDED_FROM_SUPPLY:
            continue
        pts = {}
        for p in sec.get("data", []) or []:
            try:
                pts[datetime.fromtimestamp(int(p["timestamp"]), tz=timezone.utc).date()] = float(p.get("unlocked") or 0)
            except (KeyError, TypeError, ValueError):
                continue
        if pts:
            per_section.append(pts)
    if not per_section:
        return None
    days = sorted(set().union(*[set(p) for p in per_section]))
    vals, last = [], [0.0] * len(per_section)
    for dd in days:
        for i, p in enumerate(per_section):
            if dd in p:
                last[i] = p[dd]
        vals.append(sum(last))
    return pd.Series(vals, index=days)


def unlock_flag(slug, e_day):
    """Variant 3's condition at the entry day: (flag, unlocked share of total, next-365-day unlocks / unlocked)."""
    if not slug:
        return None, None, None
    f = SCRATCH / "llama" / f"{slug}.json"
    if not f.exists():
        return None, None, None
    d = json.loads(f.read_text())
    if not d:
        return None, None, None
    s = supply_series(d)
    if s is None or s.empty:
        return None, None, None

    def at(day):
        sub = s[s.index <= day]
        return float(sub.iloc[-1]) if len(sub) else 0.0

    u0, u1, tot = at(e_day), at(e_day + timedelta(days=365)), float(s.max())
    if u0 <= 0 or tot <= 0:
        return None, None, None  # nothing unlocked yet at E in DefiLlama's model: no usable schedule (Amendments)
    share, ahead = u0 / tot, (u1 - u0) / u0
    return bool(ahead >= 0.5 or share <= 0.2), share, ahead


# ---------------------------------------------------------------- trades
def load_all():
    perps = pickle.load(open(WORK / "perps.pkl", "rb"))
    ent = [r for r in csv.DictReader(open(HERE / "listings_entry.csv", encoding="utf-8"))
           if r["status"].startswith("ok")]
    llama = {r["symbol"]: r["llama_slug"] for r in csv.DictReader(open(HERE / "listings.csv", encoding="utf-8"))}
    draws = json.loads((HERE / "null_draws.json").read_text())
    lobj, nobj = {}, {}
    for s, (k, fu) in perps["listing"].items():
        lobj[s] = (k, fu)
    for s, (k, fu) in perps["null"].items():
        nobj[s] = Perp(k, fu)
    out = []
    for r in ent:
        k, fu = lobj[r["perp"]]
        first = date.fromisoformat(r["perp_first_day"])
        kk = k[k.index >= first]  # the new coin's own run of candles (a reused ticker's old run is dropped)
        r = dict(r)
        r["P"] = Perp(kk, fu, first)
        r["e"] = date.fromisoformat(r["entry_day"])
        r["D"] = date.fromisoformat(r["day"])
        r["slug"] = llama.get(r["symbol"], "")
        r["null_coins"] = draws.get(r["entry_day"][:7], {}).get("coins", [])
        out.append(r)
    return out, nobj


def trade_table(rows, nobj, tb, period, hold, lev=1.0, stop=None, cost_mult=1.0, use_funding=True, with_null=True):
    """Every listing's short (and its 10 null shorts) for one option. Trades must end by Oct 31, 2026."""
    recs, nulls = [], []
    for r in rows:
        if r["period"] != period:
            continue
        if r["e"] + timedelta(days=hold) > FUNDING_LAST_DAY:
            continue
        t = short_trade(r["P"], r["e"], hold, lev, stop, cost_mult, use_funding)
        if t is None:
            continue
        t.update({"symbol": r["symbol"], "base": r["base"], "day": r["day"], "entry_day": r["entry_day"],
                  "when": r["when"], "month": r["day"][:7], "tbill": tbill_return(tb, r["e"], t["exit_day"])})
        recs.append(t)
        row = []
        if with_null:
            for c in r["null_coins"][:10]:
                p = nobj.get(c)
                nt = short_trade(p, r["e"], hold, lev, stop, cost_mult, use_funding, aged=True) if p else None
                row.append(np.nan if nt is None else nt["ret"])
        nulls.append(row + [np.nan] * (10 - len(row)))
    return recs, np.array(nulls, float).reshape(len(recs), 10)


# ---------------------------------------------------------------- statistics
def month_boot_p(vals, months, seed=SEED):
    """One-sided P that the mean is <= 0: block bootstrap over months, centred (PLAN.md section 7)."""
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return None
    labs = sorted(set(months))
    idx = {m: i for i, m in enumerate(labs)}
    g = np.array([idx[m] for m in months])
    S = np.bincount(g, weights=vals, minlength=len(labs))
    N = np.bincount(g, minlength=len(labs)).astype(float)
    obs = vals.mean()
    rng = np.random.default_rng(seed)
    draw = rng.integers(0, len(labs), size=(B, len(labs)))
    bm = S[draw].sum(1) / N[draw].sum(1)
    return float(np.mean(bm - obs >= obs))


def uncentred(obs_mean, null_mat, seed=SEED + 1):
    """Share of random paths (one available null coin per trade) whose mean is at least the observed mean."""
    rng = np.random.default_rng(seed)
    ok = ~np.isnan(null_mat)
    keep = ok.any(1)
    m, okm = null_mat[keep], ok[keep]
    if len(m) == 0:
        return None
    # draw a random available column per row
    u = rng.random((B, len(m))) * okm.sum(1)
    cum = np.cumsum(okm, 1)
    pick = (u[:, :, None] < cum[None, :, :]).argmax(2)
    vals = np.take_along_axis(np.broadcast_to(np.nan_to_num(m), (B,) + m.shape), pick[:, :, None], 2)[:, :, 0]
    return float(np.mean(vals.mean(1) >= obs_mean))


def one_at_a_time(recs, start=2000.0):
    """$2,000 in one short at a time: take the next trade only when none is open (by entry day)."""
    v, busy_until, n = start, None, 0
    for t in sorted(recs, key=lambda x: x["entry_day"]):
        e = date.fromisoformat(t["entry_day"])
        if busy_until is not None and e < busy_until:
            continue
        v *= 1 + t["ret"]
        busy_until = t["exit_day"]
        n += 1
    return v, n


def summarize(recs, nulls, n_months, k_tests=5):
    if not recs:
        return {"trades": 0}
    r = np.array([t["ret"] for t in recs])
    tbr = np.array([t["tbill"] for t in recs])
    months = [t["month"] for t in recs]
    nm = np.nanmean(nulls, 1) if nulls.size else np.full(len(r), np.nan)
    has_null = ~np.isnan(nm)
    diff = (r - nm)[has_null]
    fund = np.array([t["funding"] for t in recs])
    alive = np.array([not t["liquidated"] for t in recs])
    v, n1 = one_at_a_time(recs)
    out = {
        "trades": len(r), "trades_a_month": len(r) / n_months, "mean": float(r.mean()), "median": float(np.median(r)),
        "win_rate": float((r > 0).mean()), "mean_minus_tbill": float((r - tbr).mean()),
        "tbill_mean": float(tbr.mean()),
        "P_net_vs_tbill": month_boot_p(r - tbr, months),
        "P_net_vs_zero": month_boot_p(r, months),
        "null_mean": float(np.nanmean(nm)) if has_null.any() else None,
        "null_trades": int(has_null.sum()), "null_coin_trades_missing": int(np.isnan(nulls).sum()),
        "mean_minus_null": float(diff.mean()) if len(diff) else None,
        "P_vs_null": month_boot_p(diff, [m for m, h in zip(months, has_null) if h]) if len(diff) else None,
        "uncentred_share_null_paths_at_least_as_good": uncentred(r.mean(), nulls) if nulls.size else None,
        "liquidations": int(sum(t["liquidated"] for t in recs)),
        "stops": int(sum(t["reason"].startswith("stop") for t in recs)),
        "delisted_exits": int(sum(t["reason"] == "delisted" for t in recs)),
        "mean_funding": float(fund[alive].mean()) if alive.any() else None,
        "share_paying_funding": float((fund[alive] < 0).mean()) if alive.any() else None,
        "worst": float(r.min()), "best": float(r.max()),
        "dollars_one_at_a_time": v, "trades_taken_one_at_a_time": n1,
    }
    a = 0.05 / k_tests
    out["passes"] = bool(out["mean_minus_tbill"] > 0 and out["P_net_vs_tbill"] < a
                         and out["mean_minus_null"] is not None and out["mean_minus_null"] > 0 and out["P_vs_null"] < a
                         and out["uncentred_share_null_paths_at_least_as_good"] < a and out["trades"] >= 30)
    return out


# ---------------------------------------------------------------- basket (test 5)
def mondays(a: date, b: date):
    d = a + timedelta(days=(7 - a.weekday()) % 7)
    out = []
    while d <= b:
        out.append(d)
        d += timedelta(days=7)
    return out


def basket_inputs(rows, nobj, period, H, weeks):
    """Members per week and slices for the real basket (C = 1) and the null baskets (C = 10 coins per member)."""
    rows = [r for r in rows if r["period"] == period]
    members = [[] for _ in weeks]
    real, null = {}, {}
    for j, r in enumerate(rows):
        start = r["e"] + timedelta(days=1)  # entry at 00:00 of the day after e
        for w, mon in enumerate(weeks):
            if start <= mon < start + timedelta(days=H):
                sl = week_slice(r["P"], mon, aged=False)
                if sl is None:
                    continue
                members[w].append(j)
                real[(j, w)] = [sl]
                null[(j, w)] = [week_slice(nobj[c], mon, aged=True) if c in nobj else None
                                for c in (r["null_coins"] + [None] * 10)[:10]]
    return members, real, null, rows


def run_baskets(n_weeks, members, slices, choice):
    """Vectorised over S simulated baskets: choice[s, j] picks which of member j's C slices sim s uses.
    Same rules as engine.run_basket (selftest checks that one). Returns weekly returns (S, W) and member counts."""
    S = choice.shape[0]
    V = np.ones(S)
    J = choice.shape[1]
    N = np.zeros((S, J))
    last_rate = np.full((S, J), 0.0005 + 0.0025)
    rets = np.zeros((S, n_weeks))
    counts = np.zeros((S, n_weeks))
    for w in range(n_weeks):
        mem = members[w]
        avail = {}
        for j in mem:
            sl = slices[(j, w)]
            ac = np.array([s is not None for s in sl])
            avail[j] = ac[choice[:, j]] if len(sl) > 1 else np.full(S, ac[0])
        n = np.zeros(S)
        for j in mem:
            n += avail[j]
        target = np.zeros((S, J))
        rate = last_rate.copy()
        for j in mem:
            sl = slices[(j, w)]
            target[:, j] = np.where(avail[j] & (n > 0), V / np.maximum(n, 1), 0.0)
            cr = np.array([sl[c]["cost"] if sl[c] is not None else np.nan for c in range(len(sl))])
            rate[:, j] = np.where(avail[j], cr[choice[:, j] if len(sl) > 1 else 0], last_rate[:, j])
        cost = (np.abs(target - N) * rate).sum(1)
        V_start = V.copy()
        V = V - cost
        N = np.zeros((S, J))
        for j in mem:
            sl = slices[(j, w)]
            C = len(sl)
            pick = choice[:, j] if C > 1 else np.zeros(S, int)
            xe = np.array([np.nan if s is None or s["liq"] else s["x_end"] for s in sl])[pick]
            F = np.array([0.0 if s is None else s["F"] for s in sl])[pick]
            liq = np.array([False if s is None else s["liq"] for s in sl])[pick]
            dl = np.array([False if s is None else s["delisted"] for s in sl])[pick]
            fr = np.array([0.003 if s is None else s["forced"] for s in sl])[pick]
            cr = np.array([0.003 if s is None else s["cost"] for s in sl])[pick]
            t = target[:, j]
            a = avail[j]
            V = V - np.where(a & liq, t, 0.0)
            ok = a & ~liq
            pnl = np.where(ok, t * (1 - np.nan_to_num(xe) + F), 0.0)
            V = V + pnl
            V = V - np.where(ok & dl, t * np.nan_to_num(xe) * fr, 0.0)
            N[:, j] = np.where(ok & ~dl, t * np.nan_to_num(xe), 0.0)
            last_rate[:, j] = np.where(a, cr, last_rate[:, j])
        if w == n_weeks - 1:
            V = V - (N * last_rate).sum(1)
        V = np.maximum(V, 0.0)  # isolated margins: the account can lose at most everything
        rets[:, w] = np.where(V_start > 0, V / np.where(V_start > 0, V_start, 1) - 1, 0.0)
        counts[:, w] = n
        V = np.maximum(V, 0.0)
    return rets, counts


def basket_result(rows, nobj, tb, period, H, weeks, n_sims=B):
    members, real, null, prow = basket_inputs(rows, nobj, period, H, weeks)
    J = len(prow)
    r_real, cnt = run_baskets(len(weeks), members, real, np.zeros((1, J), int))
    r_real, cnt = r_real[0], cnt[0]
    rng = np.random.default_rng(SEED + 5)
    choice = rng.integers(0, 10, size=(n_sims, J))
    r_null, _ = run_baskets(len(weeks), members, null, choice)
    tbw = np.array([tbill_return(tb, m - timedelta(days=1), m + timedelta(days=6)) for m in weeks])
    months = [m.strftime("%Y-%m") for m in weeks]
    null_mean = r_null.mean(0)
    growth = float(np.prod(1 + r_real))
    null_growth = np.prod(1 + r_null, 1)
    yrs = len(weeks) / 52.18
    out = {
        "H": H, "weeks": len(weeks), "weeks_with_members": int((cnt > 0).sum()),
        "mean_members": float(cnt[cnt > 0].mean()) if (cnt > 0).any() else 0.0,
        "mean_weekly": float(r_real.mean()), "mean_weekly_log": float(np.log1p(np.maximum(r_real, -0.999999)).mean()),
        "mean_weekly_minus_tbill": float((r_real - tbw).mean()),
        "P_vs_tbill": month_boot_p(r_real - tbw, months),
        "null_mean_weekly": float(null_mean.mean()),
        "mean_weekly_minus_null": float((r_real - null_mean).mean()),
        "P_vs_null": month_boot_p(r_real - null_mean, months),
        "uncentred_share_null_baskets_at_least_as_good": float(np.mean(null_growth >= growth)),
        "growth": growth, "dollars_2000": 2000 * growth, "yearly": growth ** (1 / yrs) - 1 if growth > 0 else -1.0,
        "null_median_growth": float(np.median(null_growth)), "tbill_growth": float(np.prod(1 + tbw)),
        "worst_week": float(r_real.min()), "best_week": float(r_real.max()),
    }
    eq = np.cumprod(1 + r_real)
    out["max_drawdown"] = float((eq / np.maximum.accumulate(eq) - 1).min())
    a = 0.01
    out["passes"] = bool(out["mean_weekly_minus_tbill"] > 0 and out["P_vs_tbill"] < a
                         and out["mean_weekly_minus_null"] > 0 and out["P_vs_null"] < a
                         and out["uncentred_share_null_baskets_at_least_as_good"] < a
                         and out["weeks_with_members"] >= 30)
    out["_weekly"] = [round(float(x), 6) for x in r_real]
    out["_null_weekly"] = [round(float(x), 6) for x in null_mean]
    out["_members"] = [int(x) for x in cnt]
    return out


# ---------------------------------------------------------------- runs
PERIOD_WINDOWS = {"fit": (date(2020, 1, 1), date(2023, 11, 30), date(2023, 11, 27)),
                  "score": (date(2023, 12, 1), date(2026, 10, 16), date(2026, 10, 19))}


def n_months(period):
    a, b, _ = PERIOD_WINDOWS[period]
    return (b.year - a.year) * 12 + b.month - a.month + 1


def run_period(period, frozen=None):
    rows, nobj = load_all()
    tb = tbill_daily()
    nm = n_months(period)
    res = {"period": period, "listings_ok": sum(r["period"] == period for r in rows), "options": {}}
    trades_out = []
    for hold in (7, 30):
        for lev in (1.0, 2.0):
            for stop in (None, 1.5):
                recs, nulls = trade_table(rows, nobj, tb, period, hold, lev, stop)
                key = f"h{hold}_x{lev:g}_{'stop' if stop else 'nostop'}"
                res["options"][key] = summarize(recs, nulls, nm)
                if lev == 1.0:
                    for t, nrow in zip(recs, nulls):
                        trades_out.append({"option": key, **{c: t[c] for c in (
                            "symbol", "day", "entry_day", "when", "exit_day", "days", "reason", "ret", "funding",
                            "max_x", "tbill")}, "null_mean": float(np.nanmean(nrow)) if np.isfinite(nrow).any()
                            else None})
                if lev == 1.0 and stop is None:
                    # test 3: the unlock / float filter on the same trades
                    flt = []
                    for t, nrow in zip(recs, nulls):
                        r = next(x for x in rows if x["symbol"] == t["symbol"] and x["day"] == t["day"])
                        f, share, ahead = unlock_flag(r["slug"], r["e"])
                        t["unlock_flag"], t["unlocked_share"], t["unlocks_ahead"] = f, share, ahead
                        if f:
                            flt.append((t, nrow))
                    res["options"][f"unlock_h{hold}"] = summarize([x[0] for x in flt],
                                                                  np.array([x[1] for x in flt]).reshape(-1, 10), nm)
                    res["options"][f"unlock_h{hold}"]["covered_by_defillama"] = sum(
                        t["unlock_flag"] is not None for t in recs)
                    # context: no funding, double costs, by when the perp opened
                    r_nf, n_nf = trade_table(rows, nobj, tb, period, hold, use_funding=False, with_null=False)
                    res["options"][f"h{hold}_nofunding"] = summarize(r_nf, np.full((len(r_nf), 10), np.nan), nm)
                    r_dc, _ = trade_table(rows, nobj, tb, period, hold, cost_mult=2.0, with_null=False)
                    res["options"][f"h{hold}_doublecost"] = summarize(r_dc, np.full((len(r_dc), 10), np.nan), nm)
                    for grp, test in (("perp_at_spot_day2", lambda w: w in ("before", "same day")),
                                      ("perp_later", lambda w: w not in ("before", "same day"))):
                        sub = [(t, nrow) for t, nrow in zip(recs, nulls) if test(t["when"])]
                        res["options"][f"h{hold}_{grp}"] = summarize(
                            [x[0] for x in sub], np.array([x[1] for x in sub]).reshape(-1, 10), nm)
                    worst = sorted(recs, key=lambda t: -t["max_x"])[:10]
                    res[f"worst_squeezes_h{hold}"] = [{c: (str(t[c]) if c == "exit_day" else t[c]) for c in (
                        "symbol", "entry_day", "max_x", "reason", "ret", "funding", "exit_day")} for t in worst]
                    res[f"funding_h{hold}"] = {
                        "mean": float(np.mean([t["funding"] for t in recs if not t["liquidated"]])),
                        "median": float(np.median([t["funding"] for t in recs if not t["liquidated"]])),
                        "worst": float(min(t["funding"] for t in recs)),
                        "share_paying": float(np.mean([t["funding"] < 0 for t in recs if not t["liquidated"]]))}
    a, b, last_mon = PERIOD_WINDOWS[period]
    weeks = mondays(a + timedelta(days=1) if period == "score" else date(2020, 1, 6), last_mon)
    for H in (7, 30):
        res["options"][f"basket_H{H}"] = basket_result(rows, nobj, tb, period, H, weeks)
    if frozen:
        res["frozen_tests"] = frozen_tests(res, frozen)
    out = HERE / ("results_fit.json" if period == "fit" else "results_scored.json")
    out.write_text(json.dumps(res, indent=1, default=str))
    with open(HERE / f"trades_{period}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(trades_out[0]))
        w.writeheader()
        for t in trades_out:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in t.items()})
    print(json.dumps({k: {kk: v.get(kk) for kk in ("trades", "mean", "median", "mean_minus_tbill", "P_net_vs_tbill",
                                                   "null_mean", "P_vs_null", "passes", "mean_weekly",
                                                   "P_vs_tbill", "growth")} for k, v in res["options"].items()},
                     indent=0, default=str))


def frozen_tests(res, frozen):
    o = res["options"]
    return {"1_short_7d": o["h7_x1_nostop"], "2_short_30d": o["h30_x1_nostop"],
            "3_unlocks_or_low_float": o[f"unlock_h{frozen['test3_hold']}"],
            "4_stop_50pct": o[f"h{frozen['test4_hold']}_x1_stop"],
            "5_basket": o[f"basket_H{frozen['test5_H']}"]}


def cmd_freeze():
    fit = json.loads((HERE / "results_fit.json").read_text())["options"]
    pick = {
        "test3_hold": max((7, 30), key=lambda h: fit[f"unlock_h{h}"].get("mean_minus_tbill", -9) or -9),
        "test4_hold": max((7, 30), key=lambda h: fit[f"h{h}_x1_stop"].get("mean_minus_tbill", -9) or -9),
        "test5_H": max((7, 30), key=lambda h: fit[f"basket_H{h}"]["mean_weekly_log"]),
    }
    pick["rule"] = ("hold for tests 3-4: the higher fit mean net return per trade minus T-bills; basket H: the higher "
                    "fit mean weekly log growth (PLAN.md section 5). Tests 1-2 are fixed (7 and 30 days), all 1x.")
    pick["fit_values"] = {
        "unlock_h7": fit["unlock_h7"].get("mean_minus_tbill"), "unlock_h30": fit["unlock_h30"].get("mean_minus_tbill"),
        "stop_h7": fit["h7_x1_stop"].get("mean_minus_tbill"), "stop_h30": fit["h30_x1_stop"].get("mean_minus_tbill"),
        "basket_H7": fit["basket_H7"]["mean_weekly_log"], "basket_H30": fit["basket_H30"]["mean_weekly_log"]}
    (HERE / "frozen.json").write_text(json.dumps(pick, indent=1))
    print(json.dumps(pick, indent=1))


# ---------------------------------------------------------------- paths (context)
def cmd_paths():
    rows = [r for r in csv.DictReader(open(HERE / "listings.csv", encoding="utf-8")) if r["period"] in ("fit", "score")]
    bl = json.loads((HERE / "blinding.json").read_text())["excluded_listings"]
    rows = [r for r in rows if r["base"] not in bl]
    ent = {(r["symbol"], r["day"]): r for r in csv.DictReader(open(HERE / "listings_entry.csv", encoding="utf-8"))}
    perps = pickle.load(open(WORK / "perps.pkl", "rb"))["listing"]
    days = list(range(-1, 61))
    out = {}
    for period in ("fit", "score"):
        spot_paths, perp_paths = [], []
        for r in rows:
            if r["period"] != period:
                continue
            D = date.fromisoformat(r["day"])
            sp = load_spot(r["symbol"].split("~")[0])
            if sp is not None and (D + timedelta(days=1)) in sp.index:
                base = sp.loc[D + timedelta(days=1), "close"]
                spot_paths.append([sp["close"].get(D + timedelta(days=1 + k), np.nan) / base for k in days])
            e = ent.get((r["symbol"], r["day"]))
            if e and e["status"].startswith("ok") and e["perp"] in perps:
                k, _ = perps[e["perp"]]
                ed = date.fromisoformat(e["entry_day"])
                if ed in k.index:
                    base = k.loc[ed, "close"]
                    perp_paths.append([k["close"].get(ed + timedelta(days=kk), np.nan) / base
                                       if ed + timedelta(days=kk) <= FUNDING_LAST_DAY else np.nan for kk in days])
        res = {}
        for name, P in (("spot_from_day2_close", spot_paths), ("perp_from_entry", perp_paths)):
            A = np.array(P, float)
            pick = [-1, 0, 1, 3, 7, 14, 30, 60] if name.startswith("spot") else [0, 1, 3, 7, 14, 30, 60]
            res[name] = {"listings": len(P), "by_day": {
                str(dd): {"n": int(np.isfinite(A[:, days.index(dd)]).sum()),
                          "mean": float(np.nanmean(A[:, days.index(dd)]) - 1),
                          "median": float(np.nanmedian(A[:, days.index(dd)]) - 1),
                          "share_below": float(np.nanmean(A[:, days.index(dd)] < 1))} for dd in pick}}
        out[period] = res
    # benchmarks over each period's span (context): BTC, SOL, SOL + ~5% a year staking, T-bills
    tb = tbill_daily()
    bench = {}
    for period, (a, b) in (("fit", (date(2020, 1, 1), date(2023, 11, 30))),
                           ("score", (date(2023, 12, 1), FUNDING_LAST_DAY))):
        yrs = (b - a).days / 365.25
        row = {"from": str(a), "to": str(b), "years": yrs}
        for s in ("BTCUSDT", "SOLUSDT"):
            sp = load_spot(s)
            first = max(a - timedelta(days=1), sp.index.min())
            g = sp.loc[b, "close"] / sp.loc[first, "close"]
            row[s] = {"from": str(first), "growth": g, "dollars_2000": 2000 * g}
        sol_years = (b - max(a - timedelta(days=1), load_spot("SOLUSDT").index.min())).days / 365.25
        row["SOL_staked_5pct_dollars_2000"] = row["SOLUSDT"]["dollars_2000"] * 1.05 ** sol_years
        row["tbills_dollars_2000"] = 2000 * float(np.prod(
            1 + tb.reindex([a + timedelta(days=i) for i in range((b - a).days + 1)]).to_numpy() / 100 / 365))
        bench[period] = row
    out["benchmarks"] = bench
    (HERE / "paths.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--period")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--paths", action="store_true")
    a = ap.parse_args()
    if a.load:
        cmd_load()
    elif a.freeze:
        cmd_freeze()
    elif a.paths:
        cmd_paths()
    elif a.period:
        fz = json.loads((HERE / "frozen.json").read_text()) if a.period == "score" else None
        if a.period == "score" and not fz:
            raise SystemExit("freeze first")
        run_period(a.period, fz)
    _ = (defaultdict, MMR, slippage)
