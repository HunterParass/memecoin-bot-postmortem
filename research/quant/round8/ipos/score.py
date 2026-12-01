"""Score the frozen rules once on the scored IPOs (priced 2018-01-01 to 2025-11-30; 36 months: to 2023-11-30).

Usage: python -I score.py   -> results.json (everything RESULTS.md reports, fitting numbers copied in)
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, SEED, dump_json, load_json, raw  # noqa: E402
from core import boot_p, month_of, side_cost  # noqa: E402
from study import BLOCK, HOLDS, Study, ct_stats, factor_after, stats  # noqa: E402

LO, HI, HI36 = "2018-01-01", "2025-11-30", "2023-11-30"


def tbill_daily(P):
    """Daily idle-cash return from Treasury's monthly average T-bill rate (the latest month known on each day)."""
    d = json.load(open(raw("fred", "tbill_avg.json")))["data"]
    mon = {int(r["record_date"][:7].replace("-", "")): float(r["avg_interest_rate_amt"]) for r in d}
    keys = sorted(mon)
    out = np.zeros(P.T)
    for t in range(P.T):
        ym = int(P.cal[t]) // 100
        i = np.searchsorted(keys, ym, side="right") - 1
        out[t] = mon[keys[max(i, 0)]] / 100 / 252
    return out


def path_stats(daily):
    v = np.cumprod(1 + daily)
    peak = np.maximum.accumulate(v)
    years = len(daily) / 252
    return {"end_per_2000": float(2000 * v[-1]), "cagr": float(v[-1] ** (1 / years) - 1) if years > 0 else np.nan,
            "max_drawdown": float((v / peak - 1).min()), "years": years}


def calendar_portfolio(S, items, tb, s0, s1):
    """Equal weights across all open positions each day (entered at their entry close, left at their exit close),
    idle money in T-bills. Entry and exit costs are taken on the position's first and last day."""
    P = S.P
    sr = np.zeros(P.T)
    cnt = np.zeros(P.T)
    for rec, e, x in items:
        tr = P.total_return(rec["sym"])
        last = min(x, s1)
        if last <= e:
            continue
        r = tr[e + 1:last + 1] / tr[e:last]
        r = np.where(np.isfinite(r), r, 1.0)
        me = None
        if e == rec["d1"] and np.isfinite(rec["open1"]) and rec["open1"] > 0:
            me = float(P.close[e, rec["j"]]) / rec["open1"] - 1
        ce = float(side_cost(S.ipo_cap(rec, e), P.move(rec["sym"], e) if me is None else me))
        r[0] *= 1 - ce
        if x <= s1:
            r[-1] *= 1 - float(side_cost(S.ipo_cap(rec, x), P.move(rec["sym"], x)))
        sr[e + 1:last + 1] += r - 1
        cnt[e + 1:last + 1] += 1
    ret = np.where(cnt > 0, sr / np.maximum(cnt, 1), tb)
    return ret[s0 + 1:s1 + 1], cnt[s0 + 1:s1 + 1]


def bh_portfolio(S, items, tb, s0, s1):
    """A $2,000 account that puts an equal slice of its value into each new IPO at its entry close and leaves each
    position alone until its exit (no daily rebalancing); exits go to cash (T-bills), which funds the next entries
    first. Costs on entry and exit. Returns the daily account values from s0 to s1 (start = 1)."""
    P = S.P
    by_e = defaultdict(list)
    for rec, e, x in items:
        if s0 <= e < s1:
            by_e[e].append((rec, x))
    cash, pos = 1.0, []  # pos: [value, sym, exit day, rec]
    out = np.ones(s1 - s0 + 1)
    for t in range(s0, s1 + 1):
        if t > s0:
            cash *= 1 + tb[t]
            for p in pos:
                tr = P.total_return(p[1])
                g = tr[t] / tr[t - 1]
                p[0] *= g if np.isfinite(g) else 1.0
        keep = []
        for p in pos:  # exits at today's close
            if p[2] == t:
                cash += p[0] * (1 - float(side_cost(S.ipo_cap(p[3], t), P.move(p[1], t))))
            else:
                keep.append(p)
        pos = keep
        for k, (rec, x) in enumerate(by_e.get(t, [])):  # entries at today's close
            wealth = cash + sum(p[0] for p in pos)
            amt = wealth / (len(pos) + 1)
            if amt > cash:  # sell the others pro rata for the rest
                need = amt - cash
                tot = sum(p[0] for p in pos)
                for p in pos:
                    p[0] -= need * p[0] / tot
                cash = amt
            cash -= amt
            me = None
            if t == rec["d1"] and np.isfinite(rec["open1"]) and rec["open1"] > 0:
                me = float(P.close[t, rec["j"]]) / rec["open1"] - 1
            ce = float(side_cost(rec["cap1"], P.move(rec["sym"], t) if me is None else me))
            pos.append([amt * (1 - ce), rec["sym"], x, rec])
        out[t - s0] = cash + sum(p[0] for p in pos)
    return out


