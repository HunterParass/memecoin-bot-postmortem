"""Checks of the engine, the random null and the bootstrap on made-up numbers (no market data).

  python -I selftest.py        prints each check and writes selftest.json

1-4: hand-checkable toy cases. 5: false alarms of the block bootstrap with overlapping 7-day holds: a made-up
market with no predictability at all (a common factor plus fat-tailed coin noise), the bottom decile by past 7-day
return against a random portfolio of the same size; the share of P < 0.01 should be about 1%.
"""
import json
import sys

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE  # noqa: E402
from engine import block_bootstrap, run_long, run_longshort, run_random_long, swaps_of  # noqa: E402


def close(a, b, tol=1e-10):
    return bool(abs(a - b) < tol)


def main():
    res = {}
    # 1. one coin held, H = 1: log return = coin's log return, minus the first buy at 0.2%
    R = np.array([[0.10, 0.0, -0.05], [-0.20, 0.0, 0.05], [0.05, 0.0, 0.0]])
    tr = np.ones_like(R, bool)
    cost = np.full_like(R, 0.002)
    out = run_long(lambda t: np.array([True, False, False]), 1, R, tr, cost, cost, 0, 3)
    want = np.log(0.998 * 1.10 * 0.80 * 1.05)
    res["1_one_coin"] = close(out["log"].sum(), want)
    # 2. H = 2, coin 0 then coin 2 from day 1: cohort 0 formed at t0 (coin 0), cohort 1 also at t0 (coin 0);
    #    at t = 1 cohort 1 switches to coin 2 (sell 0, buy 2); at t = 2 cohort 0 switches.
    sel2 = {0: [True, False, False], 1: [False, False, True], 2: [False, False, True]}
    out = run_long(lambda t: np.array(sel2[t]), 2, R, tr, cost * 0, cost * 0, 0, 3)
    e = [0.5, 0.5]  # cohort values
    e = [x * 1.10 for x in e]  # day 0: both in coin 0
    e[1] = e[1] * 1.05  # day 1: cohort 1 in coin 2 (+5%), cohort 0 still coin 0 (-20%)
    e[0] = e[0] * 0.80
    e = [x * 1.0 for x in e]  # day 2: both in coin 2 (0%)
    res["2_overlap"] = close(out["log"].sum(), np.log(sum(e)))
    # 3. long-short: long coin 0, short coin 2, funding +0.1% on coin 2 (shorts receive), no costs
    F = np.zeros_like(R)
    F[:, 2] = 0.001
    o = run_longshort(lambda t: np.array([True, False, False]), lambda t: np.array([False, False, True]), 1,
                      R, F, tr, cost * 0, cost * 0, 0, 1)
    want = np.log(1 + 0.5 * 0.10 - 0.5 * (-0.05) + 0.5 * 0.001)
    res["3_longshort_day"] = close(o["log"][0, 0], want)
    # 4. identical coins: random portfolios equal the strategy
    R4 = np.tile(np.array([[0.01], [-0.02], [0.03], [0.0]]), (1, 5))
    tr4 = np.ones_like(R4, bool)
    c4 = np.full_like(R4, 0.001)
    sel4 = lambda t: np.arange(5) < 2  # noqa: E731
    s = run_long(sel4, 2, R4, tr4, c4, c4, 0, 4)
    sw = swaps_of(sel4, 2, 0, 4)
    rnd = run_random_long(sw, lambda t: np.ones(5, bool), 2, R4, tr4, c4, c4, 0, 4, S=20, seed=1)
    res["4_random_equals_when_identical"] = bool(np.allclose(rnd.sum(1), s["log"].sum(), atol=1e-3))
    # 5. bootstrap false alarms with overlapping 7-day holds and no predictability
    rng = np.random.default_rng(7)
    ps = []
    reps, days, n = 400, 1100, 60
    for k in range(reps):
        mkt = rng.standard_t(3, size=days) * 0.02
        idio = rng.standard_t(3, size=(days, n)) * 0.04
        Rk = np.clip(mkt[:, None] + idio, -0.9, 3.0)
        logp = np.cumsum(np.log1p(Rk), axis=0)
        trk = np.ones_like(Rk, bool)
        ck = np.zeros_like(Rk)

        def sel(t, logp=logp):
            if t < 7:
                return np.arange(n) < 6
            past = logp[t - 1] - logp[t - 8]
            return past <= np.sort(past)[5]
        st = run_long(sel, 7, Rk, trk, ck, ck, 8, days)
        swk = swaps_of(sel, 7, 8, days)
        rr = run_random_long(swk, lambda t: np.ones(n, bool), 7, Rk, trk, ck, ck, 8, days, S=1, seed=k)
        p, _, _ = block_bootstrap(st["log"] - rr[0], B=2000, seed=k)
        ps.append(p)
    ps = np.array(ps)
    res["5_false_alarm_rate_p<0.01"] = float(np.mean(ps < 0.01))
    res["5_false_alarm_rate_p<0.05"] = float(np.mean(ps < 0.05))
    res["5_reps"] = reps
    for k, v in res.items():
        print(k, v)
    ok = all(v for k, v in res.items() if not k.startswith("5_"))
    res["toy_checks_pass"] = bool(ok)
    (HERE / "selftest.json").write_text(json.dumps(res, indent=1))
    print("toy checks pass:", ok)


if __name__ == "__main__":
    main()
