"""The walk-forward runs, the rules and the bar (PLAN.md sections 8-15).

Usage (R9ML_SCRATCH set; run with nice and python -I):
  python -I run.py dev       # development: every price cut at 2024-08-01 00:00 UTC; writes dev_results.json
  python -I run.py scored    # the scored period, once; writes scored forecasts to scratch and scored_core.json
  python -I nulls.py ...     # shuffled-target runs (scratch)
  python -I run.py finalize  # random nulls, bootstrap and verdicts; writes results.json
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import backtest as bt
from common import HERE, masked, raw_dir
from features import FEATURES, build
from model import months, walk_forward, xs_zscore

CUT_DEV = int(pd.Timestamp("2024-08-01", tz="UTC").value // 10**6)
END = int(pd.Timestamp("2026-12-01", tz="UTC").value // 10**6)
SMOKE = os.environ.get("R9ML_SMOKE") == "1"  # mechanics check only: two months, output to scratch, unread
DEV = ("2021-01", "2021-02") if SMOKE else ("2021-01", "2024-07")
SCORED = ("2024-08", "2026-11")
OWN = [c for c in FEATURES if not c.startswith(("btc_", "mkt_")) and c not in ("dow", "hour")]
MULTS = {"gross": 0.0, "base": 1.0, "double": 2.0}
TESTS = {"T1": ("ts", "gbm", 6), "T2": ("xs", "gbm", 6), "T3": ("xs", "gbm", 1), "T4": ("xs", "lin", 6),
         "T5": ("ts", "lin", 6)}


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def period_bounds(mode):
    a, b = (DEV if mode == "dev" else SCORED)
    return int(pd.Timestamp(a + "-01", tz="UTC").value // 10**6), (CUT_DEV if mode == "dev" else END)


def spot_daily(sym):
    rows = json.loads((raw_dir("spot") / f"{sym}-1d.json").read_text())
    t = pd.to_datetime([r[0] for r in rows], unit="ms", utc=True)
    c = pd.Series([float(r[4]) for r in rows], index=t)
    return np.log(c).diff()  # day d's log return: close of d over close of d - 1


def forecasts(mode, which=None):
    """Fit the models over the mode's refit months; returns {name: (panel, dense, pred, imps, infos)}."""
    cut = CUT_DEV if mode == "dev" else None
    refits = months(*(DEV if mode == "dev" else SCORED))
    out = {}
    for h in (6, 1):
        names = [k for k, v in TESTS.items() if v[2] == h] + (["TS4"] if h == 1 else [])
        if which:
            names = [n for n in names if n in which]
        if not names:
            continue
        p, dense = build(h, cut)
        log(f"panel h={h}: {len(p)} rows, {p['t'].nunique()} decision times")
        Z = xs_zscore(p, OWN).to_numpy() if "T4" in names else None
        for n in names:
            kind, fam = ("ts", "gbm") if n == "TS4" else TESTS[n][:2]
            pred, imps, infos = walk_forward(p, kind, fam, h, refits, Z=Z if fam == "lin" and kind == "xs" else None,
                                             log=log)
            out[n] = (p, dense, pred, imps, infos)
    return out


def score_matrix(p, dense, pred):
    """Forecasts on the dense (decision time x symbol) grid."""
    tpos = {t: i for i, t in enumerate(dense["times"])}
    spos = {s: i for i, s in enumerate(dense["syms"])}
    M = np.full(dense["member"].shape, np.nan)
    ti = np.array([tpos[t] for t in p["t"].to_numpy()])
    si = np.array([spos[s] for s in p["sym"].to_numpy()])
    M[ti, si] = pred
    return M


def rule_weights(kind, dense, score, rows):
    S = len(dense["syms"])
    if kind == "ts":
        sig = (score[rows, dense["btc"]] > 0.5).astype(float)
        return bt.ts_weights(sig, dense["btc"], S)
    return bt.xs_weights(score[rows], dense["member"][rows], dense["syms"])


def momentum_weights(kind, dense, rows):
    S = len(dense["syms"])
    r30 = dense["r_30d"][rows]
    if kind == "ts":
        return bt.ts_weights((np.nan_to_num(r30[:, dense["btc"]], nan=-1) > 0).astype(float), dense["btc"], S)
    return bt.xs_weights(r30, dense["member"][rows], dense["syms"])


def run_rule(W, dense, rows, mult):
    C = bt.cost_per_side(dense["avgvol"][rows], mult)
    ret, turn, cst, fnd = bt.simulate(W, dense["ret"][rows], dense["fnext"][rows], C)
    return ret, turn, cst, fnd


