"""Validation of read.py on 2025 (all data before 2026-12-01) against shortnew's committed results. Writes
validation.json (tickers that contain an AI model's name are masked).

1. The listing finder (names and dates only) against the list shortnew used (round 6's, 2025 rows of listings.csv):
   found by both, by one only, and why the finder left each out.
2. Every trade both have: read.py's return, funding, highest price and random-shorts null against shortnew's
   trades_score.csv (test 1: 7 days, 1x).
3. The 2025 summary both ways.

  python -I validate.py --raw <the folder of: read.py --historical 2025-01-01 2025-12-31 --cutoff 2026-10-31>
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import fwcommon as fw  # noqa: E402

SRC = HERE.parents[1] / "quant" / "round8" / "shortnew"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    res = json.loads((Path(a.raw) / "result.json").read_text())
    src_list = {fw.safe(r["symbol"].split("~")[0]): r for r in csv.DictReader(open(SRC / "listings.csv",
                                                                                    encoding="utf-8"))
                if r["day"].startswith("2025")}
    src_ent = {fw.safe(r["symbol"].split("~")[0]): r for r in csv.DictReader(open(SRC / "listings_entry.csv",
                                                                                   encoding="utf-8"))
               if r["day"].startswith("2025")}
    src_tr = {fw.safe(r["symbol"]): r for r in csv.DictReader(open(SRC / "trades_score.csv", encoding="utf-8"))
              if r["option"] == "h7_x1_nostop" and r["day"].startswith("2025")}
    mine_list = {r["symbol"]: r for r in res["listings"] if r["day"].startswith("2025")}
    mine_tr = {t["symbol"]: t for t in res["trades"]}
    both = sorted(set(src_list) & set(mine_list))
    out = {"1_listings": {
        "round6_list_2025": len(src_list), "finder_2025": len(mine_list), "in_both": len(both),
        "only_round6": {s: src_list[s]["day"] for s in sorted(set(src_list) - set(mine_list))},
        "only_finder": {s: [mine_list[s]["day"], mine_list[s]["reason"]] for s in sorted(set(mine_list) -
                                                                                         set(src_list))},
        "finder_reasons_for_round6_listings": dict(Counter(mine_list[s]["reason"] for s in both)),
        "round6_listings_left_out_by_finder": {s: mine_list[s]["reason"] for s in both
                                               if mine_list[s]["reason"] != "kept"}}}
    common = sorted(set(src_tr) & set(mine_tr))
    diffs = {k: [] for k in ("ret", "funding", "max_x", "null_mean")}
    mism = {}
    for s in common:
        for k in diffs:
            x, y = mine_tr[s][k], src_tr[s][k]
            if x is None or y in ("", None):
                continue
            d = abs(float(x) - float(y))
            diffs[k].append(d)
            if d > 1e-5:
                mism.setdefault(s, {})[k] = [x, float(y)]
    out["2_trades"] = {"shortnew_2025": len(src_tr), "read_py_2025": len(mine_tr), "in_both": len(common),
                       "max_abs_diff": {k: (max(v) if v else None) for k, v in diffs.items()},
                       "over_1e-5": mism,
                       "only_shortnew": {s: (src_ent.get(s, {}).get("status"), mine_list.get(s, {}).get("reason"))
                                         for s in sorted(set(src_tr) - set(mine_tr))},
                       "only_read_py": sorted(set(mine_tr) - set(src_tr))}
    r1 = np.array([float(src_tr[s]["ret"]) for s in src_tr])
    r2 = np.array([t["ret"] for t in mine_tr.values()])
    out["3_summary_2025"] = {"shortnew": {"trades": len(r1), "mean": float(r1.mean()),
                                          "wiped_out": int((r1 <= -1).sum())},
                             "read_py": {k: res["summary"].get(k) for k in (
                                 "trades", "mean", "median", "mean_minus_tbill", "P_net_vs_tbill", "null_mean",
                                 "P_vs_null", "uncentred_share_null_paths_at_least_as_good", "liquidations")},
                             "read_py_mean_check": float(r2.mean()) if len(r2) else None}
    excl = sum(1 for s in both if mine_list[s]["reason"].startswith("pump"))
    out["pump_rule_share_of_round6_listings"] = excl / len(both) if both else None
    (HERE / "validation.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items()
                                                             if not isinstance(vv, dict) or len(vv) < 30})
                      for k, v in out.items()}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
