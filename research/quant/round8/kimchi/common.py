"""Shared loaders and the kimchi-premium arithmetic (PLAN.md sections 1, 5-7).

Every loader reads raw files from the scratch folder given by ROOT (one sub-folder per source, see fetch.py).
"""
import glob
import io
import json
import os
import zipfile

import numpy as np
import pandas as pd

COINS = ["BTC", "ETH", "XRP", "SOL"]
FIT_END = pd.Timestamp("2022-12-01", tz="UTC")  # the fit period is every UTC day before this
SCORE_START = pd.Timestamp("2022-12-01", tz="UTC")  # first scored rule day (01:00 UTC)
SCORE_DAYS = 1456  # 208 whole weeks: rule days 2022-12-01 .. 2026-11-25 (ends 2026-11-26 01:00)
COST_BINANCE = 0.001
COST_UPBIT = 0.0005
WFEE = {"BTC": 0.0003, "ETH": 0.002, "SOL": 0.01, "XRP": 0.25}  # coins per withdrawal
TRANSFER_H = {"BTC": 2, "ETH": 1, "SOL": 1, "XRP": 1}
FX_SPREAD = 0.01
WIRE_USD = 25.0
USD_TO_USDT = 0.001


# ---------- loaders ----------
def upbit_hourly(root, market):
    """Upbit hourly candles -> DataFrame(close, krw_volume) indexed by the candle's UTC start hour."""
    rows = []
    with open(os.path.join(root, "upbit", f"{market}.jsonl")) as f:
        for line in f:
            if line.strip():
                rows += json.loads(line)
    df = pd.DataFrame({"t": pd.to_datetime([r["candle_date_time_utc"] for r in rows], utc=True),
                       "close": [float(r["trade_price"]) for r in rows],
                       "krw_volume": [float(r["candle_acc_trade_price"]) for r in rows]})
    return df.drop_duplicates("t").set_index("t").sort_index()


def bithumb_daily(root, market):
    """Bithumb daily candles (Korean days, starting 15:00 UTC) -> close indexed by the candle's UTC start."""
    with open(os.path.join(root, "bithumb", f"{market}.json")) as f:
        rows = json.load(f)
    s = pd.Series([float(r["trade_price"]) for r in rows],
                  index=pd.to_datetime([r["candle_date_time_utc"] for r in rows], utc=True))
    return s[~s.index.duplicated()].sort_index()


def binance_hourly(root, sym):
    """Binance 1h klines -> DataFrame(open, close, volume) indexed by the open time (UTC)."""
    frames = []
    for path in sorted(glob.glob(os.path.join(root, "binance", f"{sym}-1h-*.zip"))):
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                raw = z.read(name).decode()
                df = pd.read_csv(io.StringIO(raw), header=None)
                if not str(df.iloc[0, 0]).isdigit():  # a header row
                    df = df.iloc[1:]
                frames.append(df.iloc[:, [0, 1, 4, 5]].astype(float))
    df = pd.concat(frames)
    df.columns = ["t", "open", "close", "volume"]
    t = df["t"].to_numpy()
    t = np.where(t > 1e14, t / 1000, t)  # from 2025 the spot files are stamped in microseconds
    df.index = pd.to_datetime(t, unit="ms", utc=True)
    df = df.drop(columns="t")
    return df[~df.index.duplicated()].sort_index()


def coinbase(root, prod, gran):
    """Coinbase candles [time, low, high, open, close, volume] -> close indexed by the bucket start (UTC)."""
    rows = []
    with open(os.path.join(root, "coinbase", f"{prod}-{gran}.jsonl")) as f:
        for line in f:
            if line.strip():
                rows += json.loads(line)["rows"]
    s = pd.Series([float(r[4]) for r in rows], index=pd.to_datetime([r[0] for r in rows], unit="s", utc=True))
    return s[~s.index.duplicated()].sort_index()


def yahoo_krw(root):
    """Yahoo KRW=X daily close, indexed by its London-time date (tz-naive date)."""
    with open(os.path.join(root, "fx", "yahoo_KRW=X.json")) as f:
        r = json.load(f)["chart"]["result"][0]
    ts = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("Europe/London")
    s = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.DatetimeIndex(ts.date)).astype(float).dropna()
    return s[~s.index.duplicated(keep="last")].sort_index()


def ecb_usdkrw(root):
    """ECB reference rates: USD/KRW = (KRW per EUR) / (USD per EUR), by fixing date."""
    def one(name):
        df = pd.read_csv(os.path.join(root, "fx", name))
        return pd.Series(df["OBS_VALUE"].astype(float).values, index=pd.DatetimeIndex(df["TIME_PERIOD"]))
    return (one("ecb_KRW_EUR.csv") / one("ecb_USD_EUR.csv")).dropna().sort_index()


