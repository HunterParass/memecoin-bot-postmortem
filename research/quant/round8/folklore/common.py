"""Shared code for the folklore study: loading, indicators, the rules, the backtest, the CME gap rule, the metrics and
the tests (PLAN.md).

Conventions: a signal is read at a daily close; the trade happens at the next day's open. Prices live on a grid of
points, two a day (point 2t = the open of day t, 2t+1 = its close); a trade is a pair of points (in, out). The
total-return index I moves with the asset (dividends on the ex-date open), the cash index K with the cash rate (the
night before each day). Costs are a fraction of the money at each buy and each sell.
"""
import glob
import hashlib
import io
import json
import os
import zipfile
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R8FOLK_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r8folklore")

CRYPTO_SIDE = 0.0015         # 0.10% fee + 0.05% slippage, each side
SPY_SIDE = 0.0003            # 0.02% + 0.01% slippage, each side
CRYPTO_CASH_SENS = 0.05      # sensitivity: USDC lending
STOCK_END = "2026-11-27"     # last complete US session (today's bar is unfinished)
CRYPTO_END = "2026-11-29"    # last complete UTC day
CME_LAST_FRIDAY = "2026-05-22"   # CME crypto futures trade 24/7 from May 29, 2026: no weekend gap after this one
SPY_NEXT_CLOSE_YEARS = (1993, 1994, 1995)   # checks.json: opens missing or equal to the close on > 2% of days
K_TESTS = 13
ALPHA = 0.05 / K_TESTS
NBOOT = 10_000
NRAND = 10_000
BLOCK_WEEKS = 4
CHI = ZoneInfo("America/Chicago")
UTC = ZoneInfo("UTC")

PERIODS = {
    "BTC": {"report": ("2018-01-01", "2022-11-30"), "score": ("2022-12-01", "2026-11-29")},
    "SOL": {"report": ("2020-10-12", "2022-11-30"), "score": ("2022-12-01", "2026-11-29")},
    "SPY": {"report": ("1993-05-03", "2016-12-30"), "score": ("2017-01-03", "2026-11-27")},
}
DAILY_RULES = ["RSI", "MACD", "BB", "DIP"]
VARIANTS = ["RSI_CROSS", "MACD_BELOW0", "BB_UPPER", "DIP20", "DIP_1Y"]


def side_cost(asset):
    return SPY_SIDE if asset == "SPY" else CRYPTO_SIDE


# ---------------------------------------------------------------- loading


def _read_kline_zip(path):
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0]).decode()
    df = pd.read_csv(io.StringIO(raw), header=None)
    if not str(df.iloc[0, 0]).strip().lstrip("-").isdigit():      # some files carry a header row
        df = df.iloc[1:]
    df = df.iloc[:, :5].astype(float)
    df.columns = ["t", "open", "high", "low", "close"]
    t = df["t"].to_numpy().astype("int64")
    t = np.where(t > 10**14, t // 1000, t)        # microseconds from 2025 on, milliseconds before
    df.index = pd.to_datetime(t, unit="ms", utc=True)
    return df[["open", "high", "low", "close"]]


def load_hourly(sym):
    """Binance spot hourly candles, indexed by the candle's UTC open time, up to the end of CRYPTO_END."""
    files = sorted(glob.glob(os.path.join(RAW, "binance", f"{sym}USDT-1h-*.zip")))
    if not files:
        raise FileNotFoundError(f"no Binance files for {sym}")
    df = pd.concat([_read_kline_zip(f) for f in files])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    end = pd.Timestamp(CRYPTO_END, tz="UTC") + pd.Timedelta(days=1)
    return df[df.index < end]


def daily_from_hourly(h):
    """UTC daily candles built from the hourly ones; 'hours' counts the hours present."""
    g = h.groupby(h.index.floor("D"))
    d = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                      "close": g["close"].last(), "hours": g["close"].size()})
    d.index = d.index.tz_localize(None)
    d.index.name = "date"
    d["div"] = 0.0
    d["rf"] = 0.0
    return d


def load_yahoo(t, end=STOCK_END):
    """Daily OHLC (split-adjusted) and cash dividends by the exchange's trading date."""
    with open(os.path.join(RAW, "yahoo", f"{t}.json")) as f:
        d = json.load(f)["chart"]["result"][0]
    tz = d["meta"]["exchangeTimezoneName"]

    def local_day(x):        # the exchange's own calendar date, daylight saving followed (not the fixed gmtoffset)
        return pd.to_datetime(x, unit="s", utc=True).tz_convert(tz).tz_localize(None).normalize()

    ts = np.array(d["timestamp"], dtype="int64")
    q = d["indicators"]["quote"][0]
    idx = local_day(ts)
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")}, index=idx, dtype=float)
    df.index.name = "date"
    div = pd.Series(0.0, index=df.index)
    for k, v in (d.get("events", {}) or {}).get("dividends", {}).items():
        day = local_day(int(k))
        if day not in div.index:
            raise ValueError(f"{t}: dividend on a day without a bar: {day}")
        div[day] += float(v["amount"])
    df["div"] = div
    n0 = len(df)
    df = df[~df.index.duplicated(keep="last")]
    df = df.dropna(subset=["close"])
    df.attrs["dropped"] = n0 - len(df)
    return df[df.index <= pd.Timestamp(end)].copy()


