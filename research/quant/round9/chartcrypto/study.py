"""The fit run and the scored run (PLAN.md sections 5-8).

  python -I study.py fit     data cut at the fit period's end (2023-11-30) before anything is computed; writes
                             fit_results.json and frozen.json (the holding H per test and the code's hash)
  python -I study.py score   once, on the scored period with frozen.json; writes results.json

Needs R9CC_RAW (downloads) and universe.py's output.
"""
import csv
import glob
import hashlib
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                      # -I leaves the script's folder off the path; this folder is ours
import analysis as A  # noqa: E402
import common as C  # noqa: E402
import patterns as P  # noqa: E402

OUT = os.environ.get("R9CC_OUT", HERE)        # a different folder only for the synthetic smoke run
HORIZON_DAYS = (1, 3, 5, 10)
N_NULL = 1000
CODE = ("patterns.py", "analysis.py", "common.py", "study.py")


def code_hash():
    return {f: hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).hexdigest() for f in CODE}


def build(end):
    data = A.load_all_4h()
    end_ts = pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)
    data = {b: df[df.index < end_ts] for b, df in data.items()}       # the cut, before anything is computed
    return {"1d": A.Panel("1d", end, data), "4h": A.Panel("4h", end, data)}


def span(panel, period):
    return panel.bar_index(period[0], "start"), panel.bar_index(period[1], "end")


# ---------------------------------------------------------------- the paper's test and the average path

def pattern_stats(panel, period, seed):
    rng = np.random.default_rng(seed)
    lo, hi = span(panel, period)
    k = A.BARS_PER_DAY[panel.freq]
    n_coins = len(panel.coins)
    fin = np.isfinite(panel.logret)
    mem = panel.member & fin
    inper = np.zeros(panel.close.shape[1], dtype=bool)
    inper[lo:hi + 1] = True
    use = mem & inper[None, :]
    mu = np.array([panel.logret[i, use[i]].mean() if use[i].any() else 0.0 for i in range(n_coins)])
    sd = np.array([panel.logret[i, use[i]].std() if use[i].sum() > 2 else 1.0 for i in range(n_coins)])
    Z = (panel.logret - mu[:, None]) / np.where(sd > 0, sd, 1.0)[:, None]
    uncond = Z[use]
    ref = np.sort(uncond)
    coin_years = float(panel.member[:, lo:hi + 1].sum() / (365 * k))
    # bar-level equal-weight basket of members (for market-adjusted paths)
    r = panel.ret
    okb = panel.member & np.isfinite(r)
    bb = np.where(okb.any(0), np.where(okb, r, 0.0).sum(0) / np.maximum(okb.sum(0), 1), 0.0)
    cb = np.concatenate([[0.0], np.cumsum(np.log1p(bb))])           # cb[t+1] = log growth through bar t
    eligible_z = {i: np.nonzero(use[i])[0] for i in range(n_coins)}
    pats = [p for p in panel.patterns() if lo <= p["seen"] <= hi and panel.member[p["coin"], p["seen"]]]
    out = {"coin_years": coin_years, "n_uncond": int(len(uncond)), "patterns": {}}
    # unconditional h-bar returns: every member bar of the period with h bars ahead inside it
    uncond_fwd = {}
    for hd in HORIZON_DAYS:
        h = hd * k
        t_all = np.arange(lo, hi - h + 1)
        m_all = panel.member[:, t_all] & np.isfinite(panel.close[:, t_all]) & np.isfinite(panel.close[:, t_all + h])
        ci, cj = np.nonzero(m_all)
        f_all = panel.close[ci, t_all[cj] + h] / panel.close[ci, t_all[cj]] - 1.0
        uncond_fwd[hd] = (t_all, m_all, float(f_all.mean()), float(np.mean(f_all > 0)))
    for name in P.PATTERNS:
        ps = [p for p in pats if p["pattern"] == name]
        res = {"count": len(ps), "per_coin_year": len(ps) / coin_years if coin_years else float("nan")}
        # the paper's conditional return: bar seen + 2 (log return from the close of bar 38 to bar 39)
        cz = [(p["coin"], p["seen"] + 2) for p in ps
              if p["seen"] + 2 <= hi and np.isfinite(Z[p["coin"], p["seen"] + 2])]
        if len(cz) >= 5:
            cond = np.array([Z[i, t] for i, t in cz])
            res.update(A.ks_and_q(cond, uncond))
            res["mean_z"] = float(cond.mean())
            res["sd_z"] = float(cond.std())          # 1 = as volatile as a random member bar
            coins, counts = np.unique([i for i, _ in cz], return_counts=True)
            draws = np.concatenate([Z[c, rng.choice(eligible_z[c], size=(N_NULL, n_c))]
                                    for c, n_c in zip(coins, counts)], axis=1)
            d_null = A.ks_stat_vs_sorted(draws, ref)
            res["p_ks_empirical"] = float((1 + np.sum(d_null >= res["ks_D"])) / (N_NULL + 1))
        # the average path after the pattern (from the close of the bar it is seen)
        path = {}
        for hd in HORIZON_DAYS:
            h = hd * k
            sel = [(p["coin"], p["seen"]) for p in ps if p["seen"] + h <= hi
                   and np.isfinite(panel.close[p["coin"], p["seen"] + h])]
            if not sel:
                continue
            ii = np.array([s[0] for s in sel])
            tt = np.array([s[1] for s in sel])
            fwd = panel.close[ii, tt + h] / panel.close[ii, tt] - 1.0
            bfwd = np.exp(cb[tt + h + 1] - cb[tt + 1]) - 1.0
            t_all, m_all, f_mean, f_up = uncond_fwd[hd]
            coins, counts = np.unique(ii, return_counts=True)
            rmeans = np.zeros(N_NULL)
            for c, n_c in zip(coins, counts):
                e = t_all[m_all[c]]
                pick = e[rng.integers(0, len(e), size=(N_NULL, n_c))]
                rmeans += (panel.close[c, pick + h] / panel.close[c, pick] - 1.0).sum(1)
            rmeans /= len(ii)
            path[str(hd)] = {"n": int(len(ii)), "mean": float(fwd.mean()), "median": float(np.median(fwd)),
                             "mean_minus_basket": float((fwd - bfwd).mean()), "random_days_mean": f_mean,
                             "share_up": float(np.mean(fwd > 0)), "random_days_share_up": f_up,
                             "pct_of_random_sets_below": float(np.mean(rmeans < fwd.mean()))}
        res["path"] = path
        out["patterns"][name] = res
    return out


