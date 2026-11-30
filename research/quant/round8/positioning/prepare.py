"""Build the daily panel (one row per UTC day and coin) from the raw downloads; no return is computed here.

Columns: spot_close, perp_close, fund_day (sum of the funding settlements that end day t: 08:00 and 16:00 of t and
00:00 of t+1), n_settle, fund_src (actual / rebuilt), oi_coin (open interest in coins, last 5-minute row of day t),
oi_rows, and for BTC and ETH a separate ETF table (US trading day, total net flow in US$m).
November 2026 funding is rebuilt from the 1-minute premium index (PLAN section 2); the rebuild is also made for
Sep-Oct 2026 so checks.py can compare it with the real settlements.
Writes CSVs to <scratch>/panel/.
"""
import io
import os
import re
import sys
import zipfile
from html import unescape

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import COINS, SCRATCH, raw_dir

LAST_DAY = pd.Timestamp("2026-11-29")
KCOLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "qv", "count", "tbv", "tbqv", "ignore"]


def read_zip_csv(path, names=None):
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0])
    first = raw.split(b"\n", 1)[0]
    has_header = not first[:1].isdigit()
    return pd.read_csv(io.BytesIO(raw), header=0 if has_header else None, names=None if has_header else names)


def to_time(ms):
    ms = pd.to_numeric(ms)
    unit = np.where(ms > 1e14, 1e3, 1.0)  # Binance spot files from 2025 use microseconds
    return pd.to_datetime((ms / unit).astype("int64"), unit="ms")


def klines(folder, sym):
    frames = []
    for p in sorted(raw_dir(folder).glob(f"{sym}-1d-*.zip")):
        df = read_zip_csv(p, KCOLS)
        df.columns = KCOLS[: len(df.columns)]
        frames.append(df[["open_time", "close"]])
    df = pd.concat(frames)
    df["day"] = to_time(df["open_time"]).dt.normalize()
    df = df.drop_duplicates("day").set_index("day").sort_index()
    return df["close"].astype(float)


def funding_actual(sym):
    frames = [read_zip_csv(p) for p in sorted(raw_dir("binance_funding").glob(f"{sym}-fundingRate-*.zip"))]
    df = pd.concat(frames)
    df["t"] = pd.to_datetime(pd.to_numeric(df["calc_time"]), unit="ms")
    df = df.drop_duplicates("t").sort_values("t")
    return df[["t", "funding_interval_hours", "last_funding_rate"]].rename(
        columns={"funding_interval_hours": "hours", "last_funding_rate": "rate"})


def premium_minutes(sym):
    frames = []
    for p in sorted(raw_dir("binance_premium1m").glob(f"{sym}-1m-*.zip")):
        df = read_zip_csv(p, KCOLS)
        df.columns = KCOLS[: len(df.columns)]
        frames.append(df[["open_time", "close"]])
    df = pd.concat(frames)
    df["t"] = to_time(df["open_time"])
    return df.drop_duplicates("t").set_index("t").sort_index()["close"].astype(float)


def rebuild_funding(prem, start, end, hours=8):
    """Binance's formula: F = (P + clamp(0.01% - P, -0.05%, +0.05%)) x N/8, P = time-weighted (1..n) mean premium."""
    rows = []
    t = start
    while t <= end:
        w = prem[(prem.index >= t - pd.Timedelta(hours=hours)) & (prem.index < t)]
        if len(w) >= 0.9 * hours * 60:
            wt = np.arange(1, len(w) + 1)
            p = float((w.values * wt).sum() / wt.sum())
            rows.append((t, hours, (p + float(np.clip(0.0001 - p, -0.0005, 0.0005))) * hours / 8))
        t += pd.Timedelta(hours=hours)
    return pd.DataFrame(rows, columns=["t", "hours", "rate"])


def settle_day(t):
    """The UTC day whose close a settlement belongs to (00:00 of t+1 counts for day t)."""
    return (t - pd.Timedelta(minutes=1)).dt.normalize()


