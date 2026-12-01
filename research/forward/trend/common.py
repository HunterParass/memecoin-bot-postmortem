"""Shared code for the trend study: loading the raw downloads, the rules, the backtest, the metrics and the tests.

Conventions (PLAN.md): a signal is computed at a close from data up to that close; the trade happens at the next
trading day's close (lag 1), so the weight it sets earns the return of the day after the trade. Costs are charged on
the trade day as a fraction of the portfolio.
"""
import glob
import json
import os
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R6TREND_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r6trend")

STOCK_SIDE = 0.0002          # 2 bps a side, on the fund and on the T-bill fund: 4 bps a full switch
CRYPTO_SIDE = 0.0015         # 0.10% taker + 0.05% slippage
SOL_SIDE = 0.0020            # plus 0.05% for the JitoSOL <-> SOL swap
SOL_STAKE = 0.067            # JitoSOL, realized over the last two years (round 4)
USDC_RATE = 0.05             # crypto cash sensitivity
STOCK_END = "2026-11-27"     # last complete US trading day (the download also holds today's unfinished bar)
CRYPTO_END = "2026-11-29"    # last complete UTC day

# ---------------------------------------------------------------- loading


def load_yahoo(t):
    """Daily close (split-adjusted) and cash dividend by New York trading date."""
    with open(os.path.join(RAW, "yahoo", f"{t}.json")) as f:
        d = json.load(f)["chart"]["result"][0]
    off = d["meta"]["gmtoffset"]
    ts = np.array(d["timestamp"], dtype="int64")
    q = d["indicators"]["quote"][0]
    df = pd.DataFrame({"close": q["close"]}, index=pd.to_datetime(ts + off, unit="s").normalize())
    df.index.name = "date"
    div = pd.Series(0.0, index=df.index)
    for k, v in (d.get("events", {}) or {}).get("dividends", {}).items():
        day = pd.to_datetime(int(k) + off, unit="s").normalize()
        if day in div.index:
            div[day] += float(v["amount"])
        else:
            raise ValueError(f"{t}: dividend on a day without a bar: {day}")
    df["div"] = div
    n0 = len(df)
    df = df[~df.index.duplicated(keep="last")]
    df = df.dropna(subset=["close"])
    dropped = n0 - len(df)
    df = df[df.index <= pd.Timestamp(STOCK_END)].copy()
    df.attrs["dropped"] = dropped
    return df


def tr_level(df):
    """Total-return level from close and dividends (ex-date): (close + div) / previous close."""
    r = (df["close"] + df["div"]) / df["close"].shift(1) - 1.0
    r.iloc[0] = 0.0
    return (1.0 + r).cumprod()


def _french_csv(path, start_marker_cols=3):
    with zipfile.ZipFile(path) as z:
        txt = z.read(z.namelist()[0]).decode("latin-1")
    rows = []
    for line in txt.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= start_marker_cols and parts[0].isdigit() and len(parts[0]) == 8:
            rows.append(parts)
        elif rows and not (parts and parts[0].isdigit()):
            break           # the daily file has one table; stop at the first non-data line after it
    return rows


def load_french_us():
    """US market daily: total return (Mkt-RF + RF) and RF, as fractions."""
    rows = _french_csv(os.path.join(RAW, "french", "F-F_Research_Data_Factors_daily_CSV.zip"))
    idx = pd.to_datetime([r[0] for r in rows], format="%Y%m%d")
    mkt_rf = np.array([float(r[1]) for r in rows]) / 100
    rf = np.array([float(r[4]) for r in rows]) / 100
    return pd.DataFrame({"ret": mkt_rf + rf, "rf": rf}, index=idx)


def load_french_devexus():
    """Developed ex-US market daily total return in US dollars (Mkt-RF + RF)."""
    rows = _french_csv(os.path.join(RAW, "french", "Developed_ex_US_3_Factors_Daily_CSV.zip"))
    idx = pd.to_datetime([r[0] for r in rows], format="%Y%m%d")
    mkt_rf = np.array([float(r[1]) for r in rows]) / 100
    rf = np.array([float(r[4]) for r in rows]) / 100
    return pd.DataFrame({"ret": mkt_rf + rf, "rf": rf}, index=idx)


