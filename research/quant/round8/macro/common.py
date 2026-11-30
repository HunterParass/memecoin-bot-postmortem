"""Shared loaders, signals and the rule engine of the recession-signal study (research/quant/round8/macro).

Raw files live in a scratch folder (fetch.sh); nothing here downloads. Months are pandas Periods ('M').
A "decision month" m starts at the close of the first trading day of month m (when the switch is made) and ends at
the close of the first trading day of month m+1 (PLAN.md section 2).
"""
import html
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

COST = 0.0005  # per switch, either direction
FIT_LAST = pd.Period("1999-12", "M")
SCORE_FIRST = pd.Period("2000-01", "M")
SCORE_LAST = pd.Period("2026-11", "M")
LEVEL = 0.05 / 10  # 5 rules x 2 routes
GRIDS = {
    "YC3M": [{"L": L, "H": H} for L in (0, 6) for H in (0, 6, 12, 18)],
    "YC2Y": [{"L": L, "H": H} for L in (0, 6) for H in (0, 6, 12, 18)],
    "SAHM": [{"theta": t} for t in (0.3, 0.4, 0.5)],
    "GT": [{"p": p, "n": n} for p in (8, 10, 12) for n in (6, 12)],
}
DEFAULTS = {"YC3M": {"L": 0, "H": 0}, "YC2Y": {"L": 0, "H": 0}, "SAHM": {"theta": 0.5}, "GT": {"p": 10, "n": 12}}
# Employment Situation delays that broke the usual "month x is public by the first trading day of x+2" (PLAN 2).
LATE_RELEASE = {pd.Period("2025-09", "M"): pd.Timestamp("2025-11-20")}
NEVER_PUBLISHED = {pd.Period("2025-10", "M")}


# ---------------------------------------------------------------------------------------------- loaders

def load_h15(root):
    """Monthly averages: 10y and 2y CMT, 3-month bill (secondary market, discount). Columns y10, y2, tb3."""
    want = {"RIFLGFCY10_N.M": "y10", "RIFLGFCY02_N.M": "y2", "RIFSGFSM03_N.M": "tb3"}
    out = {}
    with zipfile.ZipFile(Path(root) / "h15" / "FRB_H15.zip") as z, z.open("H15_data.xml") as f:
        for _, el in ET.iterparse(f, events=("end",)):
            if el.tag.endswith("}Series"):
                name = el.attrib.get("SERIES_NAME")
                if name in want:
                    vals = {}
                    for ob in el:
                        if ob.tag.endswith("}Obs") and ob.attrib.get("OBS_STATUS") == "A":
                            vals[pd.Period(ob.attrib["TIME_PERIOD"][:7], "M")] = float(ob.attrib["OBS_VALUE"])
                    out[want[name]] = pd.Series(vals)
                el.clear()
    return pd.DataFrame(out).sort_index()


def bond_equivalent(discount_pct):
    """3-month bill discount rate (%) to bond-equivalent yield (%): 365 d / (360 - 91 d)."""
    d = np.asarray(discount_pct, dtype=float) / 100
    return 100 * 365 * d / (360 - 91 * d)


def load_treasury_curve(root):
    frames = []
    for p in sorted((Path(root) / "treasury").glob("curve_*.csv")):
        df = pd.read_csv(p)
        df["Date"] = pd.to_datetime(df["Date"], format="%m/%d/%Y")
        frames.append(df[["Date", "3 Mo", "2 Yr", "10 Yr"]])
    df = pd.concat(frames).drop_duplicates("Date").set_index("Date").sort_index()
    return df.rename(columns={"3 Mo": "m3", "2 Yr": "y2", "10 Yr": "y10"}).astype(float)


def load_treasury_bills(root):
    frames = []
    for p in sorted((Path(root) / "treasury").glob("bills_*.csv")):
        df = pd.read_csv(p)
        df["Date"] = pd.to_datetime(df["Date"], format="%m/%d/%Y")
        frames.append(df[["Date", "13 WEEKS BANK DISCOUNT"]])
    df = pd.concat(frames).drop_duplicates("Date").set_index("Date").sort_index()
    return df["13 WEEKS BANK DISCOUNT"].astype(float)


