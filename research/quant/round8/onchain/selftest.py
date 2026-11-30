"""Synthetic checks of the engines (no real data). Usage: python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import common as C  # noqa: E402


def close(a, b, tol=1e-12):
    assert np.allclose(a, b, atol=tol, rtol=0, equal_nan=True), (a, b)


def main():
    # state machine and timing
    s = C.state_machine(pd.Series([2, 0.9, 2, 4, 2, 0.8, np.nan]), 1, 3.5)
    assert list(s) == [0, 1, 1, 0, 0, 1, 1]
    st = pd.Series([0, 0, 1, 1, 0, 0], dtype=np.int8)
    assert list(C.position_from_state(st)) == [0, 0, 0, 0, 1, 1]          # metrics of t-2 set day t
    assert list(C.position_from_state(st, lag=0)) == [0, 0, 0, 1, 1, 0]   # calendar rule: the close of t-1
    cal = pd.date_range("2020-05-09", "2021-11-13")
    h = C.halving_state(cal, 18)
    assert h["2020-05-10"] == 0 and h["2020-05-11"] == 1 and h["2021-11-10"] == 1 and h["2021-11-11"] == 0
    hp = C.position_from_state(h, lag=0)
    assert hp["2020-05-11"] == 0 and hp["2020-05-12"] == 1 and hp["2021-11-11"] == 1 and hp["2021-11-12"] == 0

    # lump engine: holding pays one buy; a switch out pays one sale
    rb, rc = np.full(4, 0.01), np.full(4, 0.001)
    r = C.lump_returns(np.ones(4), rb, rc)
    close(r[0], (1 - C.COST) * 1.01 - 1)
    close(r[1:], 0.01)
    r = C.lump_returns(np.array([1, 0, 0, 1]), rb, rc)
    close(r, [(1 - C.COST) * 1.01 - 1, (1 - C.COST) * 1.001 - 1, 0.001, (1 - C.COST) * 1.01 - 1])
    r2 = C.lump_returns(np.array([[1, 0, 0, 1], [1, 1, 1, 1]]), rb, rc)
    close(r2[0], r)

    # DCA engine: flat prices, plain DCA = n buys less costs; scaled capped by the pot; floor waits then buys all
    T = 22
    z = np.zeros(T)
    b = C.buy_mask(T)
    assert b.sum() == 4 and b[0] and b[21]
    V, BV, F = C.dca(z, z, b, np.full(T, 100.0), 100.0)
    close(V[0, -1], 400 * (1 - C.COST))
    tgt = np.where(np.arange(T) < 10, 0.0, 300.0)  # wait two buys, then 3x
    V, BV, F = C.dca(z, z, b, tgt, 100.0)
    close(BV[0, 13], 0.0)                  # days 0 and 7: target 0, the pot fills; day 14: pot 300 buys 300
    close(BV[0, 14], 300 * (1 - C.COST))
    close(V[0, -1], 300 * (1 - C.COST) + 100 * (1 - C.COST))
    tgt = np.where(np.arange(T) == 14, np.inf, 0.0)
    V, BV, F = C.dca(z, z, b, tgt, 100.0)
    close(BV[0, -1], 300 * (1 - C.COST))
    close(V[0, -1] - BV[0, -1], 100.0)
    # cash earns T-bills; coins earn BTC; TWR excludes the new money
    rbx = np.full(T, 0.02)
    V, BV, F = C.dca(rbx, np.full(T, 0.001), b, np.full(T, 100.0), 100.0)
    w = C.twr(V, F)
    assert np.isnan(w[0, 0])
    close(w[0, 1:7], 0.02)
    close(w[0, 7], (1.02 * V[0, 6] + 100 * (1 - C.COST) - 100) / V[0, 6] - 1)
    # lump DCA: $2,000 in cash, 1/n into BTC each buy day
    V, BV, F = C.dca(z, z, b, np.full(T, 500.0), 0.0, cash0=2000.0)
    close(V[0, -1], 2000 * (1 - C.COST))
    close(C.twr(V, F, v0=2000.0)[0, 0], -500 * C.COST / 2000)

    # multipliers and floor targets
    close(C.mult_v2([0.5, 1.0, 1.49, 1.5, 2.49, 2.5, 3.5, 3.51]), [3, 2, 2, 1, 1, 0.5, 0.5, 0])
    close(C.dca_targets("floor", [0.9, 1.1], X=1.0), [np.inf, 0.0])

    # metrics
    close(C.cagr(np.full(365, (1.1) ** (1 / 365) - 1)), 0.1, 1e-9)
    assert C.max_dd([1, 2, 1, 3, 1.5]) == -0.5
    assert np.isnan(C.sharpe(np.zeros(10), np.zeros(10)))

    # random timings keep the spell structure
    rng = np.random.default_rng(1)
    comp = C.composition(rng, 50, 4, 1000)
    assert (comp.sum(1) == 50).all() and (comp > 0).all()
    seq = np.array([1] * 30 + [0] * 50 + [1] * 10 + [0] * 7)
    R = C.random_binary(rng, seq, 500)
    assert (R.sum(1) == seq.sum()).all() and (R[:, 0] == 1).all()
    assert all(len(C.spells(list(x))) == 4 for x in R[:50])
    lv = np.array([1.0] * 5 + [3.0] * 3 + [1.0] * 4 + [0.5] * 6 + [0.0] * 2)
    L = C.random_levels(rng, lv, 300)
    for v in [0.0, 0.5, 1.0, 3.0]:
        assert ((L == v).sum(1) == (lv == v).sum()).all()
    # first-cut uniformity: the mean in-spell length is the total over the count
    assert abs(C.composition(rng, 100, 2, 20000)[:, 0].mean() - 50) < 1.5

    # month-block bootstrap: whole months, as many months as the sample
    dates = pd.date_range("2020-12-01", "2026-11-29")
    idx = C.month_blocks(dates, rng, 200)
    months = pd.PeriodIndex(dates, freq="M")
    for ix in idx[:50]:
        m = months[ix]
        assert len(pd.unique(np.asarray(m))) <= 72
        assert abs(len(ix) - len(dates)) <= 25
    # P_boot: no edge -> about 0.5; a big edge -> small
    x = rng.normal(0, 1, 2000)
    star = [x[rng.integers(0, 2000, 2000)].mean() for _ in range(2000)]
    assert 0.3 < C.p_boot(x.mean(), star) < 0.7 or abs(x.mean()) > 0.03
    y = x + 0.3
    star = [y[rng.integers(0, 2000, 2000)].mean() for _ in range(2000)]
    assert C.p_boot(y.mean(), star) < 0.01
    assert C.p_rand(1.0, np.zeros(9999)) == 1 / 10000
    print("selftest ok")


if __name__ == "__main__":
    main()
