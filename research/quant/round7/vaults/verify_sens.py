"""Check that the formula switch used by score.py's sensitivity takes effect: B on the training months under both
formulas (expected about -66.8% and -4.3% a year). Usage: python -I verify_sens.py --raw <scratch>/r7vaults/raw"""
import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from common import TEST_START, cagr, month_starts, ms  # noqa: E402
from rules import build_panel, load_vaults, run_rule  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--raw", required=True)
a = ap.parse_args()
utc = dt.timezone.utc
starts = month_starts(dt.datetime(2024, 2, 1, tzinfo=utc), dt.datetime(2025, 11, 1, tzinfo=utc))
for mode in ("main", "registered"):
    common.FORMULA["mode"] = mode
    v, _, g = load_vaults(a.raw, ms(TEST_START))
    p = build_panel(v, starts, ms(TEST_START))
    o = run_rule(p, "tr30", 5, 30, 100_000)
    print(mode, f"B training {100 * cagr(o['net']):+.1f}% a year", "floor guard", g.get("floor"))