def load_spy():
    """SPY with the cash rate: rf on day t = the previous day's 13-week T-bill rate / 100 / 252 (the night into t)."""
    spy = load_yahoo("SPY")
    irx = load_yahoo("^IRX")["close"]
    rate = irx.reindex(spy.index.union(irx.index)).ffill().reindex(spy.index)
    spy["rf"] = (rate.shift(1) / 100.0 / 252.0).fillna(0.0)
    return spy


def load_asset(asset):
    if asset == "SPY":
        return load_spy()
    d = daily_from_hourly(load_hourly(asset))
    return d


# ---------------------------------------------------------------- indicators


def rsi_wilder(close, n=14):
    c = np.asarray(close, dtype=float)
    out = np.full(len(c), np.nan)
    if len(c) <= n:
        return out
    ch = np.diff(c)
    g = np.clip(ch, 0, None)
    lo = np.clip(-ch, 0, None)
    ag, al = g[:n].mean(), lo[:n].mean()
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(c)):
        ag = (ag * (n - 1) + g[i - 1]) / n
        al = (al * (n - 1) + lo[i - 1]) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def ema(x, n):
    x = np.asarray(x, dtype=float)
    a = 2.0 / (n + 1)
    out = np.empty(len(x))
    out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def macd(close, fast=12, slow=26, sig=9):
    m = ema(close, fast) - ema(close, slow)
    return m, ema(m, sig)


def bollinger(close, n=20, k=2.0):
    s = pd.Series(np.asarray(close, dtype=float))
    mid = s.rolling(n).mean()
    sd = s.rolling(n).std(ddof=0)
    return (mid - k * sd).to_numpy(), mid.to_numpy(), (mid + k * sd).to_numpy()


def rolling_high(df, asset):
    """Highest close of the last 52 weeks (365 calendar days crypto, 252 sessions SPY), current close included."""
    if asset == "SPY":
        return df["close"].rolling(252, min_periods=1).max().to_numpy()
    return df["close"].rolling("365D", min_periods=1).max().to_numpy()


def add_indicators(df, asset):
    c = df["close"].to_numpy()
    df["rsi"] = rsi_wilder(c)
    df["macd"], df["macds"] = macd(c)
    df["bbl"], df["bbm"], df["bbu"] = bollinger(c)
    df["hi52"] = rolling_high(df, asset)
    return df


# ---------------------------------------------------------------- grid, indices


def grid(df):
    """Total-return index I and cash index K on the open/close grid (2 points a day)."""
    o, c = df["open"].to_numpy(), df["close"].to_numpy()
    dv, rf = df["div"].to_numpy(), df["rf"].to_numpy()
    n = len(df)
    step = np.empty(2 * n)
    step[0] = 1.0
    step[1] = c[0] / o[0]
    step[2::2] = (o[1:] + dv[1:]) / c[:-1]
    step[3::2] = c[1:] / o[1:]
    cstep = np.ones(2 * n)
    cstep[2::2] = 1.0 + rf[1:]
    return np.cumprod(step), np.cumprod(cstep)


# ---------------------------------------------------------------- the rules (state machines on daily closes)


