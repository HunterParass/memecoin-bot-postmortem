"""The five frozen tests, their nulls and the bootstrap (PLAN.md sections 3-8). The statistics are shortnew's
(round8/shortnew/study.py: month_boot_p, uncentred, summarize, one_at_a_time), copied unchanged.

  python -I study.py --load              parse the downloads into a cached panel (scratch)
  python -I study.py --period context    2020 - Nov 2023 (context only) -> results_context.json, trades_context.csv
  python -I study.py --period score      Dec 2023 - Oct 2026, once -> results_scored.json, trades_score.csv
  python -I study.py --paths             the average path after the announcement, and benchmarks -> paths.json
"""
import argparse
import csv
import glob
import json
import pickle
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
import engine  # noqa: E402
from common import FUNDING_LAST_DAY, HERE, SCRATCH  # noqa: E402
from engine import Perp, short_trade  # noqa: E402
from prepare import load_perp, load_spot  # noqa: E402

WORK = SCRATCH / "work"
SEED = 20261130
B = 10_000
N_MONTHS = {"context": 41, "score": 35}  # Jul 2020 (the feed's start) - Nov 2023; Dec 2023 - Oct 2026
TESTS = {  # PLAN.md section 4: name -> (set column, exchange filter, pop only, hold)
    "1_upbit_7d": ("in_upbit", None, False, 7),
    "2_coinbase_7d": ("in_coinbase", None, False, 7),
    "3_both_7d": ("in_union", None, False, 7),
    "4_pop20_7d": ("in_union", None, True, 7),
    "5_both_30d": ("in_union", None, False, 30),
}


# ---------------------------------------------------------------- loading
def cmd_load():
    ent = [r for r in csv.DictReader(open(HERE / "events_entry.csv", encoding="utf-8"))
           if r["entry_status"].startswith("ok")]
    lp = {}
    for s in sorted({r["perp"] for r in ent}):
        k, fu = load_perp(SCRATCH / "um_event", s)
        if k is not None:
            lp[s] = (k, fu)
    npp = {}
    for s in sorted({p.rsplit("-1d-", 1)[0] for p in
                     (x.split("/")[-1] for x in glob.glob(str(SCRATCH / "um_null" / "*-1d-*.zip")))}):
        k, fu = load_perp(SCRATCH / "um_null", s)
        if k is not None:
            npp[s] = (k, fu)
    pickle.dump({"event": lp, "null": npp}, open(WORK / "perps.pkl", "wb"))
    print(len(lp), "event perps,", len(npp), "null perps")


def tbill_daily():
    """Daily T-bill rate (13-week coupon equivalent, %, last published value), indexed by date (shortnew's)."""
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
    if b <= a:
        return 0.0
    days = [a + timedelta(days=i) for i in range(1, (b - a).days + 1)]
    return float(np.nansum(tb.reindex(days).to_numpy()) / 100 / 365)


def load_all():
    perps = pickle.load(open(WORK / "perps.pkl", "rb"))
    draws = json.loads((HERE / "null_draws.json").read_text())
    ent = [r for r in csv.DictReader(open(HERE / "events_entry.csv", encoding="utf-8"))
           if r["entry_status"].startswith("ok")]
    nobj = {s: Perp(k, fu) for s, (k, fu) in perps["null"].items()}
    out = []
    for r in ent:
        k, fu = perps["event"][r["perp"]]
        first = date.fromisoformat(r["perp_first_day"])
        r = dict(r)
        r["P"] = Perp(k[k.index >= first], fu, first)  # the coin's own run of candles
        r["A_d"] = date.fromisoformat(r["A"])
        r["e"] = date.fromisoformat(r["E"])
        own = r["perp"]
        coins = draws.get(r["E"][:7], {}).get("coins", [])
        r["null_coins"] = [c for c in coins if c != own]
        r["own_in_null"] = own in coins
        for c in ("in_upbit", "in_coinbase", "in_union", "in_all", "pop"):
            r[c] = r[c] == "1"
        r["age"] = int(r["perp_age_at_entry"])
        out.append(r)
    return out, nobj


