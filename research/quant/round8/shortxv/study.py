"""The frozen tests, their nulls, the bootstrap and the portfolio check (PLAN.md sections 3-7).

  python -I study.py --load            parse candles and funding into a cache (scratch)
  python -I study.py --period context  the 2022 OKX listings (context only)
  python -I study.py --period score    the scored listings, once -> results_scored.json, trades_score.csv
  python -I study.py --paths           average price path from the day-2 close, and the benchmarks
"""
import argparse
import csv
import json
import pickle
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
import engine  # noqa: E402
from common import HERE, HOLD, LAST_EXIT, MMR, SCRATCH, VENUE_FEE, WORK  # noqa: E402
from engine import Perp, short_trade  # noqa: E402
from events import hl_candles, okx_candles  # noqa: E402

SEED = 20261130
B = 10_000
K_TESTS = 3
ALPHA = 0.05 / K_TESTS


# ---------------------------------------------------------------- loading
def okx_funding_df(cache, inst):
    rows = cache.get(inst) or []
    t = pd.to_datetime([r[0] for r in rows], unit="ms", utc=True)
    rate = pd.to_numeric(pd.Series([r[1] for r in rows], dtype=object), errors="coerce")  # a few rows read "None"
    df = pd.DataFrame({"t": t, "rate": rate.to_numpy()}).dropna().drop_duplicates("t").sort_values("t")
    return df.reset_index(drop=True) if len(df) else None


def hl_funding_df(coin):
    rows = []
    for f in sorted((SCRATCH / "hl_funding").glob(f"{coin}_*.json")):
        rows += json.loads(f.read_text())
    if not rows:
        return None
    df = pd.DataFrame({"t": pd.to_datetime([int(r["time"]) for r in rows], unit="ms", utc=True),
                       "rate": [float(r["fundingRate"]) for r in rows]})
    return df.drop_duplicates("t").sort_values("t").reset_index(drop=True)


def okx_mmr():
    """Tier-1 isolated maintenance margin of each live OKX swap family, and the median of the 2023-2026 listings."""
    out = {}
    for f in (SCRATCH / "okx_tiers").glob("*.json"):
        d = json.loads(f.read_text()).get("data") or []
        t1 = [x for x in d if str(x.get("tier")) == "1"]
        if t1:
            out[f.stem + "-SWAP"] = float(t1[0]["mmr"])
    uni = list(csv.DictReader(open(HERE / "universe.csv", encoding="utf-8")))
    recent = [out[r["inst"]] for r in uni if r["venue"] == "okx" and r["inst"] in out and r["list_time"]
              and "2023-01-01" <= r["list_time"] <= "2026-12-31"]
    return out, float(np.median(recent)) if recent else 0.05


def hl_mmr():
    meta = json.loads((SCRATCH / "hl_meta" / "meta.json").read_text())["universe"]
    return {a["name"]: 1 / (2 * float(a["maxLeverage"])) for a in meta}


def cmd_load():
    ev = [r for r in csv.DictReader(open(HERE / "events.csv", encoding="utf-8")) if r["status"] == "ok"]
    draws = json.loads((HERE / "null_draws.json").read_text())
    fcache = pickle.load(open(WORK / "funding_okx.pkl", "rb"))
    need = {("okx" if r["venue"] == "okx" else "hl", r["inst"]) for r in ev}
    for k, v in draws.items():
        venue = k.split()[0]
        for c in v["coins"]:
            need.add((venue, c))
    perps = {}
    for venue, inst in sorted(need):
        k = okx_candles(inst) if venue == "okx" else hl_candles(inst)
        fu = okx_funding_df(fcache, inst) if venue == "okx" else hl_funding_df(inst)
        if k is not None and not k.empty:
            perps[(venue, inst)] = (k, fu)
    pickle.dump(perps, open(WORK / "perps.pkl", "wb"))
    print(len(perps), "perps of", len(need))


def tbill_daily():
    vals = {}
    for f in sorted((SCRATCH / "treasury").glob("bills-*.csv")):
        df = pd.read_csv(f)
        col = [c for c in df.columns if "13" in c and "COUPON" in c.upper()][0]
        for dd, v in zip(pd.to_datetime(df["Date"]).dt.date, pd.to_numeric(df[col], errors="coerce")):
            if v == v:
                vals[dd] = v
    s = pd.Series(vals).sort_index()
    idx = [date(2022, 1, 1) + timedelta(days=i) for i in range((date(2026, 12, 31) - date(2022, 1, 1)).days)]
    s = s.reindex(s.index.union(idx)).ffill().shift(1)
    return s.reindex(idx)