def _xlsx_rows(path):
    """Minimal xlsx reader (stdlib only): yields lists of cell values (str or float) of the first sheet."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(path) as z:
        strings = []
        with z.open("xl/sharedStrings.xml") as f:
            for _, el in ET.iterparse(f):
                if el.tag == ns + "si":
                    strings.append("".join(t.text or "" for t in el.iter(ns + "t")))
                    el.clear()
        with z.open("xl/worksheets/sheet1.xml") as f:
            for _, el in ET.iterparse(f):
                if el.tag != ns + "row":
                    continue
                row = {}
                for c in el.iter(ns + "c"):
                    ref = re.match(r"([A-Z]+)", c.attrib["r"]).group(1)
                    col = 0
                    for ch in ref:
                        col = col * 26 + ord(ch) - 64
                    v = c.find(ns + "v")
                    if v is None:
                        continue
                    if c.attrib.get("t") == "s":
                        row[col - 1] = strings[int(v.text)]
                    elif c.attrib.get("t") in ("str", "e"):
                        row[col - 1] = v.text
                    else:
                        row[col - 1] = float(v.text)
                el.clear()
                if row:
                    yield [row.get(i) for i in range(max(row) + 1)]


def vintage_date(name):
    """RUCyyQq -> the vintage's date (the 15th of the quarter's middle month)."""
    yy, q = int(name[3:5]), int(name[6])
    year = 1900 + yy if yy >= 60 else 2000 + yy
    return pd.Timestamp(year=year, month=3 * q - 1, day=15)


def load_philly(root):
    """Real-time unemployment: DataFrame, index = data month, columns = vintage dates (NaN where absent)."""
    rows = list(_xlsx_rows(Path(root) / "philly" / "rucQvMd.xlsx"))
    head = rows[0]
    cols = [vintage_date(h) for h in head[1:]]
    data = {}
    for r in rows[1:]:
        if r[0] is None:
            continue
        m = pd.Period(str(r[0]).replace(":", "-"), "M")
        vals = []
        for v in (r[1:] + [None] * len(cols))[: len(cols)]:
            vals.append(float(v) if isinstance(v, float) else np.nan)
        data[m] = vals
    df = pd.DataFrame.from_dict(data, orient="index", columns=cols).sort_index()
    df.columns.name = "vintage"
    return df


def load_bls(root):
    vals = {}
    for p in sorted((Path(root) / "bls").glob("LNS14000000_*.json")):
        j = json.loads(p.read_text())
        for d in j["Results"]["series"][0]["data"]:
            if d["period"].startswith("M") and d["period"] != "M13":
                try:
                    vals[pd.Period(f"{d['year']}-{d['period'][1:]}", "M")] = float(d["value"])
                except ValueError:
                    pass  # "-" for a month with no data
    return pd.Series(vals).sort_index()


def load_french(root):
    """Daily market total return and RF (decimals), French's CRSP value-weighted market."""
    with zipfile.ZipFile(Path(root) / "french" / "F-F_Research_Data_Factors_daily_CSV.zip") as z:
        text = z.read(z.namelist()[0]).decode("latin-1")
    rows = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 5 and re.fullmatch(r"\d{8}", parts[0]):
            rows.append((pd.Timestamp(parts[0]), float(parts[1]), float(parts[4])))
    df = pd.DataFrame(rows, columns=["date", "mkt_rf", "rf"]).set_index("date")
    return pd.DataFrame({"mkt": (df.mkt_rf + df.rf) / 100, "rf": df.rf / 100})


def load_spy(root):
    """SPY daily total return (close plus the dividend on its ex-date) and close, New York dates."""
    j = json.loads((Path(root) / "yahoo" / "SPY.json").read_text())["chart"]["result"][0]
    ts = pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert("America/New_York").normalize().tz_localize(None)
    close = pd.Series(j["indicators"]["quote"][0]["close"], index=ts, dtype=float)
    close = close[~close.index.duplicated(keep="last")].dropna()
    div = pd.Series(0.0, index=close.index)
    for d in (j.get("events", {}).get("dividends", {}) or {}).values():
        day = pd.Timestamp(d["date"], unit="s", tz="UTC").tz_convert("America/New_York").normalize().tz_localize(None)
        if day in div.index:
            div[day] += float(d["amount"])
    ret = (close + div) / close.shift(1) - 1
    return pd.DataFrame({"close": close, "div": div, "ret": ret})


def load_nber(root):
    """NBER peaks and troughs (monthly) since 1945 from the committee's table."""
    t = (Path(root) / "nber" / "cycles.html").read_text(encoding="utf-8")
    t = html.unescape(re.sub(r"<[^>]+>", "|", t[t.find("Peak Month"):]))
    months = re.findall(r"([A-Z][a-z]+ \d{4}) \(\d{4}Q\d\)", t)
    pairs = [(pd.Period(pd.Timestamp(months[i]), "M"), pd.Period(pd.Timestamp(months[i + 1]), "M"))
             for i in range(1, len(months) - 1, 2)]  # the first entry is a lone trough (Dec 1854)
    return [(p, tr) for p, tr in pairs if p.year >= 1945]


