"""The fitting IPOs (priced 2010-2017): every variant's result there, and the choice of X for V3 ("hot" IPOs).

Usage: python -I fit.py   -> fit_results.json and frozen.json (committed before the scored IPOs are computed)
Only IPOs priced 2010-01-01 to 2017-12-31 are evaluated here.
"""
import os
import sys
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json  # noqa: E402
from core import month_of  # noqa: E402
from study import BLOCK, GRID, HOLDS, Study, ct_stats, stats  # noqa: E402

LO, HI = "2010-01-01", "2017-12-31"


def main():
    S = Study()
    fit = [x for x in S.ipos if LO <= x["priced"] <= HI]
    lo, hi = int(month_of(20100101)), int(month_of(20180131))
    res = {"ipos": len(fit), "holds": {}, "variants": {}, "hot_grid": {}}
    for h, H in HOLDS.items():
        r = S.evaluate(S.entries_day1(fit, H))
        res["holds"][h] = stats(r, lo, hi, BLOCK[h])
    r = S.evaluate(S.entries_day1([x for x in fit if x["big"]], HOLDS["12m"]))
    res["variants"]["V2_big"] = stats(r, lo, hi, 12)
    known = [x for x in fit if np.isfinite(x["pop"])]
    res["pop_known"] = len(known)
    for X in GRID:
        sel = [x for x in known if x["pop"] >= X]
        r = S.evaluate(S.entries_day1(sel, HOLDS["12m"]))
        st = stats(r, lo, hi, 12)
        st["crit"] = min(st.get("ex_spy", np.nan), st.get("ex_null", np.nan)) if st["n"] else np.nan
        res["hot_grid"][f"{X:.2f}"] = st
    ok = [(v["crit"], -float(k), float(k)) for k, v in res["hot_grid"].items() if v["n"] >= 30]
    best = max(ok)[2] if ok else GRID[0]
    r = S.evaluate(S.entries_lock(fit, 126, 2))
    res["variants"]["V4_after_lockup"] = stats(r, lo, int(month_of(20190131)), 6)
    res["variants"]["V1_all_12m"] = dict(res["holds"]["12m"])
    res["variants"]["V3_hot"] = dict(res["hot_grid"][f"{best:.2f}"])
    items = {"V1_all_12m": S.entries_day1(fit, 252), "V2_big": S.entries_day1([x for x in fit if x["big"]], 252),
             "V3_hot": S.entries_day1([x for x in known if x["pop"] >= best], 252),
             "V4_after_lockup": S.entries_lock(fit, 126, 2)}
    for k, it in items.items():
        res["variants"][k]["calendar_time"] = ct_stats(S.calendar_time(it))
    dump_json(res, os.path.join(HERE, "fit_results.json"))
    frozen = {"hot_X": best, "rule": "highest min(mean excess over SPY, over null) at 12 months, >= 30 fitting trades",
              "frozen_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
              "scored": {"priced_from": "2018-01-01", "priced_to": "2025-11-30", "priced_to_36m": "2023-11-30"},
              "bar": "per trade: mean excess over SPY and over the null both > 0, each P < 0.01 (block bootstrap "
                     "over entry months); and (amendment 2) calendar time: mean monthly excess over SPY and over "
                     "the null portfolio both > 0, each P < 0.01 (3-month blocks)"}
    dump_json(frozen, os.path.join(HERE, "frozen.json"))
    for k, v in res["hot_grid"].items():
        print("X", k, v["n"], round(v.get("crit", np.nan), 4))
    print("chosen X", best)


if __name__ == "__main__":
    main()