def tbill_return(tb, a, b):
    if b <= a:
        return 0.0
    days = [a + timedelta(days=i) for i in range(1, (b - a).days + 1)]
    return float(np.nansum(tb.reindex(days).to_numpy()) / 100 / 365)


def load_all():
    perps = pickle.load(open(WORK / "perps.pkl", "rb"))
    draws = json.loads((HERE / "null_draws.json").read_text())
    om, om_median = okx_mmr()
    hm = hl_mmr()
    ev = [r for r in csv.DictReader(open(HERE / "events.csv", encoding="utf-8")) if r["status"] == "ok"
          and r["period"] in ("score", "context")]
    objs = {}
    for (venue, inst), (k, fu) in perps.items():
        objs[(venue, inst)] = (k, fu)
    rows = []
    for r in ev:
        key = (r["venue"], r["inst"])
        if key not in objs:
            continue
        k, fu = objs[key]
        P = date.fromisoformat(r["P"])
        r = dict(r)
        r["perp"] = Perp(k[k.index >= P], fu, P)
        r["e"] = date.fromisoformat(r["E"])
        r["month"] = r["P"][:7]
        r["mmr_venue"] = (om.get(r["inst"], om_median) if r["venue"] == "okx" else hm.get(r["inst"], MMR))
        r["null_coins"] = draws.get(f"{r['venue']} {r['E'][:7]}", {}).get("coins", [])
        rows.append(r)
    nulls = {}
    for (venue, inst), (k, fu) in objs.items():
        nulls[(venue, inst)] = Perp(k, fu)
    nmmr = {("okx", i): om.get(i, om_median) for (v, i) in nulls if v == "okx"}
    nmmr.update({("hl", i): hm.get(i, MMR) for (v, i) in nulls if v == "hl"})
    return rows, nulls, nmmr, {"okx_median_tier1_mmr": om_median, "okx_tiers": len(om)}


# ---------------------------------------------------------------- trades
def run_trade(p, e_day, hold, venue, mmr, lev=1.0, cost_mult=1.0, use_funding=True, aged=False):
    engine.PERP_FEE = VENUE_FEE[venue]
    engine.MMR = mmr
    try:
        return short_trade(p, e_day, hold, lev, None, cost_mult, use_funding, aged)
    finally:
        engine.PERP_FEE, engine.MMR = VENUE_FEE["okx"], MMR


def trade_table(rows, nulls, nmmr, tb, period, sets, hold=HOLD, venue_mmr=False, lev=1.0, cost_mult=1.0,
                use_funding=True, shift=0, mmr=MMR, with_null=True, subset=None):
    recs, nm = [], []
    for r in rows:
        if r["period"] != period or r["set"] not in sets or (subset and not subset(r)):
            continue
        e = r["e"] + timedelta(days=shift)
        if e + timedelta(days=hold) > LAST_EXIT:
            continue
        m_ev = r["mmr_venue"] if venue_mmr else mmr
        t = run_trade(r["perp"], e, hold, r["venue"], m_ev, lev, cost_mult, use_funding)
        if t is None:
            continue
        t.update({"venue": r["venue"], "inst": r["inst"], "key": r["key"], "P": r["P"], "entry_day": e.isoformat(),
                  "set": r["set"], "month": r["month"], "pre_market": r.get("pre_market", ""),
                  "tbill": tbill_return(tb, e, t["exit_day"]), "mmr": m_ev})
        recs.append(t)
        row = []
        if with_null:
            for c in r["null_coins"][:10]:
                p = nulls.get((r["venue"], c))
                m_n = nmmr.get((r["venue"], c), MMR) if venue_mmr else mmr
                nt = run_trade(p, e, hold, r["venue"], m_n, lev, cost_mult, use_funding, aged=True) if p else None
                row.append(np.nan if nt is None else nt["ret"])
        nm.append(row + [np.nan] * (10 - len(row)))
    return recs, np.array(nm, float).reshape(len(recs), 10)


