"""Checks of common.py on made-up matches (no real data). Usage: python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def table(rows):
    """rows: (week, ftr, pin_close, max_close, avg_close) triples."""
    m = pd.DataFrame({"league": "E0", "season": "2021", "home": [f"h{i}" for i in range(len(rows))], "away": "a",
                      "date": pd.Timestamp("2021-01-04"), "week": [r[0] for r in rows], "ftr": [r[1] for r in rows]})
    for k, role in ((2, "pin"), (3, "max"), (4, "avg")):
        for j, o in enumerate(C.OUT):
            m[f"close_{role}_{o}"] = [r[k][j] for r in rows]
    return m


def main():
    pin = np.array([[2.0, 3.5, 4.0]])
    p = C.fair_probs(pin)
    assert abs(p.sum() - 1) < 1e-12 and p[0, 0] > p[0, 1] > p[0, 2]

    m = table([(1, "H", (2.0, 3.5, 4.0), (2.2, 3.5, 4.0), (1.95, 3.4, 3.9)),
               (1, "A", (2.0, 3.5, 4.0), (2.0, 3.5, 6.0), (1.95, 3.4, 3.9)),   # A edge > 25%: capped
               (2, "D", (2.0, 3.5, 4.0), (2.0, 3.5, 4.0), (1.95, 3.4, 3.9))])
    mask, edge = C.rule_pinnacle(m, "close", 0.02)
    assert mask[0, 0] and not mask[0, 1] and not mask[0, 2]
    assert abs(edge[0, 0] - (2.2 * p[0, 0] - 1)) < 1e-12
    assert not mask[1, 2] and edge[1, 2] > C.EDGE_CAP          # the price-error cap
    assert C.rule_pinnacle(m, "close", 0.02, cap=None)[0][1, 2]
    assert not mask[2].any()

    # Kaunitz: average 1.95 -> threshold 1/(1/1.95 - 0.05) = 2.160; best 2.2 qualifies
    k = C.rule_kaunitz(m, "close")
    assert k[0, 0] and not k[2].any()

    b = C.bets_from_mask(m, mask, C.triple(m, "close", "max"))
    assert len(b) == 1 and b["won"].iloc[0] and abs(b["profit"].iloc[0] - 1.2) < 1e-12

    # favourites: Pinnacle odds <= 2.0 -> every home side here
    f = C.rule_favourite(m, 2.0)
    assert f[:, 0].all() and not f[:, 1:].any()

    # bootstrap: steady winners give a small P, steady losers a large one
    wk = np.repeat(np.arange(100), 3)
    win = pd.DataFrame({"week": wk, "profit": 0.1 + 0.01 * np.sin(wk), "stake": 1.0})
    lose = win.assign(profit=-win["profit"])
    assert C.week_bootstrap(win)[1] < 0.001 and C.week_bootstrap(lose)[1] > 0.99

    # worst run and drawdown
    r = pd.DataFrame({"won": [True, False, False, False, True, False], "profit": [1, -1, -1, -1, 2, -1.0]})
    assert C.worst_losing_run(r) == 3 and abs(C.max_drawdown_units(r) - 3) < 1e-12

    # Kelly: p = 0.5 at odds 2.2 -> full Kelly (1.1 - 1)/1.2 = 0.0833, quarter = 0.0208
    assert abs(C.kelly_fraction(np.array(0.5), np.array(2.2)) - 0.25 * 0.1 / 1.2) < 1e-12
    assert C.kelly_fraction(np.array(0.4), np.array(2.2)) == 0

    # random null: if every outcome pays the same, the null equals it
    m2 = table([(w, "H", (2.0, 3.5, 4.0), (3.0, 3.0, 3.0), (3, 3, 3)) for w in range(30)])
    b2 = C.bets_from_mask(m2, np.ones((30, 3), bool) & (np.arange(3) == 0), C.triple(m2, "close", "max"))
    nl = C.random_null(m2, b2, C.triple(m2, "close", "max"), nnull=200)
    assert abs(nl.mean() - (3.0 * 1 / 3 - 1)) < 0.1
    print("selftest ok")


if __name__ == "__main__":
    main()
