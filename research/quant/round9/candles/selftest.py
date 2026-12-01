"""Self-tests on hand-made candles and synthetic returns (no market data): python -I selftest.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import candles as K  # noqa: E402
import engine as E  # noqa: E402

FAILS = []


def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def prefix(trend):
    """15 bars: body 1, range 1.5 (mean body 1, mean range 1.5, so very short shadow < 0.15, near = 0.3)."""
    rows = []
    for j in range(15):
        if trend == "down":
            o, c = 100 - j, 99 - j
            rows.append((o, o + 0.25, c - 0.25, c))
        else:
            o, c = 100 + j, 101 + j
            rows.append((o, c + 0.25, o - 0.25, c))
    return rows


def fires(trend, bars, pattern, crypto=True, strict=False):
    rows = prefix(trend) + bars
    o, h, l, c = (np.array(x, float) for x in zip(*rows))
    s = K.signals(o, h, l, c, crypto=crypto, strict=strict)
    return bool(s[pattern][-1])


# (O, H, L, C) after a downtrend whose last bar is O 86, H 86.25, L 84.75, C 85
LONG_BLACK = (85, 85.1, 82.9, 83)
cases_bull = {
    "hammer": [(85, 85.05, 84.0, 84.8)],
    "inverted_hammer": [(85, 85.8, 84.75, 84.8)],
    "bull_engulfing": [(85, 86.6, 84.9, 86.5)],
    "piercing": [LONG_BLACK, (83, 84.3, 82.95, 84.2)],
    "morning_star": [LONG_BLACK, (83, 83.05, 82.6, 82.8), (82.8, 84.1, 82.75, 84.0)],
    "three_white_soldiers": [(85, 86.05, 84.9, 86), (86, 87.15, 85.95, 87.1), (87.1, 88.35, 87.05, 88.3)],
    "bull_harami": [LONG_BLACK, (83, 83.6, 82.95, 83.5)],
    "doji_after_fall": [(85, 85.5, 84.5, 85.01)],
}
# after an uptrend whose last bar is O 114, H 115.25, L 113.75, C 115
LONG_WHITE = (115, 117.1, 114.9, 117)
cases_bear = {
    "hanging_man": [(115, 115.25, 114.0, 115.2)],
    "shooting_star": [(115, 116.0, 114.99, 115.2)],
    "bear_engulfing": [(115, 115.1, 113.7, 113.8)],
    "dark_cloud": [LONG_WHITE, (117, 117.05, 115.7, 115.8)],
    "evening_star": [LONG_WHITE, (117, 117.3, 116.95, 117.2), (117.2, 117.25, 115.9, 116)],
    "three_black_crows": [(115, 115.05, 113.95, 114), (114, 114.05, 112.95, 113), (113, 113.05, 111.95, 112)],
    "bear_harami": [LONG_WHITE, (117, 117.05, 116.5, 116.6)],
    "doji_after_rise": [(115, 115.5, 114.5, 115.01)],
}
for p, bars in cases_bull.items():
    check(f"{p} fires after a fall (crypto rules)", fires("down", bars, p))
    check(f"{p} does not fire after a rise", not fires("up", [(b[0] + 30, b[1] + 30, b[2] + 30, b[3] + 30)
                                                             for b in bars], p))
for p, bars in cases_bear.items():
    check(f"{p} fires after a rise (crypto rules)", fires("up", bars, p))
# the 24/7 change: these need a gap under TA-Lib's own rules
for p in ("inverted_hammer", "piercing", "morning_star"):
    check(f"{p}: strict TA-Lib rule does not fire without a gap", not fires("down", cases_bull[p], p, strict=True))
for p in ("shooting_star", "dark_cloud", "evening_star", "three_black_crows"):
    check(f"{p}: strict TA-Lib rule does not fire without a gap", not fires("up", cases_bear[p], p, strict=True))
# ... and do fire with a real gap (stock rules)
check("morning star with a gap (stock rules)",
      fires("down", [LONG_BLACK, (82.5, 82.55, 82.2, 82.3), (82.6, 84.1, 82.55, 84.0)], "morning_star", crypto=False))
check("piercing with a gap below the prior low (stock rules)",
      fires("down", [LONG_BLACK, (82.7, 84.3, 82.6, 84.2)], "piercing", crypto=False))
check("dark cloud with a gap above the prior high (stock rules)",
      fires("up", [LONG_WHITE, (117.3, 117.35, 115.7, 115.8)], "dark_cloud", crypto=False))
check("shooting star with a body gap (stock rules)",
      fires("up", [(115.3, 116.1, 115.29, 115.5)], "shooting_star", crypto=False))
# near misses
check("hammer with a long upper shadow: no", not fires("down", [(85, 85.4, 84.0, 84.8)], "hammer"))
check("engulfing that does not cover the prior body: no", not fires("down", [(85, 86.0, 84.9, 85.9)],
                                                                       "bull_engulfing"))
check("piercing closing below the midpoint: no", not fires("down", [LONG_BLACK, (83, 84.0, 82.95, 83.9)],
                                                             "piercing"))
check("morning star whose third candle closes too low: no",
      not fires("down", [LONG_BLACK, (83, 83.05, 82.6, 82.8), (82.8, 83.6, 82.75, 83.5)], "morning_star"))
check("three white soldiers with a long upper shadow: no",
      not fires("down", [(85, 86.05, 84.9, 86), (86, 87.6, 85.95, 87.1), (87.1, 88.35, 87.05, 88.3)],
                "three_white_soldiers"))
check("doji with a body of 0.5: no", not fires("down", [(85, 85.6, 84.5, 85.5)], "doji_after_fall"))
check("harami whose second body pokes out: no", not fires("down", [LONG_BLACK, (83, 85.3, 82.95, 85.2)],
                                                          "bull_harami"))

# EMA and averages
x = np.arange(1, 21, dtype=float)
e = K.ema(x, 10)
check("EMA seeded with the first 10 average", np.isnan(e[8]) and abs(e[9] - 5.5) < 1e-12)
check("EMA step", abs(e[10] - (2 / 11 * 11 + 9 / 11 * 5.5)) < 1e-12)
check("average of the previous bars excludes the bar itself", abs(K.avg_prev(x, 3)[5] - 4.0) < 1e-12)

# positions
net = np.array([0, 1, 0, 0, 0, 0, -1, 0, 0, 1, 0, -1, 0, 0], float)
pb = E.positions(net, "buy", 3)
check("buy: long for 3 bars after each bullish signal", list(pb) == [0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 1, 1, 1, 0])
ps = E.positions(net, "sell", 2)
check("sell: out for 2 bars after each bearish signal", list(ps) == [1, 1, 1, 1, 1, 1, 1, 0, 0, 1, 1, 1, 0, 0])
pboth = E.positions(net, "both", 3)
check("both: a bearish signal ends the hold early", list(pboth) == [0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 1, 1, 0, 0])
net2 = np.array([0, 1, 0, 1, 0, 0, 0, 0], float)
check("buy: a new signal extends the hold", list(E.positions(net2, "buy", 2)) == [0, 0, 1, 1, 1, 1, 0, 0])

# costs
a = {"oo": np.array([0.01, 0.02, 0.03, 0.04]), "cash": np.zeros(4)}
s = {"k0": 0, "k1": 3, "early": True}
r = E.slot_returns(a, s, np.array([0, 1, 1, 0.0]), 0.0015)
check("slot returns: entry and exit costs", np.allclose(r, [0, 0.02 - 0.0015, 0.03, -0.0015]))
r = E.slot_returns(a, s, np.array([0, 0, 1, 1.0]), 0.0015)
check("slot returns: a slot that ends early pays the exit", np.allclose(r, [0, 0, 0.03 - 0.0015, 0.04 - 0.0015]))

# random placement keeps counts, lengths, time in market; no overlap
rng = np.random.default_rng(1)
lens = np.array([3, 1, 5, 2])
st, L = E.placements(40, lens, 2000, rng)
ok = True
for i in range(2000):
    if sorted(L[i]) != sorted(lens) or st[i, 0] < 0 or st[i, -1] + L[i, -1] > 40:
        ok = False
    if np.any(st[i, 1:] < st[i, :-1] + L[i, :-1]):
        ok = False
check("placements: same lengths, inside the slot, no overlap", ok)
first = np.bincount(st[:, 0], minlength=40)
check("placements: the first start varies (uniform idle split)", (first > 0).sum() > 15)

# random_stats' episode arithmetic equals the bar-by-bar portfolio (all three rules), on a synthetic market
rng = np.random.default_rng(2)
for kind in ("crypto", "stocks"):
    assets = {}
    for nm in ("A", "B"):
        n = 300
        assets[nm] = {"t": np.arange(n, dtype=np.int64) * 86_400_000, "oo": rng.normal(0, 0.03, n),
                      "cash": np.full(n, 0.0002 if kind == "stocks" else 0.0)}
        assets[nm]["sig"] = {p: rng.random(n) < 0.04 for p in K.ALL}
    m = {"kind": kind, "tf": "1d", "assets": assets, "bar_ms": 86_400_000}
    sl = [{"asset": "A", "k0": 10, "k1": 250, "early": True}, {"asset": "B", "k0": 0, "k1": 299, "early": False},
          {"asset": "A", "k0": 260, "k1": 299, "early": False}]
    times, nlive = E.grid(m, sl)
    for rule in ("buy", "sell", "both"):
        pats = K.BULL if rule == "buy" else (K.BEAR if rule == "sell" else K.ALL)
        port, pos_all = E.run(m, sl, times, pats, rule, 3)
        tot, own = E.random_stats(m, sl, pos_all, rule, 50, rng)
        check(f"{kind}/{rule}: episode arithmetic = bar-by-bar portfolio", abs(own - port.sum()) < 1e-10)
        paths = E.random_portfolios(m, sl, times, pos_all, rule, 30, np.random.default_rng(5))
        tot2, _ = E.random_stats(m, sl, pos_all, rule, 30, np.random.default_rng(5))
        check(f"{kind}/{rule}: random paths = random sums (same draws)", np.allclose(paths.sum(axis=1), tot2))
    hold, _ = E.run(m, sl, times, [], "buy", 1, hold=True)
    check(f"{kind}: holding pays one entry per slot and the early exit",
          abs(hold.sum() - sum((s["w"] * assets[s["asset"]]["oo"][s["k0"]:s["k1"] + 1]).sum() for s in sl)
              + 0.0015 * (sl[0]["w"][0] + sl[0]["w"][-1] + sl[1]["w"][0] + sl[2]["w"][0])
              * (1 if kind == "crypto" else 0.2)) < 1e-10)

# bootstrap
rng = np.random.default_rng(3)
d0 = rng.normal(0, 0.01, 1000)
pc, pu, _ = E.block_bootstrap(d0 - d0.mean(), 20, 2000, rng)
check("bootstrap: zero mean gives a large P", pc > 0.3)
pc, pu, _ = E.block_bootstrap(d0 - d0.mean() + 0.003, 20, 2000, rng)
check("bootstrap: a clear positive mean gives a small P and a small uncentred share", pc < 0.01 and pu < 0.01)
# false-alarm rate of the bootstrap on autocorrelated noise with zero mean (5% level)
hits = 0
for i in range(200):
    e_ = rng.normal(0, 0.01, 1100)
    d = np.convolve(e_, np.ones(5) / 5, mode="valid")[:1000]
    d = d - d.mean() + rng.normal(0, 0.01 / np.sqrt(5 * 1000 / 5))  # a mean drawn from its own sampling spread
    hits += E.block_bootstrap(d, 20, 400, rng)[0] < 0.05
check(f"bootstrap: false alarms on zero-mean autocorrelated noise near 5% ({hits / 2:.1f}%)", hits / 200 < 0.12)

print("\n%d failures" % len(FAILS))
sys.exit(1 if FAILS else 0)