# ---------------------------------------------------------------- statistics
def month_boot_p(vals, months, seed=SEED):
    """shortnew's: one-sided P that the mean is <= 0, block bootstrap over months, centred."""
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


def null_pick(null_mat, rng, n):
    """n random paths: for each trade one available null coin's return (rows without any null are left out)."""
    ok = ~np.isnan(null_mat)
    keep = ok.any(1)
    m, okm = null_mat[keep], ok[keep]
    u = rng.random((n, len(m))) * okm.sum(1)
    cum = np.cumsum(okm, 1)
    pick = (u[:, :, None] < cum[None, :, :]).argmax(2)
    vals = np.take_along_axis(np.broadcast_to(np.nan_to_num(m), (n,) + m.shape), pick[:, :, None], 2)[:, :, 0]
    return vals, keep


def uncentred(obs_mean, null_mat, seed=SEED + 1):
    if null_mat.size == 0 or not (~np.isnan(null_mat)).any():
        return None
    vals, _ = null_pick(null_mat, np.random.default_rng(seed), B)
    return float(np.mean(vals.mean(1) >= obs_mean))


def sized_paths(recs, ret_mat, f=0.10, start=2000.0):
    """The 10%-a-short account for each row of ret_mat (S x n returns): each short's margin is f x realised equity
    at its entry, capped by free cash; shorts may overlap; idle cash earns 0 (shortnew's sizing). Returns final
    equity (S,), month-end equity (S x months) and the month labels."""
    S, n = ret_mat.shape
    evs = []
    for i, t in enumerate(recs):
        e = date.fromisoformat(t["entry_day"]) + timedelta(days=1)
        x = t["exit_day"] + timedelta(days=1)
        evs.append((x, 0, i))
        evs.append((e, 1, i))
    evs.sort()
    first = date(2023, 1, 1) if min(date.fromisoformat(t["entry_day"]) for t in recs) >= date(2023, 1, 1) \
        else date(2022, 1, 1)
    last = max(t["exit_day"] for t in recs) + timedelta(days=1)
    months = []
    m = first
    while m <= last:
        months.append(m.strftime("%Y-%m"))
        m = date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    E = np.full(S, start)
    locked = np.zeros(S)
    margin = np.zeros((S, n))
    peak, mdd = E.copy(), np.zeros(S)
    eq_m = np.zeros((S, len(months)))
    mi = 0
    for day, kind, i in evs + [(date(9999, 1, 1), 2, -1)]:
        while mi < len(months) and day.strftime("%Y-%m") > months[mi]:
            eq_m[:, mi] = E
            mi += 1
        if kind == 2:
            break
        if kind == 1:
            mm = np.minimum(f * E, E - locked)
            mm = np.where(mm > 1.0, mm, 0.0)
            margin[:, i] = mm
            locked += mm
        else:
            mm = margin[:, i]
            locked -= mm
            E = E + mm * ret_mat[:, i]
            peak = np.maximum(peak, E)
            mdd = np.minimum(mdd, E / peak - 1)
    while mi < len(months):
        eq_m[:, mi] = E
        mi += 1
    return E, eq_m, months, mdd


