"""The scored years (Dec 1, 2022 - Nov 29, 2026), run once after frozen.json was committed. Writes results.json.

Usage: python -I score.py [--rerun]   (seeds are fixed, so a rerun reproduces the same numbers)
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import desc
import lib
from common import COINS, COST, FIT_END, HERE, T_END, raw_dir, read_zip_csv, to_ms

ALPHA = 0.01
OUT = Path(os.environ.get("R8SESSIONS_OUT", HERE))  # a dry run on synthetic prices writes elsewhere


def by_year(daily, st):
    days = pd.date_range(st, periods=len(daily), freq="D")
    s = pd.Series(daily, index=days)
    return {str(k): float(np.expm1(v)) for k, v in s.groupby(s.index.year).sum().items()}


def long_rule(lp, st, en, ent, ext, seed, null_fn, null_fn_circ):
    """Everything for one long-only spot rule: stats at each cost level, tests at base cost."""
    out = {"cycles": int(len(ent)), "time_in_market": float((ext - ent).sum() / (lib.point(en) - lib.point(st)))}
    for sc, cc in COST.items():
        d = lib.daily_series(lp, ent, ext, cc["spot"], st, en)
        out[sc] = lib.stats(d, len(ent))
        out[sc]["net_mean_per_trade_pct"] = float(np.expm1(lib.cycle_returns(lp, ent, ext, cc["spot"])).mean() * 100)
        out[sc]["by_year"] = by_year(d, st)
        h = lib.hold_daily(lp, st, en, cc["spot"])
        out[sc]["hold"] = lib.stats(h, 1)
        if sc == "base":
            out["test"] = lib.vs_hold_test(d, h, seed=seed)
            out["hold_by_year"] = by_year(h, st)
    rule, null, pr = null_fn()
    _, null_c, prc = null_fn_circ()
    out["test"].update({"p_random": pr, "p_random_circular": prc, "null_rule_total_log": rule,
                        "null_median_total_log": float(np.median(null)),
                        "null_circular_median_total_log": float(np.median(null_c)),
                        "null_share_at_least_as_good": float((null >= rule).mean()),
                        "null_circular_share_at_least_as_good": float((null_c >= rule).mean())})
    t = out["test"]
    # Amendment 1: both random-hours nulls must be beaten
    out["passes"] = bool(t["d_ann_log"] > 0 and t["d_sharpe"] > 0 and t["p_ret"] < ALPHA and t["p_sharpe"] < ALPHA
                         and pr < ALPHA and prc < ALPHA)
    return out


def block_rule(lp, st, en, hr, L, seed):
    ent, ext = lib.block_cycles(st, en, hr, L)
    return long_rule(lp, st, en, ent, ext, seed,
                     lambda: lib.random_block_null(lp, st, en, hr, L, COST["base"]["spot"], seed=seed),
                     lambda: lib.random_block_null(lp, st, en, hr, L, COST["base"]["spot"], seed=seed,
                                                   circular=True))


def funding(sym):
    d = raw_dir("funding")
    parts = []
    for f in sorted(d.glob(f"{sym}-fundingRate-*.zip")):
        df = read_zip_csv(f, names=["calc_time", "funding_interval_hours", "last_funding_rate"])
        parts.append(pd.DataFrame({"t": pd.to_datetime(to_ms(df.iloc[:, 0]), unit="ms"),
                                   "rate": pd.to_numeric(df.iloc[:, -1])}))
    return pd.concat(parts).sort_values("t").reset_index(drop=True)


def v4_long_short_perp(st, en, c):
    """Descriptive extra: BTC perp long outside US stock hours, short during them; flips cost 2c; funding paid or
    received at each settlement by the side held then (archive to Oct 2026; November's settlements are missing)."""
    p, _ = lib.load_prices("BTC", "perp")
    o, cl = lib.ny_hours(st, en)
    edges = np.concatenate([[lib.point(st)], np.ravel(np.column_stack([o, cl])), [lib.point(en)]])
    sides = np.array([1 if i % 2 == 0 else -1 for i in range(len(edges) - 1)])
    seg = sides * (p[edges[1:]] / p[edges[:-1]] - 1)
    wealth = np.log1p(seg).sum() + np.log1p(-c) * (2 * (len(edges) - 2) + 2)
    f = funding("BTCUSDT")
    f = f[(f["t"] >= st) & (f["t"] < en)]
    pts = ((f["t"] - lib.T0) / lib.STEP).to_numpy()
    k = np.searchsorted(edges, pts, side="right") - 1
    s_at = np.where((k >= 0) & (k < len(sides)), sides[np.clip(k, 0, len(sides) - 1)], 0)
    fund = np.log1p(-s_at * f["rate"].to_numpy()).sum()
    yrs = (en - st).days / 365
    return {"ann_log_price_and_costs": wealth / yrs, "ann_log_funding": fund / yrs,
            "usd_2000": float(2000 * np.exp(wealth + fund)), "flips_per_year": 2 * len(o) / yrs,
            "funding_settlements": int(len(f))}


def main():
    if (OUT / "results.json").exists() and "--rerun" not in sys.argv:
        sys.exit("results.json exists: the scored years are read once (use --rerun to reproduce)")
    fz = json.loads((HERE / "frozen.json").read_text())
    st, en = lib.period("score")
    assert st == pd.Timestamp(FIT_END) and en == pd.Timestamp(T_END)
    res = {"period": [str(st), str(en)], "frozen": fz, "coins": {}, "tests": {}}
    lps, firsts = {}, {}
    for coin in COINS:
        p, fp = lib.load_prices(coin, "spot")
        lps[coin], firsts[coin] = np.log(p), fp
        assert np.isfinite(p[lib.point(st): lib.point(en) + 1]).all()

    # the frozen tests
    b = fz["blocks"]
    res["tests"]["V1"] = block_rule(lps["BTC"], st, en, *b[fz["V1_BTC_block"]], lib.SEED + 1)
    res["tests"]["V2_ETH"] = block_rule(lps["ETH"], st, en, *b[fz["V2_ETH_block"]], lib.SEED + 2)
    res["tests"]["V2_SOL"] = block_rule(lps["SOL"], st, en, *b[fz["V2_SOL_block"]], lib.SEED + 2)
    res["tests"]["V2_passes"] = res["tests"]["V2_ETH"]["passes"] and res["tests"]["V2_SOL"]["passes"]
    ent, ext = lib.avoid_ny_cycles(st, en)
    res["tests"]["V4"] = long_rule(lps["BTC"], st, en, ent, ext, lib.SEED + 4,
                                   lambda: lib.random_ny_null(lps["BTC"], st, en, COST["base"]["spot"],
                                                              seed=lib.SEED + 4),
                                   lambda: lib.random_ny_null(lps["BTC"], st, en, COST["base"]["spot"],
                                                              seed=lib.SEED + 4, circular=True))
    pl = fz["V5_placebo"]
    res["tests"]["V5"] = block_rule(lps["BTC"], st, en, pl["start_hour"], pl["length_hours"], lib.SEED + 5)

    # V3 momentum on the perps
    anchor = fz["V3_anchor"]
    v3 = {"anchor": anchor}
    perps = {c: lib.load_prices(c, "perp")[0] for c in COINS}
    for sc, cc in COST.items():
        tr = {c: lib.momentum_trades(perps[c], st, en, anchor, cc["perp"]) for c in COINS}
        daily = lib.momentum_daily(tr, st, en)
        n_tr = sum(int((t["side"] != 0).sum()) for t in tr.values())
        r = lib.stats(np.log1p(daily.to_numpy()), n_tr / 3)
        r["net_mean_per_trade_pct"] = float(np.mean(np.concatenate(
            [t.loc[t["side"] != 0, "net"].to_numpy() for t in tr.values()])) * 100)
        r["daily_mean_pct"] = float(daily.mean() * 100)
        r["by_year"] = by_year(np.log1p(daily.to_numpy()), st)
        r["trades_per_coin_per_year"] = n_tr / 3 / ((en - st).days / 365)
        v3[sc] = r
        if sc == "base":
            v3["p_boot"] = lib.mean_test(daily.to_numpy(), seed=lib.SEED + 3)
            null, pf = lib.sign_flip_null(tr, daily.sum(), st, en, cc["perp"], seed=lib.SEED + 3)
            v3["p_random_direction"] = pf
            v3["null_share_at_least_as_good"] = float((null >= daily.sum()).mean())
            v3["per_coin"] = {c: json.loads(desc.momentum_by_year(t).to_json(orient="records")) for c, t in tr.items()}
            v3["passes"] = bool(daily.mean() > 0 and v3["p_boot"] < ALPHA and pf < ALPHA)
    res["tests"]["V3"] = v3

    # descriptive: every block on every coin, hour and session profiles, momentum for both anchors, all years
    for coin in COINS:
        lp = lps[coin]
        fs, fe = lib.period("fit", first_point=firsts[coin])
        r = {"hold_score": lib.stats(lib.hold_daily(lp, st, en, COST["base"]["spot"]), 1), "blocks_score": {}}
        for name, (hr, L) in b.items():
            ent, ext = lib.block_cycles(st, en, hr, L)
            x = {}
            for sc in ("gross", "base"):
                d = lib.daily_series(lp, ent, ext, COST[sc]["spot"], st, en)
                x[sc] = lib.stats(d, len(ent))
            x["p_random"] = lib.random_block_null(lp, st, en, hr, L, COST["base"]["spot"], B=5000,
                                                  seed=lib.SEED + 10)[2]
            x["p_random_circular"] = lib.random_block_null(lp, st, en, hr, L, COST["base"]["spot"], B=5000,
                                                           seed=lib.SEED + 10, circular=True)[2]
            r["blocks_score"][name] = x
        pf_, _ = desc.hour_profile(lp, fs, fe)
        ps_, _ = desc.hour_profile(lp, st, en)
        _, by_year_all = desc.hour_profile(lp, fs, en)
        r["hour_profile_fit"] = json.loads(pf_.reset_index().to_json(orient="records"))
        r["hour_profile_score"] = json.loads(ps_.reset_index().to_json(orient="records"))
        r["hour_profile_corr_fit_vs_score"] = float(np.corrcoef(pf_["mean_pct"], ps_["mean_pct"])[0, 1])
        r["hours_sign_flipped"] = int((np.sign(pf_["mean_pct"]) != np.sign(ps_["mean_pct"])).sum())
        r["hour_by_year"] = {str(k): v for k, v in by_year_all.round(5).to_dict().items()}
        r["sessions_by_year"] = json.loads(desc.session_by_year(lp, fs, en).to_json(orient="records"))
        r["sessions_fit"] = json.loads(desc.session_overall(lp, fs, fe).to_json(orient="records"))
        r["sessions_score"] = json.loads(desc.session_overall(lp, st, en).to_json(orient="records"))
        res["coins"][coin] = r
        print(coin, "done", flush=True)
    mom_all = {}
    for anchor_ in ("utc", "us"):
        mom_all[anchor_] = {}
        for c in COINS:
            s0 = lib.period("fit", first_point=lib.load_prices(c, "perp")[1])[0]
            t = lib.momentum_trades(perps[c], s0, en, anchor_, COST["base"]["perp"])
            mom_all[anchor_][c] = json.loads(desc.momentum_by_year(t).to_json(orient="records"))
    res["momentum_all_years"] = mom_all
    res["extra_V4_long_short_perp"] = v4_long_short_perp(st, en, COST["base"]["perp"])

    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=float))
    t = res["tests"]
    for k in ("V1", "V2_ETH", "V2_SOL", "V4", "V5"):
        x = t[k]
        print(k, "passes" if x["passes"] else "fails", {kk: round(v, 4) for kk, v in x["test"].items()},
              "ann", round(x["base"]["ann_ret"], 3), "hold", round(x["base"]["hold"]["ann_ret"], 3),
              "$", round(x["base"]["usd_2000"]), "hold $", round(x["base"]["hold"]["usd_2000"]))
    print("V3", "passes" if v3["passes"] else "fails", v3["p_boot"], v3["p_random_direction"],
          {sc: round(v3[sc]["net_mean_per_trade_pct"], 4) for sc in COST})


if __name__ == "__main__":
    main()