def rule_trades(df, rule, i0, i1, execution="open", close_years=()):
    """Trades of a daily rule in days [i0, i1] (row numbers of df), starting flat.

    Returns a list of (p_in, p_out) grid points; p_out = None if still open at the close of day i1.
    execution: "open" = at the next day's open (the plan); "close" = at the signal's own close (sensitivity).
    close_years: years whose opens are unreliable (PLAN.md section 2): there "open" trades at the next day's close.
    The decision read at the close of day i0-1 can buy at the open of day i0.
    """
    c = df["close"].to_numpy()
    rsi, m, ms = df["rsi"].to_numpy(), df["macd"].to_numpy(), df["macds"].to_numpy()
    bbl, bbm, bbu, hi = df["bbl"].to_numpy(), df["bbm"].to_numpy(), df["bbu"].to_numpy(), df["hi52"].to_numpy()
    dates = df.index
    years = dates.year.to_numpy()
    trades, pos, target, p_in, entry_day = [], False, None, None, None
    first = i0 - 1 if execution == "open" else i0
    for t in range(first, i1 + 1):
        # point at which a decision taken at the close of day t is executed
        p_exec = 2 * (t + 1) if execution == "open" else 2 * t + 1
        if execution == "open" and t + 1 > i1:
            break
        if execution == "open" and years[t + 1] in close_years:
            p_exec += 1
        if not pos:
            buy = False
            if rule == "RSI":
                buy = rsi[t] < 30
            elif rule == "RSI_CROSS":
                buy = rsi[t - 1] < 30 <= rsi[t]
            elif rule in ("MACD", "MACD_BELOW0"):
                buy = m[t] > ms[t] and m[t - 1] <= ms[t - 1]
                if rule == "MACD_BELOW0":
                    buy = buy and m[t] < 0
            elif rule in ("BB", "BB_UPPER"):
                buy = c[t] < bbl[t]
            elif rule in ("DIP", "DIP_1Y"):
                buy = c[t] <= 0.9 * hi[t]
            elif rule == "DIP20":
                buy = c[t] <= 0.8 * hi[t]
            else:
                raise ValueError(rule)
            if buy:
                pos, p_in, target, entry_day = True, p_exec, hi[t], t
        else:
            sell = False
            if rule == "RSI":
                sell = rsi[t] > 70
            elif rule == "RSI_CROSS":
                sell = rsi[t - 1] > 70 >= rsi[t]
            elif rule in ("MACD", "MACD_BELOW0"):
                sell = m[t] < ms[t] and m[t - 1] >= ms[t - 1]
            elif rule == "BB":
                sell = c[t] >= bbm[t]
            elif rule == "BB_UPPER":
                sell = c[t] >= bbu[t]
            elif rule in ("DIP", "DIP20"):
                sell = c[t] >= target
            elif rule == "DIP_1Y":
                held = (dates[t + 1 if execution == "open" else t] - dates[entry_day + (1 if execution == "open" else 0)])
                sell = held.days >= 365
            if sell and p_exec > p_in:
                trades.append((p_in, p_exec))
                pos = False
    if pos:
        trades.append((p_in, None))
    return trades


# ---------------------------------------------------------------- evaluating trades


def evaluate(I, K, trades, cost, p0, p1):
    """Equity at every grid point p0..p1 (start = 1 at p0) for a list of (p_in, p_out) trades (p_out None = open)."""
    n = p1 - p0 + 1
    inpos = np.zeros(n, dtype=bool)           # inpos[j]: holding the asset over the step into point p0+j
    cost_log = np.zeros(n)
    for a, b in trades:
        b2 = p1 if b is None else b
        inpos[a - p0 + 1: b2 - p0 + 1] = True
        cost_log[a - p0] += np.log1p(-cost)
        if b is not None:
            cost_log[b - p0] += np.log1p(-cost)
    li = np.diff(np.log(I[p0:p1 + 1]), prepend=np.log(I[p0]))
    lk = np.diff(np.log(K[p0:p1 + 1]), prepend=np.log(K[p0]))
    step = np.where(inpos, li, lk)
    step[0] = 0.0
    return np.exp(np.cumsum(step + cost_log))


def trade_stats(I, trades, cost, p_end):
    rows = []
    for a, b in trades:
        b2 = p_end if b is None else b
        gross = I[b2] / I[a] - 1
        net = (1 + gross) * (1 - cost) * (1 if b is None else 1 - cost) - 1
        rows.append({"p_in": int(a), "p_out": int(b2), "open": b is None, "gross": float(gross), "net": float(net)})
    return rows


# ---------------------------------------------------------------- the CME gap rule (spot BTC, hourly)


def chi_to_utc(day, hour):
    """A Chicago wall-clock time on a given date, as a UTC pandas Timestamp."""
    t = datetime(day.year, day.month, day.day, hour, tzinfo=CHI)
    return pd.Timestamp(t.astimezone(UTC))


def cme_weekends(h, start, end):
    """Spot BTC at each CME weekend: F (Friday 16:00 Chicago), S (Sunday 17:00 Chicago), for Fridays in [start, end]."""
    rows = []
    last = min(pd.Timestamp(end), pd.Timestamp(CME_LAST_FRIDAY))
    fri = pd.Timestamp(start)
    fri = fri + pd.Timedelta(days=(4 - fri.weekday()) % 7)
    while fri <= last:
        tf = chi_to_utc(fri, 16) - pd.Timedelta(hours=1)        # open time of the candle ending Friday 16:00
        ts = chi_to_utc(fri + pd.Timedelta(days=2), 17)         # open time of the candle starting Sunday 17:00
        nxt = fri + pd.Timedelta(days=7)
        te = chi_to_utc(nxt, 16) - pd.Timedelta(hours=1)        # the time stop: candle ending next Friday 16:00
        if tf in h.index and ts in h.index:
            rows.append({"friday": fri.date().isoformat(), "tF": tf, "tS": ts, "tE": te,
                         "F": float(h.at[tf, "close"]), "S": float(h.at[ts, "open"])})
        fri = nxt
    return rows