def select(rows, period, set_col, exchange=None, pop_only=False, extra=None):
    out = [r for r in rows if r["period"] == period and r[set_col]]
    if exchange:
        out = [r for r in out if r["exchange"] == exchange]
    if pop_only:
        out = [r for r in out if r["pop"]]
    if extra:
        out = [r for r in out if extra(r)]
    return out


def trade_table(rows, nobj, tb, hold, lev=1.0, cost_mult=1.0, use_funding=True, with_null=True, shift=0):
    """Every event's short (and its null shorts). Trades must end by Oct 31, 2026 (the last funding day)."""
    recs, nulls = [], []
    for r in rows:
        e = r["e"] + timedelta(days=shift)
        if e + timedelta(days=hold) > FUNDING_LAST_DAY:
            continue
        t = short_trade(r["P"], e, hold, lev, None, cost_mult, use_funding)
        if t is None:
            continue
        t.update({"event_id": r["event_id"], "exchange": r["exchange"], "coin": r["coin"], "perp": r["perp"],
                  "A": r["A"], "entry_day": e.isoformat(), "month": r["A"][:7], "age": r["age"],
                  "pop_rise": r["pop_rise"], "tbill": tbill_return(tb, e, t["exit_day"])})
        recs.append(t)
        row = []
        if with_null:
            for c in r["null_coins"][:10]:
                p = nobj.get(c)
                nt = short_trade(p, e, hold, lev, None, cost_mult, use_funding, aged=True) if p else None
                row.append(np.nan if nt is None else nt["ret"])
        nulls.append(row + [np.nan] * (10 - len(row)))
    return recs, np.array(nulls, float).reshape(len(recs), 10)


# ---------------------------------------------------------------- statistics (shortnew's, unchanged)
def month_boot_p(vals, months, seed=SEED):
    """One-sided P that the mean is <= 0: block bootstrap over months, centred (PLAN.md section 6)."""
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


def sized(recs, f, start=2000.0):
    """Realised equity with each short's margin = f x equity at its entry, capped by free cash (shortnew's
    context.py); shorts may overlap."""
    ev = []
    for i, t in enumerate(recs):
        e = date.fromisoformat(t["entry_day"]) + timedelta(days=1)
        x = t["exit_day"] + timedelta(days=1)
        ev.append((x, 0, i))
        ev.append((e, 1, i))
    ev.sort()
    E, locked, margin, peak, mdd, taken, skipped = start, 0.0, {}, start, 0.0, 0, 0
    for _, kind, i in ev:
        if kind == 1:
            m = min(f * E, E - locked)
            if m <= 1.0:
                skipped += 1
                continue
            margin[i] = m
            locked += m
            taken += 1
        elif i in margin:
            m = margin.pop(i)
            locked -= m
            E += m * recs[i]["ret"]
            peak = max(peak, E)
            mdd = min(mdd, E / peak - 1)
    return {"share_per_short": f, "end": E, "worst_drop": mdd, "taken": taken, "skipped": skipped}