# ---------------------------------------------------------------- the trading tests

def run_test(panels, tid, period, H_days, cost_mult=1.0, borrow=C.BORROW_YEAR, long_only=False):
    t = A.TESTS[tid]
    panel = panels[t["freq"]]
    lo, hi = span(panel, period)
    H = H_days * A.BARS_PER_DAY[t["freq"]]
    sigs = A.signals(panel, set(t["patterns"]), lo, hi)
    if long_only:
        sigs = [s for s in sigs if s[2] > 0]
    trades = A.make_trades(panel, sigs, H, lo, hi, borrow, cost_mult)
    bar_ret, cnt = A.portfolio(panel, trades, lo, hi)
    daily = A.to_daily_returns(panel, bar_ret, lo)
    s = A.summarize(daily, trades)
    s["time_in_market"] = float(np.mean(cnt > 0))
    s["avg_open_positions"] = float(cnt[cnt > 0].mean()) if (cnt > 0).any() else 0.0
    s["H_days"] = H_days
    s["by_pattern"] = {}
    for name in t["patterns"]:
        tr = [x for x in trades if x["pattern"] == name]
        if tr:
            s["by_pattern"][name] = {"trades": len(tr), "avg_net": float(np.mean([x["net"] for x in tr])),
                                     "hit": float(np.mean([x["net"] > 0 for x in tr]))}
    return trades, daily, s, (panel, H, lo, hi)


def bench(panels, period):
    pd_ = panels["1d"]
    lo, hi = span(pd_, period)
    out = {"basket": A.basket_daily(pd_, lo, hi)}
    for b in ("BTC", "ETH", "SOL"):
        out[b] = A.coin_daily(pd_, b, lo, hi)
    days = len(out["BTC"])
    out["SOL_staked"] = (1 + out["SOL"]) * (1.05 ** (1 / 365)) - 1
    out["_days"] = days
    return out


