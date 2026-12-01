"""STAKEROUTE read on made-up values (no download): a lasting lead must pass, equal yields must not switch, a lead
that reverses must fail; and the date lock must refuse early or forward-reaching runs. Usage: python -I selftest.py
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from read import evaluate  # noqa: E402

import fwcommon as fw  # noqa: E402

COST = json.loads((HERE / "frozen.json").read_text())["cost"]
D0 = dt.date(2030, 8, 1)


def series(rates_by_day):
    """Values from daily yields (a year 365 days), starting at 1."""
    return np.concatenate([[1.0], np.cumprod(1 + np.asarray(rates_by_day) / 365)])


def make(n, yields, switch_day=None, after=None):
    days = [D0 + dt.timedelta(days=k) for k in range(n + 1)]
    vals = {}
    for name, y in yields.items():
        r = np.full(n, y)
        if switch_day is not None and after and name in after:
            r[switch_day:] = after[name]
        vals[name] = series(r)
    return days, vals


def main():
    n, start = 92 + 182, 92
    # 1. jupSOL earns 1 point a year more, all along: switch on the first Monday, end ahead, persistence 100%
    days, vals = make(n, {"JitoSOL": 0.05, "mSOL": 0.048, "bnSOL": 0.045, "jupSOL": 0.06})
    r = evaluate(days, vals, start, n, COST, n_random=300, draws=300)
    assert r["switches"] == 1 and r["path"][0][2] == "jupSOL", r["path"]
    assert r["extra_sol_vs_JitoSOL"] > 0.02 and r["persistence_share"] == 1.0 and r["verdict"] == "PASS", r
    # 2. equal yields: never worth a switch
    days, vals = make(n, {"JitoSOL": 0.05, "mSOL": 0.05, "bnSOL": 0.05, "jupSOL": 0.05})
    r = evaluate(days, vals, start, n, COST, n_random=300, draws=300)
    assert r["switches"] == 0 and r["verdict"].startswith("NO SWITCH") and not r["passes"], r
    # 3. a gap too small to pay for the switch (0.3 points a year x 90/365 < 10 bps): no switch
    days, vals = make(n, {"JitoSOL": 0.05, "mSOL": 0.05, "bnSOL": 0.05, "jupSOL": 0.053})
    r = evaluate(days, vals, start, n, COST, n_random=300, draws=300)
    assert r["switches"] == 0, r["path"]
    # 4. jupSOL led before the window, then earns 2 points less: the switch loses and persistence fails
    days, vals = make(n, {"JitoSOL": 0.05, "mSOL": 0.05, "bnSOL": 0.05, "jupSOL": 0.07}, switch_day=start + 7,
                      after={"jupSOL": 0.03})
    r = evaluate(days, vals, start, n, COST, n_random=300, draws=300)
    assert r["switches"] >= 1 and r["verdict"] == "FAIL", r
    # 5. the costs are the frozen ones: one switch JitoSOL -> jupSOL costs 0.1% of the money
    days, vals = make(n, {"JitoSOL": 0.0, "mSOL": 0.0, "bnSOL": 0.0, "jupSOL": 0.0}, switch_day=0,
                      after={"jupSOL": 0.0})
    vals["jupSOL"][:start + 1] = np.linspace(0.9, 1.0, start + 1)    # a strong trailing yield, then flat
    r = evaluate(days, vals, start, n, COST, n_random=50, draws=50)
    assert abs(r["extra_sol_vs_JitoSOL"] + 10 * 0.001) < 1e-9, r["extra_sol_vs_JitoSOL"]
    # 6. the date lock and the name filter
    py = sys.executable
    p = subprocess.run([py, "-I", str(HERE / "read.py"), "--historical", "2026-06-01", "2026-12-01"],
                       capture_output=True, text=True)
    assert p.returncode != 0 and "refused" in p.stderr + p.stdout, p
    if fw.today_utc() < dt.date(2027, 3, 9):
        p = subprocess.run([py, "-I", str(HERE / "read.py"), "--read", "interim"], capture_output=True, text=True)
        assert p.returncode != 0 and "refused" in p.stderr + p.stdout, p
    assert fw.safe("SOL") == "SOL" and fw.safe("x" + fw.BANNED[0].upper() + "y").startswith("MASKED-")
    print("selftest ok")


if __name__ == "__main__":
    main()
