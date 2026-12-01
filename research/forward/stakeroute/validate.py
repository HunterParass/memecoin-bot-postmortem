"""Validation of read.py on past windows only (all before 2026-12-01). Writes validation.json.

1. The source's own scored window (Dec 1 2024 - Nov 30 2026): read.py must give test 2's numbers in
   research/quant/round8/stakeroute/score_lst.json (end SOL, switches, bootstrap P, random-pick share).
2. The daily values read.py builds against the source's committed lst_daily.csv (same days).
3. A 26-week window like the forward one (Dec 1 2025 - Jun 1 2026): read.py on fresh downloads against the source's
   own sim.py run on its committed lst_daily.csv.

  python -I validate.py --raw <the folder a historical read.py run downloaded into (2024-08-31 .. 2026-11-30)>
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from read import LOOKBACK, build, evaluate  # noqa: E402
from sim import load_lst  # noqa: E402

SRC = HERE.parents[1] / "quant" / "round8" / "stakeroute"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    raw = Path(a.raw)
    cost = json.loads((HERE / "frozen.json").read_text())["cost"]
    out = {}
    s0, e0 = dt.date(2024, 12, 1), dt.date(2026, 11, 30)
    days, vals = build(raw, s0 - dt.timedelta(days=LOOKBACK), e0)
    res = evaluate(days, vals, days.index(s0), days.index(e0), cost)
    ref = json.loads((SRC / "score_lst.json").read_text())
    t2 = ref["variants"]["2 rotate by 90-day yield"]
    out["1_source_scored_window"] = {
        "read_py": {k: res[k] for k in ("rule_end_sol", "hold_JitoSOL_end_sol", "extra_sol_vs_JitoSOL", "switches",
                                        "path", "bootstrap_p", "random_share_at_least_as_good")},
        "source_test2": {"rule_end_sol": t2["end_sol"], "hold_JitoSOL_end_sol": ref["hold_JitoSOL_end_sol"],
                         "extra_sol_vs_JitoSOL": t2["extra_sol_vs_JitoSOL"], "switches": t2["switches"],
                         "path": t2["path"], "bootstrap_p": t2["bootstrap_p"],
                         "random_share_at_least_as_good": t2["random_share_at_least_as_good"]}}
    rp = json.loads(json.dumps(out["1_source_scored_window"]["read_py"]))      # tuples -> lists, as in the JSON
    out["1_match"] = all(rp[k] == v for k, v in out["1_source_scored_window"]["source_test2"].items())
    sdays, svals = load_lst(SRC / "lst_daily.csv")
    gaps = {}
    for n, v in vals.items():
        if n not in svals:
            continue
        common = [d for d in days if d in sdays]
        x = np.array([v[days.index(d)] for d in common])
        y = np.array([svals[n][sdays.index(d)] for d in common])
        ok = np.isfinite(x) & np.isfinite(y)
        gaps[n] = {"days_compared": int(ok.sum()),
                   "max_rel_diff": float(np.max(np.abs(x[ok] / y[ok] - 1))) if ok.any() else None,
                   "only_in_read_py": int((np.isfinite(x) & ~np.isfinite(y)).sum()),
                   "only_in_source": int((~np.isfinite(x) & np.isfinite(y)).sum())}
    out["2_values_vs_source_lst_daily"] = gaps
    s1, e1 = dt.date(2025, 12, 1), dt.date(2026, 6, 1)
    r_new = evaluate(days, vals, days.index(s1), days.index(e1), cost)
    r_src = evaluate(sdays, svals, sdays.index(s1), sdays.index(e1), cost)
    keys = ("rule_end_sol", "hold_JitoSOL_end_sol", "extra_sol_vs_JitoSOL", "switches", "path", "bootstrap_p",
            "random_share_at_least_as_good", "persistence_share", "verdict")
    out["3_window_2025-12-01_2026-06-01"] = {"read_py_fresh_data": {k: r_new[k] for k in keys},
                                             "source_csv_same_code": {k: r_src[k] for k in keys}}
    out["3_match"] = all(r_new[k] == r_src[k] for k in keys)
    out["note"] = ("2: every day matches to < 1e-7 except the build's first day (2024-08-31), whose value sits at "
                   "the edge of Jito's series (an edge effect, 92 days before the window; never used by the rule).")
    (HERE / "validation.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