def block_boot_p(x, block=3, seed=SEED + 7):
    """One-sided P that the mean of a monthly series is <= 0: moving-block bootstrap (circular), centred."""
    x = np.asarray(x, float)
    n = len(x)
    if n == 0:
        return None
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(B, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    sm = x[idx.reshape(B, -1)[:, :n]].mean(1)
    obs = x.mean()
    return float(np.mean(sm - obs >= obs))


def portfolio_check(recs, null_mat, tb):
    """Bar line 4: the 10%-a-short account vs T-bills (monthly, 3-month blocks) and vs null accounts (uncentred)."""
    r = np.array([t["ret"] for t in recs])[None, :]
    E, eq_m, months, mdd = sized_paths(recs, r)
    eq = np.concatenate([[2000.0], eq_m[0]])
    mret = eq[1:] / eq[:-1] - 1
    tbm = []
    for m in months:
        a = date(int(m[:4]), int(m[5:]), 1)
        b = date(a.year + (a.month == 12), a.month % 12 + 1, 1)
        rates = np.nan_to_num(tb.reindex([a + timedelta(days=i) for i in range((b - a).days)]).to_numpy())
        tbm.append(float(np.prod(1 + rates / 100 / 365) - 1))  # the first days of 2022 have no rate yet: 0
    x = mret - np.array(tbm)
    out = {"months": len(months), "end_2000": float(E[0]), "worst_drop": float(mdd[0]),
           "mean_monthly_minus_tbill": float(x.mean()), "P_vs_tbill": block_boot_p(x),
           "tbill_end_2000": float(2000 * np.prod(1 + np.array(tbm)))}
    if null_mat.size and (~np.isnan(null_mat)).any():
        vals, keep = null_pick(null_mat, np.random.default_rng(SEED + 9), B)
        sub = [t for t, k in zip(recs, keep) if k]
        En, _, _, _ = sized_paths(sub, vals)
        Er, _, _, _ = sized_paths(sub, np.array([t["ret"] for t in sub])[None, :])
        out["null_accounts_median_end"] = float(np.median(En))
        out["uncentred_share_null_accounts_at_least_as_good"] = float(np.mean(En >= Er[0]))
    else:
        out["null_accounts_median_end"] = None
        out["uncentred_share_null_accounts_at_least_as_good"] = None
    out["passes"] = bool(out["mean_monthly_minus_tbill"] > 0 and out["P_vs_tbill"] < ALPHA
                         and out["uncentred_share_null_accounts_at_least_as_good"] is not None
                         and out["uncentred_share_null_accounts_at_least_as_good"] < ALPHA)
    return out


def one_at_a_time(recs, start=2000.0):
    v, busy, n = start, None, 0
    for t in sorted(recs, key=lambda x: x["entry_day"]):
        e = date.fromisoformat(t["entry_day"])
        if busy is not None and e < busy:  # shortnew's rule: the next short only when none is open
            continue
        v *= 1 + t["ret"]
        busy = t["exit_day"]
        n += 1
    return v, n


def summarize(recs, nulls, tb, bar=True):
    if not recs:
        return {"trades": 0}
    r = np.array([t["ret"] for t in recs])
    tbr = np.array([t["tbill"] for t in recs])
    months = [t["month"] for t in recs]
    nm = np.nanmean(nulls, 1) if nulls.size and (~np.isnan(nulls)).any() else np.full(len(r), np.nan)
    has = ~np.isnan(nm)
    diff = (r - nm)[has]
    fund = np.array([t["funding"] for t in recs])
    alive = np.array([not t["liquidated"] for t in recs])
    v, n1 = one_at_a_time(recs)
    out = {"trades": len(r), "mean": float(r.mean()), "median": float(np.median(r)), "win_rate": float((r > 0).mean()),
           "mean_minus_tbill": float((r - tbr).mean()), "tbill_mean": float(tbr.mean()),
           "P_net_vs_tbill": month_boot_p(r - tbr, months),
           "null_mean": float(np.nanmean(nm)) if has.any() else None, "null_trades": int(has.sum()),
           "null_coin_trades_missing": int(np.isnan(nulls).sum()) if nulls.size else None,
           "mean_minus_null": float(diff.mean()) if len(diff) else None,
           "P_vs_null": month_boot_p(diff, [m for m, h in zip(months, has) if h]) if len(diff) else None,
           "uncentred_share_null_paths_at_least_as_good": uncentred(r.mean(), nulls) if has.any() else None,
           "liquidations": int(sum(t["liquidated"] for t in recs)),
           "delisted_exits": int(sum(t["reason"] == "delisted" for t in recs)),
           "mean_funding": float(fund[alive].mean()) if alive.any() else None,
           "median_funding": float(np.median(fund[alive])) if alive.any() else None,
           "worst_funding": float(fund.min()), "share_paying_funding": float((fund[alive] < 0).mean()),
           "worst": float(r.min()), "best": float(r.max()),
           "all_in_one_at_a_time_2000": v, "all_in_trades_taken": n1,
           "months_with_trades": len(set(months))}
    if bar:
        out["portfolio"] = portfolio_check(recs, nulls, tb)
        out["passes"] = bool(out["trades"] >= 30 and out["mean_minus_tbill"] > 0 and out["P_net_vs_tbill"] < ALPHA
                             and out["mean_minus_null"] is not None and out["mean_minus_null"] > 0
                             and out["P_vs_null"] < ALPHA
                             and out["uncentred_share_null_paths_at_least_as_good"] is not None
                             and out["uncentred_share_null_paths_at_least_as_good"] < ALPHA
                             and out["portfolio"]["passes"])
    else:
        out["sized_10pct_2000"] = float(sized_paths(recs, np.array([t["ret"] for t in recs])[None, :])[0][0])
    return out


def trade_rows(recs, nulls, label):
    out = []
    for t, nrow in zip(recs, nulls):
        out.append({"option": label, "venue": t["venue"], "inst": t["inst"], "key": t["key"], "set": t["set"],
                    "P": t["P"], "entry_day": t["entry_day"], "exit_day": str(t["exit_day"]), "days": t["days"],
                    "reason": t["reason"], "ret": t["ret"], "funding": t["funding"], "max_x": t["max_x"],
                    "c_in": t["c_in"], "c_out": t["c_out"], "mmr": t["mmr"], "tbill": t["tbill"],
                    "null_mean": float(np.nanmean(nrow)) if np.isfinite(nrow).any() else None,
                    "null_n": int(np.isfinite(nrow).sum())})
    return out


def run_period(period):
    rows, nulls, nmmr, info = load_all()
    tb = tbill_daily()
    IND, ALL = ("independent",), ("independent", "overlap")
    res = {"period": period, "info": info, "events_ok": defaultdict(int), "tests": {}, "context": {}}
    for r in rows:
        if r["period"] == period:
            res["events_ok"][f"{r['venue']} {r['set']}"] += 1
    trades = []
    spec = {"1_independent_7d": dict(sets=IND), "2_independent_7d_venue_margin": dict(sets=IND, venue_mmr=True),
            "3_with_binance_listed_7d": dict(sets=ALL)}
    for name, kw in spec.items():
        recs, nm = trade_table(rows, nulls, nmmr, tb, period, **kw)
        res["tests"][name] = summarize(recs, nm, tb, bar=True)
        trades += trade_rows(recs, nm, name)
        if name == "1_independent_7d":
            base_recs, base_nm = recs, nm
        if name == "3_with_binance_listed_7d":
            all_recs, all_nm = recs, nm
    # every wipe-out of tests 1-3 (and the old-Binance context set below)
    res["wipeouts"] = {k: [{"venue": t["venue"], "inst": t["inst"], "entry_day": t["entry_day"],
                            "exit_day": str(t["exit_day"]), "max_x": t["max_x"], "funding": t["funding"]}
                           for t in tr if t["liquidated"]]
                       for k, tr in (("test1", base_recs), ("test3", all_recs))}
    res["worst_squeezes_test1"] = [{"venue": t["venue"], "inst": t["inst"], "entry_day": t["entry_day"],
                                    "max_x": t["max_x"], "ret": t["ret"], "reason": t["reason"],
                                    "funding": t["funding"]} for t in sorted(base_recs, key=lambda x: -x["max_x"])[:12]]
    res["funding_test1"] = sorted([{"venue": t["venue"], "inst": t["inst"], "entry_day": t["entry_day"],
                                    "funding": t["funding"]} for t in base_recs], key=lambda x: x["funding"])[:10]
    # context options (never part of a verdict)
    C = res["context"]
    for v in ("okx", "hl"):
        sub = [(t, n) for t, n in zip(base_recs, base_nm) if t["venue"] == v]
        C[f"test1_{v}"] = summarize([x[0] for x in sub], np.array([x[1] for x in sub]).reshape(-1, 10), tb, bar=False)
        sub = [(t, n) for t, n in zip(all_recs, all_nm) if t["venue"] == v]
        C[f"test3_{v}"] = summarize([x[0] for x in sub], np.array([x[1] for x in sub]).reshape(-1, 10), tb, bar=False)
    for y in sorted({t["P"][:4] for t in all_recs}):
        sub = [(t, n) for t, n in zip(base_recs, base_nm) if t["P"][:4] == y]
        C[f"test1_year_{y}"] = summarize([x[0] for x in sub], np.array([x[1] for x in sub]).reshape(-1, 10), tb,
                                         bar=False)
        sub = [(t, n) for t, n in zip(all_recs, all_nm) if t["P"][:4] == y]
        C[f"test3_year_{y}"] = summarize([x[0] for x in sub], np.array([x[1] for x in sub]).reshape(-1, 10), tb,
                                         bar=False)
    sub = [(t, n) for t, n in zip(all_recs, all_nm) if t["set"] == "overlap"]
    C["overlap_only"] = summarize([x[0] for x in sub], np.array([x[1] for x in sub]).reshape(-1, 10), tb, bar=False)
    opts = {"hold30": dict(hold=30), "lev2": dict(lev=2.0), "no_funding": dict(use_funding=False),
            "double_costs": dict(cost_mult=2.0), "entry_day_later": dict(shift=1), "mmr_10pct": dict(mmr=0.10)}
    for name, kw in opts.items():
        for sname, sets in (("test1", IND), ("test3", ALL)):
            recs, nm = trade_table(rows, nulls, nmmr, tb, period, sets, **kw)
            C[f"{sname}_{name}"] = summarize(recs, nm, tb, bar=False)
            if name == "hold30" and sname == "test1":
                trades += trade_rows(recs, nm, "context_test1_hold30")
    for flag in ("True", "False"):
        recs, nm = trade_table(rows, nulls, nmmr, tb, period, ALL, subset=lambda r: r["venue"] == "okx"
                               and r.get("pre_market") == flag)
        C[f"test3_okx_pre_market_{flag}"] = summarize(recs, nm, tb, bar=False)
    recs, nm = trade_table(rows, nulls, nmmr, tb, period, ("old_binance",))
    C["old_binance_coins"] = summarize(recs, nm, tb, bar=False)
    trades += trade_rows(recs, nm, "context_old_binance")
    res["wipeouts"]["old_binance"] = [{"venue": t["venue"], "inst": t["inst"], "entry_day": t["entry_day"],
                                       "max_x": t["max_x"]} for t in recs if t["liquidated"]]
    # sizing on test 1 (context): 5, 10, 20% a short
    if base_recs:
        r1 = np.array([t["ret"] for t in base_recs])[None, :]
        res["sizing_test1"] = {str(f): {"end": float(sized_paths(base_recs, r1, f)[0][0]),
                                        "worst_drop": float(sized_paths(base_recs, r1, f)[3][0])}
                               for f in (0.05, 0.10, 0.20, 1.0)}
    out = HERE / ("results_scored.json" if period == "score" else "results_context.json")
    out.write_text(json.dumps(res, indent=1, default=str))
    with open(HERE / f"trades_{period}.csv", "w", newline="", encoding="utf-8") as fh:
        if trades:
            w = csv.DictWriter(fh, fieldnames=list(trades[0]))
            w.writeheader()
            for t in trades:
                w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in t.items()})
    keys = ("trades", "mean", "median", "mean_minus_tbill", "P_net_vs_tbill", "null_mean", "P_vs_null",
            "uncentred_share_null_paths_at_least_as_good", "liquidations", "passes")
    for k, v in res["tests"].items():
        print(k, {kk: v.get(kk) for kk in keys}, {kk: v.get("portfolio", {}).get(kk) for kk in (
            "end_2000", "P_vs_tbill", "uncentred_share_null_accounts_at_least_as_good", "passes")})


