"""Pick X (tests 2-4) and T (test 5) on the fit seasons 2012/13 - 2019/20 only, and freeze them (PLAN.md section 4).

Usage: python -I train.py <fd-folder>
Writes frozen.json (the picks) and train_results.json (every grid value's fit-season numbers). Only fit-season files
are loaded, so no scored-season result can be read here.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402


def row(b):
    return {"bets": int(len(b)), "roi": round(C.roi(b), 5) if len(b) else None,
            "t": round(C.cluster_t(b), 3) if len(b) > 1 else None, "units": round(float(b["profit"].sum()), 2),
            "hit": round(float(b["won"].mean()), 4) if len(b) else None,
            "mean_odds": round(float(b["odds"].mean()), 3) if len(b) else None}


def main(root):
    m = C.load(root, C.FIT_SEASONS)
    assert set(m["season"]) <= set(C.FIT_SEASONS)
    res = {"matches": {s: int((m["season"] == s).sum()) for s in C.FIT_SEASONS}}

    # X on the pre-closing same-moment pair, all 8 fit seasons
    pre_max = C.triple(m, "pre", "max")
    res["x_grid_pre"] = {}
    for x in C.X_GRID:
        mask, _ = C.rule_pinnacle(m, "pre", x)
        res["x_grid_pre"][str(x)] = row(C.bets_from_mask(m, mask, pre_max))
    best_x = max(C.X_GRID, key=lambda x: (res["x_grid_pre"][str(x)]["t"] or -1e9, -x))

    # information only: the closing pair in 2019/20, and the Kaunitz rule where it can run in the fit seasons
    m20 = m[m["season"] == "1920"].reset_index(drop=True)
    res["x_grid_close_1920_info"] = {}
    for x in C.X_GRID:
        mask, _ = C.rule_pinnacle(m20, "close", x)
        res["x_grid_close_1920_info"][str(x)] = row(C.bets_from_mask(m20, mask, C.triple(m20, "close", "max")))
    res["kaunitz_close_1920_info"] = row(C.bets_from_mask(m20, C.rule_kaunitz(m20, "close"),
                                                          C.triple(m20, "close", "max")))
    res["kaunitz_pre_fit_info"] = row(C.bets_from_mask(m, C.rule_kaunitz(m, "pre"), pre_max))

    # T on Pinnacle's closing odds, at Pinnacle's closing price
    pin_c = C.triple(m, "close", "pin")
    res["t_grid_close"] = {}
    for t in C.T_GRID:
        res["t_grid_close"][str(t)] = row(C.bets_from_mask(m, C.rule_favourite(m, t, "close"), pin_c))
    best_t = max(C.T_GRID, key=lambda t: (res["t_grid_close"][str(t)]["t"] or -1e9, -t))

    frozen = {"X": best_x, "T": best_t, "edge_cap": C.EDGE_CAP, "kaunitz_alpha": C.KAUNITZ_ALPHA,
              "kelly_fraction": C.KELLY_FRACTION, "kelly_cap": C.KELLY_CAP, "top5": C.TOP5,
              "fit_seasons": C.FIT_SEASONS, "test_seasons": C.TEST_SEASONS,
              "pick_rule": "highest week-clustered t of the flat-stake return on the fit seasons; ties: lower value",
              "x_fit_pick_row": res["x_grid_pre"][str(best_x)], "t_fit_pick_row": res["t_grid_close"][str(best_t)]}
    with open(os.path.join(HERE, "train_results.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    with open(os.path.join(HERE, "frozen.json"), "w") as fh:
        json.dump(frozen, fh, indent=1)
    print(json.dumps(res["matches"]))
    for k in ("x_grid_pre", "x_grid_close_1920_info", "t_grid_close"):
        print(k)
        for g, r in res[k].items():
            print(f"  {g:>6} {r}")
    print("kaunitz close 1920:", res["kaunitz_close_1920_info"])
    print("kaunitz pre fit:", res["kaunitz_pre_fit_info"])
    print("FROZEN X =", best_x, " T =", best_t)
    np.seterr(all="ignore")


if __name__ == "__main__":
    main(sys.argv[1])