# ---------------------------------------------------------------------------------------------- daily series

def market_daily(root, use="french"):
    """Daily market total return and cash. use='french': French to its last day, then SPY's total return and the
    Treasury 13-week bill. use='spy': SPY's total return throughout (cash: French RF, then the Treasury bill)."""
    fr = load_french(root)
    spy = load_spy(root)
    bills = load_treasury_bills(root)
    last_fr = fr.index[-1]
    tail_days = spy.index[spy.index > last_fr]
    # the rate known at the previous close earns the day
    tail_rf = bills.reindex(bills.index.union(tail_days)).ffill().shift(1).reindex(tail_days) / 100 / 252
    if use == "french":
        mkt = pd.concat([fr.mkt, spy.ret.reindex(tail_days)])
    else:
        mkt = spy.ret.dropna()
    rf = pd.concat([fr.rf, tail_rf])
    df = pd.DataFrame({"mkt": mkt}).join(rf.rename("rf"), how="left")
    return df.dropna(), last_fr


def decision_months(daily, last_day=None):
    """Per decision month: execution day (first trading day), market and cash returns over the decision month,
    and the total-return level at the last close of the previous calendar month."""
    d = daily if last_day is None else daily[daily.index <= last_day]
    days = d.index
    per = days.to_period("M")
    first_day = pd.Series(days, index=days).groupby(per).first()
    last_close = pd.Series(days, index=days).groupby(per).last()
    level = (1 + d.mkt).cumprod()
    lm = np.concatenate([[0.0], np.cumsum(np.log1p(d.mkt.to_numpy()))])  # lm[i] = log level after day i-1
    lr = np.concatenate([[0.0], np.cumsum(np.log1p(d.rf.to_numpy()))])
    pos = {day: i for i, day in enumerate(days)}
    rows = []
    months = list(first_day.index)
    for i, m in enumerate(months):
        start = first_day[m]
        end = first_day[months[i + 1]] if i + 1 < len(months) else days[-1]
        a, b = pos[start] + 1, pos[end] + 1  # days after start, through end
        prev = m - 1
        rows.append({
            "month": m, "exec_day": start, "end_day": end,
            "mkt": float(np.expm1(lm[b] - lm[a])), "rf": float(np.expm1(lr[b] - lr[a])),
            "level_prev": float(level[last_close[prev]]) if prev in last_close.index else np.nan,
        })
    return pd.DataFrame(rows).set_index("month")


def calendar_months(daily, last_day=None):
    """Same-close sensitivity: calendar-month returns; level at the previous month's last close."""
    d = daily if last_day is None else daily[daily.index <= last_day]
    per = d.index.to_period("M")
    mkt = (1 + d.mkt).groupby(per).prod() - 1
    rf = (1 + d.rf).groupby(per).prod() - 1
    level = (1 + d.mkt).cumprod().groupby(per).last()
    exec_day = pd.Series(d.index, index=d.index).groupby(per).first()
    df = pd.DataFrame({"exec_day": exec_day, "mkt": mkt, "rf": rf, "level_prev": level.shift(1)})
    df.index.name = "month"
    return df


# ---------------------------------------------------------------------------------------------- signals

def spreads(h15):
    s = pd.DataFrame(index=h15.index)
    s["s3m"] = h15.y10 - bond_equivalent(h15.tb3)
    s["s2y"] = h15.y10 - h15.y2
    return s


def curve_out(spread, months, L, H):
    """Out for decision month m when data month m-1 lies in [start + L, end + H] of an inversion episode."""
    sp = spread.dropna()
    neg = sp < 0
    episodes = []
    start = None
    prev = None
    for m, v in neg.items():
        if v and start is None:
            start = m
        if not v and start is not None:
            episodes.append((start, prev))
            start = None
        prev = m
    if start is not None:
        episodes.append((start, prev))  # still inverted at the last month
    out = pd.Series(False, index=months, dtype=object)
    for m in months:
        x = m - 1
        if x not in sp.index:
            out[m] = np.nan
            continue
        out[m] = any(s + L <= x <= e + H and s + L <= e + H for s, e in episodes if s <= x)
    return out


