"""Benchmarks on the scored years (no verdict): hold SPY, T-bills only, a 60/40 SPY/IEF mix rebalanced at each
month's last close (1 bp a side on the traded amount), and BTC (Coin Metrics PriceUSD, context).
Writes bench.json. Usage: python -I bench.py (run after score.py)"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common as C  # noqa: E402


def sixty_forty(frame):
    s, b = frame["s"].to_numpy(), frame["b"].to_numpy()
    ends = set(C.month_ends(frame).tolist())
    vs, vb = 0.6, 0.4
    lr = np.empty(len(frame))
    v_prev = 1.0
    for i in range(len(frame)):
        vs *= 1 + s[i]
        vb *= 1 + b[i]
        v = vs + vb
        if i in ends:
            v -= 2 * C.COST * abs(vs - 0.6 * v)
            vs, vb = 0.6 * v, 0.4 * v
        lr[i] = np.log(v / v_prev)
        v_prev = v
    return lr


def main():
    fr = C.cut(C.scored_frame(), C.SCORE)
    lc = np.log1p(fr["c"].to_numpy())
    out = {"period": [str(fr.index[0].date()), str(fr.index[-1].date())]}
    out["hold_spy"] = C.summary(fr, np.log1p(fr["s"].to_numpy()), lc)
    out["tbills"] = C.summary(fr, lc, lc)
    out["hold_ief"] = C.summary(fr, np.log1p(fr["b"].to_numpy()), lc)
    out["sixty_forty"] = C.summary(fr, sixty_forty(fr), lc)
    btc = json.load(open(f"{C.SCRATCH}/coinmetrics/btc.json"))["data"]
    p = pd.Series({pd.Timestamp(r["time"][:10]): float(r["PriceUSD"]) for r in btc}).sort_index()
    p = p[(p.index >= "2016-11-30") & (p.index <= "2026-11-30")]
    years = (p.index[-1] - p.index[0]).days / 365.25
    out["btc"] = {"from": str(p.index[0].date()), "to": str(p.index[-1].date()),
                  "growth_pct_yr": float(((p.iloc[-1] / p.iloc[0]) ** (1 / years) - 1) * 100),
                  "end_2000": float(2000 * p.iloc[-1] / p.iloc[0]),
                  "worst_drop_pct": float((p / p.cummax() - 1).min() * 100)}
    out["sol_staking_note"] = "about 5% a year paid in SOL (from the brief); the dollar result depends on SOL's price"
    out["memecoin_rule_note"] = ("about -5% a trade (from the brief; not recomputed): ~$1,550 after 5 trades, "
                                 "~$1,200 after 10")
    with open(os.path.join(C.HERE, "bench.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
