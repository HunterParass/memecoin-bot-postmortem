"""Checks on made-up prices (no download needed): round8/shortnew/selftest.py's engine checks 1-12, unchanged,
plus this study's helpers. Usage: python -I selftest.py"""
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import MMR, PERP_FEE  # noqa: E402
from engine import Perp, run_basket, short_trade, ts, week_slice  # noqa: E402

D0 = date(2024, 1, 1)


def perp(closes, highs=None, opens=None, vol=200e6, funding=None, first=None):
    days = [D0 + timedelta(days=i) for i in range(len(closes))]
    c = np.array(closes, float)
    k = pd.DataFrame({"open": opens if opens is not None else np.r_[c[0], c[:-1]],
                      "high": highs if highs is not None else c, "low": c, "close": c,
                      "quote_volume": vol}, index=days)
    fu = None
    if funding is not None:
        t = [ts(D0) + pd.Timedelta(hours=8 * i) for i in range(len(closes) * 3)]
        fu = pd.DataFrame({"t": t, "rate": funding})
    return Perp(k, fu, first or days[0] - timedelta(days=400))


def close(a, b, tol=1e-9):
    assert abs(a - b) < tol, (a, b)


def main():
    cost = PERP_FEE + 0.0002  # >= $100M volume, an old perp
    # 1. flat price: lose only the costs
    r = short_trade(perp([100] * 20), D0 + timedelta(days=1), 7)
    close(r["ret"], -2 * cost)
    # 2. price falls 10%: gain 10% minus costs (exit cost on the smaller notional)
    r = short_trade(perp([100, 100] + [90] * 18), D0 + timedelta(days=1), 7)
    close(r["ret"], 1 - 0.9 - cost - cost * 0.9)
    # 3. 2x leverage doubles it
    r2 = short_trade(perp([100, 100] + [90] * 18), D0 + timedelta(days=1), 7, lev=2)
    close(r2["ret"], 2 * (1 - 0.9 - cost - cost * 0.9))
    # 4. an intraday spike to 1.95x liquidates a 1x short even if the close comes back
    h = [100] * 20
    h[4] = 195
    r = short_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7)
    assert r["liquidated"] and r["ret"] == -1.0
    # 5. a spike to 1.85x does not (x_liq ~ 1.905), but does at 2x (x_liq ~ 1.43)
    h[4] = 185
    assert not short_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7)["liquidated"]
    assert short_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7, lev=2)["liquidated"]
    # 6. the +50% stop fills at 1.5 (forced slippage 2x bucket, floor 0.25%)
    r = short_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7, stop=1.5)
    assert r["reason"] == "stop"
    close(r["ret"], 1 - 1.5 - cost - (PERP_FEE + 0.0025) * 1.5)
    # 7. a gap open above the stop fills at the open
    o = [100.0] * 20
    o[4], h[4] = 170, 175
    r = short_trade(perp([100] * 20, highs=h, opens=o), D0 + timedelta(days=1), 7, stop=1.5)
    assert r["reason"] == "stop (gap)"
    close(r["ret"], 1 - 1.7 - cost - (PERP_FEE + 0.0025) * 1.7)
    # 8. funding: +0.01% every 8 hours, flat price, 7 days -> the short receives 21 settlements
    r = short_trade(perp([100] * 20, funding=[0.0001] * 60), D0 + timedelta(days=1), 7)
    close(r["funding"], 21 * 0.0001)
    close(r["ret"], 21 * 0.0001 - 2 * cost)
    # 9. negative funding is paid and moves the liquidation level down
    r = short_trade(perp([100] * 20, funding=[-0.02] * 60), D0 + timedelta(days=1), 7)
    assert r["funding"] < 0
    # 10. a perp in its first days pays twice the slippage (floor 0.10%)
    young = perp([100] * 20, first=D0)
    r = short_trade(young, D0 + timedelta(days=1), 7)
    close(r["c_in"], PERP_FEE + 0.0010)
    # 11. delisting: forced exit at the last close
    r = short_trade(perp([100, 100, 95, 90]), D0 + timedelta(days=1), 7)
    assert r["reason"] == "delisted"
    close(r["x_exit"], 0.9)
    # 12. basket: one member, price -10% over a week, liquidation of a second member loses its slice
    p_a = perp([100] * 7 + [90] * 13)
    p_b = perp([100] * 20, highs=[100] * 9 + [300] + [100] * 10)
    mon = D0 + timedelta(days=7)  # entry at the close of day 6 (price 100)
    sa, sb = week_slice(p_a, mon, True), week_slice(p_b, mon, True)
    assert sb["liq"] and not sa["liq"]
    rets, counts = run_basket(1, [["a", "b"]], {("a", 0): sa, ("b", 0): sb})
    expect = (1 - 2 * 0.5 * sa["cost"] + 0.5 * (1 - 0.9) - 0.5 - 0.5 * 0.9 * sa["cost"]) - 1
    close(rets[0], expect, 1e-9)
    assert counts[0] == 2
    # 13. (this study) the perp's own run of candles: a gap over 7 days starts a new run; the run must start by e
    from prepare import dedupe, first_day_of_run
    days = [D0 + timedelta(days=i) for i in range(5)] + [D0 + timedelta(days=20 + i) for i in range(5)]
    assert first_day_of_run(days, D0 + timedelta(days=22)) == D0 + timedelta(days=20)
    assert first_day_of_run(days, D0 + timedelta(days=3)) == D0
    # 14. (this study) one trade per coin at a time: a second event of a coin 1-30 days later is dropped
    ev = [{"event_id": str(i), "coin": c, "A": d, "t_utc": d + " 05:00"} for i, (c, d) in enumerate(
        [("X", "2024-01-01"), ("X", "2024-01-20"), ("X", "2024-02-15"), ("Y", "2024-01-20")])]
    kept = dedupe(ev, "k")
    assert sorted(e["event_id"] for e in kept) == ["0", "2", "3"], kept
    # 15. (this study) the uncentred position: a rule equal to its null's best coin on every trade is matched by
    # the paths that pick that coin every time (rare); a rule far above every null coin is never matched
    from study import uncentred
    nulls = np.array([[0.0, 0.1]] * 3 + [[0.0, np.nan]])
    assert uncentred(10.0, nulls) == 0.0
    assert uncentred(-10.0, nulls) == 1.0
    print("selftest ok; MMR", MMR)


if __name__ == "__main__":
    main()