def cme_trades(h, weekends, mode="frozen", period_end=None, cost=CRYPTO_SIDE):
    """Trades toward each gap. mode: frozen | long | min1 | notime. Exit at F when reached, else at the time stop.

    Returns a list of dicts: entry/exit times, prices, side, exit reason, gross and net return.
    """
    hi, lo, cl = h["high"].to_numpy(), h["low"].to_numpy(), h["close"].to_numpy()
    idx = h.index
    pend = idx[-1] if period_end is None else period_end
    out, busy_until = [], None
    for w in weekends:
        F, S = w["F"], w["S"]
        if S == F:
            continue
        side = 1 if S < F else -1
        gap = S / F - 1
        if mode == "long" and side < 0:
            continue
        if mode == "min1" and abs(gap) < 0.01:
            continue
        if busy_until is not None and w["tS"] <= busy_until:
            continue
        a = idx.searchsorted(w["tS"])
        stop_t = pend if mode == "notime" else min(w["tE"], pend)
        b = idx.searchsorted(stop_t, side="right") - 1
        exit_i, exit_px, reason = b, cl[b], "time"
        rng = slice(a, b + 1)
        hit = np.nonzero(hi[rng] >= F)[0] if side > 0 else np.nonzero(lo[rng] <= F)[0]
        # a short loses all its money if the price doubles: the exchange closes it ("wiped")
        wipe = np.nonzero(hi[rng] >= 2 * S)[0] if side < 0 else np.array([], dtype=int)
        if len(wipe) and (not len(hit) or wipe[0] < hit[0]):
            exit_i, exit_px, reason = a + wipe[0], 2 * S, "wiped"
        elif len(hit):
            exit_i, exit_px, reason = a + hit[0], F, "filled"
        elif stop_t == pend and (mode == "notime" or w["tE"] > pend):
            reason = "open"
        gross = side * (exit_px / S - 1)
        c2 = 1 - cost
        net = (1 + gross) * c2 * (c2 if reason != "open" else 1) - 1
        out.append({"friday": w["friday"], "side": side, "gap": gap, "F": F, "S": S, "i_in": int(a),
                    "i_out": int(exit_i), "t_in": str(idx[a]), "t_out": str(idx[exit_i]), "exit": float(exit_px),
                    "reason": reason, "hours": int(exit_i - a + 1), "gross": float(gross), "net": float(net)})
        busy_until = idx[exit_i]
    return out


def cme_daily_equity(h, trades, start, end, cash_rate=0.0, cost=CRYPTO_SIDE):
    """Daily marks (at each 00:00 UTC, i.e. each UTC day's close) of the CME rule's equity over [start, end]."""
    days = pd.date_range(start, end, freq="D", tz="UTC")
    marks_t = days + pd.Timedelta(days=1)                         # close of UTC day d = 00:00 of d+1
    op = h["open"]
    eq, out, k = 1.0, [], 0
    tr = sorted(trades, key=lambda x: x["i_in"])
    idx = h.index
    hours_per_day_cash = (1 + cash_rate) ** (1 / 365.0)
    for mt, d in zip(marks_t, days):
        val = None
        while k < len(tr) and idx[tr[k]["i_out"]] + pd.Timedelta(hours=1) <= mt and tr[k]["reason"] != "open":
            eq *= 1 + tr[k]["net"]
            k += 1
        if k < len(tr) and idx[tr[k]["i_in"]] < mt:
            t = tr[k]
            px = op.get(mt, np.nan)
            if not np.isfinite(px):
                px = h["close"][h.index < mt].iloc[-1]
            val = eq * (1 - cost) * max(0.0, 1 + t["side"] * (px / t["S"] - 1))
        else:
            eq *= hours_per_day_cash
        out.append(eq if val is None else val)
    return pd.Series(out, index=days.tz_localize(None))


def futures_gaps(fut, last_friday=CME_LAST_FRIDAY):
    """Weekend gaps on the CME futures chart (Yahoo daily bars) and when each filled.

    A weekend gap: two consecutive bars with a Saturday between them, the first on or before last_friday. Filled when a
    later bar's low (up-gap) or high (down-gap), from the first bar after the weekend on, reaches the earlier close.
    """
    d = fut.index
    o, h, lo, c = (fut[k].to_numpy() for k in ("open", "high", "low", "close"))
    rows = []
    for i in range(1, len(d)):
        a, b = d[i - 1], d[i]
        if a > pd.Timestamp(last_friday) or (b - a).days < 2:
            continue
        sats = [a + pd.Timedelta(days=k) for k in range(1, (b - a).days)]
        if not any(x.weekday() == 5 for x in sats):
            continue
        F, S = c[i - 1], o[i]
        if not (np.isfinite(F) and np.isfinite(S)) or S == F:
            continue
        up = S > F
        hit = np.nonzero(lo[i:] <= F)[0] if up else np.nonzero(h[i:] >= F)[0]
        fill = d[i + hit[0]] if len(hit) else None
        expiry = a.weekday() == 4 and (a + pd.Timedelta(days=7)).month != a.month
        rows.append({"before": a.date().isoformat(), "after": b.date().isoformat(), "F": float(F), "S": float(S),
                     "gap": float(S / F - 1), "fill_date": None if fill is None else fill.date().isoformat(),
                     "sessions_to_fill": None if fill is None else int(hit[0]),
                     "days_to_fill": None if fill is None else int((fill - b).days), "expiry_weekend": bool(expiry)})
    return rows


