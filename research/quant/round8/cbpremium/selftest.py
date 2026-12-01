"""Synthetic checks of the arithmetic (PLAN.md section 9): premium, lag, states, costs, funding, shuffle, bootstrap."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
from common import premium, usd_per_usdt  # noqa: E402

H = pd.Timedelta(hours=1)


def close(a, b, tol=1e-12):
    assert abs(a - b) < tol, (a, b)


def main():
    t = pd.date_range("2024-01-01", periods=6, freq="h", tz="UTC")
    # premium: C / (B x U) - 1; USDT at $1.01 removes a 1% raw gap
    c = pd.Series(101.0, index=t)
    b = pd.Series(100.0, index=t)
    close(premium(c, b, pd.Series(1.0, index=t)).iloc[0], 0.01)
    close(premium(c, b, pd.Series(1.01, index=t)).iloc[0], 0.0)
    # U: Coinbase first, then 1/USDCUSDT, then the last U within 6 hours
    cbu = pd.Series([1.001, np.nan, np.nan, np.nan, np.nan, np.nan], index=t)
    usdc = pd.Series([np.nan, 0.998, np.nan, np.nan, np.nan, np.nan], index=t)
    u, srcs = usd_per_usdt(cbu.dropna(), usdc.dropna(), t)
    close(u.iloc[0], 1.001)
    close(u.iloc[1], 1 / 0.998)
    close(u.iloc[2], 1 / 0.998)
    assert list(srcs[:3]) == ["cb", "usdc", "ffill"]
    # the lag: the state decided at h sets the position over h+1
    S = pd.Series([0.001, -0.001, np.nan, 0.002, -0.002, 0.0], index=t)
    st = E.threshold_state(S, 0.0, "spot")
    assert list(st) == [1, 0, 0, 1, 0, 0]
    pos = E.positions(st, t[1:], H)
    assert list(pos) == [1, 0, 0, 1, 0]
    stp = E.threshold_state(S, 0.0, "perp")
    assert list(stp) == [1, -1, -1, 1, -1, -1]
    # exit rule: out below -Y, back in above Z, keep in between; in by default
    S2 = pd.Series([0.0002, -0.0006, -0.0002, 0.0003, 0.0006, -0.0001], index=t)
    assert list(E.exit_state(S2, 0.0005, 0.0005)) == [1, 0, 0, 0, 1, 1]
    # signals: hourly mean of the last L hours (at least half present)
    p = pd.Series([1.0, 2.0, np.nan, 4.0, 5.0, 6.0], index=t)
    s = E.sig_hourly(p, 2, "level")
    close(s.iloc[1], 1.5)
    close(s.iloc[2], 2.0)
    close(s.iloc[3], 4.0)
    # costs: 0.1% a side on each switch
    net = E.strategy_returns([1, 1, 0], [0.1, 0.1, 0.1], 0.001)
    close(net[0], 0.999 * 1.1 - 1)
    close(net[1], 0.1)
    close(net[2], 0.999 - 1)
    # perp: a flip from long to short trades twice; a long pays positive funding, a short receives it
    net = E.strategy_returns([1, -1], [0.0, 0.0], 0.0005, f=[0.0001, 0.0001])
    close(net[0], 0.9995 * (1 - 0.0001) - 1)
    close(net[1], (1 - 0.001) * (1 + 0.0001) - 1)
    # funding at 08:00 belongs to the hour 07:00-08:00, and to the day that ends at 00:00
    fund = pd.Series([0.0001, 0.0002], index=pd.DatetimeIndex(["2024-01-01 08:00", "2024-01-02 00:00"], tz="UTC"))
    hrs = pd.date_range("2024-01-01 06:00", periods=3, freq="h", tz="UTC")
    assert list(E.funding_per_period(fund, hrs, H)) == [0.0, 0.0001, 0.0]
    days = pd.date_range("2024-01-01", periods=2, freq="D", tz="UTC")
    fd = E.funding_per_period(fund, days, pd.Timedelta(days=1))
    close(fd[0], 0.0003)
    close(fd[1], 0.0)
    # prices: a missing open takes the last open; at the end, the last close if the end's open is unknown
    o = pd.Series([10.0, np.nan, 12.0], index=t[:3]).dropna()
    cl = pd.Series([11.0, 11.5, 13.0], index=t[:3])
    pp = E.price_path(o, cl, t[0], t[3], H)
    assert list(pp) == [10.0, 10.0, 12.0, 13.0]
    # weekly compounding and holding's one buy
    w = E.weekly(np.full(14, 0.01), 7)
    close(w[0], 1.01 ** 7 - 1)
    close(E.hold_returns([0.0, 0.0])[0], -0.001)
    # spell shuffle keeps time in market, spell lengths and switches
    rng = np.random.default_rng(0)
    pos = np.array([1, 1, 0, 0, 0, 1, 0, 1, 1, 1, 0, 0], float)
    for _ in range(200):
        q = E.shuffle_positions(pos, rng)
        assert len(q) == len(pos) and q.sum() == pos.sum() and q[0] == pos[0]
        assert E.switches(q, 1.0) == E.switches(pos, 1.0)
        assert sorted(E.spells(q)[1].tolist()) == sorted(E.spells(pos)[1].tolist())
    posp = np.array([1, -1, -1, 1, 1, 1, -1], float)
    q = E.shuffle_positions(posp, rng)
    assert (q == 1).sum() == (posp == 1).sum() and (q == -1).sum() == (posp == -1).sum()
    # bootstrap: no edge -> large P; a big steady edge -> small P
    r = np.random.default_rng(1).normal(0.003, 0.03, 156)
    bp = E.boot_p(r, r, B=2000)
    assert bp["p_cagr"] > 0.5 and bp["p_sharpe"] > 0.5
    bp = E.boot_p(r + 0.01, r, B=2000)
    assert bp["p_cagr"] < 0.01 and bp["share_not_better_cagr"] == 0.0
    # the grids: k counts
    assert len(E.grid("V1")) == 36 and len(E.grid("V2")) == 24 and len(E.grid("V3")) == 48 and len(E.grid("V4")) == 18
    print("selftest: all checks passed")


if __name__ == "__main__":
    main()
