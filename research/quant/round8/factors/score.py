"""The single scoring run of the factor-fund study (PLAN.md sections 3-8). Writes results.json.

Run once: /home/user/ClaudeBot/.venv/bin/python -I score.py
Smoke run (200 resamples, output to the scratch folder, not read): R8FACTORS_SMOKE=1 ... score.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

FZ = C.FZ
FUNDS = list(FZ["funds"])
TESTED = FZ["tested"]
SMOKE = os.environ.get("R8FACTORS_SMOKE") == "1"
NBOOT = 200 if SMOKE else FZ["n_boot"]
SEED = FZ["seed"]
OUT = (os.path.join(C.RAW, "smoke", "results.json") if SMOKE else os.path.join(C.HERE, "results.json"))
REG_COLS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "UMD"]
TARGET = {"value": ["HML"], "smallvalue": ["SMB", "HML"], "momentum": ["UMD"], "quality": ["RMW"],
          "lowvol": ["LowVol"], "size": ["SMB"], "none": []}


def _per_year(v):
    return None if v is None else float(v) * 12.0


def first_day_case(t):
    return C.first_full_month(t) == C.daily(t).index[0].to_period("M")


def daily_pair(t, bench, m0, m1):
    """Daily total returns of the fund and the benchmark inside months m0..m1 (each on its own trading days); in
    the first-trading-day case both start from the fund's first close."""
    fd = C.daily_window(t, m0, m1)
    bd = C.daily_window(bench, m0, m1)
    rfd = C.rf_daily()
    rfd = rfd[(rfd.index.to_period("M") >= m0) & (rfd.index.to_period("M") <= m1)]
    if first_day_case(t) and m0 == C.first_full_month(t):
        d0 = C.daily(t).index[0]
        bd, rfd = bd[bd.index > d0], rfd[rfd.index > d0]
    return fd, bd, rfd


def window_dd(daily_r, a, b, covered):
    if not covered:
        return None
    x = daily_r[(daily_r.index >= pd.Timestamp(a)) & (daily_r.index <= pd.Timestamp(b))]
    return C.max_drawdown(x.values) if len(x) else None


def summary(r, rf, d):
    return {"cagr": C.cagr(r), "vol": C.vol(r), "sharpe": C.sharpe(r, rf), "maxdd": C.max_drawdown(d.values),
            "end_2000": C.end_value(r)}


def fit(y, X, cols):
    out = C.ols_nw(y.values, X[cols].values)
    names = ["alpha"] + cols
    res = {n: {"coef": out["coef"][i], "t": out["t"][i]} for i, n in enumerate(names)}
    res["alpha"]["coef_a_year"] = out["coef"][0] * 12.0
    res["r2"], res["n"] = out["r2"], out["n"]
    return res


def delivered(target, fits):
    f1 = fits["ff6"]
    if target == "value":
        return f1["HML"]["coef"] > 0 and f1["HML"]["t"] > 2
    if target == "smallvalue":
        return all(f1[k]["coef"] > 0 and f1[k]["t"] > 2 for k in ("SMB", "HML"))
    if target == "momentum":
        return f1["UMD"]["coef"] > 0 and f1["UMD"]["t"] > 2
    if target == "quality":
        return f1["RMW"]["coef"] > 0 and f1["RMW"]["t"] > 2
    if target == "size":
        return f1["SMB"]["coef"] > 0 and f1["SMB"]["t"] > 2
    if target == "lowvol":
        return bool(fits["beta_below_1"] and fits["ff7"]["LowVol"]["coef"] > 0 and fits["ff7"]["LowVol"]["t"] > 2)
    return None


