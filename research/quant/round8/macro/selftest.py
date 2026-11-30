"""Self-tests on synthetic data: timing, spread conversion, Sahm indicator, costs, random placement, bootstrap.

Usage: python -I selftest.py   (prints "selftest ok")
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

P = lambda s: pd.Period(s, "M")  # noqa: E731


def test_bond_equivalent():
    assert abs(C.bond_equivalent(5.0) - 100 * 365 * 0.05 / (360 - 91 * 0.05)) < 1e-12
    assert C.bond_equivalent(5.0) > 5.0


def test_curve_out():
    sp = pd.Series(1.0, index=pd.period_range("1999-01", "2001-12", freq="M"))
    sp[P("2000-03"):P("2000-05")] = -0.2
    months = pd.period_range("1999-02", "2001-12", freq="M")
    out = C.curve_out(sp, months, 0, 0)
    assert list(out[out == True].index) == list(pd.period_range("2000-04", "2000-06", freq="M"))  # noqa: E712
    out = C.curve_out(sp, months, 0, 2)
    assert list(out[out == True].index) == list(pd.period_range("2000-04", "2000-08", freq="M"))  # noqa: E712
    out = C.curve_out(sp, months, 6, 0)
    assert not (out == True).any()  # noqa: E712
    out = C.curve_out(sp, months, 6, 6)
    assert list(out[out == True].index) == list(pd.period_range("2000-10", "2000-12", freq="M"))  # noqa: E712
    # no look-ahead: the flag for month m never changes when data after m-1 is altered
    sp2 = sp.copy()
    sp2[P("2000-06"):] = -1.0
    a = C.curve_out(sp, months, 0, 0)
    b = C.curve_out(sp2, months, 0, 0)
    assert (a[:P("2000-06")] == b[:P("2000-06")]).all()


def test_sahm():
    idx = pd.period_range("2000-01", "2001-05", freq="M")
    u = pd.Series(4.0, index=idx)
    u[-3:] = 4.5
    assert abs(C.sahm_value(u) - 0.5) < 1e-12
    assert np.isnan(C.sahm_value(u.iloc[:13]))  # needs 2 + 12 months before a value exists
    u2 = u.copy()
    u2[-2] = np.nan  # a never-published month: the average uses the months that exist
    assert abs(C.sahm_value(u2.dropna()) - 0.5) < 1e-12
    u3 = pd.Series(np.r_[np.full(10, 5.0), np.full(7, 4.0)], index=idx)
    assert abs(C.sahm_value(u3)) < 1e-12  # falling unemployment: 0
    assert C.growth_flag(pd.Series(np.r_[np.full(11, 4.0), 4.1], index=pd.period_range("2000-01", "2000-12", freq="M")), 12)
    assert not C.growth_flag(pd.Series(np.full(12, 4.0), index=pd.period_range("2000-01", "2000-12", freq="M")), 12)


def test_realtime_unemployment():
    months = pd.period_range("2024-01", "2026-06", freq="M")
    vints = [pd.Timestamp(y, mo, 15) for y in (2024, 2025, 2026) for mo in (2, 5, 8, 11)]
    df = pd.DataFrame(np.nan, index=months, columns=vints)
    for j, v in enumerate(vints):
        last = pd.Period(v, "M") - 1
        if v == pd.Timestamp(2025, 11, 15):
            last = P("2025-08")
        for m in months[months <= last]:
            if m == P("2025-10"):
                continue
            df.loc[m, v] = 4.0 + j / 100 + (m.month / 1000)  # each vintage a slightly different value
    # decision month 2024-09 (exec Sep 3): base = Aug 15 vintage (through Jul), Jul = m-2 -> nothing extra
    u = C.realtime_unemployment(df, pd.Timestamp("2024-09-03"), P("2024-09"))
    assert u.index[-1] == P("2024-07") and abs(u.iloc[-1] - df.loc[P("2024-07"), pd.Timestamp(2024, 8, 15)]) < 1e-12
    # decision month 2024-11 (exec Nov 1): base = Aug 15 vintage; Aug and Sep from the Nov 15 vintage
    u = C.realtime_unemployment(df, pd.Timestamp("2024-11-01"), P("2024-11"))
    assert u.index[-1] == P("2024-09")
    assert abs(u[P("2024-08")] - df.loc[P("2024-08"), pd.Timestamp(2024, 11, 15)]) < 1e-12
    assert abs(u[P("2024-06")] - df.loc[P("2024-06"), pd.Timestamp(2024, 8, 15)]) < 1e-12
    # the 2025 shutdown: Sep 2025 not known on Nov 3, 2025; Oct 2025 never
    u = C.realtime_unemployment(df, pd.Timestamp("2025-11-03"), P("2025-11"))
    assert u.index[-1] == P("2025-08")
    u = C.realtime_unemployment(df, pd.Timestamp("2025-12-01"), P("2025-12"))
    assert u.index[-1] == P("2025-09") and P("2025-10") not in u.index
    u = C.realtime_unemployment(df, pd.Timestamp("2026-01-02"), P("2026-01"))
    assert u.index[-1] == P("2025-11") and P("2025-10") not in u.index
    # revised: the last vintage, same months
    u = C.realtime_unemployment(df, pd.Timestamp("2024-11-01"), P("2024-11"), revised=True)
    assert abs(u[P("2024-06")] - df.loc[P("2024-06"), vints[-1]]) < 1e-12


def test_decision_months_and_trend():
    days = pd.bdate_range("2020-01-01", "2020-06-30")
    rng = np.random.default_rng(1)
    d = pd.DataFrame({"mkt": rng.normal(0, 0.01, len(days)), "rf": 0.0001}, index=days)
    dm = C.decision_months(d)
    m = P("2020-03")
    start, end = dm.loc[m, "exec_day"], dm.loc[m, "end_day"]
    assert start == pd.Timestamp("2020-03-02") and end == pd.Timestamp("2020-04-01")
    seg = d[(d.index > start) & (d.index <= end)]
    assert abs(dm.loc[m, "mkt"] - ((1 + seg.mkt).prod() - 1)) < 1e-12
    level = (1 + d.mkt).cumprod()
    assert abs(dm.loc[m, "level_prev"] - level[pd.Timestamp("2020-02-28")]) < 1e-12
    # the returns of the decision months chain to the whole span after the first execution day
    tot = (1 + dm.mkt).prod() - 1
    assert abs(tot - ((1 + d.mkt[d.index > dm.exec_day.iloc[0]]).prod() - 1)) < 1e-12
    t = C.trend_below(dm, 2)
    assert pd.isna(t.iloc[0]) and pd.isna(t.iloc[1])
    exp = dm.level_prev.iloc[2] < dm.level_prev.iloc[1:3].mean()
    assert bool(t.iloc[2]) == bool(exp)


def test_costs():
    r, n = C.run([False, True, True, False], np.array([0.1, 0.1, 0.1, 0.1]), np.array([0.0, 0.01, 0.01, 0.01]))
    assert n == 2
    assert np.allclose(r, [0.1, 1.01 * (1 - C.COST) - 1, 0.01, 1.1 * (1 - C.COST) - 1])
    rm = C.run_matrix(np.array([[False, True, True, False]]), np.array([0.1] * 4), np.array([0.0, 0.01, 0.01, 0.01]))
    assert np.allclose(rm[0], r)


def test_random_placements():
    rng = np.random.default_rng(2)
    for out in ([0] * 5 + [1] * 3 + [0] * 10 + [1] * 7 + [0] * 4,
                [1] * 4 + [0] * 20 + [1] * 2 + [0] * 3,
                [0] * 3 + [1] * 2 + [0] * 9 + [1] * 5,
                [1] * 3 + [0] * 3 + [1] * 1):
        out = np.array(out, dtype=bool)
        paths = C.random_placements(out, 500, rng)
        ref = sorted(ln for st, ln in C.spells(out) if st)
        for p in paths:
            assert p.sum() == out.sum()
            assert (p[1:] != p[:-1]).sum() == (out[1:] != out[:-1]).sum()
            assert sorted(ln for st, ln in C.spells(p) if st) == ref
            assert p[0] == out[0] and p[-1] == out[-1]
        assert len({p.tobytes() for p in paths}) > (20 if len(out) > 10 else 1)


def test_bootstrap():
    rng = np.random.default_rng(3)
    idx = C.block_indices(30, 200, 12, rng)
    assert idx.shape == (200, 30) and idx.min() >= 0 and idx.max() < 30
    # consecutive within a block, wrapping around
    assert ((np.diff(idx[:, :12], axis=1) % 30) == 1).all()
    # under no difference, the centred P is roughly uniform: mean near 0.5
    ps = []
    for k in range(40):
        a = rng.normal(0.01, 0.04, 240)
        b = a + rng.normal(0, 0.01, 240)
        d = C.mean_log(a) - C.mean_log(b)
        ii = C.block_indices(240, 400, 12, rng)
        ds = C.mean_log(a[ii]) - C.mean_log(b[ii])
        ps.append((1 + ((ds - d) >= d).sum()) / 401)
    assert 0.3 < np.mean(ps) < 0.7


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("selftest ok")
