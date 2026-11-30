"""Checks of the scoring helpers on made-up numbers (no data): python -I selftest.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import common  # noqa: E402
import score  # noqa: E402


def main():
    # costs: a 50-cent sports buy that wins pays 1 / (0.515 x 1.02425) - 1
    assert abs(common.net_return(1, 0.5, 0.05, 5e6) - (1 / (0.515 * (1 + 0.05 * 0.485)) - 1)) < 1e-12
    assert common.net_return(0, 0.3, 0.01, 5e4) == -1
    assert abs(common.net_return(1, 0.5, 0.0, 5e6, fees=False) - (1 / 0.515 - 1)) < 1e-12
    # prices: first point at or after the target, within 10 minutes; last point at or before
    pts = [[100, 0.4], [160, 0.45], [220, 0.5]]
    assert score.mid_after(pts, 150) == (160, 0.45) and score.mid_after(pts, 221) is None
    assert score.mid_after([[1000, 0.4]], 300) is None and score.mid_before(pts, 200) == (160, 0.45)
    rng = np.random.default_rng(1)
    # bootstrap: a clearly positive series gets a small P, a zero-mean one does not
    wk = np.repeat(np.arange(50), 10)
    p, ci = score.boot(rng.normal(0.2, 1, 500), wk, rng, b=2000)
    assert p < 0.01 and ci[0] < 0.2 < ci[1], (p, ci)
    p, _ = score.boot(rng.normal(0.0, 1, 500) - 0.0, wk, rng, b=2000)
    assert p > 0.01
    # random-side null: copies that always pick the winner sit far above the flips
    recs = [{"cond": f"c{i}", "net": 0.9, "net_o": -1.0} for i in range(200)]
    m, pos = score.side_null(recs, rng, b=2000)
    assert abs(m - (-0.05)) < 0.02 and pos == 0.0, (m, pos)
    recs = [{"cond": "same", "net": 0.9, "net_o": -1.0} for _ in range(200)]  # one market: flips move together
    m, pos = score.side_null(recs, rng, b=2000)
    assert 0.4 < pos < 0.6, pos
    # account: $40 a copy, money back at the exit
    recs = [{"entry": i, "exit": i + 10, "net": 0.1} for i in range(100)]
    a = score.account(recs, 2000, 40)
    assert a["copies"] == 100 and abs(a["pnl"] - 400) < 1e-6 and a["max_locked"] <= 440, a
    a = score.account([{"entry": 0, "exit": 1e9, "net": 0.0}] * 60, 2000, 40)
    assert a["copies"] == 50 and a["skipped"] == 10, a
    print("selftest ok")


if __name__ == "__main__":
    main()
