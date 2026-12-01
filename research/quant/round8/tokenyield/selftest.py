"""Self-test of the engine and the bar on made-up prices with no signal (no real data is read).

Each simulation: 40 tokens, 24 months of daily fat-tailed returns sharing a market factor, a "signal" drawn at random
each month, a rule holding the top 5. The rule is compared with the equal-weight basket and with the market (as BTC)
by the same block bootstrap. With no signal, P < 0.01 should happen in about 1% of simulations or fewer.

  python -I selftest.py [nsim]
"""
import json
import sys

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE  # noqa: E402
from engine import block_boot_mean_p, block_boot_sharpe_p, random_picks, run_portfolio, weekly_marks  # noqa: E402


def one(rng, ntok=40, nmonths=24, mdays=30):
    days = nmonths * mdays
    mkt = rng.standard_t(3, size=days) * 0.02
    beta = rng.uniform(0.8, 1.6, ntok)
    idio = rng.standard_t(3, size=(ntok, days)) * 0.035
    lr = beta[:, None] * mkt[None, :] + idio - 0.001
    price = np.exp(np.cumsum(lr, axis=1))
    price = np.concatenate([np.ones((ntok, 1)), price], axis=1)
    months = []
    for m in range(nmonths):
        r = m * mdays
        rel = {k: price[k, r + 1:r + mdays + 1] / price[k, r] for k in range(ntok)}
        months.append({"pool": list(range(ntok)), "rel": rel, "sold_at": {}, "ndays": mdays,
                       "slip": {k: 0.0025 for k in range(ntok)}, "slip_end": {k: 0.0025 for k in range(ntok)}})
    picks = [rng.permutation(ntok)[:5].tolist() for _ in months]
    vals, _, _ = run_portfolio(months, picks)
    bvals, _, _ = run_portfolio(months, [list(range(ntok))] * nmonths)
    mk = np.concatenate([[1.0], np.exp(np.cumsum(mkt))])
    wk, bwk, mwk = (weekly_marks(x) for x in (vals, bvals, mk))
    lr_r, lr_b, lr_m = (np.diff(np.log(x)) for x in (wk, bwk, mwk))
    sr_r, sr_b = np.diff(wk) / wk[:-1], np.diff(bwk) / bwk[:-1]
    p_b = block_boot_mean_p(lr_r - lr_b, nboot=2000, seed=int(rng.integers(1e9)))[0]
    p_m = block_boot_mean_p(lr_r - lr_m, nboot=2000, seed=int(rng.integers(1e9)))[0]
    p_s = block_boot_sharpe_p(sr_r, sr_b, nboot=2000, seed=int(rng.integers(1e9)))[0]
    ends = [run_portfolio(months, random_picks(months, picks, rng))[0][-1] for _ in range(100)]
    unc = float(np.mean(np.array(ends) >= vals[-1]))
    return p_b, p_m, p_s, unc


def main():
    nsim = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    rng = np.random.default_rng(7)
    res = np.array([one(rng) for _ in range(nsim)])
    out = {"nsim": nsim,
           "false_alarm_vs_basket_return_p<0.01": float(np.mean(res[:, 0] < 0.01)),
           "false_alarm_vs_market_return_p<0.01": float(np.mean(res[:, 1] < 0.01)),
           "false_alarm_vs_basket_sharpe_p<0.01": float(np.mean(res[:, 2] < 0.01)),
           "false_alarm_vs_basket_return_p<0.05": float(np.mean(res[:, 0] < 0.05)),
           "uncentred_random_share<0.01": float(np.mean(res[:, 3] < 0.01)),
           "uncentred_random_share_mean": float(np.mean(res[:, 3]))}
    (HERE / "selftest.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
