"""The single scoring run (PLAN.md sections 6-7): the five rules on the 2015 - Nov 2026 events with the bar, the
descriptive variants and splits, every era (the fit-period eras included, for the decade comparison), the average
path, the $2,000 account and the context (SPY, BTC, SOL). Writes results.json, score_trades.csv and paths.csv.

Usage: python -I score.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import checks  # noqa: E402
import common as C  # noqa: E402

ERAS = [("1996-1999", "1996-01-01", "1999-12-31"), ("2000-2006", "2000-01-01", "2006-12-31"),
        ("2007-2014", "2007-01-01", "2014-12-31"), ("2015-2019", "2015-01-01", "2019-12-31"),
        ("2020-2026", "2020-01-01", "2026-11-27")]


def small(res):
    keep = ("n", "mean_gross", "mean_net", "median_net", "win_share", "mean_spy", "mean_null_net", "edge_spy",
            "edge_null", "n_null", "match_size_ratio_median", "P_spy_b3", "P_null_b3", "P_net_b3", "worst",
            "best_net", "excluded", "per_year")
    return {k: res[k] for k in keep if k in res}


def subset_eval(P, L, pool, rule, start, end, mask_fn):
    Ls = L[mask_fn(L)]
    res, ok = C.evaluate(P, Ls, pool, rule, start, end)
    return small(res)


def main():
    P = C.Panel()
    ev = pd.read_csv(os.path.join(HERE, "events.csv"))
    pool = pd.read_csv(os.path.join(HERE, "pool.csv"))
    L = C.locate(P, ev)
    log = pd.read_csv(os.path.join(HERE, "fetch_log.csv")).drop_duplicates("ticker", keep="last")
    L = L.merge(log[["ticker", "name"]].rename(columns={"ticker": "yahoo", "name": "yahoo_name"}), on="yahoo",
                how="left")
    L["name_match"] = [checks.name_match(a, b) if isinstance(a, str) and a else None
                       for a, b in zip(L["name"], L["yahoo_name"].fillna(""))]
    s0, s1 = C.SCORE_START, C.END
    out = {"score_period": [str(s0.date()), str(s1.date())], "level": C.LEVEL, "rules": {}, "desc": {},
           "sens": {}, "eras": {}, "splits": {}, "accounts": {}, "context": {}}
    trades = []
    for rule in C.ALL_RULES:
        res, ok = C.evaluate(P, L, pool, rule, s0, s1, blocks=(1, 3, 6))
        if rule in C.RULES:
            res["passes"] = bool(res.get("n", 0) > 0 and res["mean_net"] > 0 and res["P_spy_b3"] < C.LEVEL
                                 and res["P_null_b3"] < C.LEVEL)
            out["rules"][rule] = res
        else:
            out["desc"][rule] = res
        if len(ok):
            trades.append(ok.assign(period="score"))
            v, taken, path = C.account(ok)
            first, last = int(ok["entry_idx"].min()), int(ok["exit_idx"].max())
            js = P.col["SPY"]
            spy_v = 2000.0 * P.aclose[last, js] / (P.aopen[first, js] if (ok["entry_part"] == "open").any()
                                                     else P.aclose[first, js])
            out["accounts"][rule] = {"end_value": v, "trades_taken": len(taken), "events": int(len(ok)),
                                     "from": str(P.days[first].date()), "to": str(P.days[last].date()),
                                     "spy_same_span": float(spy_v),
                                     "worst_step": float(ok.loc[ok["event_id"].isin(taken), "net"].min())}
        # costs doubled; without the best trade
        r2, _ = C.evaluate(P, L, pool, rule, s0, s1, cost_mult=2.0)
        out["sens"].setdefault("costs_x2", {})[rule] = small(r2)
        if len(ok) > 1:
            ok2 = ok.drop(ok["net"].idxmax())
            m1, p1, n1 = C.month_bootstrap(ok2["entry_date"], ok2["edge_spy"], s0, s1)
            m2, p2, _ = C.month_bootstrap(ok2["entry_date"], ok2["edge_null"], s0, s1)
            out["sens"].setdefault("without_best_trade", {})[rule] = {
                "n": n1, "mean_net": float(ok2["net"].mean()), "edge_spy": m1, "P_spy": p1, "edge_null": m2,
                "P_null": p2, "dropped": ok.loc[ok["net"].idxmax(), "event_id"]}
        # every era (decades), descriptive
        for name, a, b in ERAS:
            r, _ = C.evaluate(P, L, pool, rule, pd.Timestamp(a), pd.Timestamp(b))
            out["eras"].setdefault(rule, {})[name] = small(r)
        print(rule, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in res.items()
                     if k in ("n", "mean_net", "edge_spy", "edge_null", "P_spy_b3", "P_null_b3", "passes")},
              flush=True)

    # splits of the addition rules (descriptive)
    splits = {
        "from_sp400": lambda x: (x["type"] != "add") | (x["from400"] == True),  # noqa: E712
        "not_from_sp400": lambda x: (x["type"] != "add") | (x["from400"] != True),  # noqa: E712
        "recent_listing_lt3y": lambda x: (x["type"] != "add") | (x["hist_days_at_A"] < 756),
        "listed_3y_plus": lambda x: (x["type"] != "add") | (x["hist_days_at_A"] >= 756),
        "press_dates_only": lambda x: (x["type"] != "add") | (x["A_src"] == "press"),
        "prn_timed_only": lambda x: (x["type"] != "add") | x["T1_rule"].isin(["prn_before_open", "prn_after_open"]),
    }
    for name, fn in splits.items():
        for rule in ("ADD-OPEN-D0", "ADD-CLOSE-D0", "ADD-OPEN-D5", "ADD-OPEN-D20", "ADD-AFTER-D0-20"):
            out["splits"].setdefault(name, {})[rule] = subset_eval(P, L, pool, rule, s0, s1, fn)
    # including the events that failed the volume check where the Yahoo name matches Wikipedia's
    L2 = L.copy()
    relax = (L2["status"] == "failed_volume_check") & (L2["name_match"] == True)  # noqa: E712
    L2.loc[relax, "status"] = "ok"
    out["sens"]["with_failed_volume_name_match"] = {"events_added": int(relax.sum())}
    for rule in C.RULES:
        r, _ = C.evaluate(P, L2, pool, rule, s0, s1)
        out["sens"]["with_failed_volume_name_match"][rule] = small(r)

    # the average path, every era
    pa = C.path_rows(P, L, pool, L, "add")
    pe = C.path_rows(P, L, pool, L, "eff")
    paths = {}
    for kind, df, pts in (("add_from_announcement", pa, C.ADD_POINTS), ("eff_add", pe[pe["type"] == "add"],
                                                                          C.EFF_POINTS),
                          ("eff_del", pe[pe["type"] == "del"], C.EFF_POINTS)):
        for era, g in df.groupby("era"):
            row = {"n": int(len(g))}
            for p in pts:
                if p not in g:
                    continue
                row[p] = float(g[p].mean())
                row[p + "_minus_spy"] = float((g[p] - g[p + "_spy"]).mean())
                if p + "_null" in g:
                    row[p + "_minus_null"] = float((g[p] - g[p + "_null"]).mean())
                    row[p + "_n_null"] = int((g[p] - g[p + "_null"]).notna().sum())
            paths.setdefault(kind, {})[era] = row
    out["paths"] = paths
    pd.concat([pa.assign(kind="add"), pe.assign(kind="eff")]).round(6).to_csv(os.path.join(HERE, "paths.csv"),
                                                                              index=False)
    # context: $2,000 held over the scored period
    ctx = {}
    i0, i1 = P.idx_on_or_after(s0), P.idx_on_or_before(s1)
    for t in ("SPY", "BTC-USD", "SOL-USD"):
        j = P.col.get(t)
        if j is None:
            continue
        a = P.aclose[:, j]
        k0 = i0 if np.isfinite(a[i0]) else int(np.argmax(np.isfinite(a)))
        ctx[t] = {"from": str(P.days[k0].date()), "to": str(P.days[i1].date()),
                  "end_value": float(2000.0 * a[i1] / a[k0])}
    yrs = (P.days[i1] - P.days[i0]).days / 365.25
    ctx["SOL staking ~5% a year (from the brief)"] = {"end_value": 2000.0 * 1.05 ** yrs, "years": yrs}
    out["context"] = ctx
    out["status_counts"] = {f"{t}|{s}": int(n) for (t, s), n in L.groupby(["type", "status"]).size().items()}
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    pd.concat(trades).round(6).to_csv(os.path.join(HERE, "score_trades.csv"), index=False)


if __name__ == "__main__":
    main()