# ---------- the inputs of the premium ----------
def fx_daily(root, days):
    """F(d) for each UTC day in `days`: the ECB fixing of date d (13:15 UTC, the middle of the UTC day), the last
    earlier fixing on weekends and holidays. Amendment 1: Yahoo's daily bar labelled d holds the quote from the
    evening of d-1, so Yahoo is the check, not the source."""
    e = ecb_usdkrw(root)
    idx = pd.DatetimeIndex(days.tz_localize(None).normalize())
    out = e.reindex(e.index.union(idx)).sort_index().ffill().reindex(idx)
    return pd.Series(out.values, index=days), []


def usdt_usd_daily(root, bn_btc=None):
    """U(d): the median over UTC day d's hours of Coinbase BTC-USD close / Binance BTCUSDT close."""
    cb = coinbase(root, "BTC-USD", 3600)
    bn = bn_btc if bn_btc is not None else binance_hourly(root, "BTCUSDT")
    ratio = (cb / bn["close"]).dropna()
    return ratio.groupby(ratio.index.floor("D")).median()


def binance_usdt_close(root, coin, cache):
    """B(c,h): the coin's Binance USDT hourly close; XRP before XRPUSDT existed = XRPBTC x BTCUSDT."""
    if coin not in cache:
        cache[coin] = binance_hourly(root, f"{coin}USDT")
    s = cache[coin]["close"]
    if coin == "XRP":
        xb = binance_hourly(root, "XRPBTC")["close"] * cache["BTC"]["close"]
        early = xb.dropna()
        early = early[early.index < s.index.min()]
        s = pd.concat([early, s]).sort_index()
    return s


def hourly_premium(root, coin, cache, upto=None):
    """p(c,h) = K / (B x U(d) x F(d)) - 1 at matched UTC hours; `upto` cuts every input before anything is computed."""
    if "BTC" not in cache:
        cache["BTC"] = binance_hourly(root, "BTCUSDT")
    k = upbit_hourly(root, f"KRW-{coin}")["close"]
    b = binance_usdt_close(root, coin, cache)
    if upto is not None:
        k, b = k[k.index < upto], b[b.index < upto]
    df = pd.concat([k, b], axis=1, keys=["k", "b"]).dropna()
    day = df.index.floor("D")
    u = usdt_usd_daily(root, cache["BTC"] if upto is None else cache["BTC"][cache["BTC"].index < upto])
    f, _ = fx_daily(root, pd.DatetimeIndex(day.unique()))
    df["u"] = u.reindex(day).values
    df["f"] = f.reindex(day).values
    df = df.dropna()
    return df["k"] / (df["b"] * df["u"] * df["f"]) - 1


def usdt_premium(root, cache, upto=None):
    """USDT's own premium on Upbit: K(USDT) / (U x F) - 1 (context only)."""
    if "BTC" not in cache:
        cache["BTC"] = binance_hourly(root, "BTCUSDT")
    k = upbit_hourly(root, "KRW-USDT")["close"]
    if upto is not None:
        k = k[k.index < upto]
    day = k.index.floor("D")
    u = usdt_usd_daily(root, cache["BTC"])
    f, _ = fx_daily(root, pd.DatetimeIndex(day.unique()))
    out = k / (u.reindex(day).values * f.reindex(day).values) - 1
    return out.dropna()


def daily_premium(p_hourly, min_hours=12):
    g = p_hourly.groupby(p_hourly.index.floor("D"))
    m, n = g.mean(), g.count()
    return m[n >= min_hours]


# ---------- rule days and returns ----------
def rule_day_prices(bn):
    """Binance price at 01:00 UTC each day = the open of the 01:00 kline; if that kline is missing (exchange outage),
    the last hourly close within the 6 hours before 01:00 (amendment 4); else missing."""
    o = bn["open"]
    at1 = o[o.index.hour == 1]
    at1.index = at1.index.floor("D")
    hours = pd.date_range(bn.index.min().floor("D"), bn.index.max().ceil("D"), freq="h", tz="UTC")
    # the close of the kline opening at h is the price at h+1h; carry it forward at most 5 more hours
    c = pd.Series(bn["close"].values, index=bn.index + pd.Timedelta(hours=1)).reindex(hours).ffill(limit=5)
    c1 = c[c.index.hour == 1]
    c1.index = c1.index.floor("D")
    s = at1.combine_first(c1)
    days = pd.date_range(s.index.min(), s.index.max(), freq="D", tz="UTC")
    return s.reindex(days)


def binance_frame(root, coin, cache):
    """The coin's Binance hourly frame for returns; XRP before XRPUSDT existed = XRPBTC x BTCUSDT (closes only)."""
    if coin not in cache:
        cache[coin] = binance_hourly(root, f"{coin}USDT")
    df = cache[coin]
    if coin != "XRP":
        return df
    s = binance_usdt_close(root, coin, cache)
    early = s[s.index < df.index.min()]
    pre = pd.DataFrame({"open": np.nan, "close": early.values, "volume": np.nan}, index=early.index)
    return pd.concat([pre, df]).sort_index()