def tbills(period):
    files = sorted(glob.glob(os.path.join(C.raw_dir(), "treasury", "bills_*.csv")))
    rows = []
    for f in files:
        with open(f) as fh:
            for r in csv.DictReader(fh):
                col = [k for k in r if "13 WEEKS COUPON EQUIVALENT" in k.upper() or "13 WEEKS COUPON" in k.upper()]
                if col and r[col[0]]:
                    rows.append((pd.Timestamp(r["Date"]), float(r[col[0]])))
    if not rows:
        return None
    s = pd.Series(dict(rows)).sort_index()
    days = pd.date_range(period[0], period[1], freq="D")
    rate = s.reindex(s.index.union(days)).ffill().bfill().reindex(days)    # Jan 1 has no quote: next day's
    growth = float(np.prod(1 + rate.to_numpy() / 100 / 365))
    return {"end_value_2000": 2000 * growth, "avg_rate": float(rate.mean())}


def p_tests(panels, tid, period, H_days, trades, daily, b, n_rand, seed):
    t = A.TESTS[tid]
    panel = panels[t["freq"]]
    lo, hi = span(panel, period)
    H = H_days * A.BARS_PER_DAY[t["freq"]]
    out = {}
    for name in ("basket", "BTC"):
        mu, pc, pu = A.block_bootstrap(daily - b[name], seed=seed)
        out[name] = {"mean_daily_diff": mu, "p_centred": pc, "p_uncentred": pu, "p": max(pc, pu)}
    ends = A.random_portfolios(panel, trades, H, lo, hi, n_rand, seed)
    v = float(np.prod(1 + daily))
    out["random"] = {"p": float((1 + np.sum(ends >= v)) / (n_rand + 1)),
                     "median_end_2000": float(2000 * np.median(ends)),
                     "q05_end_2000": float(2000 * np.quantile(ends, 0.05)),
                     "q95_end_2000": float(2000 * np.quantile(ends, 0.95))}
    out["p_max"] = max(out["basket"]["p"], out["BTC"]["p"], out["random"]["p"])
    return out


def cv_diagnostic(panel, period):
    """The paper's printed CV rule on real windows (every 20th window of every coin in the period)."""
    lo, hi = span(panel, period)
    hs, nes = [], []
    for i in range(len(panel.coins)):
        for a, b in panel.runs(i):
            a2, b2 = max(a, lo), min(b, hi + 1)
            if b2 - a2 < P.WIN:
                continue
            W, _ = P.windows(panel.close[i, a2:b2])
            W = W[::20]
            h = P.cv_bandwidth(W, True)
            hs += list(h)
            for w, hh in zip(W, h):
                _, ds = P.fit_ops(float(P.CV_FACTOR * hh))
                sg = np.sign(w @ ds.T)
                nes.append(int(np.sum((sg[1:] != sg[:-1]) & (sg[1:] != 0) & (sg[:-1] != 0))))
    hs = np.array(hs)
    return {"windows": int(len(hs)), "h_star_median": float(np.median(hs)),
            "share_at_grid_top": float(np.mean(hs >= P.CV_GRID[-1])),
            "extrema_per_window_at_0.3h": float(np.mean(nes)),
            "share_windows_with_5plus_extrema": float(np.mean(np.array(nes) >= 5))}


def jsonable(x):
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