def fund_block(t, X, fac):
    a = C.aligned(t, "SPY")
    f, b, rf = a["fund"], a["bench"], a["rf"]
    m0, m1 = a.index[0], a.index[-1]
    fd, bd, rfd = daily_pair(t, "SPY", m0, m1)
    w = C.mix_weight(f.values, b.values)
    mix = w * b + (1 - w) * rf
    mixd = w * bd + (1 - w) * rfd.reindex(bd.index).fillna(0.0)
    res = {"name": FZ["funds"][t]["name"], "family": FZ["funds"][t]["family"], "first_trade":
           str(C.daily(t).index[0].date()), "first_month": str(m0), "last_month": str(m1), "months": int(len(a)),
           "fund": summary(f, rf, fd), "spy": summary(b, rf, bd), "mix": summary(mix, rf, mixd), "w": w}
    res["drawdowns"] = {}
    for k, (wa, wb) in FZ["drawdown_windows"].items():
        cov = pd.Timestamp(wa).to_period("M") >= m0
        res["drawdowns"][k] = {"fund": window_dd(fd, wa, wb, cov), "spy": window_dd(bd, wa, wb, cov)}
    res["years"] = {"fund": C.calendar_years(f), "spy": C.calendar_years(b)}
    res["test"] = C.boot_test(f.values, b.values, rf.values, w, FZ["block_months"], NBOOT, SEED)
    res["test_blocks"] = {str(k): C.boot_test(f.values, b.values, rf.values, w, k, NBOOT, SEED)
                          for k in FZ["sens_blocks"]}
    # second benchmark: VTI, over the months both exist
    vm0 = max(m0, C.first_full_month("VTI"))
    av = C.aligned(t, "VTI", months=pd.period_range(vm0, m1, freq="M"))
    wv = C.mix_weight(av["fund"].values, av["bench"].values)
    res["vs_vti"] = {"first_month": str(vm0), "months": int(len(av)), "fund_cagr": C.cagr(av["fund"]),
                     "vti_cagr": C.cagr(av["bench"]), "fund_sharpe": C.sharpe(av["fund"], av["rf"]),
                     "vti_sharpe": C.sharpe(av["bench"], av["rf"]), "w": wv,
                     **C.boot_test(av["fund"].values, av["bench"].values, av["rf"].values, wv, FZ["block_months"],
                                   NBOOT, SEED)}
    # factor fits on French months
    mm = a.index.intersection(X.index)
    y = f.reindex(mm) - X.loc[mm, "RF"]
    fits = {"months": int(len(mm)), "first": str(mm[0]), "last": str(mm[-1]),
            "capm": fit(y, X.loc[mm], ["Mkt-RF"]), "ff6": fit(y, X.loc[mm], REG_COLS)}
    beta = fits["ff6"]["Mkt-RF"]
    out = C.ols_nw(y.values - X.loc[mm, "Mkt-RF"].values, X.loc[mm, REG_COLS].values)   # t of (beta - 1)
    fits["t_beta_minus_1"] = out["t"][1]
    fits["beta_below_1"] = bool(beta["coef"] < 1 and out["t"][1] < -2)
    target = FZ["funds"][t]["target"]
    if target == "lowvol" or t in ("SPY",):
        fits["ff7"] = fit(y, X.loc[mm], REG_COLS + ["LowVol"])
    fits["delivered"] = delivered(target, fits)
    # did the target factor pay while the fund was live? (French months, same span)
    fits["target_factor_live"] = {}
    for k in TARGET[target]:
        s = fac.loc[mm, k]
        mean = C.ols_nw(s.values, np.zeros((len(s), 0)))
        row = {"mean_a_year": mean["coef"][0] * 12, "t": mean["t"][0]}
        if k == "LowVol":
            al = C.ols_nw(s.values, fac.loc[mm, ["Mkt-RF"]].values)
            row.update({"capm_alpha_a_year": al["coef"][0] * 12, "capm_t": al["t"][0]})
        fits["target_factor_live"][k] = row
    res["fits"] = fits
    res["regret"] = C.regret(f, b)
    if t in TESTED:
        tt = res["test"]
        passed = tt["d_ret"] > 0 and tt["p_ret"] < C.LEVEL and tt["d_sharpe"] > 0 and tt["p_sharpe"] < C.LEVEL
        safer = res["fund"]["vol"] < res["spy"]["vol"] and abs(res["fund"]["maxdd"]) < abs(res["spy"]["maxdd"])
        behind = res["fund"]["cagr"] < res["spy"]["cagr"]
        if passed:
            v = "better"
        elif safer and behind:
            v = "safer for less"
        elif safer:
            v = "no evidence (safer and ahead, within luck)"
        else:
            v = "no evidence" + (", behind" if behind else "")
        res["verdict"] = v
    return res


def spy_fit(X):
    f = C.monthly_from_daily(C.daily("SPY"))
    mm = pd.period_range("1993-02", X.index[-1], freq="M")
    y = f.reindex(mm) - X.loc[mm, "RF"]
    return {"first": str(mm[0]), "last": str(mm[-1]), "ff6": fit(y, X.loc[mm], REG_COLS),
            "ff7": fit(y, X.loc[mm], REG_COLS + ["LowVol"])}


def windows():
    out = {}
    names = ["SPY", "VTI"] + FUNDS + ["BTC-USD", "SOL-USD", "SOL staked (+5% a year)"]
    rf_m = C.monthly_from_daily(C.rf_daily())
    for wname, (a, b) in FZ["windows"].items():
        months = pd.period_range(a, b, freq="M")
        rf = rf_m.reindex(months)
        spy = C.monthly_from_daily(C.daily("SPY")).reindex(months)
        rows = {}
        for t in names:
            base = "SOL-USD" if t.startswith("SOL staked") else t
            if base not in ("BTC-USD", "SOL-USD") and C.first_full_month(base) > months[0]:
                continue
            d = C.daily(base)
            if d.index[0].to_period("M") >= months[0]:
                continue
            r = C.monthly_from_daily(d).reindex(months)
            dd = C.daily_window(base, months[0], months[-1])
            if t.startswith("SOL staked"):
                r = (1 + r) * 1.05 ** (1 / 12) - 1
                dd = (1 + dd) * 1.05 ** (1 / 365) - 1
            row = summary(r, rf, dd)
            if t != "SPY":
                row["p_vs_spy"] = C.boot_test(r.values, spy.values, rf.values, C.mix_weight(r.values, spy.values),
                                              FZ["block_months"], NBOOT, SEED)
            rows[t] = row
        out[wname] = {"first": str(months[0]), "last": str(months[-1]), "months": int(len(months)), "rows": rows}
    return out