def load_tbill():
    """US Treasury daily 13-week bill rate (bank discount, % a year); FRED's DTB3 refused this proxy."""
    parts = []
    for p in sorted(glob.glob(os.path.join(RAW, "treasury", "bills_*.csv"))):
        df = pd.read_csv(p)
        parts.append(pd.Series(pd.to_numeric(df["13 WEEKS BANK DISCOUNT"], errors="coerce").values,
                               index=pd.to_datetime(df["Date"], format="%m/%d/%Y")))
    s = pd.concat(parts).sort_index()
    return s[~s.index.duplicated(keep="last")].dropna()


def load_binance(sym):
    """Daily close by UTC day (the candle's open time)."""
    rows = []
    for p in sorted(glob.glob(os.path.join(RAW, "binance", f"{sym}-1d-*.zip"))):
        with zipfile.ZipFile(p) as z:
            txt = z.read(z.namelist()[0]).decode()
        for line in txt.splitlines():
            parts = line.split(",")
            if not parts[0].strip().isdigit():
                continue            # a header line
            t = int(parts[0])
            t = t // 1000 if t > 10**14 else t      # microseconds from 2025 on
            rows.append((t, float(parts[4])))
    s = pd.Series(dict(rows))
    s.index = pd.to_datetime(s.index, unit="ms").normalize()
    s = s.sort_index()
    s = s[~s.index.duplicated(keep="last")]
    return s[s.index <= pd.Timestamp(CRYPTO_END)]


def stock_cash(index):
    """Daily T-bill return on the given trading days: French RF to its last day, then the 13-week bill / 100 / 252."""
    fr = load_french_us()["rf"]
    dt = load_tbill().reindex(index, method="ffill") / 100 / 252
    c = fr.reindex(index)
    after = index > fr.index[-1]
    c[after] = dt[after]
    if c.isna().any():
        raise ValueError(f"cash missing on {int(c.isna().sum())} days")
    return c


def crypto_ann():
    return 365


# ---------------------------------------------------------------- signals (target weight at each close)

def month_end_mask(index):
    s = pd.Series(index, index=index)
    return (s.dt.to_period("M") != s.shift(-1).dt.to_period("M")).values


def sig_sma(level, n):
    lv = np.asarray(level, float)
    sma = pd.Series(lv).rolling(n).mean().values
    out = (lv > sma).astype(float)
    out[np.isnan(sma)] = np.nan
    return out


def sig_cross(level, fast, slow):
    s = pd.Series(np.asarray(level, float))
    f, sl = s.rolling(fast).mean().values, s.rolling(slow).mean().values
    out = (f > sl).astype(float)
    out[np.isnan(sl)] = np.nan
    return out


def _monthly_to_daily(index, me, vals):
    """vals is given at month-end closes (me mask); carry it until the next month-end close."""
    out = np.full(len(index), np.nan)
    out[me] = vals
    return pd.Series(out).ffill().values


def sig_faber(index, level, n):
    me = month_end_mask(index)
    lm = np.asarray(level, float)[me]
    sma = pd.Series(lm).rolling(n).mean().values
    v = (lm > sma).astype(float)
    v[np.isnan(sma)] = np.nan
    return _monthly_to_daily(index, me, v)


def sig_abs(index, level, cash_level, months):
    me = month_end_mask(index)
    lm, cm = np.asarray(level, float)[me], np.asarray(cash_level, float)[me]
    ra = lm / pd.Series(lm).shift(months).values - 1
    rc = cm / pd.Series(cm).shift(months).values - 1
    v = (ra > rc).astype(float)
    v[np.isnan(ra)] = np.nan
    return _monthly_to_daily(index, me, v)


def sig_vol(index, ret, window, target, ann):
    me = month_end_mask(index)
    r2 = pd.Series(np.asarray(ret, float) ** 2)
    sig = np.sqrt(ann * r2.rolling(window).mean().values)
    w = np.minimum(1.0, target / sig)
    w[np.isnan(sig)] = np.nan
    return _monthly_to_daily(index, me, w[me])


def sig_gem(index, levels, cash_level, months):
    """levels: [US, Intl, Bonds]. Returns the asset index held (0, 1, 2) at each close, as float (nan early)."""
    me = month_end_mask(index)
    rs = []
    for lv in levels:
        lm = np.asarray(lv, float)[me]
        rs.append(lm / pd.Series(lm).shift(months).values - 1)
    cm = np.asarray(cash_level, float)[me]
    rc = cm / pd.Series(cm).shift(months).values - 1
    us, intl = rs[0], rs[1]
    v = np.where(us > rc, np.where(intl > us, 1.0, 0.0), 2.0)
    v[np.isnan(us) | np.isnan(intl) | np.isnan(rc) | np.isnan(rs[2])] = np.nan
    return _monthly_to_daily(index, me, v)


