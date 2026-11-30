"""Mechanics check on made-up data (no downloads): timing of decisions, switching, the gap rule, costs, bootstrap.

Usage: .venv/bin/python -I research/quant/round8/lendrotate/selftest.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
from common import DAYS, Market, block_bootstrap_p, mondays, simulate  # noqa: E402


def pool(rate: pd.Series, tvl: float = 50e6) -> pd.DataFrame:
    df = pd.DataFrame(index=DAYS)
    df["base_raw"] = rate.reindex(DAYS)
    df["reward"] = 0.0
    df["tvl"] = tvl
    df["pps"] = np.nan
    df["has_row"] = True
    df["bad"] = False
    df["live"] = True
    df["base_f3"] = df["base_raw"]
    df["base_earn"] = df["base_raw"]
    df["tvl_f3"] = tvl
    df["rew_f3"] = 0.0
    df["rew_earn"] = 0.0
    return df


def main() -> None:
    common.GROUPS["test"] = {"pools": ["a", "b"], "stay": "a", "chain": "solana", "floor": 5e6, "unit": "SOL"}
    a = pd.Series(5.0, index=DAYS)
    b = pd.Series(3.0, index=DAYS)
    jump = pd.Timestamp("2025-01-08")            # a Wednesday: B pays 10% from then on
    b[b.index >= jump] = 10.0
    m = Market("test", {"a": pool(a), "b": pool(b)}, pd.Series(100.0, index=DAYS), pd.Series(np.nan, index=DAYS),
               None)
    weeks = mondays(pd.Timestamp("2024-12-30"), pd.Timestamp("2025-02-02"))
    r = simulate(m, weeks, 10.0, "rotate")
    # trailing mean of B on Mon Jan 13 covers Jan 6-12: 2 days at 3, 5 at 10 = 8 > 5 -> switch on Jan 13
    assert [s["monday"] for s in r.switches] == [pd.Timestamp("2025-01-13")], r.switches
    assert r.held[:2] == ["a", "a"] and r.held[2:] == ["b"] * 3, r.held
    # value check: 2 weeks at 5%, 3 weeks at 10%, minus enter + one switch + exit (0.002 SOL)
    want = (10 - 0.0005) * (1.05 ** (14 / 365))
    want = (want - 0.001) * (1.10 ** (21 / 365)) - 0.0005
    assert abs(r.value_end - want) < 1e-12, (r.value_end, want)
    # the gap rule: with X = 3.5 the switch waits until the trailing gap exceeds 3.5 points (Jan 13: 8 - 5 = 3 no;
    # Jan 20: 10 - 5 = 5 yes)
    r2 = simulate(m, weeks, 10.0, "rotate", x=3.5)
    assert [s["monday"] for s in r2.switches] == [pd.Timestamp("2025-01-20")], r2.switches
    # no rate row dated on or after the Monday is used for that Monday's decision
    tr = m.trailing(pd.Timestamp("2025-01-13"))
    assert abs(tr["b"][0] - (2 * 3 + 5 * 10) / 7) < 1e-12
    # floor: B below the floor is never chosen
    m2 = Market("test", {"a": pool(a), "b": pool(b, tvl=1e6)}, m.sol_px, m.eth_px, None)
    assert not simulate(m2, weeks, 10.0, "rotate").switches
    # stay and split
    s = simulate(m, weeks, 10.0, "stay")
    assert set(s.held) == {"a"} and not s.switches
    sp = simulate(m, weeks, 10.0, "split", split=["a", "b"])
    assert sp.held == ["split"] * 5 and abs(sp.costs - 2 * 0.0005 - 2 * 0.0005) < 1e-12
    # bootstrap: a clear positive difference gives a small P, noise around zero does not
    rng = np.random.default_rng(1)
    assert block_bootstrap_p(0.001 + 0.0001 * rng.standard_normal(104)) < 0.001
    assert block_bootstrap_p(0.001 * rng.standard_normal(104)) > 0.01
    print("selftest: ok")


if __name__ == "__main__":
    main()
