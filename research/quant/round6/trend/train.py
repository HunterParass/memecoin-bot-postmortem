"""Tuning: every grid variant on the tuning periods only, then the frozen choice per family (PLAN.md sections 3-4).
The data are cut at each family's cut-off date before anything is computed. Writes train_results.json and
frozen.json. Run: python -I train.py   (about a minute)."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import rules as R  # noqa: E402


def choose(family, sharpes):
    """Best Sharpe; the default is kept if it is within 0.02 of the best."""
    best = max(sharpes, key=lambda k: sharpes[k])
    d = R.label(R.DEFAULT[family])
    pick = d if sharpes[d] >= sharpes[best] - 0.02 else best
    return pick, best


def tune_series(family, a, end):
    outs = [R.run(family, p, a) for p in R.GRID[family]]
    i0 = R.first_valid(outs)
    start = a.index[i0]
    res = {}
    for p, o in zip(R.GRID[family], outs):
        pr = R.period_returns(family, a, o, start, end)
        binary = o["kind"] == "binary"
        res[R.label(p)] = C.summarize(pr["dates"], pr["net"], pr["cash"], pr["held"] if family != "GEM"
                                      else (pr["held"] != 2).astype(float), a.attrs["ann"], pr["hold"],
                                      pr["level"], 20 if a.attrs["ann"] == 252 else 30, binary or family == "GEM")
    hold = R.period_returns(family, a, outs[0], start, end)
    res["HOLD"] = C.summarize(hold["dates"], hold["hold"], hold["cash"], np.ones(len(hold["hold"])),
                              a.attrs["ann"], hold["hold"], binary=False)
    return res


train, frozen = {}, {}
for fam in R.STOCK_FAMILIES:
    a = R.french_asset(cutoff=R.TUNE_END[fam])
    res = tune_series(fam, a, R.TUNE_END[fam])
    train[fam] = {"series": "Ken French US market", "results": res}
    pick, best = choose(fam, {k: v["sharpe"] for k, v in res.items() if k != "HOLD"})
    frozen[fam] = {"params": pick, "best_by_sharpe": best, "tuned_on": f"French US market {res['HOLD']['start']}"
                   f" to {res['HOLD']['end']}"}

a = R.gem_assets(train=True, cutoff=R.TUNE_END["GEM"])
res = tune_series("GEM", a, R.TUNE_END["GEM"])
train["GEM"] = {"series": "French US, French developed ex-US, VBMFX", "results": res}
pick, best = choose("GEM", {k: v["sharpe"] for k, v in res.items() if k != "HOLD"})
frozen["GEM"] = {"params": pick, "best_by_sharpe": best,
                 "tuned_on": f"French US / developed ex-US / VBMFX {res['HOLD']['start']} to {res['HOLD']['end']}"}

for fam in R.CRYPTO_FAMILIES:
    per_coin = {}
    for sym in R.COINS:
        a = R.crypto_asset(sym, cutoff=R.CRYPTO_TUNE_END)
        per_coin[sym] = tune_series(fam, a, R.CRYPTO_TUNE_END)
    train[fam] = {"series": "Binance BTC, ETH, SOL (staked) to 2023-11-30", "results": per_coin}
    labels = [R.label(p) for p in R.GRID[fam]]
    avg = {k: float(np.mean([per_coin[s][k]["sharpe"] for s in R.COINS])) for k in labels}
    pick, best = choose(fam, avg)
    frozen[fam] = {"params": pick, "best_by_sharpe": best, "average_sharpe": avg,
                   "tuned_on": "; ".join(f"{s} {per_coin[s]['HOLD']['start']} to {per_coin[s]['HOLD']['end']}"
                                         for s in R.COINS)}

with open(os.path.join(C.HERE, "train_results.json"), "w") as f:
    json.dump(train, f, indent=1)
with open(os.path.join(C.HERE, "frozen.json"), "w") as f:
    json.dump(frozen, f, indent=1)
for fam, v in frozen.items():
    print(fam, "->", v["params"], "(best by Sharpe:", v["best_by_sharpe"] + ")", v["tuned_on"])