# ---------------------------------------------------------------- execution

def held_from_target(target, lag=1):
    """Weight earning day d's return: the target set at close d-1-lag (trade at close d-1)."""
    h = np.full(len(target), np.nan)
    k = 1 + lag
    h[k:] = np.asarray(target, float)[:-k]
    return h


def net_returns(held, r, c, side, cash_side=None, ann=252):
    """held: weight in the asset; r: asset daily return; c: cash daily return. Cost on the trade day (the close
    before the weight changes): side x |change| on the asset, plus cash_side x |change| on the cash fund."""
    held = np.asarray(held, float)
    cs = side if cash_side is None else cash_side
    dw = np.zeros(len(held))
    dw[:-1] = np.abs(np.diff(held))
    return held * r + (1 - held) * c - (side + cs) * dw


def net_returns_multi(held_idx, rets, side):
    """held_idx: which asset (0..k-1) earns each day; rets: list of daily return arrays. A switch sells one fund and
    buys another: 2 x side."""
    h = np.asarray(held_idx).astype(int)
    R = np.vstack(rets)
    out = R[h, np.arange(len(h))].copy()
    sw = np.zeros(len(h))
    sw[:-1] = (h[1:] != h[:-1]).astype(float)
    return out - 2 * side * sw


# ---------------------------------------------------------------- metrics

def max_dd(r):
    v = np.cumprod(1 + np.asarray(r, float))
    v = np.concatenate([[1.0], v])
    return float((v / np.maximum.accumulate(v) - 1).min())


def sharpe(r, ref, ann):
    x = np.asarray(r, float) - np.asarray(ref, float)
    sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(ann)) if sd > 0 else 0.0


def cagr(r, ann):
    g = float(np.prod(1 + np.asarray(r, float)))
    return g ** (ann / len(r)) - 1


def year_returns(dates, r, min_days):
    s = pd.Series(np.asarray(r, float), index=dates)
    g = s.groupby(s.index.year)
    yr = (1 + s).groupby(s.index.year).prod() - 1
    n = g.size()
    return yr[n >= min_days]


def spells(x):
    """Run-length encoding: (values, lengths)."""
    x = np.asarray(x)
    cut = np.flatnonzero(x[1:] != x[:-1]) + 1
    starts = np.concatenate([[0], cut])
    lens = np.diff(np.concatenate([starts, [len(x)]]))
    return x[starts], lens


def whipsaws(held, level, quick_days):
    """Exits (1 -> 0) later re-entered (0 -> 1) at a higher level. Trade prices are the closes the switches happen
    at: the close before the first day with the new weight."""
    h = np.asarray(held, float)
    lv = np.asarray(level, float)
    exits = [i for i in range(1, len(h)) if h[i - 1] > 0 and h[i] == 0]
    n_exit, n_w, n_quick = len(exits), 0, 0
    for i in exits:
        j = i
        while j < len(h) and h[j] == 0:
            j += 1
        if j >= len(h):
            continue
        if lv[j - 1] > lv[i - 1]:
            n_w += 1
            if j - i <= quick_days:
                n_quick += 1
    return n_exit, n_w, n_quick