# ---------------------------------------------------------------- metrics


def max_drawdown(eq):
    e = np.concatenate([[1.0], np.asarray(eq, dtype=float)])
    peak = np.maximum.accumulate(e)
    return float((e / peak - 1).min())


def weekly(daily, asset):
    """Weekly returns from daily equity marks (start value 1 before the first day)."""
    s = pd.Series(np.asarray(daily, dtype=float), index=pd.DatetimeIndex(daily.index))
    rule = "W-SUN" if asset != "SPY" else "W-FRI"
    wk = s.resample(rule).last().dropna()
    prev = np.concatenate([[1.0], wk.to_numpy()[:-1]])
    return pd.Series(wk.to_numpy() / prev - 1, index=wk.index)


def sharpe_weekly(w, rf_w=None):
    x = np.asarray(w, dtype=float) - (0 if rf_w is None else np.asarray(rf_w, dtype=float))
    sd = x.std(ddof=1) if len(x) > 1 else 0.0
    return 0.0 if sd == 0 else float(x.mean() / sd * np.sqrt(52))


def summarize(daily_eq, trades_rows, start, end, wk_rf=None, asset="BTC"):
    """The per-rule numbers of PLAN.md section 7, from daily equity marks and the trade list."""
    years = (pd.Timestamp(end) - pd.Timestamp(start)).days / 365.25 + 1 / 365.25
    final = float(daily_eq.iloc[-1])
    closed = [r for r in trades_rows if not r["open"]]
    nets = np.array([r["net"] for r in closed])
    gross = np.array([r["gross"] for r in closed])
    wins, losses = nets[nets > 0], nets[nets <= 0]
    w = weekly(daily_eq, asset)
    return {
        "trades": len(trades_rows), "closed": len(closed), "open_at_end": len(trades_rows) - len(closed),
        "trades_a_year": len(trades_rows) / years,
        "hit_rate_gross": float((gross > 0).mean()) if len(closed) else None,
        "hit_rate_net": float((nets > 0).mean()) if len(closed) else None,
        "avg_win": float(wins.mean()) if len(wins) else None,
        "avg_loss": float(losses.mean()) if len(losses) else None,
        "avg_trade": float(nets.mean()) if len(nets) else None,
        "median_trade": float(np.median(nets)) if len(nets) else None,
        "total_return": final - 1, "cagr": final ** (1 / years) - 1,
        "max_dd": max_drawdown(daily_eq), "end_2000": 2000 * final,
        "sharpe": sharpe_weekly(w, None if wk_rf is None else wk_rf.reindex(w.index).fillna(0).to_numpy()),
        "years": years,
    }


# ---------------------------------------------------------------- tests