def summarize(recs, nulls, n_months, k_tests=5):
    if not recs:
        return {"trades": 0, "passes": False}
    r = np.array([t["ret"] for t in recs])
    tbr = np.array([t["tbill"] for t in recs])
    months = [t["month"] for t in recs]
    nm = np.nanmean(nulls, 1) if nulls.size and np.isfinite(nulls).any() else np.full(len(r), np.nan)
    has_null = ~np.isnan(nm)
    diff = (r - nm)[has_null]
    fund = np.array([t["funding"] for t in recs])
    alive = np.array([not t["liquidated"] for t in recs])
    v, n1 = one_at_a_time(recs)
    s = np.sort(r)
    out = {
        "trades": len(r), "trades_a_month": len(r) / n_months, "mean": float(r.mean()), "median": float(np.median(r)),
        "win_rate": float((r > 0).mean()), "mean_minus_tbill": float((r - tbr).mean()),
        "tbill_mean": float(tbr.mean()),
        "P_net_vs_tbill": month_boot_p(r - tbr, months),
        "P_net_vs_zero": month_boot_p(r, months),
        "null_mean": float(np.nanmean(nm)) if has_null.any() else None,
        "null_trades": int(has_null.sum()), "null_coin_trades_missing": int(np.isnan(nulls).sum()) if nulls.size
        else None,
        "mean_minus_null": float(diff.mean()) if len(diff) else None,
        "P_vs_null": month_boot_p(diff, [m for m, h in zip(months, has_null) if h]) if len(diff) else None,
        "uncentred_share_null_paths_at_least_as_good": uncentred(r.mean(), nulls) if has_null.any() else None,
        "liquidations": int(sum(t["liquidated"] for t in recs)),
        "delisted_exits": int(sum(t["reason"] == "delisted" for t in recs)),
        "mean_funding": float(fund[alive].mean()) if alive.any() else None,
        "median_funding": float(np.median(fund[alive])) if alive.any() else None,
        "worst_funding": float(fund.min()),
        "share_paying_funding": float((fund[alive] < 0).mean()) if alive.any() else None,
        "worst": float(r.min()), "best": float(r.max()),
        "mean_without_best_5pct": float(s[:-max(1, round(0.05 * len(s)))].mean()) if len(s) > 1 else None,
        "dollars_one_at_a_time": v, "trades_taken_one_at_a_time": n1,
        "sized_10pct": sized(recs, 0.10),
    }
    a = 0.05 / k_tests
    out["passes"] = bool(out["mean_minus_tbill"] > 0 and out["P_net_vs_tbill"] < a
                         and out["mean_minus_null"] is not None and out["mean_minus_null"] > 0 and out["P_vs_null"] < a
                         and out["uncentred_share_null_paths_at_least_as_good"] < a and out["trades"] >= 30)
    out["too_few_to_judge"] = out["trades"] < 30
    return out


def lite(recs):
    """Mean, median, P vs T-bills and liquidations only (context options without a null)."""
    if not recs:
        return {"trades": 0}
    r = np.array([t["ret"] for t in recs])
    tbr = np.array([t["tbill"] for t in recs])
    return {"trades": len(r), "mean": float(r.mean()), "median": float(np.median(r)),
            "win_rate": float((r > 0).mean()), "P_net_vs_tbill": month_boot_p(r - tbr, [t["month"] for t in recs]),
            "liquidations": int(sum(t["liquidated"] for t in recs))}


