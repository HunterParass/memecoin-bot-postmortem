"""Validation of read.py on the source's own scored years (all before 2026-12-01). Writes validation.json.

1. Spot, base cost: read.py's data path + the source's lib.py must reproduce V4 in
   research/quant/round8/sessions/results.json (returns, Sharpe, $2,000, the bootstrap Ps and both random-hours Ps),
   and read.py's own evaluate() (its funding-aware null with no funding) must give the same numbers.
2. Funding: the source's descriptive extra "V4 as a long/short perpetual" (results.json extra_V4_long_short_perp),
   rebuilt with read.py's funding loader (the source's archive then ended Oct 2026; so does this check).
3. The registered rule (perpetual, maker cost, funding) on Dec 1 2022 - Nov 1 2026: numbers reported (these years
   were seen by the source study, so this is a mechanics check, not evidence).

  python -I validate.py --raw <scratch folder for the downloads>
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import lib  # noqa: E402
from read import (  # noqa: E402
    COST_MAKER,
    COST_SPOT,
    COST_TAKER,
    SEED,
    evaluate,
    fetch_funding,
    fetch_klines,
    load_funding,
    load_prices,
)

SRC = HERE.parents[1] / "quant" / "round8" / "sessions"


def long_short(lp, fpts, frates, st, en, c):
    """The source's score.v4_long_short_perp, on read.py's arrays (funding points rounded to the grid)."""
    o, cl = lib.ny_hours(st, en)
    edges = np.concatenate([[lib.point(st)], np.ravel(np.column_stack([o, cl])), [lib.point(en)]])
    sides = np.array([1 if i % 2 == 0 else -1 for i in range(len(edges) - 1)])
    p = np.exp(lp)
    seg = sides * (p[edges[1:]] / p[edges[:-1]] - 1)
    wealth = np.log1p(seg).sum() + np.log1p(-c) * (2 * (len(edges) - 2) + 2)
    k = (fpts >= lib.point(st)) & (fpts < lib.point(en))
    j = np.searchsorted(edges, fpts[k], side="right") - 1
    s_at = np.where((j >= 0) & (j < len(sides)), sides[np.clip(j, 0, len(sides) - 1)], 0)
    fund = np.log1p(-s_at * frates[k]).sum()
    yrs = (en - st).days / 365
    return {"ann_log_price_and_costs": wealth / yrs, "ann_log_funding": fund / yrs,
            "usd_2000": float(2000 * np.exp(wealth + fund)), "flips_per_year": 2 * len(o) / yrs,
            "funding_settlements": int(k.sum())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    raw = Path(a.raw)
    ref = json.loads((SRC / "results.json").read_text())
    v4 = ref["tests"]["V4"]
    s0, e0 = dt.date(2022, 12, 1), dt.date(2026, 11, 30)
    st, en = pd.Timestamp(s0), pd.Timestamp(e0)
    out = {}

    # 1. spot, the source's V4 exactly
    lps, miss = load_prices(fetch_klines(raw, "spot", s0, e0), e0)
    ent, ext = lib.avoid_ny_cycles(st, en)
    d = lib.daily_series(lps, ent, ext, COST_SPOT, st, en)
    h = lib.hold_daily(lps, st, en, COST_SPOT)
    t = lib.vs_hold_test(d, h, seed=SEED)
    _, _, pr = lib.random_ny_null(lps, st, en, COST_SPOT, seed=SEED)
    _, _, prc = lib.random_ny_null(lps, st, en, COST_SPOT, seed=SEED, circular=True)
    mine = {**{k: t[k] for k in ("d_ann_log", "d_sharpe", "p_ret", "p_sharpe")}, "p_random": pr,
            "p_random_circular": prc, "usd_2000": lib.stats(d, len(ent))["usd_2000"],
            "hold_usd_2000": lib.stats(h, 1)["usd_2000"], "cycles": int(len(ent))}
    src = {**{k: v4["test"][k] for k in ("d_ann_log", "d_sharpe", "p_ret", "p_sharpe", "p_random",
                                          "p_random_circular")},
           "usd_2000": v4["base"]["usd_2000"], "hold_usd_2000": v4["base"]["hold"]["usd_2000"], "cycles": v4["cycles"]}
    ev = evaluate(lps, np.zeros(0, np.int64), np.zeros(0), s0, e0, c=COST_SPOT)
    via_read = {**{k: ev["test"][k] for k in ("d_ann_log", "d_sharpe", "p_ret", "p_sharpe", "p_random",
                                              "p_random_circular")},
                "usd_2000": ev["rule"]["usd_2000"], "hold_usd_2000": ev["hold_perp"]["usd_2000"],
                "cycles": ev["cycles"]}
    out["1_spot_V4"] = {"source": src, "lib_on_fresh_data": mine, "read_py_evaluate": via_read,
                        "missing_bars_filled": miss,
                        "max_abs_diff_source_vs_fresh": max(abs(mine[k] - src[k]) for k in src),
                        "max_abs_diff_fresh_vs_read_py": max(abs(mine[k] - via_read[k]) for k in src)}
    print("1", json.dumps(out["1_spot_V4"], indent=1), flush=True)

    # 2. funding: the long/short extra (funding archive to Oct 2026, as the source had)
    lpp, missp = load_prices(fetch_klines(raw, "perp", s0, e0), e0)
    fpts, frates = load_funding(fetch_funding(raw, s0, dt.date(2026, 11, 1)))
    ls = long_short(lpp, fpts, frates, st, en, 0.0007)
    out["2_long_short_perp"] = {"source": ref["extra_V4_long_short_perp"], "read_py_data": ls}
    print("2", json.dumps(out["2_long_short_perp"], indent=1), flush=True)

    # 3. the registered rule on the source's scored years (to the end of the funding archive)
    e1 = dt.date(2026, 11, 1)
    r = evaluate(lpp, fpts, frates, s0, e1, c=COST_MAKER)
    r2 = evaluate(lpp, fpts, frates, s0, e1, c=COST_TAKER, b=2000)
    out["3_registered_rule_2022-12-01_2026-11-01"] = {
        k: r[k] for k in ("cycles", "time_in_market", "settlements", "settlements_held_by_rule", "rule", "hold_perp",
                          "rule_funding_ann_log", "hold_funding_ann_log", "test", "verdict")}
    out["3_registered_rule_2022-12-01_2026-11-01"]["at_taker_cost"] = {"rule": r2["rule"], "hold_perp": r2["hold_perp"]}
    out["3_note"] = "seen years (the source scored them on spot); a mechanics check, not evidence"
    (HERE / "validation.json").write_text(json.dumps(out, indent=1, default=float))
    print("3", json.dumps(out["3_registered_rule_2022-12-01_2026-11-01"], indent=1, default=float))


if __name__ == "__main__":
    main()