# ---------------------------------------------------------------- paths and benchmarks (context)
def cmd_paths():
    rows, _, _, _ = load_all()
    out = {}
    for period in ("score", "context"):
        for sname, sets in (("independent", ("independent",)), ("with_binance_listed", ("independent", "overlap")),
                            ("old_binance", ("old_binance",))):
            P = []
            for r in rows:
                if r["period"] != period or r["set"] not in sets:
                    continue
                k = r["perp"].k
                e = r["e"]
                if e not in k.index:
                    continue
                base = k.loc[e, "close"]
                P.append([k["close"].get(e + timedelta(days=dd), np.nan) / base for dd in (1, 3, 7, 14, 30)])
            A = np.array(P, float).reshape(-1, 5)
            out[f"{period}_{sname}"] = {"events": len(P), "by_day": {
                str(dd): {"n": int(np.isfinite(A[:, j]).sum()), "mean": float(np.nanmean(A[:, j]) - 1),
                          "median": float(np.nanmedian(A[:, j]) - 1),
                          "share_below": float(np.nanmean(A[:, j][np.isfinite(A[:, j])] < 1))}
                for j, dd in enumerate((1, 3, 7, 14, 30))} if len(P) else {}}
    tb = tbill_daily()
    bench = {}
    a, b = date(2023, 1, 1), LAST_EXIT
    for s in ("BTCUSDT", "SOLUSDT"):
        rows_ = json.loads((SCRATCH / "bench" / f"{s}.json").read_text())
        cl = {datetime.fromtimestamp(r[0] / 1000, tz=timezone.utc).date(): float(r[4]) for r in rows_}
        g = cl[b] / cl[a - timedelta(days=1)]
        bench[s] = {"from": str(a - timedelta(days=1)), "to": str(b), "dollars_2000": 2000 * g}
    yrs = (b - a).days / 365.25
    bench["SOL_staked_5pct_dollars_2000"] = bench["SOLUSDT"]["dollars_2000"] * 1.05 ** yrs
    bench["tbills_dollars_2000"] = 2000 * float(np.prod(
        1 + tb.reindex([a + timedelta(days=i) for i in range((b - a).days + 1)]).to_numpy() / 100 / 365))
    out["benchmarks"] = bench
    (HERE / "paths.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def cmd_checks():
    """Data mechanics only (no return): missing candles and funding inside each event's 7-day window, funding
    intervals, odd candles, null coins without data, and OKX's API days against its 1-minute files.
    Writes data_checks.json."""
    rows, nulls, _, info = load_all()
    out = {"events": len(rows), "missing_days": {}, "no_funding_in_window": [], "funding_hours": defaultdict(int),
           "bad_candles": {}, "okx_mmr": info}
    for r in rows:
        p, e = r["perp"], r["e"]
        want = [e + timedelta(days=i) for i in range(HOLD + 1)]
        miss = [x for x in want if x not in p.pos and x <= p.last]
        if miss:
            out["missing_days"][f"{r['venue']}:{r['inst']}"] = len(miss)
        k = p.k.loc[[x for x in want if x in p.pos]]
        bad = int(((k["high"] < k["close"]) | (k["close"] <= 0) | k["close"].isna()).sum())
        if bad:
            out["bad_candles"][f"{r['venue']}:{r['inst']}"] = bad
        a = pd.Timestamp(e, tz="UTC").value
        b = pd.Timestamp(e + timedelta(days=HOLD), tz="UTC").value
        ft = p.ft_ns[(p.ft_ns > a) & (p.ft_ns <= b)]
        if not len(ft):
            out["no_funding_in_window"].append(f"{r['venue']}:{r['inst']}")
        for g in np.round(np.diff(ft) / 3.6e12).astype(int):
            out["funding_hours"][f"{r['venue']} {g}h"] += 1
    draws = json.loads((HERE / "null_draws.json").read_text())
    out["null_coins_without_data"] = sorted({f"{k.split()[0]}:{c}" for k, v in draws.items() for c in v["coins"]
                                             if (k.split()[0], c) not in nulls})
    # OKX: daily candles from the API against the same days rebuilt from 1-minute files (where both exist)
    diffs = []
    for f in (SCRATCH / "okx_files").glob("*.csv"):
        inst = f.stem.rsplit("_", 1)[0]
        api = list((SCRATCH / "okx_api").glob(f"{inst}_*.json"))
        if not api:
            continue
        fd = pd.read_csv(f)
        fd["day"] = pd.to_datetime(fd["day"]).dt.date
        fd = fd[fd["minutes"] == 1440].set_index("day")
        k = okx_candles(inst)
        for dd in fd.index:
            if dd in k.index:
                for c in ("high", "close"):
                    diffs.append(abs(fd.loc[dd, c] / k.loc[dd, c] - 1))
    out["okx_api_vs_files"] = {"days_compared": len(diffs) // 2,
                               "max_rel_diff": float(max(diffs)) if diffs else None,
                               "share_over_0.1pct": float(np.mean(np.array(diffs) > 0.001)) if diffs else None}
    out["funding_hours"] = dict(sorted(out["funding_hours"].items()))
    (HERE / "data_checks.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: (v if not isinstance(v, (dict, list)) or len(v) < 25 else len(v)) for k, v in out.items()},
                     indent=1, default=str))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", action="store_true")
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--period")
    ap.add_argument("--paths", action="store_true")
    a = ap.parse_args()
    if a.checks:
        cmd_checks()
    elif a.load:
        cmd_load()
    elif a.paths:
        cmd_paths()
    elif a.period:
        run_period(a.period)
