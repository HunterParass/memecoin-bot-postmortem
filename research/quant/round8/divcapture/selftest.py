"""Self-tests on synthetic data (no downloaded returns): the split-factor reader, the trade arithmetic, the bootstrap.

Usage: python -I selftest.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare  # noqa: E402
import score  # noqa: E402


def synthetic(factors, n=600, seed=1):
    """Raw prices in whole cents; shown = raw / A rounded to 4 decimals, like Nasdaq. factors = [(start, A)]."""
    rng = np.random.default_rng(seed)
    path = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    path_o = path * (1 + rng.normal(0, 0.005, n))
    A = np.ones(n)
    for start, f in factors:
        A[:start] = A[:start] * f
    raw, raw_o = np.round(path * A * 100) / 100, np.round(path_o * A * 100) / 100  # real prices, whole cents
    return np.round(raw_o / A, 4), np.round(raw / A, 4), A


def test_split_reader():
    for factors in ([], [(300, 4.0)], [(200, 4.0), (450, 10.0)], [(250, 3.0)], [(250, 1.5)], [(300, 1 / 3)],
                    [(100, 2.0), (400, 2.0)]):
        o, c, A = synthetic(factors)
        got = prepare.split_factor(o, c)
        far = np.ones(len(A), dtype=bool)
        for start, _ in factors:
            far[max(0, start - 21):start + 21] = False
        bad = np.sum(np.abs(got[far] - A[far]) > 1e-6)
        assert bad == 0, (factors, bad, np.unique(got[far]))
    print('split reader ok')


def test_trade_math():
    # buy at 100, ex close 99.5 with a 0.5 dividend: gross 0; costs 0.05% + 0.02% a side
    g = score.gross_return(100.0, 99.5, 0.5)
    assert abs(g) < 1e-12
    c = score.side_cost(600e6, 0.01) + score.side_cost(600e6, 0.01)
    assert abs(c - 2 * 0.0005) < 1e-12, c
    assert abs(score.side_cost(50e6, 0.05) - 2 * 0.0012) < 1e-12
    assert abs(score.side_cost(200e6, 0.0) - 0.0007) < 1e-12
    print('trade math ok')


def test_bootstrap():
    rng = np.random.default_rng(0)
    months = np.repeat(np.arange(120), 10)
    x = rng.normal(0.01, 0.05, len(months))
    p = score.block_p(x, months, n_boot=2000)
    assert p < 0.01, p
    y = rng.normal(0.0, 0.05, len(months))
    p2 = score.block_p(y, months, n_boot=2000)
    assert 0.02 < p2 < 0.98, p2
    print('bootstrap ok', round(p, 4), round(p2, 3))


if __name__ == '__main__':
    test_split_reader()
    test_trade_math()
    test_bootstrap()
