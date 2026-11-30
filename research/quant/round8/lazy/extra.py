"""Descriptive numbers added after the scoring run (PLAN.md amendment of Nov 30; no test, no verdict):
the spread of the rebalancing bonus under the bootstrap (why its P is small), the bonus split into calendar years,
and the last prices (for the small-account section). Writes extra.json. Usage: python -I extra.py"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

with open(os.path.join(C.HERE, "frozen.json")) as f:
    FZ = json.load(f)


def main():
    daily = C.build_daily()
    out = {"bonus_bootstrap": {}, "last_close": {}}
    for k, spec in FZ["tests"].items():
        win = C.window_days(daily, spec["window"])
        assets, w, sch = spec["assets"], spec["w"], spec["schedule"]
        c = C.costs_for(assets)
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
            return {"sharpe_vs_spy": s(vr) - s(vs), "sharpe_vs_never": s(vr) - s(vn),
                    "bonus_cagr": C.cagr(vr) - C.cagr(vn)}

        obs = {n: float(x[0]) for n, x in stats(R[None], rf[None]).items()}
        idx = C.boot_index(len(R))  # the same resamples as score.py
        bs = stats(R[idx], rf[idx])
        out["bonus_bootstrap"][k] = {
            n: {"observed": round(obs[n], 5), "boot_mean": round(float(x.mean()), 5),
                "boot_sd": round(float(x.std()), 5), "boot_p05": round(float(np.quantile(x, 0.05)), 5),
                "boot_p95": round(float(np.quantile(x, 0.95)), 5),
                # where the observed value sits among reshuffled histories (not the plan's centred P)
                "share_resamples_at_or_above_observed": round(float((1 + np.sum(x >= obs[n])) / (len(x) + 1)), 4)}
            for n, x in bs.items()}
    for t in ["SPY", "AGG", "BND", "TLT", "GLD", "IAU", "BIL"]:
        y = C.load_yahoo(t)
        out["last_close"][t] = round(float(y["close"].dropna().loc[:C.END].iloc[-1]), 2)
    out["last_close"]["BTC"] = round(float(daily["BTC"].iloc[-1]), 2)
    out["last_close"]["SOL"] = round(float(daily["SOL"].iloc[-1]), 2)
    with open(os.path.join(C.HERE, "extra.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
