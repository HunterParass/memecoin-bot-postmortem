"""The 16 candlestick signals of PLAN.md section 2: TA-Lib's rules with its default candle settings, the 10-bar EMA
trend context, and (crypto only) the 24/7 change to the gap conditions. Vectorized with numpy; bar i is the signal
bar (the pattern's last candle); every average uses the bars before the bar it judges, as TA-Lib does.
"""
import numpy as np

BULL = ["hammer", "inverted_hammer", "bull_engulfing", "piercing", "morning_star", "three_white_soldiers",
        "bull_harami", "doji_after_fall"]
BEAR = ["hanging_man", "shooting_star", "bear_engulfing", "dark_cloud", "evening_star", "three_black_crows",
        "bear_harami", "doji_after_rise"]
ALL = BULL + BEAR
DIRECTION = {**{p: 1 for p in BULL}, **{p: -1 for p in BEAR}}
# bars back from the signal bar to the bar where the prior trend is read (the bar before the first candle)
TREND_LAG = {"hammer": 1, "hanging_man": 1, "inverted_hammer": 1, "shooting_star": 1, "doji_after_fall": 1,
             "doji_after_rise": 1, "bull_engulfing": 2, "bear_engulfing": 2, "piercing": 2, "dark_cloud": 2,
             "bull_harami": 2, "bear_harami": 2, "morning_star": 3, "evening_star": 3, "three_white_soldiers": 3,
             "three_black_crows": 4}
NICE = {"hammer": "Hammer", "inverted_hammer": "Inverted hammer", "bull_engulfing": "Bullish engulfing",
        "piercing": "Piercing line", "morning_star": "Morning star", "three_white_soldiers": "Three white soldiers",
        "bull_harami": "Bullish harami", "doji_after_fall": "Doji after a fall", "hanging_man": "Hanging man",
        "shooting_star": "Shooting star", "bear_engulfing": "Bearish engulfing", "dark_cloud": "Dark cloud cover",
        "evening_star": "Evening star", "three_black_crows": "Three black crows", "bear_harami": "Bearish harami",
        "doji_after_rise": "Doji after a rise"}


def sh(x, k):
    """x shifted k bars later (sh(x, 1)[i] = x[i-1]); NaN (or False) where there is no earlier bar."""
    out = np.full_like(x, np.nan if x.dtype.kind == "f" else False)
    if k < len(x):
        out[k:] = x[:len(x) - k]
    return out


def avg_prev(x, n):
    """Mean of x over the n bars before each bar (NaN for the first n bars)."""
    c = np.concatenate([[0.0], np.cumsum(x)])
    out = np.full(len(x), np.nan)
    if len(x) > n:
        out[n:] = (c[n:-1] - c[:-1 - n]) / n
    return out


def ema(x, n=10):
    """EMA with weight 2/(n+1), seeded with the simple average of the first n values (NaN before)."""
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    a = 2.0 / (n + 1)
    v = float(np.mean(x[:n]))
    out[n - 1] = v
    for i in range(n, len(x)):
        v = a * x[i] + (1 - a) * v
        out[i] = v
    return out


