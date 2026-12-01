"""The single scored run (PLAN.md sections 5-8): the frozen rules on Dec 1, 2023 - Nov 27, 2026, the bar, and the
hourly descriptive numbers (the premium over time, events, links with what comes next, the hourly arbitrage view).

Reads frozen.json (committed before this file existed); writes results.json.
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import rankdata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
from common import COINS, DATA_END, ERAS, EVENTS, HERE, SCORE_END, SPLIT, WARM_START, load_all  # noqa: E402

LEVEL = {"V1": 0.01, "V2": 0.01, "V3": 0.005, "V4": 0.01}
COSTS = {"pro, inventory (0.10%)": 0.001, "small account (1.0%)": 0.01, "small account, low (0.7%)": 0.007,
         "small account, high (1.3%)": 0.013, "Coinbase app (2.1%)": 0.021}
LADDER = [0.001, 0.0025, 0.005, 0.01, 0.02]


def score_rules(d, prem, frozen):
    m = E.Market(d, prem, SPLIT, SCORE_END)
    out, others = {}, {}
    for key, fz in frozen.items():
        v, coin, cand = fz["variant"], fz["coin"], fz["cand"]
        k = "h" if v in ("V1", "V4") else "d"
        pw = 168 if k == "h" else 7
        pos, r, f, cost, net, _ = m.run(coin, cand, v)
        s, w = E.summarize(net, pos, pw, form=cand["form"], f=f)
        hnet = m.hold(coin, k)
        hs, hw = E.summarize(hnet, np.ones(len(hnet)), pw, start_pos=1.0)
        bp = E.boot_p(w, hw)
        rt = E.random_timing(pos, r, cost, f, pw, s["cagr"], s["sharpe"])
        lvl = LEVEL[v]
        never = s["switches"] <= 1 and (pos == pos[0]).all() and cand["form"] == "spot" and pos[0] == 1.0
        passes = bool(s["cagr"] > hs["cagr"] and s["sharpe"] > hs["sharpe"] and bp["p_cagr"] < lvl
                      and bp["p_sharpe"] < lvl and rt["p_cagr"] < lvl and rt["p_sharpe"] < lvl and not never)
        # shown, no verdict: the same rule on the raw premium (USDT = $1); holding the perp long
        posr, rr, fr, costr, netr, _ = m.run(coin, cand, v, raw=True)
        sr, _ = E.summarize(netr, posr, pw, form=cand["form"], f=fr)
        pn = m.hold_perp(coin, k)
        ps, _ = E.summarize(pn, np.ones(len(pn)), pw, form="perp", f=m.f[(coin, k)])
        by_year = {}
        per = m.hours if k == "h" else m.days
        for y in sorted(set(per.year)):
            sel = per.year == y
            by_year[str(y)] = {"rule": float(np.prod(1 + net[sel]) - 1), "hold": float(np.prod(1 + hnet[sel]) - 1)}
        out[key] = {"variant": v, "coin": coin, "name": fz["name"], "rule": s, "hold": hs, "boot": bp, "random": rt,
                    "level": lvl, "passes": passes, "raw_premium_rule": sr, "hold_perp": ps, "by_year": by_year}
        print(key, fz["name"], f"CAGR {s['cagr']:.3f} vs {hs['cagr']:.3f}; Sharpe {s['sharpe']:.2f} vs "
              f"{hs['sharpe']:.2f}; P {bp['p_cagr']:.3f}/{bp['p_sharpe']:.3f}; rand {rt['p_cagr']:.3f}/"
              f"{rt['p_sharpe']:.3f}; passes {passes}", flush=True)
    # every candidate, scored, no verdict
    for coin, v, cand in E.all_candidates():
        pos, r, f, cost, net, pw = m.run(coin, cand, v)
        s, _ = E.summarize(net, pos, pw, form=cand["form"], f=f)
        others.setdefault(f"{v}_{coin}", []).append({"name": E.name(cand), "cagr": s["cagr"], "sharpe": s["sharpe"],
                                                     "end_2000": s["end_2000"],
                                                     "switches_per_year": s["switches_per_year"]})
    return out, others, m


# ---------- descriptive: the premium over time ----------
def by_year(prem):
    out = {}
    for c in COINS:
        p, raw = prem[c].dropna(), prem[f"{c}_raw"].dropna()
        rows = {}
        for y, g in p.groupby(p.index.year):
            gr = raw[raw.index.year == y]
            rows[str(y)] = {"hours": int(len(g)), "mean": float(g.mean()), "median": float(g.median()),
                            "p5": float(g.quantile(0.05)), "p95": float(g.quantile(0.95)),
                            "share_pos": float((g > 0).mean()), "max": float(g.max()), "max_at": str(g.idxmax()),
                            "min": float(g.min()), "min_at": str(g.idxmin()),
                            "beyond_5pct": int((g.abs() > 0.05).sum()),
                            "abs_mean": float(g.abs().mean()),
                            "raw_mean": float(gr.mean()), "raw_median": float(gr.median()),
                            "raw_abs_mean": float(gr.abs().mean())}
        out[c] = rows
    u = prem["U"].dropna()
    out["U"] = {str(y): {"mean_minus_1": float(g.mean() - 1), "median_minus_1": float(g.median() - 1),
                         "p5_minus_1": float(g.quantile(0.05) - 1), "p95_minus_1": float(g.quantile(0.95) - 1),
                         "min": float(g.min()), "max": float(g.max())} for y, g in u.groupby(u.index.year)}
    src = prem["U_src"]
    out["U_src"] = {str(y): g.value_counts(normalize=True).round(4).to_dict() for y, g in src.groupby(src.index.year)}
    return out


def monthly(prem):
    rows = {}
    for c in COINS:
        p = prem[c].dropna()
        g = p.groupby(p.index.strftime("%Y-%m"))
        rows[c] = {k: float(v) for k, v in g.mean().items()}
        if c == "BTC":
            r = prem["BTC_raw"].dropna()
            rows["BTC_raw"] = {k: float(v) for k, v in r.groupby(r.index.strftime("%Y-%m")).mean().items()}
    return rows


def events(prem, d):
    out = {}
    p = prem["BTC"]
    daily = E.daily_mean(p.dropna())
    for name, day in EVENTS.items():
        t = pd.Timestamp(day, tz="UTC")
        w = p[(p.index >= t - pd.Timedelta(days=1)) & (p.index < t + pd.Timedelta(days=2))].dropna()
        before = daily[(daily.index >= t - pd.Timedelta(days=7)) & (daily.index < t)]
        after = daily[(daily.index > t) & (daily.index <= t + pd.Timedelta(days=7))]
        out[name] = {"day": day, "hourly_min": float(w.min()), "hourly_min_at": str(w.idxmin()),
                     "hourly_max": float(w.max()), "hourly_max_at": str(w.idxmax()), "mean_3d": float(w.mean()),
                     "daily_mean_week_before": float(before.mean()), "daily_mean_week_after": float(after.mean()),
                     "daily_path": {str(k.date()): float(v) for k, v in
                                    daily[(daily.index >= t - pd.Timedelta(days=3)) &
                                          (daily.index <= t + pd.Timedelta(days=3))].items()}}
    return out


# ---------- descriptive: the link with what comes next ----------
def spearman(x, y):
    return float(np.corrcoef(rankdata(x), rankdata(y))[0, 1])


def boot_ci(x, y, block, B=1000, seed=7):
    n = len(x)
    idx = E.block_indices(n, B, block, np.random.default_rng(seed))
    vals = np.array([spearman(x[i], y[i]) for i in idx])
    return float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))


def links(d, prem):
    out = {}
    end = DATA_END - pd.Timedelta(hours=1)
    for c in COINS:
        o = d[f"bn_{c}_open"]
        hours = pd.date_range(WARM_START, end, freq="h", tz="UTC")
        px = o.reindex(o.index.union(hours)).ffill().reindex(hours)
        p = prem[c]
        s24 = E.sig_hourly(p, 24, "level")
        fwd = {hz: px.shift(-(1 + hz)) / px.shift(-1) - 1 for hz in (1, 4, 24)}
        P = E.daily_mean(p.dropna())
        days = pd.date_range(P.index.min(), DATA_END - pd.Timedelta(days=1), freq="D", tz="UTC")
        P = P.reindex(days)
        pxd = px[px.index.hour == 0].reindex(days)
        fwdd = {hz: pxd.shift(-(1 + hz)) / pxd.shift(-1) - 1 for hz in (1, 7)}
        rows = {}
        for era, (a, b) in ERAS.items():
            a, b = pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC")
            r = {}
            for lab, x in (("p", p), ("s24", s24)):
                for hz, y in fwd.items():
                    j = pd.concat([x, y], axis=1).loc[a:b - pd.Timedelta(hours=1)].dropna()
                    if len(j) < 500:
                        continue
                    xv, yv = j.iloc[:, 0].to_numpy(), j.iloc[:, 1].to_numpy()
                    lo, hi = boot_ci(xv, yv, 168, B=400)
                    q = pd.qcut(xv, 5, labels=False, duplicates="drop")
                    r[f"{lab}_next{hz}h"] = {"n": int(len(j)), "spearman": spearman(xv, yv), "ci95": [lo, hi],
                                             "quintile_mean_next": [float(yv[q == i].mean()) for i in range(5)]}
            for hz, y in fwdd.items():
                j = pd.concat([P, y], axis=1).loc[a:b - pd.Timedelta(days=1)].dropna()
                xv, yv = j.iloc[:, 0].to_numpy(), j.iloc[:, 1].to_numpy()
                if len(j) < 100:
                    continue
                lo, hi = boot_ci(xv, yv, 7 if hz == 1 else 28)
                q = pd.qcut(xv, 5, labels=False, duplicates="drop")
                r[f"daily_next{hz}d"] = {"n": int(len(j)), "spearman": spearman(xv, yv), "ci95": [lo, hi],
                                         "quintile_mean_next": [float(yv[q == i].mean()) for i in range(5)],
                                         "quintile_bounds": [float(np.quantile(xv, k / 5)) for k in range(6)]}
            rows[era] = r
        out[c] = rows
        print("links", c, flush=True)
    return out


# ---------- descriptive: the hourly arbitrage view (variant 5) ----------
def arbitrage_hourly(d, prem):
    out = {}
    p = prem["BTC"]
    hours = p.index
    b = d["bn_BTC"].reindex(hours)
    u = prem["U"].reindex(hours)
    c = d["cb_BTC"].reindex(hours)
    df = pd.DataFrame({"p": p, "p1": p.shift(-1), "b": b, "b1": b.shift(-1), "u": u, "u1": u.shift(-1), "c": c})
    df = df[(df.index >= pd.Timestamp("2020-01-01", tz="UTC"))].dropna(subset=["p"])
    sgn = np.sign(df["p"])
    # with a transfer: buy where cheap at h, sell where dear at h+1 (the coin's own move included)
    up = df["b1"] * df["u1"] * (1 + df["p1"]) / (df["b"] * df["u"]) - 1  # Coinbase dear: buy Binance, sell Coinbase
    dn = df["b1"] * df["u1"] / df["c"] - 1  # Coinbase cheap: buy Coinbase, sell Binance
    df["transfer_gross"] = np.where(sgn > 0, up, dn)
    df["inventory_gross"] = sgn * df["p1"]
    years = sorted(set(df.index.year))
    lad = {}
    for y in years + ["all", "E1", "E2", "E3"]:
        if y in ERAS:
            a, bnd = ERAS[y]
            g = df[(df.index >= pd.Timestamp(a, tz="UTC")) & (df.index < pd.Timestamp(bnd, tz="UTC"))]
        else:
            g = df if y == "all" else df[df.index.year == y]
        row = {"hours": int(len(g))}
        for th in LADDER:
            hit = g[g["p"].abs() > th]
            still = (np.sign(hit["p1"]) == np.sign(hit["p"])) & (hit["p1"].abs() > th)
            row[f"{th:.4f}"] = {"share_hours": float(len(hit) / max(len(g), 1)), "n": int(len(hit)),
                                "share_still_after_1h": float(still.mean()) if len(hit) else None,
                                "share_coinbase_dear": float((hit["p"] > 0).mean()) if len(hit) else None}
        lad[str(y)] = row
    out["ladder"] = lad
    btc_px = df["b"] * df["u"]
    scen = {}
    for name, cost in COSTS.items():
        inventory = name.startswith("pro")
        rows = {}
        for y in years + ["all"]:
            g = df if y == "all" else df[df.index.year == y]
            gpx = btc_px.loc[g.index]
            fee = 0.0 if inventory else (0.0002 * gpx / 2000 + 5 / 2000)
            net = (g["inventory_gross"] if inventory else g["transfer_gross"]) - cost - fee
            trig = g["p"].abs() > cost
            took, last, total = [], None, 0.0
            for t, ok, v in zip(g.index, trig.to_numpy(), net.to_numpy()):
                if ok and not np.isnan(v) and (last is None or t - last >= pd.Timedelta(hours=2)):
                    took.append(v)
                    total += v
                    last = t
            n_years = len(g) / 8766
            rows[str(y)] = {"hours_above_cost": int(trig.sum()), "share_hours_above_cost": float(trig.mean()),
                            "mean_net_capture_when_above": float(net[trig].mean()) if trig.any() else None,
                            "share_positive_when_above": float((net[trig] > 0).mean()) if trig.any() else None,
                            "trips": len(took), "dollars_on_2000": float(2000 * total),
                            "dollars_per_year_on_2000": float(2000 * total / n_years) if n_years else None}
        scen[name] = rows
    out["scenarios"] = scen
    top = df["p"].abs().sort_values(ascending=False)
    days, seen = [], set()
    for t in top.index:
        if t.date() not in seen:
            seen.add(t.date())
            days.append({"day": str(t.date()), "hour": str(t), "p": float(df.at[t, "p"])})
        if len(days) == 10:
            break
    out["top10_days"] = days
    return out


def main():
    with open(os.path.join(HERE, "frozen.json")) as f:
        frozen = json.load(f)["frozen"]
    d = load_all()
    prem = E.premia(d, DATA_END)
    rules, others, m = score_rules(d, prem, frozen)
    res = {"period": {"start": str(SPLIT), "end": str(SCORE_END), "weeks": 156},
           "rules": rules, "all_candidates_scored": others}
    res["premium_by_year"] = by_year(prem)
    res["premium_monthly"] = monthly(prem)
    res["events"] = events(prem, d)
    res["links"] = links(d, prem)
    res["arbitrage_hourly"] = arbitrage_hourly(d, prem)
    res["prices_for_scale"] = {c: {"start": float(d[f"bn_{c}_open"].get(SPLIT, np.nan)),
                                   "end": float(d[f"bn_{c}_open"].get(SCORE_END, np.nan))} for c in COINS}
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(res, f, indent=1, default=float)
    print("written results.json", flush=True)


if __name__ == "__main__":
    main()
