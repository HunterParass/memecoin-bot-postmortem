"""Descriptive extra after the scored run (no verdict; PLAN.md amendments): are the frozen rules' scored numbers
driven by bad hourly candles? Hours whose premium is more than 0.5 points away from the median of the previous 24
hours are treated as missing (a filter a live trader could apply), and the five frozen rules are rerun.

Writes extra.json.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
from common import COINS, DATA_END, HERE, SCORE_END, SPLIT, load_all  # noqa: E402


def main():
    frozen = json.load(open(os.path.join(HERE, "frozen.json")))["frozen"]
    d = load_all()
    prem = E.premia(d, DATA_END)
    clean = dict(prem)
    flagged = {}
    for c in COINS:
        for key in (c, f"{c}_raw"):
            p = prem[key]
            med = p.shift(1).rolling(24, min_periods=12).median()
            bad = (p - med).abs() > 0.005
            clean[key] = p.where(~bad)
            if key == c:
                flagged[c] = {str(y): int(g.sum()) for y, g in bad.groupby(bad.index.year)}
    m = E.Market(d, clean, SPLIT, SCORE_END)
    out = {"flagged_hours_by_year": flagged, "rules": {}}
    for key, fz in frozen.items():
        v, coin, cand = fz["variant"], fz["coin"], fz["cand"]
        k = "h" if v in ("V1", "V4") else "d"
        pos, r, f, cost, net, pw = m.run(coin, cand, v)
        s, w = E.summarize(net, pos, pw, form=cand["form"], f=f)
        hnet = m.hold(coin, k)
        hs, hw = E.summarize(hnet, np.ones(len(hnet)), pw, start_pos=1.0)
        bp = E.boot_p(w, hw)
        out["rules"][key] = {"cagr": s["cagr"], "sharpe": s["sharpe"], "end_2000": s["end_2000"],
                             "switches_per_year": s["switches_per_year"], "hold_cagr": hs["cagr"],
                             "p_boot_cagr": bp["p_cagr"], "p_boot_sharpe": bp["p_sharpe"]}
        print(key, {k2: round(v2, 3) for k2, v2 in out["rules"][key].items()}, flush=True)
    print(flagged)
    with open(os.path.join(HERE, "extra.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
