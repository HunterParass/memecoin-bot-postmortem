"""Validation of the CEF recorder and the panel builder on the first snapshot (Nov 2026; prices and NAVs only, no
return is computed). Writes validation.json.

1. Counts: funds with daily prices, NAVs, distributions, splits; trading days; glitches and scale jumps the panel
   builder found.
2. The discounts: on Oct 29, 2026 (the day before round8/cef's last decision, Oct 30), the 10 widest discounts among
   funds priced at least $2 as recorded, with a NAV at most 3 trading days old, against round8/cef's own rule-3 picks
   for that decision (results.json picks_last). The snapshot starts Sep 1, too late for the 63-day volume and the
   6-month age screens, so these two are left out here; a small difference is expected from them alone.

  python -I validate.py [--raw DIR]
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import core  # noqa: E402
import read as R  # noqa: E402

import fwcommon as fw  # noqa: E402

SRC = HERE.parents[1] / "quant" / "round8" / "cef"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw")
    a = ap.parse_args()
    raw = Path(a.raw) if a.raw else fw.newdir(fw.SCRATCH, "cef_validate")
    registry = {r["ticker"]: r for r in csv.DictReader(open(HERE / "funds.csv"))}
    snaps = R.load_snapshots(HERE / "snapshots", "2026-11")
    rows = snaps["2026-11"]
    kinds = {}
    for r in rows:
        kinds.setdefault(r["kind"], set()).add(r["ticker"])
    out = {"1_counts": {"registry_funds": len(registry), "rows": len(rows),
                        "funds_with_daily_rows": len(kinds.get("day", set()) - {"SPY"}),
                        "funds_with_a_price": len({r["ticker"] for r in rows if r["kind"] == "day" and r["close"]}
                                                  - {"SPY"}),
                        "funds_with_a_nav": len({r["ticker"] for r in rows if r["kind"] == "day" and r["nav"]}),
                        "funds_with_distributions": len(kinds.get("div", set()) - {"SPY"}),
                        "split_events": sum(r["kind"] == "split" for r in rows),
                        "funds_on_yahoo_backup_prices": len(kinds.get("yday", set())),
                        "meta": [r["info"] for r in rows if r["kind"] == "meta"]}}
    path, PT, info = R.build_panel(snaps, registry, raw, "2026-11-30")
    out["1_counts"]["panel"] = info
    p = core.Panel(str(raw))
    j = p.days.index("2026-10-29")
    d = p.discount_at(j)
    ok = ~np.isnan(d) & (PT[:, j] >= core.MIN_PRICE)
    idx = np.where(ok)[0]
    widest = [p.tickers[i] for i in idx[np.argsort(d[idx], kind="stable")[:10]]]
    ref = json.loads((SRC / "results.json").read_text())["rules"]["3_all_abs"]["picks_last"]
    out["2_oct29_widest_vs_round8_picks"] = {
        "snapshot_10_widest": widest, "round8_cef_picks_oct30": ref, "in_both": sorted(set(widest) & set(ref)),
        "only_snapshot": sorted(set(widest) - set(ref)), "only_round8": sorted(set(ref) - set(widest)),
        "discounts_of_round8_picks_in_snapshot": {t: (round(float(d[p.tickers.index(t)]), 4)
                                                      if t in p.tickers and not np.isnan(d[p.tickers.index(t)])
                                                      else None) for t in ref},
        "funds_with_a_discount_on_oct29": int(ok.sum())}
    (HERE / "validation.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