def realtime_unemployment(vint, exec_day, month, revised=False):
    """The unemployment history as known at exec_day for decision month `month` (PLAN section 3).

    Returns a Series of data months (up to month-2, the delays in LATE_RELEASE / NEVER_PUBLISHED applied)."""
    last = month - 2
    while last in NEVER_PUBLISHED or (last in LATE_RELEASE and LATE_RELEASE[last] > exec_day):
        last -= 1
    cols = vint.columns
    if revised:
        base = vint[cols[-1]]
        s = base.loc[:last].dropna()
        return s[[m not in NEVER_PUBLISHED for m in s.index]]
    usable = [c for c in cols if c <= exec_day]
    base_col = usable[-1] if usable else cols[0]
    s = vint[base_col].loc[:last].dropna()
    got_to = s.index[-1] if len(s) else None
    extra = {}
    m = (got_to + 1) if got_to is not None else vint.index[0]
    while m <= last:
        if m not in NEVER_PUBLISHED:
            later = vint.loc[m, [c for c in cols if c > base_col]].dropna() if m in vint.index else pd.Series()
            if len(later):
                extra[m] = float(later.iloc[0])
        m += 1
    if extra:
        s = pd.concat([s, pd.Series(extra)])
    return s[[m not in NEVER_PUBLISHED for m in s.index]]


def sahm_value(u):
    """Sahm indicator at the last month of u: 3-month average minus the lowest 3-month average of the previous
    12 months. Missing months are skipped (averages use the months that exist)."""
    u = u.dropna()
    if len(u) == 0:
        return np.nan
    full = pd.period_range(u.index[0], u.index[-1], freq="M")
    s = u.reindex(full)
    ma3 = s.rolling(3, min_periods=1).mean()  # pandas skips a missing month inside the window
    ma3.iloc[:2] = np.nan  # no full 3-month window yet
    x = full[-1]
    prev = ma3.loc[x - 12: x - 1].dropna()
    if len(prev) < 12 or pd.isna(ma3[x]):
        return np.nan
    return float(ma3[x] - prev.min())


def growth_flag(u, n):
    """Unemployment (last known month) above its n-month average, that month included."""
    u = u.dropna()
    if len(u) == 0:
        return np.nan
    x = u.index[-1]
    window = u.loc[x - n + 1: x]
    if (x - n + 1) < u.index[0]:
        return np.nan
    return bool(u[x] > window.mean() + 1e-12)


def macro_inputs(vint, dm, revised=False):
    """Per decision month: Sahm value, growth flags for n in {6, 12}, the last known data month."""
    rows = {}
    for m, r in dm.iterrows():
        u = realtime_unemployment(vint, r.exec_day, m, revised=revised)
        rows[m] = {"sahm": sahm_value(u), "g6": growth_flag(u, 6), "g12": growth_flag(u, 12),
                   "u_last": u.index[-1] if len(u) else None, "u": float(u.iloc[-1]) if len(u) else np.nan}
    return pd.DataFrame.from_dict(rows, orient="index")


def trend_below(dm, p):
    """Total-return level at the previous month's last close below its p-month average (that month included)."""
    lv = dm.level_prev
    ma = lv.rolling(p, min_periods=p).mean()
    out = (lv < ma).astype(object)
    out[ma.isna()] = np.nan
    return out


def rule_out(name, setting, dm, sp, macro, frozen=None):
    """Out-of-the-market flag per decision month (True = T-bills); NaN where the rule cannot run yet."""
    months = dm.index
    if name in ("YC3M", "YC2Y"):
        col = "s3m" if name == "YC3M" else "s2y"
        return curve_out(sp[col], months, setting["L"], setting["H"])
    if name == "SAHM":
        v = macro.sahm.reindex(months)
        out = (v >= setting["theta"] - 1e-9).astype(object)
        out[v.isna()] = np.nan
        return out
    if name == "GT":
        g = macro["g%d" % setting["n"]].reindex(months)
        t = trend_below(dm, setting["p"])
        out = pd.Series(np.nan, index=months, dtype=object)
        ok = g.notna() & t.notna()
        out[ok] = (g[ok].astype(bool) & t[ok].astype(bool))
        return out
    if name == "TREND":
        return trend_below(dm, setting["p"])
    if name == "ANY2":
        parts = [rule_out(k, frozen[k], dm, sp, macro) for k in ("YC3M", "SAHM", "GT")]
        df = pd.concat(parts, axis=1)
        out = pd.Series(np.nan, index=months, dtype=object)
        ok = df.notna().all(axis=1)
        out[ok] = df[ok].astype(bool).sum(axis=1) >= 2
        return out
    raise ValueError(name)


