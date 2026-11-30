"""The single scored run (PLAN.md sections 1, 4, 6, 7): C1-C4 on their histories, B1 on 2021+ entries with the
frozen Y, the nulls, the $2,000 account and the sensitivities.

Usage: python -I score.py   -> results.json
"""
import bisect
import datetime as dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import fit_b  # noqa: E402
import spac as B  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
K = 5
LEVEL = 0.05 / K
FUNDS = {"C1": "MNA", "C2": "MRGR", "C3": "ARB", "C4": "MERFX"}
EXTRA = ["ARBFX", "GABCX"]
SCORE_START = dt.date(2021, 1, 1)
NULL_DRAWS = 10_000
WINDOWS = {"2008": (dt.date(2007, 10, 1), dt.date(2009, 6, 30)), "2020": (dt.date(2020, 2, 1), dt.date(2020, 3, 31)),
           "2022": (dt.date(2022, 1, 1), dt.date(2022, 12, 31))}


def series(t):
    s = C.yahoo("yahoo_funds", t)
    return s["dates"], C.total_return_index(s)


def window_fall(dates, idx, a, b):
    ii = [i for i, d in enumerate(dates) if a <= d <= b]
    if len(ii) < 5 or dates[0] > a:
        return None
    x = idx[ii[0]:ii[-1] + 1]
    return float((x / np.maximum.accumulate(x)).min() - 1)


def fund_block(t, rf, spy_m, first_key=None, last_key=None):
    dates, idx = series(t)
    cash = C.cash_index(dates, rf)
    m = C.monthly(dates, idx, first_key, last_key)
    mc = dict(C.monthly(dates, cash))
    keys = [k for k, r in m]
    r = np.array([v for k, v in m])
    f = np.array([mc[k] for k in keys])
    ov = np.array([k in spy_m for k in keys])  # SPY starts in Feb 1993: SPY comparisons use the common months
    s = np.array([spy_m[k] for k in keys if k in spy_m])
    st = C.stats(r, f)
    st_ov = C.stats(r[ov], f[ov], s)
    st["beta"], st["corr"] = st_ov["beta"], st_ov["corr"]
    st_spy = C.stats(s, f[ov])
    ex = r - f
    p = C.block_boot_p(ex)
    # same-risk mix of SPY and T-bills (monthly rebalanced), on the common months
    w = r[ov].std(ddof=1) / s.std(ddof=1)
    mix = w * s + (1 - w) * f[ov]
    st_mix = C.stats(mix, f[ov])
    a = dt.date(int(keys[0][:4]), int(keys[0][5:]), 1)
    ii = [i for i, d in enumerate(dates) if d >= a - dt.timedelta(days=7)]
    i0 = next(i for i in ii if dates[i].strftime("%Y-%m") < keys[0]) if ii else 0
    i1 = max(i for i, d in enumerate(dates) if d.strftime("%Y-%m") <= keys[-1])
    dd, at = C.max_drawdown(idx[i0:i1 + 1])
    falls = {k: window_fall(dates, idx, *v) for k, v in WINDOWS.items()}
    tb = np.prod(1 + f)
    return {"ticker": t, "first_month": keys[0], "last_month": keys[-1], **st, "P_boot": p,
            "passes": bool(st["excess_mean_month"] > 0 and p < LEVEL),
            "end_2000": 2000 * st["growth"] * 0.999 ** 2, "tbill_end_2000": 2000 * tb,
            "spy": {**st_spy, "end_2000": 2000 * st_spy["growth"], "from": [k for k in keys if k in spy_m][0],
                    "fund_cagr_same_months": st_ov["cagr"], "fund_end_2000_same_months": 2000 * st_ov["growth"]},
            "mix_w": float(w),
            "mix": {**st_mix, "end_2000": 2000 * st_mix["growth"]},
            "worst_dd_daily": dd, "worst_dd_date": str(dates[i0 + at]), "worst_dd_dollars": 2000 * dd,
            "worst_month_key": keys[int(np.argmin(r))], "worst_month_dollars": 2000 * float(r.min()),
            "falls": falls, "years": yearly(keys, r, f, [spy_m.get(k, float("nan")) for k in keys])}


def yearly(keys, r, f, s):
    out = {}
    for k, a, b, c in zip(keys, r, f, s):
        y = out.setdefault(k[:4], [1.0, 1.0, 1.0])
        y[0] *= 1 + a
        y[1] *= 1 + b
        y[2] *= 1 + c
    return {y: {"fund": v[0] - 1, "tbill": v[1] - 1, "spy": v[2] - 1} for y, v in out.items()}


def asset_block(t, rf, first_key, last_key):
    dates, idx = series(t)
    m = C.monthly(dates, idx, first_key, last_key)
    if not m or m[0][0] > first_key:
        return None
    g = float(np.prod([1 + v for k, v in m]))
    n = len(m)
    return {"first_month": m[0][0], "months": n, "cagr": g ** (12 / n) - 1, "end_2000": 2000 * g}


