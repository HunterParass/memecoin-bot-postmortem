"""Fit years only (bars before 2022-12-01; the arrays are cut at load): describe, choose, freeze.

Writes fit_results.json and frozen.json (PLAN.md sections 3 and 8). Usage: python -I fit.py
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import desc
import lib
from common import COINS, COST, FIT_END, HERE


def block_results(lp, st, en, hr, L):
    ent, ext = lib.block_cycles(st, en, hr, L)
    out = {}
    for sc, cc in COST.items():
        d = lib.daily_series(lp, ent, ext, cc["spot"], st, en)
        out[sc] = lib.stats(d, len(ent))
        out[sc]["net_mean_per_trade_pct"] = float(np.expm1(lib.cycle_returns(lp, ent, ext, cc["spot"])).mean() * 100)
    out["time_in_market"] = L / 24
    return out


def hold_results(lp, st, en):
    return {sc: lib.stats(lib.hold_daily(lp, st, en, cc["spot"]), 1) for sc, cc in COST.items()}


def recs(df):
    return json.loads(df.to_json(orient="records"))


def main():
    res = {"fit_end": str(FIT_END), "coins": {}}
    frozen = {"costs_a_side": COST, "seed": lib.SEED}
    for coin in COINS:
        p, fp = lib.load_prices(coin, "spot", cut=FIT_END)
        assert np.isnan(p[lib.point(FIT_END) + 1:]).all()
        lp = np.log(p)
        st, en = lib.period("fit", first_point=fp)
        r = {"period": [str(st), str(en)], "hold": hold_results(lp, st, en), "blocks": {}}
        for name, (hr, L) in lib.BLOCKS.items():
            r["blocks"][name] = block_results(lp, st, en, hr, L)
        best = max(lib.BLOCKS, key=lambda k: (r["blocks"][k]["base"]["ann_log"], -lib.BLOCKS[k][1]))
        r["chosen"] = best
        hr, L = lib.BLOCKS[best]
        _, _, pr = lib.random_block_null(lp, st, en, hr, L, COST["base"]["spot"], seed=lib.SEED)
        r["chosen_in_sample_p_random"] = pr
        r["chosen_in_sample_p_random_circular"] = lib.random_block_null(lp, st, en, hr, L, COST["base"]["spot"],
                                                                        seed=lib.SEED, circular=True)[2]
        prof, by_year = desc.hour_profile(lp, st, en)
        r["hour_profile"] = recs(prof.reset_index())
        r["hour_by_year"] = {str(k): v for k, v in by_year.round(5).to_dict().items()}
        r["sessions_overall"] = recs(desc.session_overall(lp, st, en))
        r["sessions_by_year"] = recs(desc.session_by_year(lp, st, en))
        if coin == "BTC":
            ent, ext = lib.avoid_ny_cycles(st, en)
            r["V4_avoid_us_hours"] = {sc: lib.stats(lib.daily_series(lp, ent, ext, cc["spot"], st, en), len(ent))
                                      for sc, cc in COST.items()}
        res["coins"][coin] = r
        print(coin, r["period"], "chosen", best, {k: round(v["base"]["ann_log"], 3) for k, v in r["blocks"].items()},
              "hold", round(r["hold"]["base"]["ann_log"], 3), flush=True)

    # V5 placebo: same length as V1's block, start = first draw that is not V1's start hour
    v1h, v1L = lib.BLOCKS[res["coins"]["BTC"]["chosen"]]
    ph = next(h for h in lib.PLACEBO_DRAWS if h != v1h)
    p, fp = lib.load_prices("BTC", "spot", cut=FIT_END)
    lp = np.log(p)
    st, en = lib.period("fit", first_point=fp)
    res["V5_placebo_fit"] = block_results(lp, st, en, ph, v1L)

    # V3 momentum on the perps: both anchors, pooled daily portfolio
    mom = {}
    for anchor in ("utc", "us"):
        tr, per = {}, {}
        starts = []
        for coin in COINS:
            pp, fpp = lib.load_prices(coin, "perp", cut=FIT_END)
            assert np.isnan(pp[lib.point(FIT_END) + 1:]).all()
            s, e = lib.period("fit", first_point=fpp)
            starts.append(s)
            tr[coin] = lib.momentum_trades(pp, s, e, anchor, COST["base"]["perp"])
            per[coin] = recs(desc.momentum_by_year(tr[coin]))
        s0 = min(starts)
        daily = lib.momentum_daily(tr, s0, FIT_END)
        gross = lib.momentum_daily(tr, s0, FIT_END, field="gross")
        n_tr = sum(int((t["side"] != 0).sum()) for t in tr.values())
        mom[anchor] = {"period": [str(s0), str(FIT_END)], "per_coin": per, "trades": n_tr,
                       "pooled_net_mean_per_trade_pct": float(np.mean(np.concatenate(
                           [t.loc[t["side"] != 0, "net"].to_numpy() for t in tr.values()])) * 100),
                       "pooled_gross_mean_per_trade_pct": float(np.mean(np.concatenate(
                           [t.loc[t["side"] != 0, "gross"].to_numpy() for t in tr.values()])) * 100),
                       "daily_net_mean_pct": float(daily.mean() * 100),
                       "daily_gross_mean_pct": float(gross.mean() * 100),
                       "in_sample_p_boot": lib.mean_test(daily.to_numpy())}
        print(anchor, {k: v for k, v in mom[anchor].items() if k != "per_coin"}, flush=True)
    res["V3_momentum_fit"] = mom
    anchor = max(mom, key=lambda a: mom[a]["pooled_net_mean_per_trade_pct"])

    frozen.update({
        "V1_BTC_block": res["coins"]["BTC"]["chosen"],
        "V2_ETH_block": res["coins"]["ETH"]["chosen"],
        "V2_SOL_block": res["coins"]["SOL"]["chosen"],
        "V3_anchor": anchor,
        "V4": "BTC spot, out of the market Mon-Fri 09:30-16:00 New York time",
        "V5_placebo": {"start_hour": ph, "length_hours": v1L},
        "blocks": lib.BLOCKS,
        "k": 5, "alpha": 0.01,
        "score_period": [str(FIT_END), "2026-11-30 00:00"],
    })
    (HERE / "fit_results.json").write_text(json.dumps(res, indent=1, default=float))
    (HERE / "frozen.json").write_text(json.dumps(frozen, indent=1))
    print(json.dumps({k: v for k, v in frozen.items() if k.startswith("V")}, indent=1))


if __name__ == "__main__":
    main()
