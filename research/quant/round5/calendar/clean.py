"""Parse and check the calendar study's downloads (prices and dates only; no strategy return here).

Usage: python -I clean.py --data <scratch>/data --out <scratch>/clean --repo <this folder>
Writes cleaned daily files to --out (scratch), and the event dates plus data_checks.json to --repo/data.
"""
import argparse
import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
     "November", "December"], start=1)}
MON3 = {k[:3]: v for k, v in MONTHS.items()}


def yahoo(path):
    r = json.load(open(path))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    ts = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    df = pd.DataFrame({"date": ts.strftime("%Y-%m-%d"), "o": q["open"], "h": q["high"], "l": q["low"],
                       "c": q["close"], "v": q["volume"],
                       "adj": r["indicators"]["adjclose"][0]["adjclose"]})
    div = {}
    for ev in r.get("events", {}).get("dividends", {}).values():
        d = pd.to_datetime(ev["date"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d")
        div[d] = div.get(d, 0.0) + float(ev["amount"])
    splits = [(pd.to_datetime(ev["date"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d"),
               ev["splitRatio"]) for ev in r.get("events", {}).get("splits", {}).values()]
    n0 = len(df)
    df = df.dropna(subset=["o", "h", "l", "c"]).drop_duplicates("date", keep="last").reset_index(drop=True)
    df["div"] = df["date"].map(div).fillna(0.0)
    lost_div = sorted(set(div) - set(df["date"]))
    return df, {"rows_raw": n0, "rows": len(df), "splits": splits, "dividends": len(div),
                "dividends_not_on_a_trading_row": lost_div}


def price_checks(df):
    out = {"first": df["date"].iloc[0], "last": df["date"].iloc[-1], "rows": len(df)}
    prev_c = df["c"].shift(1)
    eps = 1e-9
    outside = (df["o"] > df["h"] * (1 + 1e-6)) | (df["o"] < df["l"] * (1 - 1e-6))
    same = (df["o"] - prev_c).abs() < eps * df["c"]
    flat = (df["o"] == df["h"]) & (df["h"] == df["l"]) & (df["l"] == df["c"])
    yr = df["date"].str[:4]
    per = pd.DataFrame({"yr": yr, "outside": outside, "same": same, "flat": flat}).groupby("yr").agg(
        n=("outside", "size"), outside=("outside", "mean"), open_eq_prev_close=("same", "mean"),
        flat=("flat", "mean"))
    out["per_year"] = {y: {k: (round(float(v), 4) if k != "n" else int(v)) for k, v in row.items()}
                       for y, row in per.iterrows()}
    bad = per[(per["open_eq_prev_close"] > 0.20) | (per["outside"] > 0.01)].index.tolist()
    out["years_failing_open_rule"] = bad
    # gaps: calendar gaps longer than 4 days between trading rows
    dd = pd.to_datetime(df["date"])
    gaps = dd.diff().dt.days
    out["gaps_over_4_days"] = [(str(dd[i - 1].date()), str(dd[i].date())) for i in np.where(gaps > 4)[0]]
    return out


def stockanalysis(path):
    d = json.load(open(path))["data"]
    rows = d["data"] if isinstance(d, dict) else d
    return pd.DataFrame([{"date": x["t"], "o2": x["o"], "c2": x["c"]} for x in rows])


def compare_sources(ya, sa):
    m = ya.merge(sa, on="date", how="inner")
    do = (m["o"] / m["o2"] - 1).abs()
    dc = (m["c"] / m["c2"] - 1).abs()
    worst = m.assign(do=do, dc=dc).sort_values("do", ascending=False).head(3)
    return {"common_days": len(m), "first": m["date"].min(), "last": m["date"].max(),
            "yahoo_only": int(len(set(ya["date"][ya["date"] >= m["date"].min()]) - set(sa["date"]))),
            "second_only": int(len(set(sa["date"]) - set(ya["date"]))),
            "open_within_0.05pct": round(float((do <= 0.0005).mean()), 4),
            "close_within_0.05pct": round(float((dc <= 0.0005).mean()), 4),
            "open_median_abs_diff_pct": round(float(do.median() * 100), 5),
            "close_median_abs_diff_pct": round(float(dc.median() * 100), 5),
            "worst_open_days": [{"date": r.date, "yahoo": round(r.o, 4), "second": r.o2,
                                 "diff_pct": round(r.do * 100, 3)} for r in worst.itertuples()]}


def cboe(path, col):
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["DATE"], format="%m/%d/%Y").dt.strftime("%Y-%m-%d")
    return df[["date", col]].rename(columns={col: col.lower()}).dropna()


def binance(folder, sym):
    rows = []
    for f in sorted(Path(folder).glob(f"{sym}-1d-*.zip")):
        with zipfile.ZipFile(f) as z:
            for n in z.namelist():
                t = pd.read_csv(io.BytesIO(z.read(n)), header=None)
                if not str(t.iloc[0, 0]).isdigit():   # a header row in some files
                    t = t.iloc[1:].astype(float)
                rows.append(t.iloc[:, :6])
    t = pd.concat(rows, ignore_index=True)
    t.columns = ["ot", "o", "h", "l", "c", "v"]
    t["ot"] = t["ot"].astype("int64")
    us = t["ot"] > 10**14
    t.loc[us, "ot"] = t.loc[us, "ot"] // 1000
    t["date"] = pd.to_datetime(t["ot"], unit="ms", utc=True).dt.strftime("%Y-%m-%d")
    t = t.drop_duplicates("date").sort_values("date").reset_index(drop=True)
    full = pd.date_range(t["date"].iloc[0], t["date"].iloc[-1], freq="D").strftime("%Y-%m-%d")
    missing = sorted(set(full) - set(t["date"]))
    cont = (t["o"].iloc[1:].values / t["c"].iloc[:-1].values - 1)
    return t[["date", "o", "h", "l", "c", "v"]], {
        "first": t["date"].iloc[0], "last": t["date"].iloc[-1], "rows": len(t), "missing_days": missing,
        "open_vs_prev_close_over_1pct": int((np.abs(cont) > 0.01).sum())}


def fng(path):
    d = json.load(open(path))["data"]
    t = pd.DataFrame({"date": pd.to_datetime([int(x["timestamp"]) for x in d], unit="s", utc=True)
                      .strftime("%Y-%m-%d"), "fng": [int(x["value"]) for x in d]})
    t = t.drop_duplicates("date").sort_values("date").reset_index(drop=True)
    full = pd.date_range(t["date"].iloc[0], t["date"].iloc[-1], freq="D").strftime("%Y-%m-%d")
    return t, {"first": t["date"].iloc[0], "last": t["date"].iloc[-1], "rows": len(t),
               "missing_days": sorted(set(full) - set(t["date"]))}


def alfred_dates(path):
    out = []
    for line in open(path):
        m = re.match(r"^(\d{4}-\d{2}-\d{2})\s*$", line.strip())
        if m:
            out.append(m.group(1))
    return sorted(set(out))


def fomc_dates(folder):
    meetings = []
    # "March 17-18 Meeting - 2015", "January 31-February 1 Meeting - 2006", "Jan/Feb 31-1 Meeting - 2017",
    # "March 15 (unscheduled) Meeting - 2020", "April 18 Conference Call - 1994"
    pat = re.compile(r"([A-Z][a-z]+)(?:/([A-Z][a-z]+))?\s+(\d{1,2})(?:\s*-\s*(?:([A-Z][a-z]+)\s+)?(\d{1,2}))?\s*"
                     r"(\([^)]*\))?\s*(Meeting|Conference Call)\s*-\s*(\d{4})")
    month_of = lambda s: MONTHS.get(s) or MON3.get(s[:3]) if s else None
    dropped = []
    for f in sorted(Path(folder).glob("fomchistorical*.htm")):
        text = re.sub(r"<[^>]+>", " ", open(f, encoding="utf-8", errors="replace").read())
        text = re.sub(r"\s+", " ", text)
        for m in pat.finditer(text):
            mon1, mon_slash, d1, mon2, d2, note, kind, yr = m.groups()
            if month_of(mon1) is None:
                continue
            mon = month_of(mon2 or mon_slash or mon1)
            day = int(d2 or d1)
            if mon is None:
                continue
            date = f"{yr}-{mon:02d}-{day:02d}"
            if kind != "Meeting" or (note and note.strip("()").lower() in ("unscheduled", "cancelled")):
                dropped.append((date, kind, note))
                continue
            meetings.append(date)
    # current calendar page (2021 on)
    html = open(Path(folder) / "fomccalendars.htm", encoding="utf-8", errors="replace").read()
    parts = re.split(r"(\d{4}) FOMC Meetings", html)
    for i in range(1, len(parts), 2):
        yr = int(parts[i])
        body = parts[i + 1]
        months = re.findall(r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>', body)
        dates = re.findall(r'fomc-meeting__date[^>]*>([^<]+)<', body)
        for mo, da in zip(months, dates):
            da = da.strip()
            note = re.search(r"\(([^)]*)\)", da)
            if note:
                dropped.append((f"{yr}-{mo}-{da}", "calendar", note.group(1)))
                continue
            mo_last = mo.split("/")[-1].strip()[:3]
            day = int(re.findall(r"\d+", da)[-1])
            if mo_last not in MON3:
                continue
            meetings.append(f"{yr}-{MON3[mo_last]:02d}-{day:02d}")
    # amendment 1: two archive "meetings" on consecutive days (Sept 15 and 16, 2003) are one meeting; keep the later
    out = []
    for d in sorted(set(meetings)):
        if out and (pd.Timestamp(d) - pd.Timestamp(out[-1])).days <= 2:
            dropped.append((out[-1], "merged into", d))
            out[-1] = d
        else:
            out.append(d)
    return out, dropped


def one_a_month(dates, keep):
    s = pd.Series(sorted(dates))
    g = s.groupby(s.str[:7])
    pick = g.max() if keep == "latest" else g.min()
    return sorted(pick.tolist()), sorted(set(s) - set(pick))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo", required=True)
    a = ap.parse_args()
    D, O, R = Path(a.data), Path(a.out), Path(a.repo) / "data"
    O.mkdir(parents=True, exist_ok=True)
    R.mkdir(parents=True, exist_ok=True)
    checks = {}

    ya = {}
    for t in ["SPY", "QQQ", "IWM"]:
        df, info = yahoo(D / "yahoo" / f"{t}.json")
        info.update(price_checks(df))
        sa = stockanalysis(D / "stockanalysis" / f"{t.lower()}.json")
        info["vs_second_source"] = compare_sources(df, sa)
        # split adjustment check: the largest close-to-close move ratio (a missed 2:1 split shows as ~0.5)
        ratio = (df["c"] / df["c"].shift(1)).dropna()
        info["largest_close_jumps"] = [round(float(x), 4) for x in sorted(ratio)[:2] + sorted(ratio)[-2:]]
        df.drop(columns=["adj"]).to_csv(O / f"{t}.csv", index=False)
        ya[t] = df
        checks[t] = info

    spx = cboe(D / "cboe" / "SPX_History.csv", "SPX")
    vix = cboe(D / "cboe" / "VIX_History.csv", "CLOSE").rename(columns={"close": "vix"})
    spx.to_csv(O / "SPX.csv", index=False)
    vix.to_csv(O / "VIX.csv", index=False)
    full = pd.to_datetime(spx["date"])
    checks["SPX"] = {"first": spx["date"].iloc[0], "last": spx["date"].iloc[-1], "rows": len(spx),
                     "gaps_over_4_days": [(str(full[i - 1].date()), str(full[i].date()))
                                          for i in np.where(full.diff().dt.days > 4)[0]]}
    checks["VIX"] = {"first": vix["date"].iloc[0], "last": vix["date"].iloc[-1], "rows": len(vix)}
    # SPY close moves against the SPX index's (a check of dates and closes)
    m = ya["SPY"][["date", "c", "div"]].merge(spx, on="date", how="outer", indicator=True).sort_values("date")
    m = m[m["date"] >= ya["SPY"]["date"].iloc[0]]
    both = m[m["_merge"] == "both"].copy()
    r1 = ((both["c"] + both["div"]) / both["c"].shift(1) - 1) * 100
    r2 = (both["spx"] / both["spx"].shift(1) - 1) * 100
    diff = (r1 - r2).abs()
    checks["SPY_vs_SPX"] = {"common_days": int(len(both)),
                            "spy_only_days": m.loc[m["_merge"] == "left_only", "date"].tolist()[:20],
                            "spx_only_days": m.loc[m["_merge"] == "right_only", "date"].tolist()[:20],
                            "daily_move_correlation": round(float(np.corrcoef(r1[1:], r2[1:])[0, 1]), 5),
                            "days_differing_over_0.5_points": int((diff > 0.5).sum()),
                            "dates_differing_over_0.5_points": both.loc[diff > 0.5, "date"].tolist()[:20]}

    tb = pd.read_csv(D / "fred" / "DTB3.csv")
    tb.columns = ["date", "dtb3"]
    tb["dtb3"] = pd.to_numeric(tb["dtb3"], errors="coerce")
    tb.dropna().to_csv(O / "DTB3.csv", index=False)
    checks["DTB3"] = {"first": tb["date"].iloc[0], "last": tb["date"].iloc[-1], "rows": int(tb["dtb3"].notna().sum())}

    for sym, name in [("BTCUSDT", "BTC"), ("SOLUSDT", "SOL")]:
        t, info = binance(D / "binance", sym)
        t.to_csv(O / f"{name}.csv", index=False)
        checks[name] = info
    f, info = fng(D / "fng" / "fng.json")
    f.to_csv(O / "FNG.csv", index=False)
    checks["FNG"] = info

    # event dates
    fomc, dropped = fomc_dates(D / "fed")
    fomc = [d for d in fomc if d >= "1994-09-27"]
    cpi_raw = alfred_dates(D / "alfred" / "release_dates_10.txt")
    jobs_raw = alfred_dates(D / "alfred" / "release_dates_50.txt")
    cpi, cpi_drop = one_a_month([d for d in cpi_raw if d >= "1990-01-01"], "latest")
    jobs, jobs_drop = one_a_month([d for d in jobs_raw if d >= "1990-01-01"], "earliest")
    pd.DataFrame({"announcement_date": fomc}).to_csv(R / "fomc_dates.csv", index=False)
    pd.DataFrame({"release_date": cpi}).to_csv(R / "cpi_dates.csv", index=False)
    pd.DataFrame({"release_date": jobs}).to_csv(R / "jobs_dates.csv", index=False)
    per_year = lambda xs: pd.Series([x[:4] for x in xs]).value_counts().sort_index().to_dict()
    checks["FOMC"] = {"count": len(fomc), "first": fomc[0], "last": fomc[-1], "per_year": per_year(fomc),
                      "dropped_entries": len(dropped), "dropped_examples": dropped[:12]}
    checks["CPI"] = {"count": len(cpi), "first": cpi[0], "last": cpi[-1], "dropped_extra_dates": cpi_drop,
                     "per_year": per_year(cpi)}
    checks["JOBS"] = {"count": len(jobs), "first": jobs[0], "last": jobs[-1], "dropped_extra_dates": jobs_drop,
                      "per_year": per_year(jobs)}
    json.dump(checks, open(R / "data_checks.json", "w"), indent=1, default=str)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk not in ("per_year",)} for k, v in checks.items()},
                     indent=1, default=str)[:12000])


if __name__ == "__main__":
    main()
