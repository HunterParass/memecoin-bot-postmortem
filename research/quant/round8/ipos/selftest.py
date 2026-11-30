"""Synthetic self-test, run before scoring: the bootstrap must find a planted edge and must not find one where none
exists; the cost rule and the dividend arithmetic must give known answers.

Usage: python -I selftest.py   -> selftest.json
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json  # noqa: E402
from core import boot_p, side_cost  # noqa: E402


def fake(rng, mu, months=95, per=15, month_sd=0.10, own_sd=0.60, overlap=12):
    """Trades with a shared shock per month that also spills into the next `overlap` months (overlapping holds)."""
    shock = rng.normal(0, month_sd, months + overlap)
    mshock = np.convolve(shock, np.ones(overlap) / np.sqrt(overlap), "valid")[:months]
    m = np.repeat(np.arange(months), per)
    x = mu + mshock[m] + rng.normal(0, own_sd, len(m))
    return m, x


def main():
    rng = np.random.default_rng(1)
    out = {}
    for mu in (0.0, 0.15):
        ps = []
        for _ in range(200):
            m, x = fake(rng, mu)
            ps.append(boot_p(m, x, 0, 94, rng, B=1000, block=12)[1])
        ps = np.array(ps)
        out[f"planted_{mu}"] = {"share_P_below_0.01": float(np.mean(ps < 0.01)),
                                "share_P_below_0.05": float(np.mean(ps < 0.05)), "median_P": float(np.median(ps))}
    # calendar-time test (amendment 2): monthly excess returns, fat-tailed, 3-month blocks
    for mu in (0.0, 0.02):
        ps = []
        for _ in range(400):
            x = mu + 0.05 * rng.standard_t(4, 95) / np.sqrt(2)
            ps.append(boot_p(np.arange(95), x, 0, 94, rng, B=1000, block=3)[1])
        ps = np.array(ps)
        out[f"calendar_time_planted_{mu}"] = {"share_P_below_0.01": float(np.mean(ps < 0.01)),
                                              "share_P_below_0.05": float(np.mean(ps < 0.05))}
    # cost rule
    c = side_cost([5e9, 1e9, 1e8, np.nan, 5e9], [0.0, 0.0, 0.0, 0.0, 0.05])
    out["costs"] = c.tolist()
    assert np.allclose(c, [0.0015, 0.0025, 0.0035, 0.0035, 0.003])
    # dividend arithmetic: price flat at 100, one 2.00 payment -> +2%
    close = np.full(10, 100.0)
    g = np.ones(10)
    g[1:] = close[1:] / close[:-1]
    g[5] += 2.0 / close[4]
    assert abs(np.cumprod(g)[-1] - 1.02) < 1e-12
    out["dividend_check"] = "ok"
    # The per-trade P (plan) finds the planted edge but is too lenient with no edge when 12-month holds overlap
    # (about 8% of P values fall below 0.01): recorded, and the reason for amendment 2's calendar-time condition.
    out["per_trade_P_false_alarm_rate_at_0.01"] = out["planted_0.0"]["share_P_below_0.01"]
    ct0 = out["calendar_time_planted_0.0"]["share_P_below_0.01"]
    ok = (out["planted_0.15"]["share_P_below_0.01"] >= 0.5 and ct0 <= 0.025
          and out["calendar_time_planted_0.02"]["share_P_below_0.01"] >= 0.5)
    out["passed"] = bool(ok)
    dump_json(out, os.path.join(HERE, "selftest.json"))
    print(out)


if __name__ == "__main__":
    main()
