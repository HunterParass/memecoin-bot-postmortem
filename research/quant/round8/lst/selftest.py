"""Checks of sim.py on made-up data (no real data): no discount, no trades; a planted 3% discount on mSOL for 10
hours is bought once and earns about 3% less the costs; the bootstrap gives a small P for a steady gain.

  python -I research/quant/round8/lst/selftest.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
import sim  # noqa: E402


def table(n=2000, plant=None):
    h = np.arange(n)
    npz = {"hours": h, "SOLUSD": 100 * (1 + 0.001 * np.sin(h))}   # calm: moves under 0.5% an hour
    start = {"JitoSOL": 1.2, "mSOL": 1.3, "jupSOL": 1.1, "bSOL": 1.25}
    for k, (v0, g) in {n: (v, 6e-6) for n, v in start.items()}.items():
        v = v0 * (1 + g) ** h
        p = v * (1 - 0.0005)
        if plant and k == plant[0]:
            p = p.copy()
            p[plant[1]:plant[1] + 10] = v[plant[1]:plant[1] + 10] * (1 - plant[2])
        npz[f"V_{k}"], npz[f"P_{k}"] = v, p
    return npz


def main() -> None:
    D = sim.Data(table(), 0, 2000)
    for v in (1, 2, 3):
        r = sim.run(D, v, 0.01)
        assert not r["trades"] and abs(r["total"]) < 1e-12, (v, r["total"])
    D = sim.Data(table(plant=("mSOL", 500, 0.03)), 0, 2000)
    r1 = sim.run(D, 1, 0.01)
    assert len(r1["trades"]) == 1 and r1["trades"][0]["e"] == 502, r1["trades"]
    exp = (1 / (1 - 0.03)) * (1 - 0.0005) * (1 - sim.C) ** 2 * (1 - 0.002) * (1 - sim.NET_RT) - 1
    got = r1["trades"][0]["r"]
    # the lock costs JitoSOL's growth over 60 hours (6e-6 an hour)
    assert abs(got - (exp + 1) / (1 + 6e-6) ** 60 + 1) < 1e-9, (got, exp)
    r2 = sim.run(D, 2, 0.01)
    assert len(r2["trades"]) == 1 and r2["trades"][0]["b"] == 511, r2["trades"]
    assert r2["total"] > 0.025, r2["total"]
    r3 = sim.run(D, 3, 0.01)
    assert r3["total"] > 0.025 and len(r3["trades"]) == 1, (r3["total"], r3["trades"])   # then holds mSOL
    assert sim.boot_p(np.full(52, 0.001) + np.random.default_rng(0).normal(0, 1e-4, 52)) < 0.01
    assert sim.boot_p(np.random.default_rng(1).normal(0, 1e-3, 52)) > 0.05
    print("selftest ok:", round(got * 1e4, 1), "bps on the planted trade (variant 1);",
          round(r2["total"] * 1e4, 1), "(2);", round(r3["total"] * 1e4, 1), "(3)")


if __name__ == "__main__":
    main()
