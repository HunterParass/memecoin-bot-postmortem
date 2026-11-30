"""Self-tests on synthetic data (no downloads needed): indicators, next-open timing, costs, the CME fill logic, the
random placement and the bootstrap. Usage: python -I selftest.py   (prints "all ok")
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

rng = np.random.default_rng(0)

# 1. Indicators against independent pandas versions
x = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 400)))
ch = pd.Series(np.diff(x))
g, lo = ch.clip(lower=0), (-ch).clip(lower=0)
ag = pd.concat([pd.Series([g[:14].mean()]), g[14:]]).reset_index(drop=True).ewm(alpha=1 / 14, adjust=False).mean()
al = pd.concat([pd.Series([lo[:14].mean()]), lo[14:]]).reset_index(drop=True).ewm(alpha=1 / 14, adjust=False).mean()
ref = (100 - 100 / (1 + ag / al)).to_numpy()
mine = C.rsi_wilder(x)[14:]
assert np.allclose(mine, ref, atol=1e-9), "rsi"
assert np.isnan(C.rsi_wilder(x)[:14]).all()
assert C.rsi_wilder(np.arange(1, 40.0))[-1] == 100.0
m, s = C.macd(x)
pm = pd.Series(x).ewm(span=12, adjust=False).mean() - pd.Series(x).ewm(span=26, adjust=False).mean()
assert np.allclose(m, pm) and np.allclose(s, pm.ewm(span=9, adjust=False).mean()), "macd"
lb, mid, ub = C.bollinger(x)
w = x[100:120]
assert np.isclose(mid[119], w.mean()) and np.isclose(lb[119], w.mean() - 2 * w.std()), "bollinger"

# 2. Next-open timing and costs: a flat market with one dip that pushes RSI below 30
n = 120
close = np.full(n, 100.0)
close[60:66] = [97, 94, 91, 88, 85, 82]
close[66:] = 82.0
close[90:] = 100.0
df = pd.DataFrame({"open": np.r_[close[0], close[:-1]], "high": close, "low": close, "close": close,
                   "div": 0.0, "rf": 0.0}, index=pd.date_range("2020-01-01", periods=n, freq="D"))
df = C.add_indicators(df, "BTC")
k = int(np.argmax(df["rsi"].to_numpy() < 30))
tr = C.rule_trades(df, "RSI", 20, n - 1)
assert tr[0][0] == 2 * (k + 1), "buy at the next open after the signal"
trc = C.rule_trades(df, "RSI", 20, n - 1, execution="close")
assert trc[0][0] == 2 * k + 1, "same-close sensitivity buys at the signal close"
I, K = C.grid(df)
flat = pd.DataFrame({"open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0, "div": 0.0, "rf": 0.0},
                    index=pd.date_range("2020-01-01", periods=10, freq="D"))
If, Kf = C.grid(flat)
eq = C.evaluate(If, Kf, [(4, 10)], 0.0015, 0, 19)
assert np.isclose(eq[-1], (1 - 0.0015) ** 2), "round trip costs"
eq = C.evaluate(If, Kf, [(4, None)], 0.0015, 0, 19)
assert np.isclose(eq[-1], 1 - 0.0015), "open trade pays the entry cost only"

# 3. The rule's own total equals the evaluator's; dividends and cash are counted
d2 = pd.DataFrame({"open": 100 + rng.normal(0, 1, 300).cumsum(), "div": 0.0, "rf": 0.0001},
                  index=pd.bdate_range("2010-01-01", periods=300))
d2["close"] = d2["open"] * np.exp(rng.normal(0, 0.01, 300))
d2.loc[d2.index[50], "div"] = 1.0
d2["high"], d2["low"] = d2[["open", "close"]].max(axis=1), d2[["open", "close"]].min(axis=1)
I2, K2 = C.grid(d2)
trades = [(2 * 10, 2 * 60), (2 * 100, 2 * 101), (2 * 250, None)]
p0, p1 = 2 * 5, 2 * 299 + 1
eq = C.evaluate(I2, K2, trades, 0.0003, p0, p1)
lo2 = np.log(np.concatenate([I2[p0:p1 + 1:2], [I2[p1]]]))
lk2 = np.log(np.concatenate([K2[p0:p1 + 1:2], [K2[p1]]]))
days = (p1 + 1 - p0) // 2
spells = [((a - p0) // 2, days if b is None else (b - p0) // 2) for a, b in trades]
tot = (lk2[days] - lk2[0]) + sum((lo2[u] - lo2[s]) - (lk2[u] - lk2[s]) for s, u in spells) + 5 * np.log1p(-0.0003)
assert np.isclose(np.expm1(tot), eq[-1] - 1), "rule total vs evaluator"
withdiv = C.evaluate(I2, K2, [(2 * 49, 2 * 52)], 0.0, p0, p1)[-1]
d3 = d2.copy()
d3["div"] = 0.0
I3, K3 = C.grid(d3)
assert withdiv > C.evaluate(I3, K3, [(2 * 49, 2 * 52)], 0.0, p0, p1)[-1], "dividend counted while held"

# 4. Random placement keeps the count, the lengths and time in market; no overlaps; inside [0, T]
st, Lp, sg = C.random_placements(500, [10, 3, 40, 1], nrand=2000, seed=5, signs=[1, -1, 1, -1])
en = st + Lp
assert (np.sort(Lp, axis=1) == np.array([1, 3, 10, 40])).all()
assert (st[:, 1:] > en[:, :-1]).all() and (st >= 0).all() and (en <= 500).all()
assert set(map(tuple, np.stack([Lp.ravel(), sg.ravel()], 1))) == {(10, 1), (3, -1), (40, 1), (1, -1)}
assert en[:, -1].max() == 500 or en[:, -1].max() > 480        # the last spell can reach the end

# 5. Bootstrap: identical series give a large P; a clearly better one a small P
w = rng.normal(0.002, 0.03, 300)
_, p_same, _, ps_same = C.block_bootstrap(w, w)
assert p_same > 0.4 and ps_same > 0.4
_, p_better, _, ps_better = C.block_bootstrap(w + 0.01, w)
assert p_better < 0.01 and ps_better < 0.01

# 6. The CME rule: a long fill, a short time stop, the weekend times in Chicago (daylight saving followed)
hrs = pd.date_range("2024-03-01 00:00", "2024-03-20 00:00", freq="h", tz="UTC")
px = pd.Series(100.0, index=hrs)
h = pd.DataFrame({"open": px, "high": px, "low": px, "close": px})
we = C.cme_weekends(h, "2024-03-01", "2024-03-10")
assert [w_["friday"] for w_ in we] == ["2024-03-01", "2024-03-08"]
assert str(we[0]["tF"]) == "2024-03-01 21:00:00+00:00"            # CST: Friday 16:00 = 22:00 UTC, candle opens 21:00
assert str(we[0]["tS"]) == "2024-03-03 23:00:00+00:00"            # CST: Sunday 17:00 = 23:00 UTC
assert str(we[1]["tS"]) == "2024-03-10 22:00:00+00:00"            # CDT from Mar 10: Sunday 17:00 = 22:00 UTC
h.loc[we[0]["tS"]:, ["open", "high", "low", "close"]] = 98.0       # down gap: buy at 98, target 100
h.loc[we[0]["tS"] + pd.Timedelta(hours=5), "high"] = 100.5        # fill five hours later
we = C.cme_weekends(h, "2024-03-01", "2024-03-01")
t = C.cme_trades(h, we)
assert t[0]["side"] == 1 and t[0]["reason"] == "filled" and t[0]["hours"] == 6 and np.isclose(t[0]["exit"], 100)
assert np.isclose(t[0]["net"], (100 / 98) * (1 - C.CRYPTO_SIDE) ** 2 - 1)
h2 = h.copy()
h2.loc[:, ["open", "high", "low", "close"]] = 100.0
h2.loc[we[0]["tS"]:, ["open", "high", "low", "close"]] = 103.0     # up gap that never fills: short, time stop
t2 = C.cme_trades(h2, C.cme_weekends(h2, "2024-03-01", "2024-03-01"))
assert t2[0]["side"] == -1 and t2[0]["reason"] == "time" and np.isclose(t2[0]["gross"], 0.0)
assert str(h2.index[t2[0]["i_out"]]) == "2024-03-08 21:00:00+00:00"
eqd = C.cme_daily_equity(h, t, "2024-03-01", "2024-03-09")
assert np.isclose(eqd.iloc[-1], 1 + t[0]["net"])
print("all ok")