def premium(s, mkt, lowvol):
    """The premium of a factor series s (fractions): mean (long-shorts) or CAPM alpha (LowVol), % a year, with t;
    the Sharpe; the CAPM alpha for reference."""
    m = C.ols_nw(s.values, np.zeros((len(s), 0)))
    al = C.ols_nw(s.values, mkt.reindex(s.index).values)
    x = s.values
    row = {"months": int(len(s)), "first": str(s.index[0]), "last": str(s.index[-1]),
           "mean_a_year": m["coef"][0] * 12, "t_mean": m["t"][0],
           "sharpe": float(x.mean() / x.std(ddof=1) * np.sqrt(12)),
           "capm_alpha_a_year": al["coef"][0] * 12, "t_capm": al["t"][0]}
    row["premium"], row["t"] = ((row["capm_alpha_a_year"], row["t_capm"]) if lowvol
                                else (row["mean_a_year"], row["t_mean"]))
    return row


def split(s, mkt, pub, lowvol):
    pub = pd.Period(pub, "M")
    bef, aft = s[s.index <= pub], s[s.index > pub]
    pb, pa = premium(bef, mkt, lowvol), premium(aft, mkt, lowvol)
    dummy = (s.index > pub).astype(float)
    if lowvol:
        mk = mkt.reindex(s.index).values
        ch = C.ols_nw(s.values, np.column_stack([mk, dummy, dummy * mk]))
        change, t_change = ch["coef"][2] * 12, ch["t"][2]
    else:
        ch = C.ols_nw(s.values, dummy.reshape(-1, 1))
        change, t_change = ch["coef"][1] * 12, ch["t"][1]
    return {"published": str(pub), "before": pb, "after": pa, "change_a_year": change, "t_change": t_change,
            "decline": (1 - pa["premium"] / pb["premium"]) if pb["premium"] != 0 else None,
            "survived": bool(pa["premium"] > 0 and pa["t"] >= 2)}


def factor_history():
    fac = C.french_factors()
    mkt = fac["Mkt-RF"]
    out = {}
    for name, info in FZ["factors"].items():
        lowvol = name == "LowVol"
        s = fac[name].dropna()
        row = {"paper": info["paper"], "full": premium(s, mkt, lowvol),
               "main": split(s, mkt, info["published"], lowvol)}
        if "sens_published" in info:
            row["sens"] = split(s, mkt, info["sens_published"], lowvol)
            row["sens"]["paper"] = info["sens_paper"]
        a, b = (pd.Period(x, "M") for x in info["sample"])
        pub = pd.Period(info["published"], "M")
        three = {"in_sample": s[(s.index >= a) & (s.index <= b)],
                 "sample_end_to_pub": s[(s.index > b) & (s.index <= pub)], "after_pub": s[s.index > pub]}
        row["three_way"] = {k: (premium(v, mkt, lowvol) if len(v) >= 12 else None) for k, v in three.items()}
        out[name] = row
    # the long-only side a fund can buy
    rf, mtot = fac["RF"], fac["Mkt-RF"] + fac["RF"]
    legs = {}
    for k, (fname, col) in FZ["long_legs"].items():
        p = C.french_monthly(fname)[col].dropna()
        ex_mkt = p - mtot.reindex(p.index)
        pub = FZ["factors"]["HML" if k == "HML_small" else k]["published"]
        pp = pd.Period(pub, "M")
        row = {"portfolio": f"{fname}: {col}", "published": pub}
        for part, sel in (("full", slice(None)), ("before", p.index <= pp), ("after", p.index > pp)):
            e = ex_mkt[sel]
            mean = C.ols_nw(e.values, np.zeros((len(e), 0)))
            y = (p[sel] - rf.reindex(p.index)[sel])
            al = C.ols_nw(y.values, mkt.reindex(p.index)[sel].values)
            row[part] = {"months": int(len(e)), "minus_market_a_year": mean["coef"][0] * 12, "t": mean["t"][0],
                         "capm_alpha_a_year": al["coef"][0] * 12, "t_capm": al["t"][0], "beta": al["coef"][1]}
        legs[k] = row
    declines = [v["main"]["decline"] for v in out.values() if v["main"]["decline"] is not None]
    return {"factors": out, "long_legs": legs, "average_decline": float(np.mean(declines)),
            "median_decline": float(np.median(declines))}


def main():
    X = C.five_factor_regressors()
    fac = C.french_factors()
    res = {"smoke": SMOKE, "n_boot": NBOOT, "level": C.LEVEL, "funds": {}}
    for t in FUNDS:
        res["funds"][t] = fund_block(t, X, fac)
        print("done", t, flush=True)
    res["spy_fit"] = spy_fit(X)
    res["windows"] = windows()
    res["factor_history"] = factor_history()
    with open(os.path.join(C.HERE, "fees.json")) as fh:
        res["fees"] = json.load(fh)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
