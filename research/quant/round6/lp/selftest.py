"""Checks of the position simulator on made-up prices, against formulas worked out by hand. No downloaded data.

  python -I selftest.py
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lp  # noqa: E402


def close(a, b, tol=1e-9):
    assert abs(a - b) <= tol * max(1.0, abs(a), abs(b)), (a, b)


def main() -> None:
    n = 24 * 10
    rec = np.arange(23, n, 24)
    chk = np.ones(n, bool)
    zero = np.zeros(n)
    net = np.zeros(n)

    # 1. full range, no fees, no costs: value = 2 sqrt(P P0) x V0 / (2 P0) ... i.e. V0 sqrt(P/P0)
    P = np.linspace(100, 64, n)
    st = lp.simulate(P, zero, zero, chk, rec, None, 1.0, 0.0, net, 0.0, 1000.0)
    close(st["vals"][-1], 1000 * math.sqrt(P[rec[-1]] / P[0]))
    # IL vs holding the starting 50/50: 2 sqrt(r)/(1+r) - 1 of the hold value
    r = P[-1] / P[0]
    hold = 500 * r + 500
    close(st["il_q"], hold - 1000 * math.sqrt(r))
    assert st["recenters"] == 0

    # 2. concentrated +-10%: at the top of the range everything is quote; the value there matches the formula
    P = np.concatenate([np.full(24, 100.0), np.full(n - 24, 109.0)])
    st = lp.simulate(P, zero, zero, chk, rec, 0.10, 1.0, 0.0, net, 0.0, 1000.0)
    sa, sb, s0 = math.sqrt(90), math.sqrt(110), 10.0
    L = 1000 / (2 * s0 - 100 / sb - sa)
    x, y = L * (1 / math.sqrt(109) - 1 / sb), L * (math.sqrt(109) - sa)
    close(st["vals"][-1], x * 109 + y)
    assert st["recenters"] == 0

    # 3. leaving the range triggers exactly one re-center at the first check outside it
    P = np.concatenate([np.full(30, 100.0), np.full(n - 30, 120.0)])
    st = lp.simulate(P, zero, zero, chk, rec, 0.10, 1.0, 0.0, net, 0.0, 1000.0)
    assert st["recenters"] == 1, st["recenters"]

    # 4. fees scale as 1/C and a full-range position earns value/(C x TVL) of the pool's fees
    P = np.full(n, 100.0)
    tvl, fee_per_step = 1e6, 10.0
    g = fee_per_step * 2 * np.sqrt(P) / tvl
    st1 = lp.simulate(P, g, zero, chk, rec, None, 1.0, 0.0, net, 0.0, 1000.0)
    st4 = lp.simulate(P, g, zero, chk, rec, None, 4.0, 0.0, net, 0.0, 1000.0)
    close(st1["fees_q"], 1000 / tvl * fee_per_step * (n - 1))
    close(st1["fees_q"] / st4["fees_q"], 4.0)

    # 5. a swap cost is charged on the amount swapped: starting all in quote, half is swapped (full range)
    st = lp.simulate(np.full(n, 100.0), zero, zero, chk, rec, None, 1.0, 10.0, net, 0.0, 1000.0)
    close(st["cost_q"], 10 / 1e4 * 500)
    print("selftest: all checks passed")


if __name__ == "__main__":
    main()
