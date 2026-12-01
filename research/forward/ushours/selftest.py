"""USHOURS read on made-up prices (no download). Usage: python -I selftest.py

1. A planted effect (BTC falls in US stock hours, rises otherwise) must pass; a random walk must not.
2. Costs: on a flat price the rule loses exactly 2 x log(1 - c) per cycle.
3. Funding: a long pays every settlement it holds; the weekday 16:00 UTC settlement falls in US hours and is skipped.
4. With no funding, read.py's null equals the source's lib.random_ny_null (same draws, same P).
5. The date lock refuses a historical window that reaches 2026-12-01, and a read before its date.
"""
import datetime as dt
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import lib  # noqa: E402
from read import COST_MAKER, evaluate, perp_ny_null, rule_pos  # noqa: E402

import fwcommon as fw  # noqa: E402

S, E = dt.date(2025, 1, 6), dt.date(2025, 7, 7)


def grid(drift_us, drift_else, vol=0.002, seed=1):
    """Log prices on the source's 30-minute grid up to E, with drifts inside and outside US stock hours."""
    n = lib.point(pd.Timestamp(E)) + 1
    rng = np.random.default_rng(seed)
    r = rng.normal(drift_else, vol, n)
    o, c = lib.ny_hours(pd.Timestamp(S), pd.Timestamp(E))
    for a, b in zip(o, c):
        r[a:b] = rng.normal(drift_us, vol, b - a)
    lp = np.full(n + 1, np.nan)
    s = lib.point(pd.Timestamp(S)) - 1
    lp[s:] = np.concatenate([[0.0], np.cumsum(r[s:])])[: n + 1 - s]
    return lp


def funding_grid(rate):
    s, e = lib.point(pd.Timestamp(S)), lib.point(pd.Timestamp(E))
    pts = np.arange(s, e, 16, dtype=np.int64)          # every 8 hours from 00:00 UTC
    return pts, np.full(len(pts), rate)


def main():
    nof = (np.zeros(0, np.int64), np.zeros(0))
    # 1. planted effect passes, random walk does not
    r = evaluate(grid(-0.0006, 0.0002), *nof, S, E, b=2000)
    assert r["passes"] and r["test"]["p_random"] < 0.01 and r["test"]["p_random_circular"] < 0.01, r["test"]
    r = evaluate(grid(0.0, 0.0, seed=7), *nof, S, E, b=2000)
    assert not r["passes"], r["test"]
    # 2. costs on a flat price
    n = lib.point(pd.Timestamp(E)) + 1
    flat = np.zeros(n + 1)
    r = evaluate(flat, *nof, S, E, b=200)
    exp = r["cycles"] * 2 * np.log1p(-COST_MAKER)
    assert abs(sum(r["_daily"]["rule"]) - exp) < 1e-12, (sum(r["_daily"]["rule"]), exp)
    assert abs(sum(r["_daily"]["hold"]) - 2 * np.log1p(-COST_MAKER)) < 1e-12
    # 3. funding: hold pays all settlements; the rule skips those in US hours (every weekday's 16:00 UTC one)
    fp, fr = funding_grid(0.0001)
    r = evaluate(flat, fp, fr, S, E, b=200)
    pos, _, _ = rule_pos(pd.Timestamp(S), pd.Timestamp(E))
    s0 = lib.point(pd.Timestamp(S))
    held = int(pos[fp - s0].sum())
    assert r["settlements_held_by_rule"] == held
    sixteen = (fp % 48 == 32)
    t = lib.times(fp)
    weekday16 = sixteen & (t.day_of_week < 5)
    assert not pos[fp[weekday16] - s0].any(), "a weekday 16:00 UTC settlement was held"
    hold_fund = sum(r["_daily"]["hold"]) - 2 * np.log1p(-COST_MAKER)
    assert abs(hold_fund - len(fp) * np.log1p(-0.0001)) < 1e-12
    # 4. no funding: identical to the source's null
    lp = grid(-0.0002, 0.0001, seed=3)
    for circ in (False, True):
        a = perp_ny_null(lp, *nof, pd.Timestamp(S), pd.Timestamp(E), COST_MAKER, B=3000, seed=5, circular=circ)
        b = lib.random_ny_null(lp, pd.Timestamp(S), pd.Timestamp(E), COST_MAKER, B=3000, seed=5, circular=circ)
        assert abs(a[0] - b[0]) < 1e-9 and np.allclose(a[1], b[1]) and a[2] == b[2], circ
    # 5. the date lock and the name filter
    py = sys.executable
    p = subprocess.run([py, "-I", str(HERE / "read.py"), "--historical", "2026-06-01", "2026-12-01"],
                       capture_output=True, text=True)
    assert p.returncode != 0 and "refused" in p.stdout + p.stderr
    if fw.today_utc() < dt.date(2027, 6, 8):
        p = subprocess.run([py, "-I", str(HERE / "read.py"), "--read", "interim"], capture_output=True, text=True)
        assert p.returncode != 0 and "refused" in p.stdout + p.stderr
    print("selftest ok")


if __name__ == "__main__":
    main()
