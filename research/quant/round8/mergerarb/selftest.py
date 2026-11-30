"""Checks of the machinery on synthetic data (no downloaded data): bootstrap, split un-adjustment, TPS rules, the
B exit and the pooled portfolio. Usage: python -I selftest.py   (prints OK or fails an assert)
"""
import datetime as dt
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import spac as B  # noqa: E402

D = dt.date


def test_bootstrap():
    rng = np.random.default_rng(1)
    ps = [C.block_boot_p(rng.normal(0, 0.01, 120), seed=k, nboot=2000) for k in range(200)]
    share = np.mean(np.array(ps) < 0.05)
    assert 0.01 < share < 0.10, share  # about 5% false positives on zero-mean data
    assert C.block_boot_p(rng.normal(0.004, 0.01, 120)) < 0.01  # a clear positive mean passes
    assert C.block_boot_p(rng.normal(-0.004, 0.01, 120)) > 0.9


def test_unsplit():
    dates = [D(2021, 1, 4), D(2021, 6, 1), D(2023, 1, 3)]
    shown = np.array([100.0, 98.0, 3.0])  # a 1-for-10 reverse split in 2022 makes the $10 SPAC show as $100
    act = B.unsplit(dates, shown, [(D(2022, 5, 2), 1, 10)])
    assert np.allclose(act, [10.0, 9.8, 3.0])


def test_tps_rules():
    f = {"us-gaap:TemporaryEquitySharesOutstanding": {"shares": [
            [None, "2021-03-31", 20e6, "10-Q", "2021-05-10"], [None, "2021-06-30", 20e6, "10-Q", "2021-08-10"],
            [None, "2021-06-30", 20e6, "10-K", "2022-03-01"], [None, "2021-09-30", 20e6, "S-4", "2021-10-01"]]},
         "us-gaap:TemporaryEquityCarryingAmountAttributableToParent": {"USD": [
            [None, "2021-03-31", 200e6, "10-Q", "2021-05-10"], [None, "2021-06-30", 200.4e6, "10-Q", "2021-08-10"]]},
         "us-gaap:AssetsHeldInTrustNoncurrent": {"USD": [[None, "2021-03-31", 230e6, "10-Q", "2021-05-10"]]},
         "abc:WithdrawalFromTrustAccount": {"USD": [["2021-01-01", "2021-03-31", 1e5, "10-Q", "2021-05-10"]]},
         "us-gaap:TemporaryEquityRedemptionPricePerShare": {"USD/shares": [
            [None, "2021-06-30", 10.03, "10-Q", "2021-08-10"], [None, "2021-12-31", 14.0, "10-K", "2022-03-01"]]}}
    s = B.tps_series(f)
    assert [(e, round(v, 3), m) for e, v, fl, m in s] == [(D(2021, 3, 31), 10.0, 2), (D(2021, 6, 30), 10.03, 1)], s
    cal = [D(2021, 1, 1) + dt.timedelta(days=k) for k in range(400)]
    cash = B.Cash(cal, {d: 0.0 for d in cal})
    assert B.tps_known(s, D(2021, 5, 1), cash) == 10.0  # nothing filed yet: $10.00
    assert abs(B.tps_known(s, D(2021, 5, 11), cash) - 10.0) < 1e-9
    assert abs(B.tps_known(s, D(2021, 8, 11), cash) - 10.03) < 1e-9
    assert abs(B.tps_at(s, D(2021, 7, 15), cash) - 10.03) < 1e-9


def test_company_share_tags():
    f = {"us-gaap:TemporaryEquityCarryingAmountAttributableToParent": {"USD": [
            [None, "2022-12-31", 104.5e6, "10-K", "2023-03-20"]]},
         "abc:ClassACommonStockSubjectToPossibleRedemptionShares": {"shares": [
            [None, "2022-12-31", 10e6, "10-K", "2023-03-20"]]},
         "abc:ClassBSharesSubjectToForfeiture": {"shares": [[None, "2022-12-31", 1e5, "10-K", "2023-03-20"]]},
         "abc:WarrantRedemptionPricePerShare": {"USD/shares": [[None, "2022-12-31", 10.0, "10-K", "2023-03-20"]]}}
    s = B.tps_series(f)
    assert [(e, round(v, 3), m) for e, v, fl, m in s] == [(D(2022, 12, 31), 10.45, 5)], s


def test_exit_and_pool():
    cal = [D(2022, 1, 3) + dt.timedelta(days=k) for k in range(60)]
    cash = B.Cash(cal, {d: 0.0 for d in cal})
    px = {d: 9.8 for d in cal[:40]}
    sp = {"cik": 1, "name": "x", "ticker": "X", "px": px, "T": cal[30], "V": cal[36], "D": cal[40],
          "tps": [(D(2021, 12, 31), 10.0, D(2021, 12, 20), 2)], "usable": True}
    sp["tps_v"] = B.tps_at(sp["tps"], sp["V"], cash)
    vals, info = B.position_values(sp, cal[5], cal, cash)
    assert info["kind"] == "redeem" and vals[-1][0] == cal[40]
    assert abs(vals[-1][1] - 10.0 / (9.8 * 1.005)) < 1e-12
    px2 = dict(px)
    px2[cal[30]] = 9.5  # the market at T is 5% under the estimate: the guard sells instead
    sp2 = {**sp, "px": px2}
    vals2, info2 = B.position_values(sp2, cal[5], cal, cash)
    assert info2["kind"] == "sale" and abs(vals2[-1][1] - 9.5 * 0.995 / (9.8 * 1.005)) < 1e-12
    days, idx, cnt = B.pooled([vals], cal, {d: 0.0 for d in cal}, cal[0], cal[-1])
    assert abs(idx[-1] - 10.0 / (9.8 * 1.005)) < 1e-12 and cnt.max() == 1
    assert B.entry_day(sp, cash, 0.01, cal[0], cal[-1]) == cal[0]  # 9.8 <= 10 x 0.99
    assert B.entry_day(sp, cash, 0.03, cal[0], cal[-1]) is None


if __name__ == "__main__":
    test_bootstrap()
    test_unsplit()
    test_tps_rules()
    test_company_share_tags()
    test_exit_and_pool()
    print("OK")