def day_returns(px):
    """r[t] = price(t+1, 01:00) / price(t, 01:00) - 1, indexed by the rule day t."""
    return (px.shift(-1) / px - 1).dropna()


def strategy_returns(pos, r, cost=COST_BINANCE, start_pos=0.0):
    """Daily net returns of holding `pos` (0..1) on day t: (1 - cost x |pos_t - pos_t-1|) x (1 + pos_t r_t) - 1."""
    pos = np.asarray(pos, float)
    r = np.asarray(r, float)
    prev = np.concatenate([[start_pos], pos[:-1]])
    return (1 - cost * np.abs(pos - prev)) * (1 + pos * r) - 1


def weekly(r_daily):
    """Compound consecutive 7-day blocks (the series must be a whole number of weeks)."""
    r = np.asarray(r_daily, float)
    n = len(r) // 7
    return np.prod(1 + r[: n * 7].reshape(n, 7), axis=1) - 1


def cagr(r, per_year):
    r = np.asarray(r, float)
    return np.prod(1 + r) ** (per_year / len(r)) - 1


def sharpe(r, per_year):
    r = np.asarray(r, float)
    sd = r.std(ddof=1)
    return float(r.mean() / sd * np.sqrt(per_year)) if sd > 0 else 0.0


def max_drawdown(r):
    w = np.cumprod(1 + np.asarray(r, float))
    w = np.concatenate([[1.0], w])
    return float((w / np.maximum.accumulate(w) - 1).min())


def switches(pos, start_pos=0.0):
    pos = np.asarray(pos, float)
    prev = np.concatenate([[start_pos], pos[:-1]])
    return int((np.abs(pos - prev) > 0).sum())


# ---------- the rules (PLAN.md section 4, variant 2) ----------
def rel_signal(P, window=90, min_n=60):
    """P(d) minus the median of the previous `window` days' P (at least min_n present)."""
    med = P.shift(1).rolling(window, min_periods=min_n).median()
    return P - med


def positions(P, days, kind, x):
    """Position on each rule day in `days` (a DatetimeIndex of UTC dates), from the daily premium P (indexed by UTC
    date). The rule day t uses P up to day t-1. Missing signals keep the previous position.
    kind: 'level_out' (out while P > x), 'rel_out' (out while P - median90 > x),
          'level_disc' (in for the 7 days after P < x), 'rel_disc' (in for the 7 days after P - median90 < x)."""
    full = pd.date_range(min(P.index.min(), days.min() - pd.Timedelta(days=8)), days.max(), freq="D", tz="UTC")
    Pf = P.reindex(full)
    if kind in ("level_out", "level_disc"):
        S = Pf
    else:
        S = rel_signal(P.reindex(pd.date_range(P.index.min(), days.max(), freq="D", tz="UTC"))).reindex(full)
    S_prev = S.shift(1)  # the signal known at the start of rule day t is day t-1's
    if kind.endswith("_out"):
        state = (S_prev <= x).astype(float).where(S_prev.notna())
        pos = state.ffill().fillna(1.0)
    else:
        hit = (S < x).astype(float).where(S.notna(), 0.0)
        # in on rule days t when some day in [t-7, t-1] was a signal day
        pos = hit.rolling(7, min_periods=1).max().shift(1).fillna(0.0)
    return pos.reindex(days).to_numpy()


CANDIDATES = [("level_out", 0.03), ("level_out", 0.05), ("level_out", 0.10), ("rel_out", 0.02), ("rel_out", 0.04),
              ("level_disc", 0.0), ("level_disc", -0.01), ("rel_disc", -0.02)]


