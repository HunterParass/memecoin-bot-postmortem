"""strat-pool's two finalists re-run at other reaction times (a stress test of speed's feasibility study, not a new
variant: nothing here is chosen, tuned or proposed; discovery days only, through qlab and strat-pool's own code).

The lab fills every decision LATENCY_S = 2 s later (qlab.fill_curve, poolsim.curve_fill / pool_fill). Here that one
number is set to L for both the curve buy and the pool sales, so "L" is the time from the trade that triggers a
decision to our transaction's fill. The data's timestamps are whole seconds, so any L under 1 s behaves like
"fills unless the curve completed in the signal trade's own second" (L = 0.5 stands for all of 0 < L < 1).

Usage: /home/user/ClaudeBot/.venv/bin/python research/quant/speed/latency_stress.py [--split] [a cache dir of
strat-pool's day arrays]. Without one it builds them (slow: ~1-2 min a day). --split: one leg at L, the other at 2 s.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "strat-pool"))

import qlab  # noqa: E402
import families as fam  # noqa: E402
import poolsim as ps  # noqa: E402

LAGS = (0.5, 1.0, 2.0, 3.0, 4.0, 5.0)
RULES = {
    "late-curve-99 stop20 tp1.7 day": lambda: fam.eoc(0.99, {"kind": "tp", "x": 1.7, "then": fam.AGENT},
                                                      curve_drop=0.20, night=False),
    "late-curve-99 stop20 tp1.5 all-hours": lambda: fam.eoc(0.99, {"kind": "tp", "x": 1.5, "then": fam.AGENT},
                                                            curve_drop=0.20, night=True),
}


_CURVE_FILL = ps.curve_fill


def set_lag(lag: float, pool_lag: float | None = None) -> None:
    """L for the curve fills (the buy and the curve stop's sale) and, unless pool_lag is given, the pool sales."""
    qlab.LATENCY_S = lag
    ps.LAT = lag if pool_lag is None else pool_lag

    def curve_fill(coin, decision_ts):
        px = qlab.fill_curve(coin["cts"], coin["cpx"], decision_ts, coin["g"])
        return None if px is None else (decision_ts + lag, px)

    ps.curve_fill = curve_fill if pool_lag is not None else _CURVE_FILL


# split mode: one side at the lab's 2 s, the other at L
SPLIT = [("buy", lag, 2.0) for lag in (0.5, 1.0, 3.0, 5.0)] + [("sale", 2.0, lag) for lag in (0.5, 1.0, 3.0, 5.0)]


def main() -> None:
    split = "--split" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--split"]
    if args:
        ps.CACHE = Path(args[0])
    if split:
        return main_split()
    trades = {(name, lag): [] for name in RULES for lag in LAGS}
    for day in qlab.days("discovery"):
        coins = ps.load_day(day, qlab)
        for lag in LAGS:
            set_lag(lag)
            for name, mk in RULES.items():
                for t in mk()(coins):
                    trades[(name, lag)].append({"mint": t["mint"], "day": t["day"], "entry_ts": float(t["entry_ts"]),
                                                "exit_ts": float(t["exit_ts"]), "ret": float(t["ret"]),
                                                "size": 1.0})
        set_lag(2.0)
        print(day, {f"{n[:14]}@{lag}": len(v) for (n, lag), v in trades.items() if lag in (0.5, 2.0)}, flush=True)
    print()
    for name in RULES:
        for lag in LAGS:
            # tried=1: a stress line, not a candidate (the round's count is strat-pool's 67)
            print(qlab.report(f"{name} @ L={lag:g}s", trades[(name, lag)], tried=1))
        print()


def main_split() -> None:
    trades = {(name, side, lc, lp): [] for name in RULES for side, lc, lp in SPLIT}
    for day in qlab.days("discovery"):
        coins = ps.load_day(day, qlab)
        for side, lc, lp in SPLIT:
            set_lag(lc, lp)
            for name, mk in RULES.items():
                for t in mk()(coins):
                    trades[(name, side, lc, lp)].append({"mint": t["mint"], "day": t["day"],
                                                         "entry_ts": float(t["entry_ts"]),
                                                         "exit_ts": float(t["exit_ts"]), "ret": float(t["ret"]),
                                                         "size": 1.0})
        set_lag(2.0)
        print(day, flush=True)
    print()
    for name in RULES:
        for side, lc, lp in SPLIT:
            print(qlab.report(f"{name} @ buy L={lc:g}s, pool sales L={lp:g}s", trades[(name, side, lc, lp)],
                              tried=1))
        print()


if __name__ == "__main__":
    main()