# ---------- B ----------

def held_matrix(spacs, cal, k0, cash):
    """Per eligible SPAC (scored window), the daily return of a held position on each scored day (independent of
    the entry day), its end index, and its candidate entry-day indexes."""
    days = cal[k0:]
    pos = {d: k for k, d in enumerate(days)}
    rows, ends, wins, ids = [], [], [], []
    for sp in spacs:
        if not sp["usable"]:
            continue
        cand = [pos[d] for d in sorted(sp["px"]) if d in pos and d >= SCORE_START and (not sp["T"] or d < sp["T"])]
        if not cand:
            continue
        plan = B.exit_plan(sp, None)
        path = np.full(len(days), np.nan)  # value of one share held: carried close before T, the exit value after
        last = None
        for k, d in enumerate(days):
            if plan is not None and d >= sp["T"]:
                path[k] = plan[1]
                continue
            last = sp["px"].get(d, last)
            if last is not None:
                path[k] = min(last, B.tps_known(sp["tps"], d, cash))  # capped marks (Amendment 5)
        h = np.zeros(len(days))
        ok = np.isfinite(path[1:]) & np.isfinite(path[:-1])
        h[1:][ok] = path[1:][ok] / path[:-1][ok] - 1
        end = len(days) - 1 if plan is None else bisect.bisect_right(days, plan[2]) - 1
        rows.append(h)
        ends.append(end)
        wins.append(np.array(cand))
        ids.append(sp["cik"])
    return days, np.array(rows), np.array(ends), wins, ids


def pooled_fast(H, ends, sel, t0, rfd, month_idx):
    """Mean monthly return of the pooled portfolio for positions sel entered at t0 (indexes), vectorized."""
    nd = H.shape[1]
    kk = np.arange(nd)
    M = (kk[None, :] > t0[:, None]) & (kk[None, :] <= ends[sel][:, None])
    num = (H[sel] * M).sum(0)
    cnt = M.sum(0).astype(float)
    e = -B.BUY_COST / (1 + B.BUY_COST)
    np.add.at(num, t0, e)
    np.add.at(cnt, t0, 1)
    r = np.where(cnt > 0, num / np.maximum(cnt, 1), rfd)
    r[0] = 0.0 if cnt[0] == 0 else r[0]
    idx = np.cumprod(1 + r)
    me = idx[month_idx]
    return me[1:] / me[:-1] - 1


def b_block(spacs, cal, rf, cash, y):
    trs = B.trades(spacs, cal, cash, y, SCORE_START, C.END)
    k0 = bisect.bisect_left(cal, SCORE_START) - 1  # the pool starts at the last close of 2020
    days, idx, cnt = B.pooled([t["vals"] for t in trs], cal, rf, cal[k0], C.END)
    cidx = C.cash_index(days, rf)
    m = C.monthly(days, idx)
    mc = dict(C.monthly(days, cidx))
    keys = [k for k, v in m]
    r = np.array([v for k, v in m])
    f = np.array([mc[k] for k in keys])
    spy_d, spy_i = series("SPY")
    spy_m = dict(C.monthly(spy_d, spy_i))
    s = np.array([spy_m[k] for k in keys])
    st = C.stats(r, f, s)
    ex = r - f
    p = C.block_boot_p(ex)
    per = []
    for t in trs:
        days_held = max((t["end"] - t["t0"]).days, 1)
        R = t["exit_value"] - 1
        tb = cash.at(t["end"]) / cash.at(t["t0"]) - 1
        per.append({"name": t["name"], "ticker": t["ticker"], "t0": str(t["t0"]), "end": str(t["end"]),
                    "kind": t["kind"], "price": t["price"], "tps_known": t["tps_known"],
                    "discount": 1 - t["price"] / t["tps_known"], "R": R, "days": days_held,
                    "ann": (1 + R) ** (365 / days_held) - 1 if R > -1 else -1, "excess": R - tb})
    return trs, {"Y": y, "trades": len(trs), "months": len(keys), "first_month": keys[0], "last_month": keys[-1],
                 **st, "P_boot": p, "end_2000_pooled": 2000 * st["growth"],
                 "tbill_end_2000": 2000 * float(np.prod(1 + f)), "spy_cagr": C.stats(s, f)["cagr"],
                 "spy_end_2000": 2000 * float(np.prod(1 + s)),
                 "share_days_with_position": float((cnt > 0).mean()), "mean_open": float(cnt.mean()),
                 "per_trade": per, "months_r": [[k, float(a), float(b)] for k, a, b in zip(keys, r, f)]}, \
        (days, keys, f)