def rule_report(W, dense, rows, hold, label=""):
    times = dense["times"][rows]
    res = {}
    for mname, mult in MULTS.items():
        ret, turn, cst, fnd = run_rule(W, dense, rows, mult)
        daily = bt.daily_log(times, ret)
        st = bt.stats(daily)
        yrs = len(daily) / 365.0
        st.update({"turnover_per_year": float(turn.sum() / yrs), "costs_per_year": float(cst.sum() / yrs),
                   "funding_per_year": float(fnd.sum() / yrs),
                   "time_in_market": float(np.mean(np.abs(W).sum(1) > 0)),
                   "trades_per_year": float(np.sum(np.abs(np.diff(np.vstack([np.zeros(W.shape[1]), W]), axis=0))
                                                   > 1e-12) / yrs)})
        h = hold.reindex(daily.index)
        d = (daily - h).dropna()
        m, pv, unc = bt.block_bootstrap(d.to_numpy())
        st.update({"vs_hold_mean_daily": m, "vs_hold_P": pv, "vs_hold_uncentred": unc})
        st["by_year"] = {str(y): float(np.exp(g.sum()) - 1) for y, g in daily.groupby(daily.index.year)}
        res[mname] = st
        res[mname + "_daily"] = daily
    return res


def oos_quality(p, pred, kind, t0, t1):
    """Out-of-sample accuracy/AUC (TS) or daily IC (XS), by calendar year."""
    from sklearn.metrics import roc_auc_score
    d = p[["t", "sym", "y", "up"]].copy()
    d["f"] = pred
    d = d[(d["t"] >= t0) & (d["t"] < t1) & d["f"].notna() & d["y"].notna()]
    d["year"] = pd.to_datetime(d["t"], unit="ms", utc=True).dt.year
    out = {}
    for yr, g in list(d.groupby("year")) + [("all", d)]:
        if kind == "ts":
            b = g[g["sym"] == "BTCUSDT"]
            r = {"rows": len(g), "auc": float(roc_auc_score(g["up"], g["f"])) if g["up"].nunique() == 2 else None,
                 "accuracy": float(((g["f"] > 0.5) == (g["up"] > 0.5)).mean()), "share_up": float(g["up"].mean()),
                 "share_forecast_up": float((g["f"] > 0.5).mean()),
                 "btc_auc": float(roc_auc_score(b["up"], b["f"])) if b["up"].nunique() == 2 else None,
                 "btc_accuracy": float(((b["f"] > 0.5) == (b["up"] > 0.5)).mean()), "btc_days": len(b)}
        else:
            ics = g.groupby("t").apply(lambda x: x["f"].rank().corr(x["y"].rank()) if len(x) > 2 else np.nan,
                                       include_groups=False).dropna()
            r = {"decisions": int(len(ics)), "mean_ic": float(ics.mean()),
                 "t_stat": float(ics.mean() / ics.std() * np.sqrt(len(ics))) if len(ics) > 1 else None,
                 "share_ic_pos": float((ics > 0).mean())}
        out[str(yr)] = r
    return out


def importance_summary(imps):
    if not imps:
        return None
    ms = sorted(imps)
    A = np.array([imps[m] for m in ms])
    avg = A.mean(0)
    top = np.argsort(-avg)[:15]
    in_top10 = (np.argsort(np.argsort(-A, axis=1), axis=1) < 10).mean(0)
    from scipy.stats import spearmanr
    consec = [spearmanr(A[i], A[i + 1])[0] for i in range(len(A) - 1)]
    fam = {}
    for i, f in enumerate(FEATURES):
        fam.setdefault(family_of(f), 0.0)
        fam[family_of(f)] += float(avg[i])
    return {"refits": len(ms), "top15": [[FEATURES[i], float(avg[i]), float(in_top10[i])] for i in top],
            "consecutive_spearman_median": float(np.median(consec)) if consec else None,
            "first_last_spearman": float(spearmanr(A[0], A[-1])[0]) if len(A) > 1 else None,
            "by_family": fam}


def family_of(f):
    if f.startswith("r_"):
        return "past returns"
    if f.startswith(("vol", "hl_", "dist_")):
        return "volatility and range"
    if f.startswith(("vlm", "log_vlm")):
        return "volume"
    if f.startswith("taker_") and not f.startswith("taker_ls"):
        return "taker flow (candles)"
    if f.startswith("fund"):
        return "funding"
    if f.startswith("oi_"):
        return "open interest"
    if f.startswith(("top_", "glob")):
        return "long/short ratios"
    if f.startswith("taker_ls"):
        return "taker ratio (metrics)"
    if f.startswith("btc_"):
        return "BTC context"
    if f.startswith(("mkt_", "xr_")):
        return "market and cross-section ranks"
    return "calendar"