def shapes(o, h, l, c, crypto, strict=False):
    """Boolean arrays for the 14 shapes (no trend yet). crypto=True applies the 24/7 change unless strict."""
    o, h, l, c = (np.asarray(v, float) for v in (o, h, l, c))
    relax = crypto and not strict
    B = np.abs(c - o)
    R = h - l
    top, bot = np.maximum(o, c), np.minimum(o, c)
    US, LS = h - top, bot - l
    white = c >= o
    black = ~white
    aB, aR, aR5 = avg_prev(B, 10), avg_prev(R, 10), avg_prev(R, 5)
    with np.errstate(invalid="ignore"):
        short_b = B < aB
        short_le = B <= aB
        long_b = B > aB
        vshort = 0.1 * aR
        near, far = 0.2 * aR5, 0.6 * aR5
        o1, c1, h1, l1, B1 = sh(o, 1), sh(c, 1), sh(h, 1), sh(l, 1), sh(B, 1)
        o2, c2, B2 = sh(o, 2), sh(c, 2), sh(B, 2)
        top1, bot1, top2, bot2 = sh(top, 1), sh(bot, 1), sh(top, 2), sh(bot, 2)
        w1, w2, w3 = sh(white, 1), sh(white, 2), sh(white, 3)
        b1, b2 = sh(black, 1), sh(black, 2)
        lt = np.less_equal if relax else np.less
        gt = np.greater_equal if relax else np.greater
        s = {}
        hammer_shape = short_b & (LS > B) & (US < vshort)
        s["hammer"] = hammer_shape & (bot <= l1 + sh(near, 1))
        s["hanging_man"] = hammer_shape & (bot >= h1 - sh(near, 1))
        star_shape = short_b & (US > B) & (LS < vshort)
        s["inverted_hammer"] = star_shape & lt(top, bot1)
        s["shooting_star"] = star_shape & gt(bot, top1)
        s["bull_engulfing"] = white & b1 & (((c >= o1) & (o < c1)) | ((c > o1) & (o <= c1)))
        s["bear_engulfing"] = black & w1 & (((o >= c1) & (c < o1)) | ((o > c1) & (c <= o1)))
        open_low = (o <= c1) if relax else (o < l1)
        open_high = (o >= c1) if relax else (o > h1)
        s["piercing"] = b1 & white & open_low & sh(long_b, 1) & long_b & (c < o1) & (c > c1 + 0.5 * B1)
        s["dark_cloud"] = w1 & black & open_high & sh(long_b, 1) & (c > o1) & (c < c1 - 0.5 * B1)
        s["morning_star"] = (b2 & white & lt(top1, bot2) & (c > c2 + 0.3 * B2) & sh(long_b, 2) & sh(short_le, 1)
                             & long_b)
        s["evening_star"] = (w2 & black & gt(bot1, top2) & (c < c2 - 0.3 * B2) & sh(long_b, 2) & sh(short_le, 1)
                             & long_b)
        us_vs = US < vshort
        s["three_white_soldiers"] = (w2 & w1 & white & sh(us_vs, 2) & sh(us_vs, 1) & us_vs
                                     & (c > c1) & (c1 > c2)
                                     & (o1 > o2) & (o1 <= c2 + sh(near, 2))
                                     & (o > o1) & (o <= c1 + sh(near, 1))
                                     & (B1 > B2 - sh(far, 2)) & (B > B1 - sh(far, 1)) & long_b)
        ls_vs = LS < vshort
        s["three_black_crows"] = (w3 & b2 & b1 & black
                                  & (o1 < o2) & gt(o1, c2) & (o < o1) & gt(o, c1)
                                  & (sh(h, 3) > c2) & (c2 > c1) & (c1 > c)
                                  & sh(ls_vs, 2) & sh(ls_vs, 1) & ls_vs)
        harami = sh(long_b, 1) & short_le & (top <= top1) & (bot >= bot1)
        s["bull_harami"] = harami & b1
        s["bear_harami"] = harami & w1
        s["doji"] = B <= 0.1 * aR
    return {k: np.nan_to_num(v.astype(float)).astype(bool) for k, v in s.items()}


def signals(o, h, l, c, crypto, strict=False):
    """The 16 directional signals (dict name -> bool array): shapes plus the trend before the first candle."""
    c_ = np.asarray(c, float)
    e = ema(c_, 10)
    with np.errstate(invalid="ignore"):
        down = c_ < e
        up = c_ > e
    s = shapes(o, h, l, c, crypto, strict)
    out = {}
    for p in ALL:
        shape = s["doji"] if p.startswith("doji") else s[p]
        trend = down if DIRECTION[p] > 0 else up
        out[p] = shape & sh(trend, TREND_LAG[p])
    return out