def null_random(spacs, cal, rf, cash, n_trades, actual, seed=C.SEED):
    k0 = bisect.bisect_left(cal, SCORE_START) - 1
    days, H, ends, wins, ids = held_matrix(spacs, cal, k0, cash)
    rfd = np.array([rf.get(d, np.nan) for d in days])
    for k in range(len(rfd)):  # carry the last known T-bill rate
        if not np.isfinite(rfd[k]):
            rfd[k] = rfd[k - 1] if k else 0.0
    rfd = np.concatenate([[0.0], rfd[:-1]])  # a day's cash return uses the previous day's rate, as in pooled()
    me = np.array(C.month_ends(days))
    cash = np.cumprod(1 + rfd)
    mrf = cash[me][1:] / cash[me][:-1] - 1
    # consistency check: the vectorized pool reproduces the actual trades' pooled months
    pos = {c: i for i, c in enumerate(ids)}
    dpos = {d: k for k, d in enumerate(days)}
    sel = np.array([pos[t["cik"]] for t in actual])
    t0 = np.array([dpos[t["t0"]] for t in actual])
    mine = pooled_fast(H, ends, sel, t0, rfd, me) - mrf
    rng = np.random.default_rng(seed)
    out = np.empty(NULL_DRAWS)
    n = min(n_trades, len(ids))
    for j in range(NULL_DRAWS):
        sel = rng.choice(len(ids), n, replace=False)
        t0 = np.array([wins[i][rng.integers(len(wins[i]))] for i in sel])
        out[j] = (pooled_fast(H, ends, sel, t0, rfd, me) - mrf).mean()
    return float(mine.mean()), out, len(ids)


def account(trs, cal, rf, cash_obj, fee=0.0):
    """A $2,000 account: at most 5 positions, each min(cash, value/5) at entry, $1 + 0.25% a purchase, signals in
    date order (ties by CIK), idle cash in T-bills, proceeds back on the exit date."""
    k0 = bisect.bisect_left(cal, SCORE_START) - 1
    days = cal[k0:]
    sig = sorted(trs, key=lambda t: (t["t0"], t["cik"]))
    si = 0
    cash, open_, value, taken, skipped = 2000.0, [], [], 0, 0
    adj = (1 + B.BUY_COST) / 1.0025
    rfs = sorted(rf)
    for k, d in enumerate(days):
        if k:
            j = bisect.bisect_right(rfs, days[k - 1]) - 1
            cash *= 1 + rf[rfs[max(j, 0)]]
        still = []
        for p in open_:
            if p["t"]["kind"] != "open" and d >= p["t"]["end"]:
                v = p["size_net"] * p["t"]["vals"][-1][1] * adj  # the exit value (end may not be a trading day)
                if p["t"]["kind"] == "sale":
                    v = v * (1 - 0.0025) / (1 - B.SELL_COST) - 1
                else:
                    v -= fee
                cash += v
            else:
                still.append(p)
        open_ = still
        mark = sum(p["size_net"] * p["vals"].get(d, p["last"]) * adj for p in open_)
        while si < len(sig) and sig[si]["t0"] <= d:
            t = sig[si]
            si += 1
            if t["t0"] < d:
                continue
            if len(open_) >= 5 or cash < 100:
                skipped += 1
                continue
            size = min(cash, (cash + mark) / 5)
            cash -= size
            vals = dict(t["vals"])
            open_.append({"t": t, "size_net": size - 1, "vals": vals, "last": vals[t["t0"]]})
            taken += 1
            mark += (size - 1) * vals[t["t0"]] * adj
        for p in open_:
            p["last"] = p["vals"].get(d, p["last"])
        value.append(cash + sum(p["size_net"] * p["last"] * adj for p in open_))
    v = np.array(value)
    dd, at = C.max_drawdown(v)
    return {"end_value": float(v[-1]), "taken": taken, "skipped_full": skipped, "worst_dd": dd,
            "worst_dd_dollars": float(v[at] - np.maximum.accumulate(v)[at])}


