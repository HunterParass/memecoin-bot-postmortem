"""The single scoring run (PLAN.md sections 3, 5, 6) with the choices in frozen.json. Writes results.json.

Run once: /home/user/ClaudeBot/.venv/bin/python -I score.py
Smoke run (200 resamples, output to the scratch folder, nothing printed but the time): R8LAZY_SMOKE=1 ... score.py
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

with open(os.path.join(C.HERE, "frozen.json")) as _f:
    FZ = json.load(_f)
SMOKE = os.environ.get("R8LAZY_SMOKE") == "1"
NBOOT = 200 if SMOKE else FZ["n_boot"]
ALPHA = FZ["alpha_each"]
SCHEDULES = ["monthly", "quarterly", "annual", "band", "band_daily"]
ALT = {}  # daily frames with other BTC sources


def sim(win, assets, w, sch, crypto_cost=None):
    return C.simulate(win[assets], w, sch, C.costs_for(assets, crypto_cost))


def boot(win, assets, w, sch, crypto_cost=None, block=C.BLOCK, B=None, no_costs=False):
    """Sharpe differences (mix - SPY, mix - never rebalanced) and the CAGR bonus, observed and resampled; the
    strategies are re-run on every resampled path (PLAN.md section 5)."""
    B = B or NBOOT
    c = C.costs_for(assets, crypto_cost) * (not no_costs)
    Lm = C.monthly_levels(win, assets)
    R = Lm.values[1:] / Lm.values[:-1]
    rf = C.monthly_rf(win)
    months = Lm.index[1:].month
    j = assets.index("SPY")

    def stats(Rb, rfb):
        vr, _ = C.simulate_paths(Rb, w, sch, c, months, assets)
        vn, _ = C.simulate_paths(Rb, w, "never", c, months, assets)
        vs, _ = C.simulate_paths(Rb[:, :, [j]], [1.0], "never", c[[j]], months, ["SPY"])
        s = lambda v: C.sharpe(C.month_returns(v), rfb)  # noqa: E731
        return s(vr) - s(vs), s(vr) - s(vn), C.cagr(vr) - C.cagr(vn)

    d1, d2, b = (x[0] for x in stats(R[None], rf[None]))
    idx = C.boot_index(len(R), B=B, block=block, seed=C.SEED)
    d1s, d2s, bs = stats(R[idx], rf[idx])
    return {"d_sharpe_vs_spy": round(float(d1), 4), "p_vs_spy": C.p_boot(d1, d1s),
            "sd_boot_vs_spy": round(float(np.std(d1s)), 4),
            "d_sharpe_vs_never": round(float(d2), 4), "p_vs_never": C.p_boot(d2, d2s),
            "sd_boot_vs_never": round(float(np.std(d2s)), 4),
            "bonus_cagr": round(float(b), 5), "p_bonus_positive": C.p_boot(b, bs),
            "p_bonus_negative": C.p_boot(-b, -bs), "n_boot": B, "block": block}


def verdict(t, b):
    if b["p_vs_spy"] < ALPHA and b["p_vs_never"] < ALPHA and b["d_sharpe_vs_spy"] > 0 and b["d_sharpe_vs_never"] > 0:
        return "better"
    m, s = t["rebalanced"], t["SPY"]
    if m["vol"] < s["vol"] and m["max_dd"] > s["max_dd"]:
        return "safer for less" if m["cagr"] < s["cagr"] else "no evidence (safer, not shown better)"
    return "no evidence" + (", behind" if m["cagr"] < s["cagr"] else "")


def one_test(daily, spec, crypto_cost=None):
    win = C.window_days(daily, spec["window"])
    assets, w, sch = spec["assets"], spec["w"], spec["schedule"]
    assert win[assets].notna().all().all(), spec["name"]
    out = {"window": [str(win.index[0].date()), str(win.index[-1].date())], "schedule": sch}
    s_reb = sim(win, assets, w, sch, crypto_cost)
    s_nev = sim(win, assets, w, "never", crypto_cost)
    s_spy = sim(win, ["SPY"], [1.0], "never")
    out["rebalanced"] = C.summarize(s_reb, win)
    out["never"] = C.summarize(s_nev, win)
    out["SPY"] = C.summarize(s_spy, win)
    wsv = min(1.0, out["rebalanced"]["vol"] / out["SPY"]["vol"])
    out["same_vol_mix"] = C.summarize(sim(win, ["SPY", "TBILL"], [wsv, 1 - wsv], "monthly"), win)
    out["same_vol_mix"]["w_spy"] = round(wsv, 4)
    for a in assets:
        if a != "SPY":
            out[a] = C.summarize(sim(win, [a], [1.0], "never", crypto_cost), win)
    out["bonus_usd"] = round(out["rebalanced"]["end_value"] - out["never"]["end_value"], 2)
    out["bonus_cagr"] = round(out["rebalanced"]["cagr"] - out["never"]["cagr"], 5)
    out["years_of"] = {}
    for y in (2008, 2020, 2022):
        if win.index[0].year < y <= win.index[-1].year:
            out["years_of"][y] = {k: {"return": out[k]["calendar_years"].get(y),
                                      "worst_fall": C.year_drawdown(s, y)}
                                  for k, s in (("rebalanced", s_reb), ("never", s_nev), ("SPY", s_spy))}
    out["final_weights_never"] = {a: round(float(x), 4) for a, x in zip(
        assets, (np.asarray(w) * (win[assets].iloc[-1] / win[assets].iloc[0]).values) /
        (np.asarray(w) * (win[assets].iloc[-1] / win[assets].iloc[0]).values).sum())}
    return out, win, s_reb


def main():
    t0 = time.time()
    daily = C.build_daily()
    res = {"frozen": FZ, "tests": {}, "sensitivities": {}, "context": {}}
    for k, spec in FZ["tests"].items():
        t, win, _ = one_test(daily, spec)
        t["boot"] = boot(win, spec["assets"], spec["w"], spec["schedule"])
        t["verdict"] = verdict(t, t["boot"])
        t["name"] = spec["name"]
        # Sensitivities (no verdict): every schedule; blocks of 3 and 12; crypto costs
        sens = {}
        schs = SCHEDULES + (["browne"] if k == "T2" else [])
        for s in schs:
            if s == spec["schedule"]:
                continue
            x = C.summarize(sim(win, spec["assets"], spec["w"], s), win)
            if s != "band_daily":
                x["boot"] = boot(win, spec["assets"], spec["w"], s)
            sens[f"schedule={s}"] = x
        for bl in (3, 12):
            sens[f"block={bl}"] = {"boot": boot(win, spec["assets"], spec["w"], spec["schedule"], block=bl)}
        if any(a in C.CRYPTO_COST for a in spec["assets"]):
            for lab, cc in (("crypto_cost=0.6%", {"BTC": 0.006, "SOL": 0.006}),
                            ("crypto_cost=0", {"BTC": 0.0, "SOL": 0.0})):
                x = C.summarize(sim(win, spec["assets"], spec["w"], spec["schedule"], cc), win)
                x["boot"] = boot(win, spec["assets"], spec["w"], spec["schedule"], crypto_cost=cc)
                sens[lab] = x
        if "BTC" in spec["assets"]:  # source sensitivity (amendment of Nov 30)
            for src in ("cm", "yahoo"):
                d2 = ALT.setdefault(src, C.build_daily(src))
                x, w2, _ = one_test(d2, spec)
                y = x["rebalanced"]
                y["boot"] = boot(w2, spec["assets"], spec["w"], spec["schedule"])
                y["never_end_value"] = x["never"]["end_value"]
                sens[f"btc_source={src}"] = y
        res["tests"][k] = t
        res["sensitivities"][k] = sens

    # Context (no verdict)
    ctx = res["context"]
    lazy = C.window_days(daily, "lazy")
    aw_assets, aw_w = ["SPY", "TLT", "IEF", "GLD", "DBC"], [0.30, 0.40, 0.15, 0.075, 0.075]
    ctx["all_weather"] = one_test(daily, {"name": "All-weather", "assets": aw_assets, "w": aw_w,
                                          "schedule": "annual", "window": "lazy"})[0]
    ctx["all_weather"]["boot"] = boot(lazy, aw_assets, aw_w, "annual")
    ctx["all_weather"]["other_schedules"] = {s: C.summarize(sim(lazy, aw_assets, aw_w, s), lazy)
                                             for s in ["monthly", "quarterly", "band"]}
    first_bnd = daily["BND"].first_valid_index()
    bnd_win = (pd.Period(first_bnd, "M") + 1, pd.Period("2026-11", "M"))
    ctx["60/40 SPY/BND"] = one_test(daily, {"name": "60/40 BND", "assets": ["SPY", "BND"], "w": [0.6, 0.4],
                                            "schedule": "annual", "window": bnd_win})[0]
    # Vanguard's index mutual funds: long context, no costs
    first_mf = max(daily["VFINX"].first_valid_index(), daily["VBMFX"].first_valid_index())
    mf_win = C.window_days(daily, (pd.Period(first_mf, "M") + 1, pd.Period("2026-11", "M")))
    mf = {"window": [str(mf_win.index[0].date()), str(mf_win.index[-1].date())]}
    for s in ["annual", "monthly", "never"]:
        mf[s] = C.summarize(C.simulate(mf_win[["VFINX", "VBMFX"]], [0.6, 0.4], s, np.zeros(2)), mf_win)
    mf["VFINX"] = C.summarize(C.simulate(mf_win[["VFINX"]], [1.0], "never", np.zeros(1)), mf_win)
    mf["VBMFX"] = C.summarize(C.simulate(mf_win[["VBMFX"]], [1.0], "never", np.zeros(1)), mf_win)
    mf_as_spy = mf_win.drop(columns="SPY").rename(columns={"VFINX": "SPY"})  # VFINX plays SPY's part
    mf["boot_annual"] = boot(mf_as_spy, ["SPY", "VBMFX"], [0.6, 0.4], "annual",
                         no_costs=True)
    ctx["60/40 VFINX/VBMFX"] = mf
    # The lazy portfolios on the crypto mixes' scored years, and the crypto mixes over the whole span
    for k in ("T1", "T2"):
        spec = dict(FZ["tests"][k], window="score")
        ctx[f"{k} on Dec 2021 - Nov 2026"] = one_test(daily, spec)[0]
    whole = (pd.Period("2015-01", "M"), pd.Period("2026-11", "M"))
    for k in ("T3", "T4"):
        spec = dict(FZ["tests"][k], window=whole)
        ctx[f"{k} on Jan 2015 - Nov 2026"] = one_test(daily, spec)[0]
    # Single holdings on the scored crypto years, SOL with a flat 5% a year staking yield added
    sw = C.window_days(daily, "score")
    ctx["single_score_years"] = {a: C.summarize(sim(sw, [a], [1.0], "never"), sw)
                                 for a in ["SPY", "BTC", "SOL", "AGG", "TLT", "GLD", "TBILL"]}
    days = (sw.index - sw.index[0]).days.values
    staked = sw[["SOL"]].mul(np.exp(np.log(1.05) * days / 365.25), axis=0)
    ctx["single_score_years"]["SOL staked ~5%"] = C.summarize(sim(staked, ["SOL"], [1.0], "never"), sw)
    ctx["single_lazy_years"] = {a: C.summarize(sim(lazy, [a], [1.0], "never"), lazy)
                                for a in ["SPY", "AGG", "TLT", "IEF", "GLD", "DBC", "TBILL"]}
    res["seconds"] = round(time.time() - t0, 1)
    path = (os.path.join(C.RAW, "smoke", "results_smoke.json") if SMOKE else os.path.join(C.HERE, "results.json"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(res, f, indent=1, default=float)
    print(f"done in {res['seconds']} s")
    if not SMOKE:
        for k, t in res["tests"].items():
            b = t["boot"]
            print(f"{k} {t['name']}: {t['verdict']}; Sharpe diff vs SPY {b['d_sharpe_vs_spy']} (P {b['p_vs_spy']}), "
                  f"vs never {b['d_sharpe_vs_never']} (P {b['p_vs_never']}), bonus {b['bonus_cagr']}")


if __name__ == "__main__":
    main()