def main():
    mode = sys.argv[1]
    t0 = time.time()
    period = C.FIT if mode == "fit" else C.SCORE
    panels = build(period[1])
    print(f"panels built ({time.time() - t0:.0f}s): {len(panels['1d'].coins)} coins", flush=True)
    res = {"period": period, "mode": mode, "run_utc": pd.Timestamp.now(tz="UTC").isoformat()}
    res["data"] = {"coins": len(panels["1d"].coins),
                   "filled_4h_bars_total": int(sum(panels["4h"].filled.values())),
                   "partial_days_total": int(sum(panels["1d"].partial_days.values()))}
    res["pattern_stats"] = {}
    for f in ("1d", "4h"):
        res["pattern_stats"][f] = pattern_stats(panels[f], period, seed=11)
        res["pattern_stats"][f]["windows"] = panels[f].windows
        w = np.array(panels[f].ext_per_window)
        res["pattern_stats"][f]["extrema_per_window"] = float((w[:, 0] * w[:, 1]).sum() / w[:, 0].sum())
        print(f"pattern stats {f} ({time.time() - t0:.0f}s)", flush=True)
    b = bench(panels, period)
    res["benchmarks"] = {k: A.summarize(v) for k, v in b.items() if not k.startswith("_")}
    res["benchmarks"]["tbills"] = tbills(period)
    res["tests"] = {}
    if mode == "fit":
        frozen = {"H_days": {}}
        for tid in A.TESTS:
            per_h = {}
            for hd in C.H_DAYS:
                _, _, s, _ = run_test(panels, tid, period, hd)
                per_h[str(hd)] = s
            best = max(C.H_DAYS, key=lambda hd: (per_h[str(hd)]["avg_net_trade"], -hd))
            frozen["H_days"][tid] = best
            trades, daily, s, _ = run_test(panels, tid, period, best)
            s["p"] = p_tests(panels, tid, period, best, trades, daily, b, C.N_RAND, seed=21)
            res["tests"][tid] = {"name": A.TESTS[tid]["name"], "by_H": per_h, "chosen_H_days": best, "chosen": s}
            print(f"{tid} H={best} ({time.time() - t0:.0f}s)", flush=True)
        res["cv_diagnostic"] = cv_diagnostic(panels["1d"], period)
        res["bandwidth_sensitivity"] = {}
        for hh in (1.0, 2.0):
            for f in ("1d", "4h"):
                panels[f].h, panels[f]._patterns = hh, None
                st = pattern_stats(panels[f], period, seed=12)
                res["bandwidth_sensitivity"][f"{f}_h{hh}"] = {
                    k: {"count": v["count"], "p_ks": v.get("p_ks"), "p_ks_empirical": v.get("p_ks_empirical")}
                    for k, v in st["patterns"].items()}
        frozen["code_sha256"] = code_hash()
        frozen["made_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
        json.dump(frozen, open(os.path.join(OUT, "frozen.json"), "w"), indent=1)
        json.dump(jsonable(res), open(os.path.join(OUT, "fit_results.json"), "w"), indent=1)
    else:
        frozen = json.load(open(os.path.join(OUT, "frozen.json")))
        res["code_matches_frozen"] = code_hash() == frozen["code_sha256"]
        for tid in A.TESTS:
            hd = frozen["H_days"][tid]
            trades, daily, s, _ = run_test(panels, tid, period, hd)
            s["p"] = p_tests(panels, tid, period, hd, trades, daily, b, C.N_RAND, seed=31)
            s["verdict"] = "passes" if s["p"]["p_max"] < C.ALPHA else "no evidence"
            sens = {}
            for label, kw in (("zero_costs", {"cost_mult": 0.0, "borrow": 0.0}), ("borrow_0", {"borrow": 0.0}),
                              ("borrow_25", {"borrow": 0.25}), ("long_only", {"long_only": True})):
                _, _, ss, _ = run_test(panels, tid, period, hd, **kw)
                sens[label] = {k: ss[k] for k in ("end_value_2000", "trades", "avg_net_trade", "hit_rate")}
            other = {}
            for h2 in C.H_DAYS:
                if h2 != hd:
                    _, _, ss, _ = run_test(panels, tid, period, h2)
                    other[str(h2)] = {k: ss[k] for k in ("end_value_2000", "trades", "avg_net_trade")}
            res["tests"][tid] = {"name": A.TESTS[tid]["name"], "frozen_H_days": hd, "scored": s,
                                 "sensitivities": sens, "other_H_not_chosen": other}
            print(f"{tid}: {s['verdict']} p_max {s['p']['p_max']:.4f} ({time.time() - t0:.0f}s)", flush=True)
        json.dump(jsonable(res), open(os.path.join(OUT, "results.json"), "w"), indent=1)
    print(f"done ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
