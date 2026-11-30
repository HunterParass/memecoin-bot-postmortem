"""Score the five frozen tests once on Dec 1, 2023 - Nov 29, 2026 (PLAN.md sections 4-5), plus sensitivities.

Usage: python -I score.py   (reads frozen.json; writes results.json)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import FIT_END, HERE, T0, T_END
from engine import (
    ALPHA,
    COST,
    MAKER,
    SCORE_DAYS,
    SCORE_LAST,
    Coin,
    compound,
    null_p,
    px,
    random_null,
    session_anchors,
    summary,
    tmin,
    v1_trades,
    v2_trades,
    week_bootstrap,
)


def p1(fz):
    return fz["m"], fz["hi"], fz["lo"]


def trades_for(test, coins, fz, period="score", cost=None, signal=None):
    """The test's trades in a period, with an optional cost override or a forced pre-settlement signal
    ("last" = the last settled rate, "fhat" = the rebuilt predicted rate) for every coin."""
    if signal is not None:
        saved = {n: c.use_last_settled for n, c in coins.items()}
        for c in coins.values():
            c.use_last_settled = signal == "last"
        try:
            return trades_for(test, coins, fz, period, cost)
        finally:
            for n, c in coins.items():
                c.use_last_settled = saved[n]
    out = []
    if test in ("T1", "T3"):
        names = ["BTC"] if test == "T1" else ["ETH", "SOL"]
        for n in names:
            c = coins[n]
            m, hi, lo = p1(fz[test])
            out.append(v1_trades(c, c.events(period)["t"].to_numpy(), m, hi, lo, cost=cost))
    elif test in ("T2", "T4"):
        names = ["BTC"] if test == "T2" else ["ETH", "SOL"]
        for n in names:
            c, ev = coins[n], coins[n].events(period)
            out.append(v2_trades(c, ev["t"].to_numpy(), ev["F8_known"].to_numpy(), fz[test]["h"], fz[test]["hi"],
                                 cost=cost))
    elif test == "T5":
        start = FIT_END if period == "score" else T0 + pd.Timedelta(days=1)
        end = SCORE_LAST if period != "fit" else FIT_END - pd.Timedelta(minutes=1)
        anc = session_anchors(start, end)
        for n in ("BTC", "ETH", "SOL"):
            c = coins[n]
            m, hi, lo = p1(fz["T1" if n == "BTC" else "T3"])
            tr = v1_trades(c, anc["t"].to_numpy(), m, hi, lo, cost=cost)
            tr["which"] = anc.set_index("t").loc[tr["t"], "which"].to_numpy()
            out.append(tr)
    return pd.concat(out, ignore_index=True)


def null_for(test, coins, fz, trades):
    sums, cnts, miss = 0.0, 0.0, 0
    for n, tr in trades.groupby("coin"):
        c = coins[n]
        if test in ("T1", "T3", "T5"):
            key = "T1" if (test == "T1" or (test == "T5" and n == "BTC")) else "T3"
            m, hi, lo = p1(fz[key])
            s, k, ms = random_null(c, tr, "v1", (m, hi, lo, COST["perp"]))
        else:
            s, k, ms = random_null(c, tr, "v2", (fz[test]["h"], fz[test]["hi"], COST["spot"]))
        sums, cnts, miss = sums + s, cnts + k, miss + ms
    out = null_p(float(trades["net"].mean()), sums, cnts)
    out["trades_without_eligible_minute"] = int(miss)
    return out


def by_year(trades):
    y = (T0 + pd.to_timedelta(trades["t"], unit="min")).dt.year
    g = trades.groupby(y)
    return {int(k): {"n": int(len(v)), "gross_mean": float(v["gross"].mean()), "net_mean": float(v["net"].mean())}
            for k, v in g}


def dollars(test, trades):
    if test in ("T1", "T2"):
        return compound(trades, 2000.0)
    coins = sorted(trades["coin"].unique())
    per = 2000.0 / len(coins)
    return sum(compound(trades[trades["coin"] == n], per) for n in coins)


def holding(coins):
    t0, t1 = tmin(FIT_END), tmin(T_END)
    out = {}
    for n, c in coins.items():
        p0, p1_ = float(px(c.spot, np.array([t0]))[0]), float(px(c.spot, np.array([t1]))[0])
        out[n] = {"start": p0, "end": p1_, "dollars_2000": 2000 * (1 - COST["spot"]) ** 2 * p1_ / p0}
    return out


def main():
    fz = json.loads((HERE / "frozen.json").read_text())
    coins = {n: Coin(n) for n in ("BTC", "ETH", "SOL")}
    res = {"frozen": fz, "score_days": SCORE_DAYS, "alpha": ALPHA, "tests": {}}
    for test in ("T1", "T2", "T3", "T4", "T5"):
        tr = trades_for(test, coins, fz)
        s = summary(tr, SCORE_DAYS)
        r = {"summary": s, "by_coin": {n: summary(v, SCORE_DAYS) for n, v in tr.groupby("coin")}}
        if len(tr) >= 2:
            r["bootstrap"] = week_bootstrap(tr)
            r["null"] = null_for(test, coins, fz, tr)
            r["dollars_2000"] = dollars(test, tr)
            r["by_year_scored"] = by_year(tr)
            r["passes"] = bool(s["n"] >= 30 and s["net_mean"] > 0 and r["bootstrap"]["p_centred"] < ALPHA
                               and r["null"]["p_null"] < ALPHA)
        else:
            r["passes"] = False
        if test == "T5":
            r["by_session"] = {w: summary(v, SCORE_DAYS) for w, v in tr.groupby("which")}
        # sensitivities (not tests): maker fees; each pre-settlement signal forced for every coin
        mk = MAKER["perp"] if test in ("T1", "T3", "T5") else MAKER["spot"]
        trm = trades_for(test, coins, fz, cost=mk)
        r["maker"] = {"summary": summary(trm, SCORE_DAYS)}
        if len(trm) >= 2:
            r["maker"]["bootstrap"] = week_bootstrap(trm)
            r["maker"]["dollars_2000"] = dollars(test, trm)
        if test in ("T1", "T3", "T5"):
            for key, sig in (("last_settled_signal", "last"), ("rebuilt_signal", "fhat")):
                trl = trades_for(test, coins, fz, signal=sig)
                r[key] = {"summary": summary(trl, SCORE_DAYS)}
                if len(trl) >= 2:
                    r[key]["bootstrap"] = week_bootstrap(trl)
        # the frozen rule in every year (fit years are in-sample for T1-T4)
        tra = trades_for(test, coins, fz, period="all")
        r["by_year_all"] = by_year(tra)
        r["fit_summary"] = summary(trades_for(test, coins, fz, period="fit"), 1.0)
        res["tests"][test] = r
        print(test, json.dumps(s), "boot", r.get("bootstrap", {}).get("p_centred"), "null",
              r.get("null", {}).get("p_null"), "passes", r["passes"], flush=True)
    res["holding"] = holding(coins)
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=float) + "\n")


if __name__ == "__main__":
    main()