# ---------------------------------------------------------------- runs
def run_period(period):
    rows, nobj = load_all()
    tb = tbill_daily()
    nm = N_MONTHS[period]
    res = {"period": period, "tests": {}, "context": {}, "liquidations": {}, "worst_squeezes": {}}
    trades_out = []
    for name, (col, ex, pop, hold) in TESTS.items():
        sel = select(rows, period, col, ex, pop)
        recs, nulls = trade_table(sel, nobj, tb, hold)
        s = summarize(recs, nulls, nm)
        s["events_in_set"] = len(sel)
        s["own_coin_dropped_from_null"] = int(sum(r["own_in_null"] for r in sel))
        res["tests"][name] = s
        res["liquidations"][name] = [{c: (str(t[c]) if c == "exit_day" else t[c]) for c in (
            "coin", "exchange", "A", "entry_day", "exit_day", "max_x", "funding", "age")}
            for t in sorted(recs, key=lambda x: x["entry_day"]) if t["liquidated"]]
        res["worst_squeezes"][name] = [{c: (str(t[c]) if c == "exit_day" else t[c]) for c in (
            "coin", "exchange", "A", "entry_day", "max_x", "reason", "ret", "funding")}
            for t in sorted(recs, key=lambda x: -x["max_x"])[:10]]
        for t, nrow in zip(recs, nulls):
            trades_out.append({"test": name, **{c: t[c] for c in (
                "event_id", "exchange", "coin", "perp", "A", "entry_day", "exit_day", "days", "reason", "ret",
                "funding", "max_x", "tbill", "age", "pop_rise")},
                "null_mean": float(np.nanmean(nrow)) if np.isfinite(nrow).any() else None,
                "null_n": int(np.isfinite(nrow).sum())})
        if name in ("3_both_7d", "5_both_30d"):
            by = {}
            for y in sorted({t["A"][:4] for t in recs}):
                sub = [t for t in recs if t["A"][:4] == y]
                by[y] = lite(sub)
            res["context"][f"{name}_by_year"] = by
    ctx = res["context"]
    # context only (PLAN.md section 8): all events including shortnew's coins, and options on test 3 / 5
    for name, (col, ex, pop, hold) in TESTS.items():
        sel = select(rows, period, "in_all", {"1_upbit_7d": "upbit", "2_coinbase_7d": "coinbase"}.get(name), pop)
        recs, nulls = trade_table(sel, nobj, tb, hold)
        ctx[f"all_events_{name}"] = summarize(recs, nulls, nm)
    for hold in (7, 30):
        sel = select(rows, period, "in_union")
        tag = f"both_{hold}d"
        recs, nulls = trade_table(sel, nobj, tb, hold, lev=2.0)
        ctx[f"{tag}_2x"] = summarize(recs, nulls, nm)
        ctx[f"{tag}_no_funding"] = lite(trade_table(sel, nobj, tb, hold, use_funding=False, with_null=False)[0])
        ctx[f"{tag}_double_costs"] = lite(trade_table(sel, nobj, tb, hold, cost_mult=2.0, with_null=False)[0])
        ctx[f"{tag}_entry_a_day_later"] = lite(trade_table(sel, nobj, tb, hold, with_null=False, shift=1)[0])
        engine.MMR = 0.10
        ctx[f"{tag}_maintenance_margin_10pct"] = lite(trade_table(sel, nobj, tb, hold, with_null=False)[0])
        engine.MMR = 0.05
        for lab, f in (("new_perp_under_30d", lambda r: r["age"] < 30), ("older_perp", lambda r: r["age"] >= 30),
                       ("upbit_krw_market", lambda r: r["exchange"] == "upbit" and r["krw"] == "1"),
                       ("upbit_btc_usdt_only", lambda r: r["exchange"] == "upbit" and r["krw"] != "1"),
                       ("not_pop20", lambda r: r["pop_rise"] != "" and not r["pop"]),
                       ("pop10", lambda r: r["pop_rise"] != "" and float(r["pop_rise"]) >= 0.10),
                       ("pop30", lambda r: r["pop_rise"] != "" and float(r["pop_rise"]) >= 0.30)):
            sub = [r for r in sel if f(r)]
            recs, nulls = trade_table(sub, nobj, tb, hold)
            ctx[f"{tag}_{lab}"] = summarize(recs, nulls, nm)
        recs, _ = trade_table(sel, nobj, tb, hold, with_null=False)
        ctx[f"{tag}_sizing"] = [sized(recs, f) for f in (0.05, 0.10, 0.20, 1.0)]
    out = HERE / ("results_scored.json" if period == "score" else "results_context.json")
    out.write_text(json.dumps(res, indent=1, default=str))
    with open(HERE / f"trades_{period}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(trades_out[0]))
        w.writeheader()
        for t in trades_out:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in t.items()})
    for k, v in res["tests"].items():
        print(k, {kk: (round(v[kk], 4) if isinstance(v.get(kk), float) else v.get(kk)) for kk in (
            "trades", "mean", "median", "mean_minus_tbill", "P_net_vs_tbill", "null_mean", "P_vs_null",
            "uncentred_share_null_paths_at_least_as_good", "liquidations", "passes")})