def evaluate(mode, fc):
    t0, t1 = period_bounds(mode)
    hold = {s: spot_daily(s) for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}
    res = {"mode": mode, "period": [pd.Timestamp(t0, unit="ms").isoformat(), pd.Timestamp(t1, unit="ms").isoformat()]}
    days = None
    for n, (p, dense, pred, imps, infos) in fc.items():
        kind = "ts" if n in ("T1", "T5", "TS4") else "xs"
        rows = (dense["times"] >= t0) & (dense["times"] < t1)
        score = score_matrix(p, dense, pred)
        W = rule_weights(kind, dense, score, rows)
        r = {"quality": oos_quality(p, pred, kind, t0, t1), "importance": importance_summary(imps),
             "penalties": {m: v.get("C", v.get("alpha")) for m, v in infos.items() if "C" in v or "alpha" in v}}
        rr = rule_report(W, dense, rows, hold["BTCUSDT"])
        mm = rule_report(momentum_weights(kind, dense, rows), dense, rows, hold["BTCUSDT"])
        r["rule"] = {k: v for k, v in rr.items() if not k.endswith("_daily")}
        r["momentum"] = {k: v for k, v in mm.items() if not k.endswith("_daily")}
        d = (rr["double_daily"] - mm["double_daily"]).dropna()
        r["vs_momentum_double"] = dict(zip(["mean_daily", "P", "uncentred"], bt.block_bootstrap(d.to_numpy())))
        # descriptive extras
        ex = {}
        if kind == "ts" and n != "TS4":
            S = len(dense["syms"])
            sc = score[rows]
            for coin in ("ETHUSDT", "SOLUSDT"):
                if coin in dense["syms"]:
                    j = dense["syms"].index(coin)
                    sig = np.where(dense["member"][rows][:, j], (sc[:, j] > 0.5).astype(float), 0.0)
                    e = rule_report(bt.ts_weights(sig, j, S), dense, rows, hold[coin])
                    ex[coin + " long/flat"] = {k: v for k, v in e.items() if not k.endswith("_daily")}
            sig = np.where(sc[:, dense["btc"]] > 0.5, 1.0, -1.0)
            e = rule_report(bt.ts_weights(sig, dense["btc"], S), dense, rows, hold["BTCUSDT"])
            ex["BTC long/short"] = {k: v for k, v in e.items() if not k.endswith("_daily")}
        if kind == "xs":
            Wl = np.where(W > 0, W * 2, 0.0)  # long-only top quintile, fully invested
            e = rule_report(Wl, dense, rows, hold["BTCUSDT"])
            ex["long-only top quintile"] = {k: v for k, v in e.items() if not k.endswith("_daily")}
            mem = dense["member"][rows]
            We = np.where(mem, 1.0, 0.0) / np.maximum(mem.sum(1, keepdims=True), 1)
            e = rule_report(We, dense, rows, hold["BTCUSDT"])
            ex["equal-weight members (long)"] = {k: v for k, v in e.items() if not k.endswith("_daily")}
        r["extras"] = ex
        res[n] = r
        if n == "T1":
            days = rr["double_daily"].index
    if days is not None:
        res["holding"] = {s: bt.stats(h.reindex(days).dropna()) for s, h in hold.items()}
    return res


def save_preds(mode, fc):
    d = raw_dir("smoke") if SMOKE else raw_dir("preds")
    for n, (p, dense, pred, imps, infos) in fc.items():
        pd.DataFrame({"t": p["t"], "sym": p["sym"], "pred": pred}).to_parquet(d / f"{mode}_{n}.parquet")
        (d / f"{mode}_{n}_imps.json").write_text(json.dumps({"imps": imps, "infos": infos}))