def metrics_oi(sym):
    out = {}
    for p in sorted(raw_dir("binance_metrics").glob(f"{sym}-metrics-*.zip")):
        day = pd.Timestamp(p.stem.rsplit("-metrics-", 1)[1])
        df = read_zip_csv(p)
        df["t"] = pd.to_datetime(df["create_time"])
        df = df[(df["t"] >= day) & (df["t"] < day + pd.Timedelta(days=1))].sort_values("t")
        oi = pd.to_numeric(df["sum_open_interest"], errors="coerce")
        good = oi[oi > 0]
        out[day] = (float(good.iloc[-1]) if len(good) else np.nan, len(df),
                    df["t"].iloc[-1] if len(df) else pd.NaT)
    s = pd.DataFrame.from_dict(out, orient="index", columns=["oi_coin", "oi_rows", "oi_last_t"])
    return s.sort_index()


def num(cell):
    c = cell.replace(",", "").replace("*", "").strip()
    if c in ("", "-"):
        return np.nan
    neg = c.startswith("(") and c.endswith(")")
    v = float(c.strip("()"))
    return -v if neg else v


def farside(coin):
    t = (raw_dir("farside") / f"{coin}.html").read_text(encoding="utf-8", errors="replace")
    tb = max(re.findall(r"<table.*?</table>", t, flags=re.S), key=len)
    rows = []
    for r in re.findall(r"<tr.*?</tr>", tb, flags=re.S):
        cells = [unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh].*?</t[dh]>", r, flags=re.S)]
        rows.append(cells)
    header = next(r for r in rows if r and r[-1] == "Total")
    out = []
    for r in rows:
        if not r or not re.fullmatch(r"\d{1,2} [A-Z][a-z]{2} \d{4}", r[0]):
            continue  # header, fee, seed and summary rows
        day = pd.Timestamp(pd.to_datetime(r[0], format="%d %b %Y"))
        vals = [num(c) for c in r[1:]]
        issuers = np.array(vals[:-1], dtype=float)
        out.append({"day": day, "total": vals[-1], "issuer_sum": np.nansum(issuers),
                    "n_empty": int(np.isnan(issuers).sum()), "n_issuers": len(issuers)})
    df = pd.DataFrame(out).set_index("day").sort_index()
    return df[df.index <= LAST_DAY], header


def main():
    pdir = SCRATCH / "panel"
    pdir.mkdir(exist_ok=True)
    days = pd.date_range("2019-12-01", LAST_DAY, freq="D")
    for c in COINS:
        sym = c + "USDT"
        panel = pd.DataFrame(index=days)
        panel.index.name = "day"
        panel["spot_close"] = klines("binance_spot", sym)
        panel["perp_close"] = klines("binance_perp", sym)
        fa = funding_actual(sym)
        fa = fa[fa["t"] <= LAST_DAY + pd.Timedelta(days=1)]
        prem = premium_minutes(sym)
        hours = int(fa["hours"].iloc[-1])  # the symbol's current settlement interval
        rb = rebuild_funding(prem, pd.Timestamp("2026-09-01") + pd.Timedelta(hours=hours),
                             LAST_DAY + pd.Timedelta(days=1), hours)
        rb.to_csv(pdir / f"{c}_funding_rebuilt.csv", index=False)
        fa.to_csv(pdir / f"{c}_funding_actual.csv", index=False)
        nov = rb[rb["t"] > fa["t"].max() + pd.Timedelta(minutes=1)]  # every settlement after the last real one
        allf = pd.concat([fa.assign(src="actual"), nov.assign(src="rebuilt")])
        allf["day"] = settle_day(allf["t"])
        g = allf.groupby("day")
        panel["fund_day"] = g["rate"].sum()
        panel["n_settle"] = g["rate"].size()
        panel["fund_src"] = g["src"].agg(lambda s: "rebuilt" if (s == "rebuilt").any() else "actual")
        oi = metrics_oi(sym)
        panel = panel.join(oi)
        panel.to_csv(pdir / f"{c}_daily.csv")
        print(c, "panel rows", len(panel), "first perp", panel["perp_close"].first_valid_index(),
              "first OI", panel["oi_coin"].first_valid_index(), flush=True)
    for c in ("BTC", "ETH"):
        df, header = farside(c)
        df.to_csv(pdir / f"{c}_etf.csv")
        print(c, "ETF rows", len(df), "columns", header, flush=True)


if __name__ == "__main__":
    main()