def block_bootstrap(w_rule, w_hold, rf_w=None, block=BLOCK_WEEKS, nboot=NBOOT, seed=1):
    """Paired circular block bootstrap over weeks. Returns (d_cagr, P_ret, d_sharpe, P_sharpe)."""
    a, b = np.asarray(w_rule, float), np.asarray(w_hold, float)
    rf = np.zeros_like(a) if rf_w is None else np.asarray(rf_w, float)
    n = len(a)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(nboot, nb))
    idx = ((starts[:, :, None] + np.arange(block)[None, None, :]) % n).reshape(nboot, -1)[:, :n]

    def cagr(x):
        return np.exp(np.log1p(x).sum(axis=-1) * 52 / x.shape[-1]) - 1

    def shp(x, r):
        e = x - r
        sd = e.std(axis=-1, ddof=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            s = np.where(sd > 0, e.mean(axis=-1) / sd * np.sqrt(52), 0.0)
        return s

    d_ret = float(cagr(a) - cagr(b))
    d_sh = float(shp(a, rf) - shp(b, rf))
    ra, rb, rr = a[idx], b[idx], rf[idx]
    bs_ret = cagr(ra) - cagr(rb)
    bs_sh = shp(ra, rr) - shp(rb, rr)
    p_ret = (1 + np.sum(bs_ret - d_ret >= d_ret)) / (nboot + 1)
    p_sh = (1 + np.sum(bs_sh - d_sh >= d_sh)) / (nboot + 1)
    return d_ret, float(p_ret), d_sh, float(p_sh)


def random_placements(T, lengths, nrand=NRAND, seed=2, signs=None):
    """Random non-overlapping placements of spells with the given lengths on [0, T] (a spell [s, s+L)).

    Same number of spells and lengths (shuffled); interior gaps >= 1; the idle time is split by sorted uniform draws.
    Returns starts (nrand, n), lengths (nrand, n) and signs (nrand, n) in placement order.
    """
    L = np.asarray(lengths, dtype=np.int64)
    n = len(L)
    rng = np.random.default_rng(seed)
    free = T - L.sum() - (n - 1)
    if n == 0 or free < 0:
        raise ValueError("spells do not fit")
    perm = np.argsort(rng.random((nrand, n)), axis=1)
    Lp = L[perm]
    sg = np.ones_like(Lp) if signs is None else np.asarray(signs)[perm]
    cuts = np.sort(rng.integers(0, free + 1, size=(nrand, n)), axis=1)
    gaps = np.diff(np.concatenate([np.zeros((nrand, 1), np.int64), cuts], axis=1), axis=1)
    gaps[:, 1:] += 1
    starts = np.cumsum(gaps, axis=1) + np.concatenate([np.zeros((nrand, 1), np.int64),
                                                        np.cumsum(Lp, axis=1)[:, :-1]], axis=1)
    return starts, Lp, sg


def random_totals_daily(I, K, p0, p1, trades, cost, nrand=NRAND, seed=2):
    """Total net return of random placements of a daily rule's trades (entries and exits at opens)."""
    days = (p1 + 1 - p0) // 2                  # p0 is an open, p1 a close
    lo = np.log(np.concatenate([I[p0:p1 + 1:2], [I[p1]]]))     # opens of each day, then the final close
    lk = np.log(np.concatenate([K[p0:p1 + 1:2], [K[p1]]]))
    lengths = []
    for a, b in trades:
        s = (a - p0) // 2
        u = days if b is None else (b - p0) // 2
        lengths.append(u - s)
    if not lengths:
        return np.zeros(nrand)
    st, Lp, _ = random_placements(days, lengths, nrand, seed)
    en = st + Lp
    gain = (lo[en] - lo[st]) - (lk[en] - lk[st])
    exits = (en < days).sum(axis=1)
    tot = (lk[days] - lk[0]) + gain.sum(axis=1) + (len(lengths) + exits) * np.log1p(-cost)
    return np.expm1(tot)


def random_totals_hourly(h, i0, i1, trades, nrand=NRAND, seed=3, cost=CRYPTO_SIDE):
    """Total net return of random placements of the CME rule's trades on the hourly grid [i0, i1]."""
    op = h["open"].to_numpy()
    px = np.concatenate([op[i0:i1 + 1], [h["close"].to_numpy()[i1]]])
    T = i1 - i0 + 1
    lengths = [t["hours"] for t in trades]
    signs = [t["side"] for t in trades]
    if not lengths:
        return np.zeros(nrand)
    st, Lp, sg = random_placements(T, lengths, nrand, seed, signs)
    en = st + Lp
    r = sg * (px[en] / px[st] - 1)
    exits = (en < T)
    lg = np.log1p(r) + np.log1p(-cost) + np.where(exits, np.log1p(-cost), 0.0)
    return np.expm1(lg.sum(axis=1))


def p_random(rule_total, rand_totals):
    return float((1 + np.sum(rand_totals >= rule_total)) / (len(rand_totals) + 1))


def file_hash(*names):
    h = hashlib.sha256()
    for n in names:
        with open(os.path.join(HERE, n), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:16]


def day_index(df, start, end):
    i0 = int(df.index.searchsorted(pd.Timestamp(start)))
    i1 = int(df.index.searchsorted(pd.Timestamp(end), side="right")) - 1
    return i0, i1


def to_jsonable(o):
    if isinstance(o, dict):
        return {str(k): to_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else round(float(o), 6)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (pd.Timestamp, datetime, timedelta)):
        return str(o)
    return o


# ---------------------------------------------------------------- one asset, one period


def _pt_date(df, p):
    return f"{df.index[p // 2].date()} {'open' if p % 2 == 0 else 'close'}"


def _tests(w_rule, w_hold, rf_w, rand, rule_total):
    out = {}
    for blk in (BLOCK_WEEKS, 1, 13):
        d_ret, p_ret, d_sh, p_sh = block_bootstrap(w_rule, w_hold, rf_w, block=blk)
        key = "" if blk == BLOCK_WEEKS else f"_block{blk}"
        out.update({f"d_cagr{key}": d_ret, f"p_ret{key}": p_ret, f"d_sharpe{key}": d_sh, f"p_sharpe{key}": p_sh})
    out["p_rand"] = p_random(rule_total, rand)
    out["rand_median_total"] = float(np.median(rand))
    out["rand_median_end_2000"] = float(2000 * (1 + np.median(rand)))
    out["P"] = max(out["p_ret"], out["p_sharpe"], out["p_rand"])
    out["passes"] = bool(out["P"] < ALPHA)
    return out


def run_daily_asset(asset, df, start, end, tests=True, nrand=NRAND):
    """Every daily rule (frozen and variants) and holding on one asset and period. df must already be cut."""
    df = add_indicators(df.copy(), asset)
    i0, i1 = day_index(df, start, end)
    I, K = grid(df)
    p0, p1 = 2 * i0, 2 * i1 + 1
    cost = side_cost(asset)
    dates = df.index[i0:i1 + 1]

    def marks(eq):
        return pd.Series(eq[1::2], index=dates)

    rf_w = None
    if asset == "SPY":
        kd = pd.Series(K[p0 + 1:p1 + 1:2] / K[p0], index=dates)
        rf_w = weekly(kd, asset)
    hold_eq = marks(evaluate(I, K, [(p0, None)], cost, p0, p1))
    w_hold = weekly(hold_eq, asset)
    res = {"period": [str(dates[0].date()), str(dates[-1].date())], "days": int(len(dates))}
    res["hold"] = summarize(hold_eq, [], start, end, rf_w, asset)
    if asset == "SOL":                       # staked SOL, shown only: ~5% a year on top
        st = hold_eq * (1.05 ** (np.arange(1, len(hold_eq) + 1) / 365.0))
        res["hold_staked5"] = summarize(st, [], start, end, None, asset)
    if asset != "SPY":                       # crypto cash at 5% (sensitivity): the same data with a cash rate
        d5 = df.copy()
        d5["rf"] = 1.05 ** (1 / 365.0) - 1
        I5, K5 = grid(d5)
    for rule in DAILY_RULES + VARIANTS:
        tr = rule_trades(df, rule, i0, i1, close_years=SPY_NEXT_CLOSE_YEARS if asset == "SPY" else ())
        eq = marks(evaluate(I, K, tr, cost, p0, p1))
        rows = trade_stats(I, tr, cost, p1)
        s = summarize(eq, rows, start, end, rf_w, asset)
        s["time_in_market"] = float(sum(((p1 if b is None else b) - a) for a, b in tr) / (p1 - p0))
        s["trade_list"] = [{"in": _pt_date(df, r["p_in"]), "out": _pt_date(df, r["p_out"]), "open": r["open"],
                            "gross": r["gross"], "net": r["net"],
                            "days": int((df.index[r["p_out"] // 2] - df.index[r["p_in"] // 2]).days)} for r in rows]
        if rule in DAILY_RULES:
            trc = rule_trades(df, rule, i0, i1, execution="close")
            eqc = marks(evaluate(I, K, trc, cost, p0, p1))
            eq0 = marks(evaluate(I, K, tr, 0.0, p0, p1))
            s["sens_same_close"] = {"total_return": float(eqc.iloc[-1] - 1), "trades": len(trc),
                                    "end_2000": float(2000 * eqc.iloc[-1])}
            s["sens_zero_cost"] = {"total_return": float(eq0.iloc[-1] - 1), "end_2000": float(2000 * eq0.iloc[-1])}
            if asset != "SPY":
                eq5 = marks(evaluate(I5, K5, tr, cost, p0, p1))
                s["sens_cash5"] = {"total_return": float(eq5.iloc[-1] - 1), "end_2000": float(2000 * eq5.iloc[-1])}
            if tests:
                rand = random_totals_daily(I, K, p0, p1, tr, cost, nrand=nrand)
                s["tests"] = _tests(weekly(eq, asset), w_hold, rf_w, rand, float(eq.iloc[-1] - 1))
        res[rule] = s
    return res


def spot_fill_stats(h, weekends, data_end):
    """Did spot BTC get back to Friday's 16:00 Chicago price, and when (hours from Sunday 17:00 Chicago)?"""
    hi, lo = h["high"].to_numpy(), h["low"].to_numpy()
    idx = h.index
    last = idx.searchsorted(pd.Timestamp(data_end, tz="UTC") + pd.Timedelta(days=1)) - 1
    rows = []
    for w in weekends:
        F, S = w["F"], w["S"]
        if S == F:
            continue
        a = idx.searchsorted(w["tS"])
        seg = hi[a:last + 1] >= F if S < F else lo[a:last + 1] <= F
        k = np.nonzero(seg)[0]
        hours = None if not len(k) else int(k[0] + 1)
        week_h = int((w["tE"] - w["tS"]) / pd.Timedelta(hours=1)) + 1
        rows.append({"friday": w["friday"], "gap": S / F - 1, "hours_to_fill": hours,
                     "same_week": hours is not None and hours <= week_h})
    return rows


def fill_summary(rows, kind="futures"):
    """Shares filled: in 24 hours (spot) or the first session (futures), the same CME week, 4 weeks, ever."""
    n = len(rows)
    if n == 0:
        return {"gaps": 0}
    if kind == "spot":
        t = np.array([np.inf if r["hours_to_fill"] is None else r["hours_to_fill"] for r in rows], dtype=float)
        out = {"gaps": n, "filled_24h": float((t <= 24).mean()),
               "filled_same_week": float(np.mean([r["same_week"] for r in rows])),
               "filled_4_weeks": float((t <= 28 * 24).mean()), "filled_ever": float(np.isfinite(t).mean()),
               "median_hours_to_fill": float(np.median(t[np.isfinite(t)])) if np.isfinite(t).any() else None}
    else:
        s = np.array([np.inf if r["sessions_to_fill"] is None else r["sessions_to_fill"] for r in rows], dtype=float)
        dd = np.array([np.inf if r["days_to_fill"] is None else r["days_to_fill"] for r in rows], dtype=float)
        out = {"gaps": n, "filled_first_session": float((s == 0).mean()),
               "filled_same_week": float((s <= 4).mean()), "filled_4_weeks": float((dd <= 28).mean()),
               "filled_ever": float(np.isfinite(s).mean()),
               "median_days_to_fill": float(np.median(dd[np.isfinite(dd)])) if np.isfinite(dd).any() else None}
    g = np.array([abs(r["gap"]) for r in rows])
    out["median_abs_gap_pct"] = float(np.median(g) * 100)
    out["share_gaps_under_0.3pct"] = float((g < 0.003).mean())
    return out


def run_cme(h, daily, fut, start, end, tests=True, nrand=NRAND):
    """The CME gap rule on spot BTC over [start, end] (h, daily and fut already cut at end)."""
    we = cme_weekends(h, start, end)
    pend = h.index[h.index.searchsorted(pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)) - 1]
    I, K = grid(daily)
    i0, i1 = day_index(daily, start, end)
    hold_eq = pd.Series(evaluate(I, K, [(2 * i0, None)], CRYPTO_SIDE, 2 * i0, 2 * i1 + 1)[1::2],
                        index=daily.index[i0:i1 + 1])
    w_hold = weekly(hold_eq, "BTC")
    res = {"period": [start, end], "weekends": len(we)}
    ih0 = int(h.index.searchsorted(pd.Timestamp(start, tz="UTC")))
    ih1 = int(h.index.get_loc(pend))
    for mode in ("frozen", "long", "notime", "min1"):
        tr = cme_trades(h, we, mode, period_end=pend)
        eq = cme_daily_equity(h, tr, start, end)
        rows = [{"open": t["reason"] == "open", "gross": t["gross"], "net": t["net"]} for t in tr]
        s = summarize(eq, rows, start, end, None, "BTC")
        s["time_in_market"] = float(sum(t["hours"] for t in tr) / (ih1 - ih0 + 1))
        s["filled_share"] = float(np.mean([t["reason"] == "filled" for t in tr])) if tr else None
        s["median_hours"] = float(np.median([t["hours"] for t in tr])) if tr else None
        for side, name in ((1, "long_side"), (-1, "short_side")):
            sub = [(r, t) for r, t in zip(rows, tr) if t["side"] == side and not r["open"]]
            nets = np.array([r["net"] for r, _ in sub])
            s[name] = {"trades": len(sub), "hit_rate_net": float((nets > 0).mean()) if sub else None,
                       "hit_rate_gross": float(np.mean([r["gross"] > 0 for r, _ in sub])) if sub else None,
                       "avg_trade": float(nets.mean()) if sub else None,
                       "compounded": float(np.prod(1 + nets) - 1) if sub else None,
                       "filled_share": float(np.mean([t["reason"] == "filled" for _, t in sub])) if sub else None}
        if mode == "frozen":
            s["trade_list"] = [{k: t[k] for k in ("friday", "side", "gap", "reason", "hours", "gross", "net")}
                               for t in tr]
            tr0 = cme_trades(h, we, mode, period_end=pend, cost=0.0)
            eq0 = cme_daily_equity(h, tr0, start, end, cost=0.0)
            eq5 = cme_daily_equity(h, tr, start, end, cash_rate=0.05)
            s["sens_zero_cost"] = {"total_return": float(eq0.iloc[-1] - 1), "end_2000": float(2000 * eq0.iloc[-1])}
            s["sens_cash5"] = {"total_return": float(eq5.iloc[-1] - 1), "end_2000": float(2000 * eq5.iloc[-1])}
            if tests:
                rand = random_totals_hourly(h, ih0, ih1, tr, nrand=nrand)
                s["tests"] = _tests(weekly(eq, "BTC"), w_hold, None, rand, float(eq.iloc[-1] - 1))
        res[mode] = s
    res["hold"] = summarize(hold_eq, [], start, end, None, "BTC")
    spot_rows = spot_fill_stats(h, we, end)
    res["spot_fill"] = fill_summary(spot_rows, "spot")
    fg = [r for r in futures_gaps(fut) if start <= r["before"] <= end]
    res["futures_fill"] = fill_summary(fg)
    res["futures_fill_no_expiry"] = fill_summary([r for r in fg if not r["expiry_weekend"]])
    by_fri = {r["friday"]: r for r in spot_rows}
    agree = [np.sign(r["gap"]) == np.sign(by_fri[r["before"]]["gap"]) for r in fg if r["before"] in by_fri]
    res["direction_agreement"] = {"pairs": len(agree), "share_same_direction": float(np.mean(agree)) if agree else None}
    unf = sorted([r for r in fg if r["fill_date"] is None], key=lambda r: -abs(r["gap"]))
    res["futures_unfilled_biggest"] = [{k: r[k] for k in ("before", "F", "S", "gap")} for r in unf[:10]]
    res["futures_gaps"] = fg
    return res