# ---------- statistics (PLAN.md section 7) ----------
def block_indices(n, B, block, rng):
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(B, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return idx.reshape(B, nb * block)[:, :n]


def boot_p(a, b, per_year=52, B=10000, block=4, seed=1):
    """Paired circular block bootstrap, centred: P for 'a beats b' on CAGR and on Sharpe."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = len(a)
    rng = np.random.default_rng(seed)
    idx = block_indices(n, B, block, rng)
    A, Bm = a[idx], b[idx]

    def cg(X):
        return np.prod(1 + X, axis=1) ** (per_year / n) - 1

    def sh(X):
        sd = X.std(axis=1, ddof=1)
        return np.where(sd > 0, X.mean(axis=1) / np.where(sd > 0, sd, 1) * np.sqrt(per_year), 0.0)

    d_c = cagr(a, per_year) - cagr(b, per_year)
    d_s = sharpe(a, per_year) - sharpe(b, per_year)
    dc_star = cg(A) - cg(Bm)
    ds_star = sh(A) - sh(Bm)
    p_c = (1 + np.sum(dc_star - d_c >= d_c)) / (B + 1)
    p_s = (1 + np.sum(ds_star - d_s >= d_s)) / (B + 1)
    return {"d_cagr": float(d_c), "d_sharpe": float(d_s), "p_cagr": float(p_c), "p_sharpe": float(p_s)}


def spells(pos):
    pos = np.asarray(pos, float)
    out, start = [], 0
    for i in range(1, len(pos) + 1):
        if i == len(pos) or pos[i] != pos[start]:
            out.append((pos[start], i - start))
            start = i
    return out


def shuffle_positions(pos, rng):
    """Shuffle the in-spells and the out-spells separately, alternating as in the rule, same starting state."""
    sp = spells(pos)
    first = sp[0][0]
    ins = [n for v, n in sp if v == 1.0]
    outs = [n for v, n in sp if v != 1.0]
    rng.shuffle(ins)
    rng.shuffle(outs)
    seq, a, b = [], list(ins), list(outs)
    cur = first
    while a or b:
        src = a if cur == 1.0 else b
        if not src:
            break
        seq.append(np.full(src.pop(), cur))
        cur = 0.0 if cur == 1.0 else 1.0
    return np.concatenate(seq)


def random_timing_p(pos, r, rule_cagr, rule_sharpe, start_pos, B=10000, seed=2):
    rng = np.random.default_rng(seed)
    cg, sh = np.empty(B), np.empty(B)
    for i in range(B):
        p = shuffle_positions(pos, rng)
        w = weekly(strategy_returns(p, r, start_pos=start_pos))
        cg[i], sh[i] = cagr(w, 52), sharpe(w, 52)
    return {"p_cagr": float((1 + np.sum(cg >= rule_cagr - 1e-12)) / (B + 1)),
            "p_sharpe": float((1 + np.sum(sh >= rule_sharpe - 1e-12)) / (B + 1)),
            "rand_cagr_median": float(np.median(cg)), "rand_sharpe_median": float(np.median(sh))}


# ---------- variant 4: the weekly alt pick ----------
def alt_week_table(P_by_coin, thursdays):
    """Excess premium of each alt over BTC, averaged over the 7 UTC days before each Thursday (>= 5 present, and the
    coin's first premium day at least 7 days earlier). Returns a DataFrame (thursday x alt), NaN when ineligible."""
    btc = P_by_coin["BTC"]
    out = {}
    for c in ["ETH", "XRP", "SOL"]:
        P = P_by_coin[c]
        vals = []
        for t in thursdays:
            win = pd.date_range(t - pd.Timedelta(days=7), t - pd.Timedelta(days=1), freq="D", tz="UTC")
            a, b = P.reindex(win), btc.reindex(win)
            ok = a.notna() & b.notna()
            if ok.sum() >= 5 and P.index.min() <= t - pd.Timedelta(days=7):
                vals.append(float((a[ok] - b[ok]).mean()))
            else:
                vals.append(np.nan)
        out[c] = vals
    return pd.DataFrame(out, index=thursdays)


def weekly_alt_returns(px_by_coin, thursdays):
    """Each alt's Binance return from Thursday 01:00 to the next Thursday 01:00."""
    out = {}
    for c, px in px_by_coin.items():
        a = px.reindex(thursdays)
        b = px.reindex(thursdays + pd.Timedelta(days=7))
        out[c] = b.values / a.values - 1
    return pd.DataFrame(out, index=thursdays)


def pick_returns(choice, R, cost=COST_BINANCE):
    """Weekly net returns of holding 100% of the chosen alt (a list of names, one per week).
    A switch costs a sale and a buy; the first week pays a buy."""
    out, prev = [], None
    for t, c in zip(R.index, choice):
        r = R.at[t, c]
        k = (1 - cost) if prev is None else ((1 - cost) ** 2 if c != prev else 1.0)
        out.append(k * (1 + r) - 1)
        prev = c
    return np.array(out)


def equal_weight_returns(E, R, cost=COST_BINANCE):
    """Equal weight of the eligible alts, rebalanced each Thursday; cost = 0.1% of the turnover."""
    out, w_prev = [], None
    for t in R.index:
        elig = [c for c in R.columns if not np.isnan(E.at[t, c]) and not np.isnan(R.at[t, c])]
        w = pd.Series(0.0, index=R.columns)
        w[elig] = 1.0 / len(elig)
        turnover = w.abs().sum() if w_prev is None else (w - w_prev).abs().sum()
        r = float((w * R.loc[t].fillna(0.0)).sum())
        out.append((1 - cost * turnover) * (1 + r) - 1)
        grown = w * (1 + R.loc[t].fillna(0.0))
        w_prev = grown / grown.sum()
    return np.array(out)
