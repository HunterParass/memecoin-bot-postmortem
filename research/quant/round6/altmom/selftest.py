"""Checks the engine, the null and the bootstrap on made-up numbers (no market data).

  python -I selftest.py
"""
import math
import sys

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
import study  # noqa: E402


class Fake:
    pass


def main():
    pn = Fake()
    T, N = 6, 3
    pn.fee = 0.001
    pn.R = np.array([[0.10, 0.0, -0.5]] * T)
    pn.DL = np.zeros((T, N), dtype=bool)
    pn.slip = np.full((T, N), 0.0005)
    # buy and hold coin 0: one buy at the start, one sale at the end
    w = np.array([1.0, 0, 0])
    r = study.engine(pn, (w for _ in range(T)), 0, T)
    lg = r["log"][0]
    expect = T * math.log(1.10) + 2 * math.log(1 - 0.0015)
    assert abs(lg.sum() - expect) < 1e-12, (lg.sum(), expect)
    assert abs(r["turn"][0][0] - 1.0) < 1e-12 and r["turn"][0][1:].max() < 1e-12
    # 50/50 coin 0 and coin 1, rebalanced weekly: drift trades only
    w = np.array([0.5, 0.5, 0])
    r = study.engine(pn, (w for _ in range(T)), 0, T)
    wd0 = 0.55 / 1.05
    trade = abs(0.5 - wd0) * 2
    assert abs(r["cost"][0][1] - trade * 0.0015) < 1e-12
    # a delisting: sold at the last price with 0.5% extra slippage, then cash
    pn.DL[2, 0] = True
    w = np.array([1.0, 0, 0])
    r = study.engine(pn, (w for _ in range(3)), 0, 3)
    f2 = 1 + 0.10 - 1.10 * (0.001 + 0.005)
    assert abs(r["log"][0][2] - math.log(f2)) < 1e-9
    pn.DL[:] = False
    # matched null keeps the count and the number of new entries
    pn.syms = ["a", "b", "c", "d", "e", "f"]
    H = np.array([[1, 1, 0, 0, 0, 0], [1, 0, 1, 0, 0, 0], [0, 0, 1, 1, 0, 0]], dtype=bool)
    pools = [np.ones(6, dtype=bool)] * 3
    prev = None
    for t, wts in enumerate(study.matched_null(pn, H, 0, 3, draws=200, pools=pools)):
        held = wts > 0
        assert (held.sum(1) == 2).all()
        if prev is not None:
            new = (held & ~prev).sum(1)
            assert (new == (H[t] & ~H[t - 1]).sum()).all(), new
        prev = held
    # bootstrap: a strong positive series gives a tiny P, a zero-mean one a large P
    rng = np.random.default_rng(1)
    assert study.block_boot_p(rng.normal(0.05, 0.1, 300)) < 0.001
    assert study.block_boot_p(rng.normal(0.0, 0.1, 300) - 0.01) > 0.2
    g = np.repeat(np.arange(30), 5)
    assert study.group_boot_p(rng.normal(0.05, 0.1, 150), g) < 0.01
    print("selftest ok")


if __name__ == "__main__":
    main()