def main():
    cal, rf = fit_b.calendar()
    frozen = json.load(open(os.path.join(HERE, "frozen.json")))
    y = frozen["B1_Y"]
    spy_d, spy_i = series("SPY")
    spy_m = dict(C.monthly(spy_d, spy_i))
    res = {"k": K, "level": LEVEL, "frozen_Y": y, "C": {}, "C_2019": {}, "extra": {}, "context": {}}
    for v, t in FUNDS.items():
        res["C"][v] = fund_block(t, rf, spy_m)
        res["C_2019"][v] = fund_block(t, rf, spy_m, "2019-01" if t != "ARB" else None, "2026-11")
        c = res["C"][v]
        print(v, t, c["first_month"], f"cagr {c['cagr']:.4f} ex/yr {c['excess_per_year']:.4f} P {c['P_boot']:.4f}",
              "pass" if c["passes"] else "fail", f"spy {c['spy']['cagr']:.4f}")
        res["context"][v] = {a: asset_block(a, rf, c["first_month"], c["last_month"])
                             for a in ("BTC-USD", "SOL-USD")}
    for t in EXTRA:
        res["extra"][t] = fund_block(t, rf, spy_m)
        res["extra"][t + "_2019"] = fund_block(t, rf, spy_m, "2019-01", "2026-11")
    # B1
    spacs, cash = B.build(cal, rf)
    trs, b, (days, keys, f) = b_block(spacs, cal, rf, cash, y)
    mine, null, n_elig = null_random(spacs, cal, rf, cash, len(trs), trs)
    b["mean_excess_check_vectorized"] = mine
    b["P_rand"] = (1 + int(np.sum(null >= b["excess_mean_month"]))) / (len(null) + 1)
    b["null_mean"] = float(null.mean())
    b["null_p95"] = float(np.percentile(null, 95))
    b["eligible_spacs_scored"] = n_elig
    b["passes"] = bool(b["excess_mean_month"] > 0 and b["P_boot"] < LEVEL and b["P_rand"] < LEVEL)
    b["account"] = account(trs, cal, rf, cash)
    b["account_fee25"] = account(trs, cal, rf, cash, fee=25.0)
    print("B1", y, "trades", b["trades"], f"ex/month {b['excess_mean_month']:.5f} P {b['P_boot']:.4f}",
          f"P_rand {b['P_rand']:.4f} vec {mine:.5f}", "pass" if b["passes"] else "fail", b["account"])
    res["B1"] = b
    sens = {}
    for name, kw in {"exit_sale": {"exit_mode": "sale"}, "exit_best": {"exit_mode": "best"}}.items():
        t2 = B.trades(spacs, cal, cash, y, SCORE_START, C.END, **kw)
        sens[name] = summarize_pool(t2, cal, rf)
    sens["Y0"] = summarize_pool(B.trades(spacs, cal, cash, 0.0, SCORE_START, C.END), cal, rf)
    # costs: a $25 redemption fee on $400 (6.25% of the position) and a 1% half-spread (buy and sell 1.25%)
    t25 = [dict(t, vals=[(d, v - (0.0625 if (t["kind"] == "redeem" and d >= t["end"]) else 0.0))
                         for d, v in t["vals"]]) for t in trs]
    sens["fee25"] = summarize_pool(t25, cal, rf)
    old = (B.BUY_COST, B.SELL_COST)
    B.BUY_COST, B.SELL_COST = 0.0125, 0.0125
    sens["spread1pct"] = summarize_pool(B.trades(spacs, cal, cash, y, SCORE_START, C.END), cal, rf)
    B.BUY_COST, B.SELL_COST = old
    res["B1_sens"] = sens
    for k, v in sens.items():
        print(" sens", k, {a: v[a] for a in ("trades", "excess_mean_month", "P_boot", "cagr")})
    # capacity: SPACs below TPS x (1 - Y) on an average scored day
    below = {}
    for sp in spacs:
        if not sp["usable"]:
            continue
        for d, p in sp["px"].items():
            if d >= SCORE_START and (not sp["T"] or d < sp["T"]) and p <= B.tps_known(sp["tps"], d, cash) * (1 - y):
                below[d] = below.get(d, 0) + 1
    k0 = bisect.bisect_left(cal, SCORE_START)
    per_day = np.array([below.get(d, 0) for d in cal[k0:]])
    by_year = {}
    for d, n in zip(cal[k0:], per_day):
        by_year.setdefault(d.year, []).append(n)
    res["B1_capacity"] = {"mean": float(per_day.mean()), "median": float(np.median(per_day)),
                          "by_year": {str(a): float(np.mean(v)) for a, v in by_year.items()}}
    res["SPY_2021"] = C.stats(np.array([spy_m[k] for k in keys]), f)
    json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, default=float)


def summarize_pool(trs, cal, rf):
    if not trs:
        return {"trades": 0, "excess_mean_month": None, "P_boot": None, "cagr": None}
    k0 = bisect.bisect_left(cal, SCORE_START) - 1
    days, idx, cnt = B.pooled([t["vals"] for t in trs], cal, rf, cal[k0], C.END)
    cidx = C.cash_index(days, rf)
    m = C.monthly(days, idx)
    mc = dict(C.monthly(days, cidx))
    r = np.array([v for k, v in m])
    f = np.array([mc[k] for k, v in m])
    st = C.stats(r, f)
    return {"trades": len(trs), **st, "P_boot": C.block_boot_p(r - f),
            "redeemed": sum(t["kind"] == "redeem" for t in trs), "sold": sum(t["kind"] == "sale" for t in trs)}


if __name__ == "__main__":
    main()
