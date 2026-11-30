"""Checks of the rule's mechanics on made-up prices (no real data). Run: python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c  # noqa: E402


def frame(vals, start="2022-01-01"):
    d = pd.date_range(start, periods=len(vals), freq="D")
    return pd.DataFrame({"X": vals}, index=d, dtype=float)


def run(vals, **kw):
    p = frame(vals)
    t = pd.DataFrame(True, index=p.index, columns=p.columns)
    f = pd.DataFrame(False, index=p.index, columns=p.columns)
    return c.simulate(p, t, f, t, first=p.index[0], last=p.index[-1], **kw)


def main():
    # 1. never armed (never at $0.995): no trade
    assert len(run([0.97] * 10)) == 0
    # 2. a dip and a recovery: buy at 0.90 on day 2, sell at 1.0 on day 4
    tr = run([1.0, 0.99, 0.90, 0.95, 1.0, 1.0])
    assert len(tr) == 1 and tr.p_in[0] == 0.90 and tr.p_out[0] == 1.0 and tr.days[0] == 2, tr
    want = c.sell_net(1.0) / c.buy_cost(0.90) - 1
    assert abs(tr.ret[0] - want) < 1e-12
    assert abs(c.slip(0.88) - 0.0125) < 1e-12 and abs(c.slip(0.98) - 0.0025) < 1e-12
    # 3. never recovers: sold at the time limit at that day's price, and not bought again
    vals = [1.0] + [0.5] * 200
    tr = run(vals, limit=90)
    assert len(tr) == 1 and tr.reason[0] == "time limit" and tr.days[0] == 90 and tr.p_out[0] == 0.5, tr
    # 4. re-arm only after a later day at $0.995
    tr = run([1.0, 0.97, 1.0, 1.0, 0.97, 1.0])
    assert len(tr) == 2, tr
    # 5. the coin stops trading: last price used, zero in the stress case
    vals = [1.0, 0.9, 0.5] + [np.nan] * 100
    tr = run(vals, limit=90)
    assert tr.reason[0] == "stopped trading" and tr.p_out[0] == 0.5, tr
    tr = run(vals, limit=90, stop_zero=True)
    assert tr.ret[0] == -1.0
    # 6. fixed 30-day hold ignores the recovery
    tr = run([1.0, 0.9] + [1.0] * 40, hold=30)
    assert tr.days[0] == 30 and tr.reason[0] == "fixed hold"
    # 7. a trade running past the data end is marked open at the last day
    tr = run([1.0, 0.9, 0.9, 0.9])
    assert tr.reason[0] == "open" and tr.days[0] == 2
    # 8. episodes chain within 7 days
    e = pd.Series(pd.to_datetime(["2022-01-01", "2022-01-05", "2022-01-11", "2022-02-01"]))
    assert list(c.episodes(e)) == [0, 0, 0, 1]
    # 9. bootstrap: all positive -> P = 0; centred -> P near 0.5
    p, lo, hi = c.boot_p([1, 2, 3], [0, 1, 2], n=2000)
    assert p == 0 and lo > 0
    p, lo, hi = c.boot_p([-1, 1] * 20, list(range(40)), n=4000)
    assert 0.4 < p < 0.6
    print("selftest: all checks passed")


if __name__ == "__main__":
    main()