def clean(o):
    if isinstance(o, dict):
        return {(masked(k) if isinstance(k, str) else k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    return o


def load_fc(mode):
    """Rebuild panels and reload a mode's saved forecasts."""
    cut = CUT_DEV if mode == "dev" else None
    d = raw_dir("preds")
    out = {}
    for h in (6, 1):
        p, dense = build(h, cut)
        for n in [k for k, v in TESTS.items() if v[2] == h] + (["TS4"] if h == 1 else []):
            f = pd.read_parquet(d / f"{mode}_{n}.parquet")
            assert (f["t"].to_numpy() == p["t"].to_numpy()).all()
            assert (f["sym"].to_numpy() == p["sym"].to_numpy()).all()
            j = json.loads((d / f"{mode}_{n}_imps.json").read_text())
            out[n] = (p, dense, f["pred"].to_numpy(), j["imps"], j["infos"])
    return out


def daily_sum_paths(times, pr):
    """Per-path sums of step log returns by UTC day: (P, days)."""
    day = pd.to_datetime(times, unit="ms", utc=True).floor("D")
    _, inv = np.unique(day.to_numpy(), return_inverse=True)
    lp = np.log1p(pr)
    dsum = np.zeros((lp.shape[0], inv.max() + 1))
    for k in range(lp.shape[1]):
        dsum[:, inv[k]] += lp[:, k]
    return dsum


def finalize():
    """Random same-turnover nulls, the shuffled-target nulls (from nulls.py), the bar's verdicts."""
    core = json.loads((HERE / "scored_core.json").read_text())
    fc = load_fc("scored")
    t0, t1 = period_bounds("scored")
    rng = np.random.default_rng(20261201)
    out = {"tests": {}}
    for n in TESTS:
        p, dense, pred, _, _ = fc[n]
        kind = TESTS[n][0]
        rows = (dense["times"] >= t0) & (dense["times"] < t1)
        times = dense["times"][rows]
        W = rule_weights(kind, dense, score_matrix(p, dense, pred), rows)
        C = bt.cost_per_side(dense["avgvol"][rows], 2.0)
        ret, _, _, _ = bt.simulate(W, dense["ret"][rows], dense["fnext"][rows], C)
        m_model = float(bt.daily_log(times, ret).mean())
        if kind == "ts":
            b = dense["btc"]
            paths = bt.spell_shuffle(W[:, b], rng, 10_000)
            pr = bt.ts_paths_returns(paths, np.nan_to_num(dense["ret"][rows][:, b]),
                                     np.nan_to_num(dense["fnext"][rows][:, b]), C[:, b])
        else:
            pr = bt.xs_random_paths(W, dense["member"][rows], dense["ret"][rows], dense["fnext"][rows], C, rng, 2_000)
        rand_means = daily_sum_paths(times, pr).mean(1)
        p_rand = float((1 + np.sum(rand_means >= m_model)) / (len(rand_means) + 1))
        sd = raw_dir("nulls")
        shuf = [json.loads((sd / f).read_text())["mean_daily_log"] for f in sorted(os.listdir(sd))
                if f.startswith(n + "_") and f.endswith(".json")]
        S = len(shuf)
        p_shuf = float((1 + np.sum(np.array(shuf) >= m_model)) / (S + 1)) if S else None
        c = core[n]
        dbl = c["rule"]["double"]
        beats_mom = dbl["mean_daily_log"] > c["momentum"]["double"]["mean_daily_log"]
        passed = (dbl["vs_hold_P"] < 0.01 and dbl["vs_hold_mean_daily"] > 0 and p_rand < 0.01
                  and p_shuf is not None and p_shuf <= 0.05 and beats_mom)
        out["tests"][n] = {"mean_daily_log_double": m_model, "P_hold": dbl["vs_hold_P"],
                           "uncentred_hold": dbl["vs_hold_uncentred"], "P_rand": p_rand,
                           "random_paths": len(rand_means), "random_mean_daily_log": float(rand_means.mean()),
                           "random_share_at_least_as_good": float(np.mean(rand_means >= m_model)),
                           "P_shuf": p_shuf, "shuffled_runs": S, "shuffled_mean_daily_log": shuf,
                           "momentum_mean_daily_log_double": c["momentum"]["double"]["mean_daily_log"],
                           "beats_momentum": bool(beats_mom), "verdict": "pass" if passed else "no evidence"}
        log(f"{n}: {out['tests'][n]['verdict']} P_hold {dbl['vs_hold_P']:.4f} P_rand {p_rand:.4f} P_shuf {p_shuf}")
    (HERE / "results.json").write_text(json.dumps(clean(out), indent=1))
    log("wrote results.json")


def main():
    mode = sys.argv[1]
    if mode in ("dev", "scored"):
        fc = forecasts(mode)
        save_preds(mode, fc)
        res = evaluate(mode, fc)
        name = "dev_results.json" if mode == "dev" else "scored_core.json"
        dest = (raw_dir("smoke") / name) if SMOKE else (HERE / name)
        dest.write_text(json.dumps(clean(res), indent=1))
        log(f"wrote {name}")
    elif mode == "finalize":
        finalize()


if __name__ == "__main__":
    main()