def coinbase_close(pair, P):
    rows = json.load(open(raw("coinbase", f"{pair}.json")))
    m = {}
    for t, lo, hi, op, cl, vol in rows:
        d = int(datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y%m%d"))
        m[d] = cl
    return m


def main():
    S = Study()
    P = S.P
    frozen = load_json(os.path.join(HERE, "frozen.json"))
    X = frozen["hot_X"]
    sc = [x for x in S.ipos if LO <= x["priced"] <= HI]
    sc36 = [x for x in sc if x["priced"] <= HI36]
    lo = int(month_of(20180101))
    hi = int(month_of(20251231))
    out = {"frozen": frozen, "scored_ipos": len(sc), "holds": {}, "variants": {}}

    # ---- all IPOs by hold ----
    R = {}
    for h, H in HOLDS.items():
        R[h] = S.evaluate(S.entries_day1(sc36 if h == "36m" else sc, H))
        out["holds"][h] = stats(R[h], lo, hi, BLOCK[h])

    # ---- the variants ----
    v4_items = S.entries_lock(sc, 126, 2)
    ITEMS = {"V1_all_12m": S.entries_day1(sc, HOLDS["12m"]),
             "V2_big": S.entries_day1([x for x in sc if x["big"]], HOLDS["12m"]),
             "V3_hot": S.entries_day1([x for x in sc if np.isfinite(x["pop"]) and x["pop"] >= X], HOLDS["12m"]),
             "V4_after_lockup": v4_items,
             # amendment 6: the same rule with every IPO whose pop is unknown counted as hot (part of V3's bar)
             "V3_hot_unknown_as_hot": S.entries_day1([x for x in sc if not np.isfinite(x["pop"]) or x["pop"] >= X],
                                                     HOLDS["12m"])}
    hi4 = int(month_of(int(P.cal[max(e for _, e, _ in v4_items)])))
    for k, items in ITEMS.items():
        r = R["12m"] if k == "V1_all_12m" else S.evaluate(items)
        st = stats(r, lo, hi4 if k == "V4_after_lockup" else hi, 6 if k == "V4_after_lockup" else 12)
        ct = ct_stats(S.calendar_time(items))
        st["calendar_time"] = ct
        st["passes"] = bool(st["ex_spy"] > 0 and st["ex_null"] > 0 and st["p_spy"] < 0.01 and st["p_null"] < 0.01
                            and ct["mean_monthly_ex_spy"] > 0 and ct["mean_monthly_ex_null"] > 0
                            and ct["p_spy"] < 0.01 and ct["p_null"] < 0.01)
        out["variants"][k] = st
    v3b = out["variants"].pop("V3_hot_unknown_as_hot")
    out["variants"]["V3_hot"]["unknown_as_hot"] = v3b
    out["variants"]["V3_hot"]["passes"] = bool(out["variants"]["V3_hot"]["passes"] and v3b["passes"])

    # V5: the IPO ETF against SPY, month by month over its whole life
    out["variants"]["V5_ipo_etf"] = etf_test(S)

    # ---- cost stress (every stock cost doubled) ----
    out["stress_x2"] = {}
    for k, items in (("V1_all_12m", S.entries_day1(sc, 252)),
                     ("V2_big", S.entries_day1([x for x in sc if x["big"]], 252)),
                     ("V3_hot", S.entries_day1([x for x in sc if np.isfinite(x["pop"]) and x["pop"] >= X], 252)),
                     ("V4_after_lockup", v4_items)):
        r = S.evaluate(items, mult=2.0)
        out["stress_x2"][k] = {"mean_net": float(np.mean(r["net"])), "ex_spy": float(np.mean(r["net"] - r["spy"])),
                               "ex_null": float(np.nanmean(r["net"] - r["null"]))}

    # ---- by IPO year and group (12 months) ----
    r12 = R["12m"]
    yrs = np.array([int(P.cal[e]) // 10000 for e in r12["e"]])
    items12 = S.entries_day1(sc, 252)
    pyear = np.array([rec["year"] for rec, _, _ in items12])
    foreign = np.array([rec["foreign"] for rec, _, _ in items12])
    by = {}
    groups = {str(y): pyear == y for y in range(2018, 2026)}
    groups.update({"2018-19": (pyear <= 2019), "2020-21 boom": (pyear >= 2020) & (pyear <= 2021),
                   "2022-25": pyear >= 2022, "US issuers": foreign == 0, "foreign issuers": foreign == 1})
    for g, m in groups.items():
        if m.sum() == 0:
            continue
        sub = {k: v[m] for k, v in r12.items()}
        st = stats(sub, lo, hi, 12, B=2000)
        by[g] = st
    out["by_group_12m"] = by
    out["entry_years_12m"] = dict(Counter(yrs.tolist()))

    # ---- by group for 36 months ----
    r36 = R["36m"]
    items36 = S.entries_day1(sc36, 756)
    py36 = np.array([rec["year"] for rec, _, _ in items36])
    out["by_group_36m"] = {}
    for g, m in {"2018-19": py36 <= 2019, "2020-21 boom": (py36 >= 2020) & (py36 <= 2021),
                 "2022-23": py36 >= 2022}.items():
        if m.sum():
            out["by_group_36m"][g] = stats({k: v[m] for k, v in r36.items()}, lo, hi, 12, B=2000)

    # ---- first-day pop, below offer ----
    out["pop"] = pop_table(S)
    out["below_offer"] = below_offer(S, sc)

    # ---- lock-up window ----
    out["lockup"] = lockup(S, sc, v4_items)

    # ---- money ----
    tb = tbill_daily(P)
    s0 = P.day(20180102) - 1
    s1 = P.T - 1
    spy = P.total_return("SPY")
    port, cnt = calendar_portfolio(S, items12, tb, s0, s1)
    spy_d = spy[s0 + 1:s1 + 1] / spy[s0:s1] - 1
    out["portfolio_V1"] = {**path_stats(port), "positions_mean": float(cnt.mean()), "positions_max": int(cnt.max()),
                           "days_with_none": int((cnt == 0).sum()), "spy": path_stats(spy_d),
                           "start": int(P.cal[s0]), "end": int(P.cal[s1])}
    yearly = defaultdict(lambda: [1.0, 1.0])
    for t in range(len(port)):
        y = int(P.cal[s0 + 1 + t]) // 10000
        yearly[y][0] *= 1 + port[t]
        yearly[y][1] *= 1 + spy_d[t]
    out["portfolio_V1"]["by_year"] = {y: [v[0] - 1, v[1] - 1] for y, v in sorted(yearly.items())}
    for k, sel in (("portfolio_V2", [x for x in sc if x["big"]]),
                   ("portfolio_V3", [x for x in sc if np.isfinite(x["pop"]) and x["pop"] >= X])):
        p2, c2 = calendar_portfolio(S, S.entries_day1(sel, 252), tb, s0, s1)
        out[k] = {**path_stats(p2), "positions_mean": float(c2.mean())}
    # the same accounts without daily rebalancing (added after the first scoring run: the plan's daily equal
    # weights sell every one-day spike of a tiny IPO at the close, a gain a buy-and-hold buyer never gets)
    for k, sel in (("bh_V1", sc), ("bh_V2", [x for x in sc if x["big"]]),
                   ("bh_V3", [x for x in sc if np.isfinite(x["pop"]) and x["pop"] >= X])):
        v = bh_portfolio(S, S.entries_day1(sel, 252), tb, s0, s1)
        d = v[1:] / v[:-1] - 1
        out[k] = path_stats(d)
        if k == "bh_V1":
            yr = defaultdict(lambda: 1.0)
            for t in range(len(d)):
                yr[int(P.cal[s0 + 1 + t]) // 10000] *= 1 + d[t]
            out[k]["by_year"] = {y: g - 1 for y, g in sorted(yr.items())}
    st = out["holds"]["12m"]
    out["per_ipo_2000"] = {"ipo": 2000 * (1 + st["mean_net"]), "spy": 2000 * (1 + st["mean_spy"]),
                           "null": 2000 * (1 + st["mean_null"]), "median_ipo": 2000 * (1 + st["median_net"])}
    out["compare"] = compare(S, s0, s1)
    # amendment 9 sizing: the dividend part of Nasdaq-listed IPOs' 12-month returns (NYSE IPOs have none recorded)
    dp = [float(P.total_return(rec["sym"])[x] / P.total_return(rec["sym"])[e]
                - P.close[x, rec["j"]] / P.close[e, rec["j"]]) for rec, e, x in items12 if rec["sym"] in S.nasdaq]
    out["ipo_dividend_part_12m"] = {"nasdaq_listed_ipos": len(dp), "mean": float(np.mean(dp)),
                                    "share_with_any": float(np.mean(np.array(dp) > 1e-9)),
                                    "nyse_or_other_ipos": len(items12) - len(dp)}
    # sensitivity: the null drawn from the full pool (NYSE stocks price only)
    S2 = Study(pool="all")
    sc2 = [x for x in S2.ipos if LO <= x["priced"] <= HI]
    out["sensitivity_full_pool_V1"] = stats(S2.evaluate(S2.entries_day1(sc2, 252)), lo, hi, 12, B=2000)
    out["fitting"] = load_json(os.path.join(HERE, "fit_results.json"))
    out["div_stats"] = {k: v for k, v in P.div_stats.items() if k != "dropped_list"}
    out["coverage"] = coverage(S)
    dump_json(out, os.path.join(HERE, "results.json"))
    for k, v in out["variants"].items():
        print(k, {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items()
                  if kk in ("n", "mean_net", "ex_spy", "p_spy", "ex_null", "p_null", "passes")})


def etf_test(S):
    P = S.P
    out = {}
    for sym in ("IPO", "QQQ", "IWM"):
        tr = P.total_return(sym)
        spy = P.total_return("SPY")
        t0 = int(np.argmax(np.isfinite(tr)))
        # month ends from the first full month
        ends = [t for t in range(t0, P.T - 1) if int(P.cal[t]) // 100 != int(P.cal[t + 1]) // 100] + [P.T - 1]
        ends = [t for t in ends if t > t0]
        a, b = tr[ends], spy[ends]
        ra, rb = a[1:] / a[:-1] - 1, b[1:] / b[:-1] - 1
        months = np.array([int(month_of(int(P.cal[t]))) for t in ends[1:]])
        d = ra - rb
        m, p, q5, q95 = boot_p(months, d, months.min(), months.max(), np.random.default_rng(SEED), block=3)
        n_years = (ends[-1] - ends[0]) / 252
        cost = (1 - 0.0005) ** 2
        g_a = a[-1] / a[0] * cost
        g_b = b[-1] / b[0]
        va, vb = a / a[0], b / b[0]
        dd = lambda v: float((v / np.maximum.accumulate(v) - 1).min())  # noqa: E731
        res = {"start": int(P.cal[ends[0]]), "end": int(P.cal[ends[-1]]), "months": int(len(d)),
               "mean_monthly_diff": m, "p": p, "diff_5_95": [q5, q95],
               "end_per_2000": float(2000 * g_a), "spy_end_per_2000": float(2000 * g_b),
               "cagr": float(g_a ** (1 / n_years) - 1), "spy_cagr": float(g_b ** (1 / n_years) - 1),
               "max_drawdown": dd(va), "spy_max_drawdown": dd(vb)}
        # by calendar year and from 2018
        yr = {}
        for t1, t2 in zip(ends[:-1], ends[1:]):
            y = int(P.cal[t2]) // 10000
            yr.setdefault(y, [1.0, 1.0])
            yr[y][0] *= tr[t2] / tr[t1]
            yr[y][1] *= spy[t2] / spy[t1]
        res["by_year"] = {y: [v[0] - 1, v[1] - 1] for y, v in yr.items()}
        k18 = [i for i, t in enumerate(ends) if int(P.cal[t]) >= 20171229][0]
        res["from_2018_end_per_2000"] = float(2000 * a[-1] / a[k18] * cost)
        res["from_2018_spy_end_per_2000"] = float(2000 * b[-1] / b[k18])
        m18 = months >= int(month_of(20180101))
        mm, pp, _, _ = boot_p(months[m18], d[m18], months[m18].min(), months[m18].max(),
                              np.random.default_rng(SEED), block=3)
        res["from_2018_mean_monthly_diff"], res["from_2018_p"] = mm, pp
        if sym == "IPO":
            res["passes"] = bool(m > 0 and p < 0.01)
        out[sym] = res
    return {**out["IPO"], "context_QQQ": out["QQQ"], "context_IWM": out["IWM"]}


def pop_table(S):
    by = defaultdict(list)
    flagged = Counter()
    for x in S.ipos:
        if x["priced"] < "2010-01-01":
            continue
        y = x["year"]
        if np.isfinite(x["pop"]):
            by[y].append(x["pop"])
        flagged["split check: " + x["split_src"]] += 1
        if not np.isfinite(x["pop"]):
            flagged["pop unknown"] += 1
    tab = {y: {"n": len(v), "mean": float(np.mean(v)), "median": float(np.median(v)),
               "share_up": float(np.mean(np.array(v) > 0)), "share_over_50": float(np.mean(np.array(v) >= 0.5))}
           for y, v in sorted(by.items())}
    allv = [p for v in by.values() for p in v]
    sc = [p for y, v in by.items() if y >= 2018 for p in v]
    return {"by_year": tab, "all_2010_2025": {"n": len(allv), "mean": float(np.mean(allv)),
                                               "median": float(np.median(allv))},
            "scored_2018_2025": {"n": len(sc), "mean": float(np.mean(sc)), "median": float(np.median(sc)),
                                 "share_up": float(np.mean(np.array(sc) > 0))},
            "flags": dict(flagged)}


def below_offer(S, sc):
    P = S.P
    out = {}
    for lab, H, cut in (("1y", 252, "2025-11-30"), ("3y", 756, "2023-11-30")):
        below, n, gone = 0, 0, Counter()
        for x in sc:
            if x["priced"] > cut or not np.isfinite(x["pop"]):
                continue
            t = x["d1"] + H
            if t > P.T - 1:
                continue
            price = float(P.close[t, x["j"]]) * factor_after(S.splits.get(x["sym"]), int(P.cal[t]))
            n += 1
            below += price < x["offer"]
        for r in S.all_kept:
            if LO <= r["priced"] <= cut and r["match"] != "matched":
                gone[r["fate"]] += 1
        out[lab] = {"n_with_prices": n, "share_below": below / n if n else np.nan, "missing_by_fate": dict(gone)}
        # bounds: every bankrupt / other-delisted missing IPO below its offer; acquired ones above
        bad = gone["bankrupt"] + gone["delisted-other"]
        tot = n + sum(gone.values())
        out[lab]["share_below_if_failed_below_acquired_above"] = (below + bad) / tot if tot else np.nan
        out[lab]["share_below_if_all_missing_below"] = (below + sum(gone.values())) / tot if tot else np.nan
    return out


def lockup(S, sc, v4_items):
    P = S.P
    spy = P.total_return("SPY")
    ks = np.arange(-20, 21)
    ps, pn, how = [], [], Counter()
    so_s, so_n, so_m = [], [], []
    for x in sc:
        d0 = P.day(x["lock"])
        how[x["lock_how"]] += 1
        if d0 - 20 < x["d1"] or d0 + 20 > P.T - 1:
            continue
        tr = P.total_return(x["sym"])
        base = d0 - 20
        s = tr[d0 + ks] / tr[base] - 1
        m = spy[d0 + ks] / spy[base] - 1
        pick, _ = S.null_matches(x, base)
        if pick:
            nv = np.mean([P.total_return(S.pool.sym[i])[d0 + ks] / P.total_return(S.pool.sym[i])[base] - 1
                          for i in pick], axis=0)
        else:
            nv = np.full(len(ks), np.nan)
        ps.append(s - m)
        pn.append(s - nv)
        # stay out from day -10 to day +2 (gross, no costs)
        a, b = d0 - 10, d0 + 2
        g = tr[b] / tr[a] - 1
        pick2, _ = S.null_matches(x, a)
        ng = np.mean([P.total_return(S.pool.sym[i])[b] / P.total_return(S.pool.sym[i])[a] - 1 for i in pick2]) \
            if pick2 else np.nan
        so_s.append(g - (spy[b] / spy[a] - 1))
        so_n.append(g - ng)
        so_m.append(int(month_of(int(P.cal[a]))))
    ps, pn = np.array(ps), np.array(pn)
    so_m = np.array(so_m)
    lo, hi = int(so_m.min()), int(so_m.max())
    ms, p_s, _, _ = boot_p(so_m, np.array(so_s), lo, hi, np.random.default_rng(SEED), block=3)
    mn, p_n, _, _ = boot_p(so_m, np.array(so_n), lo, hi, np.random.default_rng(SEED + 1), block=3)
    out = {"n": int(len(ps)), "lock_how": dict(how), "days": ks.tolist(),
           "path_vs_spy_mean": np.nanmean(ps, 0).tolist(), "path_vs_null_mean": np.nanmean(pn, 0).tolist(),
           "path_vs_spy_median": np.nanmedian(ps, 0).tolist(),
           "stay_out_m10_p2": {"mean_vs_spy": ms, "p_below0_vs_spy": 1 - p_s if np.isfinite(p_s) else np.nan,
                               "mean_vs_null": mn, "p_below0_vs_null": 1 - p_n if np.isfinite(p_n) else np.nan,
                               "note": "P here = share of resamples with mean >= 0 (staying out helps if the "
                                       "window's return is below 0)"}}
    out["v4_random_days"] = random_days(S, v4_items)
    return out


def random_days(S, items, nsets=1000, H=126):
    """For each V4 trade, the same stock bought on random days 60-500 trading days after day 1 (not within 15 days
    of its lock-up day 0); excess over SPY after costs. The share of random sets with a mean at least the real one."""
    P = S.P
    spy = P.total_return("SPY")
    rng = np.random.default_rng(SEED)
    real, pools = [], []
    for rec, e, x in items:
        tr = P.total_return(rec["sym"])
        c = P.close[:, rec["j"]].astype(float)
        d0 = P.day(rec["lock"])
        ts = np.arange(rec["d1"] + 60, min(rec["d1"] + 500, P.T - 1 - H) + 1)
        ts = ts[np.abs(ts - d0) > 15]
        if len(ts) == 0:
            continue
        g = tr[ts + H] / tr[ts] - 1
        cap = rec["cap1"] * c / rec["adj1"]
        mv = np.r_[0.0, c[1:] / c[:-1] - 1]
        net = (1 + g) * (1 - side_cost(cap[ts], mv[ts])) * (1 - side_cost(cap[ts + H], mv[ts + H])) - 1
        ex = net - (spy[ts + H] / spy[ts] - 1)
        gr = tr[x] / tr[e] - 1
        rn = (1 + gr) * (1 - side_cost(cap[e], mv[e])) * (1 - side_cost(cap[x], mv[x])) - 1
        real.append(rn - (spy[x] / spy[e] - 1))
        pools.append(ex[np.isfinite(ex)])
    real_mean = float(np.mean(real))
    sets = np.array([np.mean([p[rng.integers(len(p))] for p in pools if len(p)]) for _ in range(nsets)])
    return {"real_mean_ex_spy": real_mean, "random_mean_ex_spy": float(sets.mean()),
            "share_random_at_least_real": float(np.mean(sets >= real_mean)), "trades": len(real)}


def compare(S, s0, s1):
    P = S.P
    spy = P.total_return("SPY")
    out = {"spy": path_stats(spy[s0 + 1:s1 + 1] / spy[s0:s1] - 1)}
    for pair in ("BTC-USD", "SOL-USD"):
        m = coinbase_close(pair, P)
        days = sorted(d for d in m if d >= int(P.cal[s0]) and d <= int(P.cal[s1]))
        v = np.array([m[d] for d in days])
        yrs = (len(days) - 1) / 365.25
        out[pair] = {"start": days[0], "end": days[-1], "end_per_2000": float(2000 * v[-1] / v[0]),
                     "cagr": float((v[-1] / v[0]) ** (1 / yrs) - 1),
                     "max_drawdown": float((v / np.maximum.accumulate(v) - 1).min())}
        if pair == "SOL-USD":
            out["SOL staked (~5% a year on top)"] = {"end_per_2000": float(2000 * v[-1] / v[0] * 1.05 ** yrs)}
    return out


def coverage(S):
    tab = defaultdict(Counter)
    for r in S.all_kept:
        if r["priced"] < "2010-01-01":
            continue
        y = r["priced"][:4]
        tab[y]["kept"] += 1
        if r["match"] == "matched":
            tab[y]["with_prices"] += 1
        else:
            tab[y]["no_prices:" + r["fate"]] += 1
            tab[y]["why:" + r["match"]] += 1
    excl = defaultdict(Counter)
    for r in csv.DictReader(open(os.path.join(HERE, "deals.csv"))):
        if r["priced"] >= "2010-01-01" and r["excl2"]:
            excl[r["priced"][:4]][r["excl2"]] += 1
    for r in csv.DictReader(open(os.path.join(HERE, "deals_all.csv"))):
        if "2010-01-01" <= r["priced"] <= HI and r["excl1"]:
            excl[r["priced"][:4]][r["excl1"]] += 1
    return {"by_year": {y: dict(c) for y, c in sorted(tab.items())},
            "excluded_by_year": {y: dict(c) for y, c in sorted(excl.items())}}


if __name__ == "__main__":
    main()