def summarize(dates, r, ref, held, ann, hold_r, level=None, quick_days=20, binary=True):
    # calendar years, and the sample's own trading days a year (the French data trade on Saturdays before 1952)
    years = ((dates[-1] - dates[0]).days + 1) / 365.25
    ann_eff = len(r) / years
    yr = year_returns(dates, r, ann // 2)
    hyr = year_returns(dates, hold_r, ann // 2)
    h = np.asarray(held, float)
    dh = np.diff(h)
    out = {
        "start": str(dates[0].date()), "end": str(dates[-1].date()), "days": int(len(r)),
        "cagr": cagr(r, ann_eff), "end_value_2000": 2000 * float(np.prod(1 + r)), "max_dd": max_dd(r),
        "worst_year": float(yr.min()) if len(yr) else None,
        "worst_year_when": int(yr.idxmin()) if len(yr) else None,
        "sharpe": sharpe(r, ref, ann_eff), "time_in": float(h.mean()),
        "switches_per_year": float((dh != 0).sum() / years), "sales_per_year": float((dh < 0).sum() / years),
        "years_beat_hold": int((yr > hyr.reindex(yr.index)).sum()), "years": int(len(yr)),
    }
    if binary and level is not None:
        ne, nw, nq = whipsaws(h, level, quick_days)
        out.update({"exits": ne, "whipsaws": nw, "whipsaws_quick": nq})
    return out


# ---------------------------------------------------------------- tests

def _block_index(n, block, rng, m):
    nb = -(-n // block)
    starts = rng.integers(0, n, size=(m, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return idx.reshape(m, -1)[:, :n]


def _sharpe_rows(x, ann):
    sd = x.std(axis=1, ddof=1)
    return np.where(sd > 0, x.mean(axis=1) / np.where(sd > 0, sd, 1) * np.sqrt(ann), 0.0)


def _maxdd_rows(r):
    v = np.cumprod(1 + r, axis=1)
    v = np.concatenate([np.ones((len(r), 1)), v], axis=1)
    return (v / np.maximum.accumulate(v, axis=1) - 1).min(axis=1)


def block_bootstrap(rule, hold, ref, ann, block, B=10000, seed=1, chunk=200):
    """Paired circular block bootstrap. Returns one-sided, centred P for Sharpe(rule) > Sharpe(hold) and for
    |DD(rule)| < |DD(hold)|."""
    rule, hold, ref = (np.asarray(a, float) for a in (rule, hold, ref))
    n = len(rule)
    d_s = sharpe(rule, ref, ann) - sharpe(hold, ref, ann)
    d_d = max_dd(rule) - max_dd(hold)          # positive = rule's worst fall is smaller
    rng = np.random.default_rng(seed)
    ge_s = ge_d = 0
    done = 0
    while done < B:
        m = min(chunk, B - done)
        idx = _block_index(n, block, rng, m)
        a, b, c = rule[idx], hold[idx], ref[idx]
        ds = _sharpe_rows(a - c, ann) - _sharpe_rows(b - c, ann)
        dd = _maxdd_rows(a) - _maxdd_rows(b)
        ge_s += int((ds - d_s >= d_s).sum())
        ge_d += int((dd - d_d >= d_d).sum())
        done += m
    return (1 + ge_s) / (B + 1), (1 + ge_d) / (B + 1)


def random_held(held, kind, rng, block_id=None):
    """One random timing with the same time in market and switches (PLAN.md section 6)."""
    h = np.asarray(held, float)
    if kind == "binary":
        vals, lens = spells(h)
        ins, outs = lens[vals > 0], lens[vals == 0]
        ins, outs = rng.permutation(ins), rng.permutation(outs)
        seq_l, seq_v = [], []
        ii = oo = 0
        for v in vals:
            if v > 0:
                seq_l.append(ins[ii])
                seq_v.append(1.0)
                ii += 1
            else:
                seq_l.append(outs[oo])
                seq_v.append(0.0)
                oo += 1
        return np.repeat(seq_v, seq_l)
    if kind == "blocks":            # VOL: keep the month blocks in place, permute their weights
        ids, lens = spells(block_id)
        starts = np.concatenate([[0], np.cumsum(lens)[:-1]])
        w = h[starts]
        return np.repeat(rng.permutation(w), lens)
    if kind == "spells":            # GEM: spells (asset, length) in random order
        vals, lens = spells(h)
        p = rng.permutation(len(vals))
        return np.repeat(vals[p], lens[p])
    raise ValueError(kind)


def random_timing(held, kind, make_returns, ref, ann, obs_sharpe, obs_dd, N=10000, seed=2, block_id=None):
    """P that random timing does at least as well as the rule: Sharpe >= rule's; worst fall no deeper."""
    rng = np.random.default_rng(seed)
    ref = np.asarray(ref, float)
    ge_s = ge_d = 0
    for _ in range(N):
        hr = random_held(held, kind, rng, block_id)
        r = make_returns(hr)
        if sharpe(r, ref, ann) >= obs_sharpe - 1e-12:
            ge_s += 1
        if max_dd(r) >= obs_dd - 1e-12:
            ge_d += 1
    return (1 + ge_s) / (N + 1), (1 + ge_d) / (N + 1)


def fixed_mix(r, c, w, dates):
    """Constant weight w in the asset, the rest in cash, rebalanced at each month's first day; no costs."""
    r, c = np.asarray(r, float), np.asarray(c, float)
    mon = pd.Series(dates).dt.to_period("M").values
    out = np.empty(len(r))
    a, b = w, 1 - w
    for i in range(len(r)):
        if i == 0 or mon[i] != mon[i - 1]:
            tot = a + b
            a, b = w * tot, (1 - w) * tot
        tot0 = a + b
        a *= 1 + r[i]
        b *= 1 + c[i]
        out[i] = (a + b) / tot0 - 1
    return out
