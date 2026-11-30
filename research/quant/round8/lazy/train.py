"""Choose the crypto mixes' rebalancing schedule on the fit years only (PLAN.md section 4): Jan 2015 - Nov 2021.
Writes train_results.json and frozen.json. Nothing after Nov 2021 is computed for any portfolio.
Usage: python -I train.py"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

CANDIDATES = ["monthly", "quarterly", "band"]
SHOWN = CANDIDATES + ["annual", "band_daily", "never"]


def run(win, assets, w, sch):
    return C.summarize(C.simulate(win[assets], w, sch, C.costs_for(assets)), win)


def main():
    daily = C.build_daily()
    fit = C.window_days(daily, "fit")
    assert fit.index[-1] <= C.pd.Timestamp("2021-11-30") and fit.index[0] == C.pd.Timestamp("2014-12-31")
    out = {"window": [str(fit.index[0].date()), str(fit.index[-1].date())], "btc_splice": daily.attrs["btc_splice"]}
    out["SPY"] = run(fit, ["SPY"], [1.0], "never")
    out["BTC"] = run(fit, ["BTC"], [1.0], "never")
    for name, w in (("90/10 SPY/BTC", [0.9, 0.1]), ("95/5 SPY/BTC", [0.95, 0.05])):
        out[name] = {s: run(fit, ["SPY", "BTC"], w, s) for s in SHOWN}
    # SOL: only Sep 2020 - Nov 2021 (descriptive; too short to choose from)
    sol = C.window_days(daily, (C.pd.Period("2020-09", "M"), C.pd.Period("2021-11", "M")))
    assert sol["SOL"].notna().all()
    out["90/10 SPY/SOL (Sep 2020 - Nov 2021)"] = {s: run(sol, ["SPY", "SOL"], [0.9, 0.1], s) for s in SHOWN}
    out["SPY (Sep 2020 - Nov 2021)"] = run(sol, ["SPY"], [1.0], "never")

    cand = out["90/10 SPY/BTC"]
    best = max(CANDIDATES, key=lambda s: cand[s]["sharpe"])
    ties = [s for s in CANDIDATES if cand[best]["sharpe"] - cand[s]["sharpe"] <= 0.005]
    choice = min(ties, key=lambda s: (cand[s]["trades_a_year"], CANDIDATES.index(s)))
    out["choice"] = {"schedule": choice, "by": "highest fit-year Sharpe of 90/10 SPY/BTC (ties within 0.005: fewer "
                     "trades)", "sharpes": {s: cand[s]["sharpe"] for s in CANDIDATES}, "ties": ties}
    # Source sensitivity (amendment of Nov 30; no effect on the choice): the same choice with BTC from Coin Metrics
    # throughout, or from Yahoo's BTC-USD
    out["choice_by_btc_source"] = {}
    for src in ("cm", "yahoo"):
        fit2 = C.window_days(C.build_daily(src), "fit")
        alt = {s: run(fit2, ["SPY", "BTC"], [0.9, 0.1], s) for s in CANDIDATES}
        b2 = max(CANDIDATES, key=lambda s: alt[s]["sharpe"])
        t2 = [s for s in CANDIDATES if alt[b2]["sharpe"] - alt[s]["sharpe"] <= 0.005]
        out["choice_by_btc_source"][src] = {
            "schedule": min(t2, key=lambda s: (alt[s]["trades_a_year"], CANDIDATES.index(s))),
            "sharpes": {s: alt[s]["sharpe"] for s in CANDIDATES},
            "end_values": {s: alt[s]["end_value"] for s in CANDIDATES}}
    with open(os.path.join(C.HERE, "train_results.json"), "w") as f:
        json.dump(out, f, indent=1)

    frozen = {
        "written": "Nov 30, 2026, by train.py, before any month after Nov 2021 of any portfolio was computed",
        "k": 5, "alpha_each": 0.01, "n_boot": C.NBOOT, "block_months": C.BLOCK, "seed": C.SEED,
        "costs_a_side": {"etf": C.ETF_COST, **C.CRYPTO_COST}, "tbill_fee_a_year": C.TBILL_FEE,
        "windows": C.WINDOWS, "end": str(C.END.date()),
        "tests": {
            "T1": {"name": "60/40", "assets": ["SPY", "AGG"], "w": [0.6, 0.4], "schedule": "annual", "window": "lazy"},
            "T2": {"name": "Permanent portfolio", "assets": ["SPY", "TLT", "GLD", "TBILL"], "w": [0.25] * 4,
                   "schedule": "browne", "window": "lazy"},
            "T3": {"name": "90/10 SPY/BTC", "assets": ["SPY", "BTC"], "w": [0.9, 0.1], "schedule": choice,
                   "window": "score"},
            "T4": {"name": "95/5 SPY/BTC", "assets": ["SPY", "BTC"], "w": [0.95, 0.05], "schedule": choice,
                   "window": "score"},
            "T5": {"name": "90/10 SPY/SOL", "assets": ["SPY", "SOL"], "w": [0.9, 0.1], "schedule": choice,
                   "window": "score"},
        },
    }
    with open(os.path.join(C.HERE, "frozen.json"), "w") as f:
        json.dump(frozen, f, indent=1)
    for s in SHOWN:
        x = cand[s]
        print(f"90/10 BTC {s:10s} Sharpe {x['sharpe']:.3f} CAGR {x['cagr']:.3%} end ${x['end_value']:,.0f} "
              f"rebal/yr {x['rebalances_a_year']}")
    print("choice:", choice)


if __name__ == "__main__":
    main()
