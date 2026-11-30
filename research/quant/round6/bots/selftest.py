"""Checks of the simulators on made-up prices (no market data). Run: python -I selftest.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm  # noqa: E402


class Fake:
    def __init__(self, bars, tick=0.01):
        a = np.array(bars, dtype=float)
        self.o, self.h, self.l, self.c = (np.ascontiguousarray(a[:, k]) for k in range(4))
        self.tk = np.full(len(a), tick)


def close(a, b, tol=1e-9):
    assert abs(a - b) < tol * max(1, abs(b)), (a, b)


# 1. grid: lines 90..110 step 5, start 100 -> buys at 90, 95; coin for sells at 105, 110.
lv = np.array([90.0, 95, 100, 105, 110])
flat = [[100, 100, 100, 100]]
F = Fake(flat * 3)
out = cm.run_grid(F, 0, 3, lv, 0.0, 0.0)
close(out[0], 1000.0)  # no fees, no move: value unchanged
q = 1000.0 / (90 + 95 + 2 * 100)
# a touch of 105 does not fill; 105.01 does
F = Fake([[100, 105, 100, 105]])
out = cm.run_grid(F, 0, 1, lv, 0.0, 0.0)
assert out[2] == 0, out
F = Fake([[100, 105.01, 100, 105.01]])
out = cm.run_grid(F, 0, 1, lv, 0.0, 0.0)
assert out[2] == 1, out
# five cycles 100 -> 105.01 -> 99.99: each sells q at 105 and buys q back at 100 -> +5q a cycle
bars = []
for _ in range(5):
    bars += [[100, 105.01, 100, 105.01], [105.01, 105.01, 99.99, 99.99]]
F = Fake(bars)
out = cm.run_grid(F, 0, len(bars), lv, 0.0, 0.0)
close(out[0], 1000 + 5 * 5 * q - 2 * q * (100 - 99.99))  # 2q coins valued at 99.99 at the end
assert out[2] == 10
# the same cycles inside one bar each (green bar: open -> low -> high -> close)
F = Fake([[100, 105.01, 99.99, 100]] * 5)
out = cm.run_grid(F, 0, 5, lv, 0.0, 0.0)
# bar 1: low first: buy at 95? no (99.99 > 95.01). high: sell 105. close 100: no buy (needs 99.99). bar 2: low 99.99
# buys at 100, high sells at 105 ... => 5 sells, 4 buys
assert out[7] == 5 and out[2] == 9, out
# fees: one round trip with 0.1% each way
F = Fake([[100, 105.01, 100, 105.01], [105.01, 105.01, 99.99, 100]])
o0 = cm.run_grid(F, 0, 2, lv, 0.0, 0.0)
o1 = cm.run_grid(F, 0, 2, lv, 0.001, 0.001)
assert o1[0] < o0[0] and o1[1] > 0
# below the range: everything in coin; above: everything in cash
F = Fake([[100, 100, 80, 80]])
out = cm.run_grid(F, 0, 1, lv, 0.0, 0.0)
close(out[6], 4 * q)
F = Fake([[100, 120, 100, 120]])
out = cm.run_grid(F, 0, 1, lv, 0.0, 0.0)
close(out[6], 0.0)
assert out[3] == 1  # out of range at the close

# 2. infinity grid: value held in coin stays V at each line
F = Fake([[100, 100, 100, 100]])
out = cm.run_inf(F, 0, 1, 0.01, 0.9, 0.0, 0.0)
V = out[5]
nd = int(np.floor(np.log(1 / 0.9) / np.log(1.01) + 1e-9))
close(V, 1000 / (1 + nd * 0.01 / 1.01))
F = Fake([[100, 102.03, 100, 102.03]])  # crosses 101 and 102.01 -> two sells
out = cm.run_inf(F, 0, 1, 0.01, 0.9, 0.0, 0.0)
assert out[2] == 2, out
close(out[7] * 100 * 1.01 ** 2, V)
F = Fake([[100, 100, 50, 50]])  # far below the floor: buys stop at the lowest line
out = cm.run_inf(F, 0, 1, 0.01, 0.9, 0.0, 0.0)
assert out[2] == nd
assert out[0] > 0

# 3. DCA bot: base 100, safety orders at 99, 98, ... sizes x2; take profit 1.5% over the average
F = Fake([[100, 100, 100, 100], [100, 100, 97.5, 97.5], [97.5, 101, 97.5, 101]])
out = cm.run_dca(F, 0, 3, 0.01, 2.0, 0.015, 6, 0.0, 0.0)
unit = 1000 / (1 + sum(2.0 ** k for k in range(6)))
coins = unit / 100 + unit / 99 + 2 * unit / 98
cost = unit * 4
avg = cost / coins
tpp = avg * 1.015
assert out[9] == 2 and out[3] == 1, out
if out[3] == 1:
    close(out[0], 1000 + coins * tpp - cost)
# a crash fills all 6 and leaves a bag
F = Fake([[100, 100, 100, 100], [100, 100, 50, 50]])
out = cm.run_dca(F, 0, 2, 0.01, 2.0, 0.015, 6, 0.0, 0.0)
assert out[9] == 6 and out[6] == 1 and out[5] < -400, out

# 4. block bootstrap: a clearly positive series gets a small P, a zero-mean one does not
rng = np.random.default_rng(1)
assert cm.block_boot_p(rng.normal(1, 1, 100), n=2000) < 0.01
assert cm.block_boot_p(rng.normal(0, 1, 100) - 0.0, n=2000) > 0.01
print("selftest ok")
