"""Synthetic checks of the statistics and bookkeeping in common.py (no real data): the month bootstrap, the costs
and the one-at-a-time account. Usage: python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def main():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2015-01-01", "2026-11-27")
    pick = np.sort(rng.choice(len(days), 300, replace=False))
    dates = days[pick]
    # 1. no edge: P should be roughly uniform; over 200 draws about 1% below 0.01, about 5% below 0.05
    ps = []
    for s in range(200):
        e = np.random.default_rng(100 + s).normal(0, 0.05, len(dates))
        e = e - e.mean() + np.random.default_rng(500 + s).normal(0, 0.05 / np.sqrt(len(dates)))
        ps.append(C.month_bootstrap(dates, e, "2015-01-01", "2026-11-27", nboot=2000, seed=s)[1])
    ps = np.array(ps)
    print("null: share P<0.05 =", round((ps < 0.05).mean(), 3), "share P<0.01 =", round((ps < 0.01).mean(), 3))
    assert 0.0 <= (ps < 0.05).mean() <= 0.12
    # 2. a real edge of +1% a trade with 5% noise over 300 trades is found
    e = rng.normal(0.01, 0.05, len(dates))
    m, p, n = C.month_bootstrap(dates, e, "2015-01-01", "2026-11-27")
    print("edge: mean", round(m, 4), "P", p, "n", n)
    assert p < 0.01 and n == 300
    # 3. costs: a big stock at the close round trip = 0.10%; a small one at the open = 0.50%
    assert abs(C.net_of(0.0, 1e9, "close") - ((1 - 0.0005) ** 2 - 1)) < 1e-12
    assert abs(C.net_of(0.0, 5e7, "open") - ((1 - 0.003) * (1 - 0.002) - 1)) < 1e-12
    # 4. the account: overlapping trades are skipped, same-entry trades share the money
    tr = pd.DataFrame({"event_id": ["a", "b", "c", "d"], "entry_idx": [10, 10, 12, 30], "entry_part": ["open"] * 4,
                       "exit_idx": [15, 15, 20, 35], "exit_date": [1, 1, 2, 3], "net": [0.10, -0.10, 0.5, 0.2]})
    v, taken, _ = C.account(tr)
    assert taken == ["a", "b", "d"], taken
    assert abs(v - 2000 * 1.0 * 1.2) < 1e-9, v
    print("selftest ok")


if __name__ == "__main__":
    main()