# ---------------------------------------------------------------- paths (context)
def cmd_paths():
    rows, _ = load_all()
    perps = pickle.load(open(WORK / "perps.pkl", "rb"))["event"]
    offs = list(range(-1, 62))  # days after the announcement day A (-1 = the close before it)
    out = {}
    for period in ("context", "score"):
        for setname in ("in_union", "in_all"):
            P = []
            for r in rows:
                if r["period"] != period or not r[setname]:
                    continue
                k = perps[r["perp"]][0]
                k = k[k.index >= date.fromisoformat(r["perp_first_day"])]
                A = r["A_d"]
                base_day = A - timedelta(days=1)
                if base_day not in k.index:
                    continue
                base = k.loc[base_day, "close"]
                P.append([k["close"].get(A + timedelta(days=d), np.nan) / base
                          if A + timedelta(days=d) <= FUNDING_LAST_DAY else np.nan for d in offs])
            A_ = np.array(P, float)
            res = {"events": len(P), "from_close_before_announcement": {}, "from_entry": {}}
            for d in (0, 1, 3, 8, 15, 31, 61):
                col = A_[:, offs.index(d)]
                res["from_close_before_announcement"][str(d)] = {
                    "n": int(np.isfinite(col).sum()), "mean": float(np.nanmean(col) - 1),
                    "median": float(np.nanmedian(col) - 1), "share_below": float(np.nanmean(col[np.isfinite(col)] < 1))}
            ent = A_[:, offs.index(1)]
            for d in (1, 3, 7, 14, 30, 60):
                col = A_[:, offs.index(1 + d)] / ent
                res["from_entry"][str(d)] = {
                    "n": int(np.isfinite(col).sum()), "mean": float(np.nanmean(col) - 1),
                    "median": float(np.nanmedian(col) - 1), "share_below": float(np.nanmean(col[np.isfinite(col)] < 1))}
            res["mean_path"] = [None if not np.isfinite(x) else round(float(x - 1), 5) for x in np.nanmean(A_, 0)]
            res["median_path"] = [None if not np.isfinite(x) else round(float(x - 1), 5) for x in np.nanmedian(A_, 0)]
            out[f"{period}_{setname}"] = res
    tb = tbill_daily()
    bench = {}
    for period, (a, b) in (("context", (date(2020, 7, 1), date(2023, 11, 30))),
                           ("score", (date(2023, 12, 1), FUNDING_LAST_DAY))):
        row = {"from": str(a), "to": str(b)}
        for s in ("BTCUSDT", "SOLUSDT"):
            sp = load_spot(s)
            first = max(a - timedelta(days=1), sp.index.min())
            g = sp.loc[b, "close"] / sp.loc[first, "close"]
            row[s] = {"from": str(first), "growth": float(g), "dollars_2000": float(2000 * g)}
        yrs = (b - max(a - timedelta(days=1), load_spot("SOLUSDT").index.min())).days / 365.25
        row["SOL_staked_5pct_dollars_2000"] = row["SOLUSDT"]["dollars_2000"] * 1.05 ** yrs
        row["tbills_dollars_2000"] = 2000 * float(np.prod(
            1 + tb.reindex([a + timedelta(days=i) for i in range((b - a).days + 1)]).to_numpy() / 100 / 365))
        bench[period] = row
    out["benchmarks"] = bench
    (HERE / "paths.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        if k != "benchmarks":
            print(k, v["events"], {d: (round(x["mean"], 3), round(x["median"], 3)) for d, x in v["from_entry"].items()})
    print(json.dumps(bench, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--period", choices=("context", "score"))
    ap.add_argument("--paths", action="store_true")
    a = ap.parse_args()
    if a.load:
        cmd_load()
    elif a.paths:
        cmd_paths()
    elif a.period:
        run_period(a.period)