# ---------------------------------------------------------------------------------------------- engine

def run(out, mkt, rf, cost=COST):
    """Net decision-month returns of an in/out rule. out: bool array. The first month has no entry cost."""
    out = np.asarray(out, dtype=bool)
    r = np.where(out, rf, mkt)
    sw = np.zeros(len(out), dtype=bool)
    sw[1:] = out[1:] != out[:-1]
    return (1 + r) * np.where(sw, 1 - cost, 1.0) - 1, int(sw.sum())


def run_matrix(outs, mkt, rf, cost=COST):
    """Vectorised run() for many paths (rows)."""
    outs = np.asarray(outs, dtype=bool)
    r = np.where(outs, rf[None, :], mkt[None, :])
    sw = np.zeros_like(outs)
    sw[:, 1:] = outs[:, 1:] != outs[:, :-1]
    return (1 + r) * np.where(sw, 1 - cost, 1.0) - 1


def sharpe(r, rf):
    """Annualised Sharpe of excess returns; works on 1-D or on rows of a 2-D array."""
    ex = r - rf
    sd = ex.std(axis=-1, ddof=1)
    return np.where(sd > 0, ex.mean(axis=-1) / np.where(sd > 0, sd, 1) * np.sqrt(12), 0.0)


def mean_log(r):
    return np.log1p(r).mean(axis=-1)


def cagr(r):
    return float(np.exp(12 * np.log1p(r).mean()) - 1)


def max_drawdown(r):
    v = np.cumprod(1 + np.asarray(r))
    v = np.concatenate([[1.0], v])
    return float((v / np.maximum.accumulate(v) - 1).min())


def spells(out):
    """Run-length encoding: list of (state, length)."""
    out = np.asarray(out, dtype=bool)
    res = []
    i = 0
    while i < len(out):
        j = i
        while j < len(out) and out[j] == out[i]:
            j += 1
        res.append((bool(out[i]), j - i))
        i = j
    return res


def random_placements(out, n, rng):
    """n random paths with the rule's out-spells (same lengths, random order) at random places: the in-months are
    split at random into the gaps (inner gaps >= 1; an end gap is 0 only where the rule itself is out at that end).
    Keeps time out, the number of switches and so the costs exactly."""
    out = np.asarray(out, dtype=bool)
    T = len(out)
    sp = spells(out)
    outs_len = [ln for st, ln in sp if st]
    k = len(outs_len)
    if k == 0:
        return np.zeros((n, T), dtype=bool)
    n_in = T - sum(outs_len)
    starts_out, ends_out = bool(out[0]), bool(out[-1])
    mins = np.ones(k + 1, dtype=int)
    mins[0] = 0 if starts_out else 1
    mins[-1] = 0 if ends_out else 1
    fixed_zero = np.zeros(k + 1, dtype=bool)
    fixed_zero[0], fixed_zero[-1] = starts_out, ends_out
    free = np.flatnonzero(~fixed_zero)
    rem = n_in - int(mins.sum())
    paths = np.zeros((n, T), dtype=bool)
    for i in range(n):
        gaps = mins.copy()
        if rem > 0 and len(free):
            g = len(free)
            cuts = np.sort(rng.choice(rem + g - 1, g - 1, replace=False)) if g > 1 else np.array([], dtype=int)
            parts = np.diff(np.concatenate([[-1], cuts, [rem + g - 1]])) - 1
            gaps[free] += parts
        order = rng.permutation(outs_len)
        pos = 0
        for j in range(k):
            pos += gaps[j]
            paths[i, pos: pos + order[j]] = True
            pos += order[j]
    return paths


def block_indices(T, n, block, rng):
    """Circular block bootstrap index matrix (n x T)."""
    nb = int(np.ceil(T / block))
    starts = rng.integers(0, T, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % T
    return idx.reshape(n, -1)[:, :T]


def summarize(r, rf, out=None, mkt=None):
    r = np.asarray(r)
    d = {"cagr": cagr(r), "sharpe": float(sharpe(r, rf)), "maxdd": max_drawdown(r), "end_2000": 2000 * float(np.prod(1 + r)),
         "months": int(len(r))}
    if out is not None:
        out = np.asarray(out, dtype=bool)
        d["months_out"] = int(out.sum())
        d["share_out"] = float(out.mean())
        d["switches"] = int((out[1:] != out[:-1]).sum())
        d["switches_per_year"] = d["switches"] / (len(out) / 12)
        d["sales"] = int((~out[:-1] & out[1:]).sum())
    return d
