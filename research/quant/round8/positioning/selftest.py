"""Checks of the engine on made-up numbers (no real data): lag, costs, funding sign, percentiles, shuffle, bootstrap."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E


def panel(n=800, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2021-01-01", periods=n, freq="D")
    px = 100 * np.exp(np.cumsum(rng.normal(0, 0.03, n)))
    return pd.DataFrame({"spot_close": px, "perp_close": px * 1.0005, "fund_day": 0.0003,
                         "oi_coin": 1000 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))}, index=idx)


def main():
    # 1. lag: crowded at the close of t moves the position on t+1..t+H only
    idx = pd.date_range("2022-01-01", periods=12, freq="D")
    cr = pd.Series(False, idx)
    cr.iloc[3] = True
    p1 = E.positions(cr, 1)
    assert list(p1.values) == [1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1], p1.values
    p3 = E.positions(cr, 3)
    assert list(p3.values) == [1, 1, 1, 1, 0, 0, 0, 1, 1, 1, 1, 1], p3.values
    late = E.positions(cr, 1, lag=1)
    assert list(late.values) == [1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1], late.values

    # 2. costs: flat prices, one exit and one re-entry cost 0.15% each (LO)
    pn = pd.DataFrame({"spot_close": 100.0, "perp_close": 100.0, "fund_day": 0.0}, index=idx)
    net, pos, costs, _ = E.rule_returns(pn, p1, "LO", idx[1], idx[-1])
    assert np.isclose((1 + net).prod(), (1 - 0.0015) ** 2), (1 + net).prod()
    assert np.isclose(costs.sum(), 0.003)

    # 3. funding sign (LS): +0.1% funding a day, flat price: long loses it, short earns it
    pn["fund_day"] = 0.001
    always_long = pd.Series(1, idx)
    always_short = pd.Series(0, idx)
    nl = E.rule_returns(pn, always_long, "LS", idx[1], idx[-1])[0]
    ns = E.rule_returns(pn, always_short, "LS", idx[1], idx[-1])[0]
    assert np.allclose(nl, -0.001) and np.allclose(ns, 0.001)
    # a flip long -> short costs 2 x 0.10%
    flip = pd.Series([1] * 6 + [0] * 6, idx)
    nf = E.rule_returns(pn.assign(fund_day=0.0), flip, "LS", idx[1], idx[-1])[0]
    assert np.isclose((1 + nf).prod(), 1 - 0.002), (1 + nf).prod()
    # LS price move: short gains when the perp falls
    pm = pn.assign(fund_day=0.0)
    pm.loc[idx[5]:, "perp_close"] = 90.0
    ns2 = E.rule_returns(pm, always_short, "LS", idx[1], idx[-1])[0]
    assert np.isclose(ns2.loc[idx[5]], 0.10)

    # 4. trailing percentile: reference = the previous 365 days only (today excluded); needs 180 values
    x = pd.Series(np.arange(500, dtype=float), pd.date_range("2020-01-01", periods=500, freq="D"))
    pct, cut = E.trailing_pct(x)
    assert np.isnan(pct.iloc[179]) and pct.iloc[180] == 1.0 and pct.iloc[499] == 1.0
    assert np.isclose(cut.iloc[499], np.quantile(np.arange(134, 499), 0.9))
    y = pd.Series(1.0, x.index)
    pcty, cuty = E.trailing_pct(y)
    assert pcty.iloc[300] == 0.5  # ties split evenly
    assert not ((y > cuty) & cuty.notna()).any()  # a flat series is never "crowded"

    # 5. shuffle keeps time in market, spell lengths and the number of switches
    rng = np.random.default_rng(0)
    path = np.array([1] * 10 + [0] * 3 + [1] * 20 + [0] * 7 + [1] * 5 + [0] * 1 + [1] * 4) > 0
    for _ in range(200):
        s = E.shuffle_path(path, rng)
        assert s.sum() == path.sum() and len(s) == len(path) and s[0] == path[0]
        assert np.abs(np.diff(s.astype(int))).sum() == np.abs(np.diff(path.astype(int))).sum()
        assert sorted(E.spells(s)[1]) == sorted(E.spells(path)[1])

    # 6. bootstrap: identical series -> P = 1; a large steady edge -> small P
    p = panel()
    r = p["spot_close"].pct_change().iloc[1:]
    pr, ps, _, _ = E.block_boot_p(r, r, B=2000)
    assert pr == 1.0 and ps == 1.0
    pr2, ps2, d, _ = E.block_boot_p(r + 0.01, r, B=2000)
    assert pr2 < 0.01 and d > 0, (pr2, d)

    # 7. ETF lag: a flow on trading day d first counts at the close of d+1 (so moves the position on d+2)
    days = pd.date_range("2023-01-01", periods=500, freq="D")
    tdays = days[days.day_of_week < 5]
    etf = pd.DataFrame({"total": 1.0}, index=tdays)
    big = tdays[300]
    etf.loc[big, "total"] = 1000.0
    pnl = pd.DataFrame({"spot_close": 1.0, "perp_close": 1.0, "fund_day": 0.0}, index=days)
    xx, pp, crowd = E.signal("ETF", {"H": 7}, pnl, etf)
    first = crowd[crowd].index[0]
    assert first == big + pd.Timedelta(days=1), (first, big)
    pos = E.positions(crowd, 1)
    assert pos.loc[big + pd.Timedelta(days=1)] == 1 and pos.loc[big + pd.Timedelta(days=2)] == 0

    # 8. OI crowded needs the price up over the same N days
    q = panel(900)
    q["oi_coin"] = 1000.0
    q.iloc[-1, q.columns.get_loc("oi_coin")] = 5000.0
    q.iloc[-1, q.columns.get_loc("spot_close")] = q["spot_close"].iloc[-2] * 0.9
    _, _, c1 = E.signal("OI", {"N": 1, "H": 1}, q)
    assert not c1.iloc[-1]
    q.iloc[-1, q.columns.get_loc("spot_close")] = q["spot_close"].iloc[-2] * 1.1
    _, _, c2 = E.signal("OI", {"N": 1, "H": 1}, q)
    assert c2.iloc[-1]

    # 9. random-timing P: a rule that is out exactly on the worst days beats almost every shuffle
    p = panel(400, seed=3)
    r = p["spot_close"].pct_change()
    worst = r.nsmallest(20).index
    normal = pd.Series(1, p.index)
    normal.loc[worst] = 0
    st, en = p.index[1], p.index[-1]
    pr = E.random_timing_p(p, normal.loc[st:en], "LO", st, en, B=1000)
    assert pr < 0.01, pr
    print("selftest: all checks passed")


if __name__ == "__main__":
    main()
