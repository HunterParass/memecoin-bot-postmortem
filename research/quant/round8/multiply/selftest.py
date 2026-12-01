"""Checks of sim.py on made-up data (no real data is read).

  python -I research/quant/round8/multiply/selftest.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
import sim  # noqa: E402


def series(days: int, stake: float, borrow: float, start: str = "2025-01-01") -> sim.Series:
    t = np.arange(days)
    V = 1.2 * (1 + stake) ** (t / 365)
    Ix = (1 + borrow) ** (t / 365)
    return sim.Series(pd.date_range(start, periods=days, freq="D"), V, Ix, V.copy(), V.copy())


def main() -> None:
    zero = sim.Costs(0, 0, 0, 0, 0)
    # 1. no costs, constant rates: equity = 30/V0 x V_T - 20 x I_T
    s = series(731, 0.08, 0.05)
    r = sim.run(s, 3.0, zero)
    want = 30 / s.V[0] * s.V[-1] - 20 * s.I[-1]
    assert abs(r.final - want) < 1e-9, (r.final, want)
    assert not r.liquidations and r.actions == 2
    # 2. costs: buy leg on the 20 SOL swapped in, sell leg on the debt at the end, flash and network fees
    c = sim.Costs(0.0005, 0.0012, 0.001, 1e-5, 0.001)
    r2 = sim.run(s, 3.0, c)
    N = (10 + 20 * (1 - c.buy)) / s.V[0] - c.net / s.V[0]
    D = 20 * (1 + c.flash) * s.I[-1]
    N -= D * (1 + c.flash) / (s.V[-1] * (1 - c.sell)) + c.net / s.V[-1]
    assert abs(r2.final - N * s.V[-1]) < 1e-9
    # 3. a borrow rate far above staking liquidates a 5x loop; the always-on loop re-opens the next day
    s3 = series(400, 0.07, 2.0)
    r3 = sim.run(s3, 5.0, zero)
    assert r3.liquidations, "expected a liquidation"
    first = pd.Timestamp(r3.liquidations[0]["day"])
    day = (first - s3.dates[0]).days
    ltv0 = 0.8
    # LTV grows like (I/V): it crosses 92% when ltv0 x (I_t/V_t x V0) > 0.92
    growth = s3.I / (s3.V / s3.V[0])
    assert growth[day - 1] * ltv0 <= sim.LT < growth[day] * ltv0 * 1.0000001
    # 4. the switch rule with a constant positive spread is always on; with a negative one, never on
    lead = 28
    s4 = series(400, 0.08, 0.05)
    on = sim.rule_schedule(s4, lead, 7, 0.0)
    assert all(on.values())
    off = sim.rule_schedule(series(400, 0.05, 0.08), lead, 7, 0.0)
    assert not any(off.values())
    # 5. random schedules keep the spells and never overlap
    sched = {i: f for i, f in enumerate([1, 1, 0, 0, 1, 0, 0, 0, 1, 1, 1, 0, 0])}
    sched = {k: bool(v) for k, v in sched.items()}
    for rs in sim.random_schedules(sched, 500, 1):
        assert sorted(sim.spells(rs)) == sorted(sim.spells(sched))
        assert sum(rs.values()) == sum(sched.values())
    # 6. weekly excess: holding JitoSOL itself (L = 1, no costs) gives zero excess every week
    s6 = series(120, 0.07, 0.05, start="2024-12-01")
    r6 = sim.run(s6, 1.0, zero)
    x = sim.weekly_excess(s6, r6, 0)
    assert np.allclose(x, 0) and len(x) >= 16
    # 7. bootstrap: zero-mean noise rarely passes, a clear positive mean always does
    rng = np.random.default_rng(0)
    ps = [sim.bootstrap_p(rng.normal(0, 1, 104), draws=2000, seed=i)["p_one_sided"] for i in range(50)]
    assert 0.2 < np.mean(ps) < 0.8, np.mean(ps)
    assert sim.bootstrap_p(rng.normal(0.5, 1, 104), draws=2000)["p_one_sided"] < 0.01
    print("selftest: all checks passed")


if __name__ == "__main__":
    main()
