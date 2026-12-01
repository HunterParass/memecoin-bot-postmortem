"""Engine checks on made-up numbers (no market data). Usage: python -I -B selftest.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402


def close(a, b, tol=1e-12):
    assert abs(a - b) < tol, (a, b)


# one asset, +1% a month, 0.5% a side: the first month pays the purchase, later months nothing
r = E.simulate([({"A": 1.0}, {"A": 0.01}, {"A": 0.005}, set())] * 3)
close(r[0], 0.005)
close(r[1], 0.01)
# two assets: +10% and 0%; the second month rebalances back to 50/50
r = E.simulate([({"A": .5, "B": .5}, {"A": .10, "B": 0.0}, {"A": .01, "B": .01}, set())] * 2)
close(r[0], 0.05 - 0.01)
drift_a = 0.55 / 1.05
close(r[1], 0.05 - 0.01 * (abs(0.5 - drift_a) * 2))
# a forced exit inside the month: exit cost on the exited value, then cash (no cost to redeploy)
r = E.simulate([({"A": 1.0}, {"A": 0.10}, {"A": 0.01}, {"A"}), ({"B": 1.0}, {"B": 0.0}, {"B": 0.01}, set())])
close(r[0], 0.10 - 0.01 - 1.1 * 0.01)
close(r[1], -0.01)
# switching from A to B costs both sides
r = E.simulate([({"A": 1.0}, {"A": 0.0}, {"A": 0.01, "B": 0.02}, set()),
                ({"B": 1.0}, {"B": 0.0}, {"A": 0.01, "B": 0.02}, set())])
close(r[1], -(0.01 + 0.02))
# bootstrap: a strong positive series is significant, a zero-mean one is not
rng = np.random.default_rng(1)
assert E.boot_p_mean(0.05 + 0.02 * rng.standard_normal(30), draws=2000) < 0.01
p0 = E.boot_p_mean(0.02 * rng.standard_normal(30) - 0.0, draws=2000)
assert 0.02 < p0 < 0.98, p0
# slope: y = -0.5 x + noise
x = rng.uniform(-0.4, 0.2, 200)
rows = [(i // 5, f"T{i % 5}", xi, -0.5 * xi + 0.01 * rng.standard_normal()) for i, xi in enumerate(x)]
assert abs(E.slope(rows) + 0.5) < 0.02
assert E.boot_p_slope(rows, draws=500) < 0.01
assert E.rotation_share(rows, draws=300) < 0.02
# growth and worst fall
close(E.growth([0.1, -0.5]), 2000 * 1.1 * 0.5)
close(E.worst_fall([0.1, -0.5, 0.2]), -0.5)
print("selftest ok")
