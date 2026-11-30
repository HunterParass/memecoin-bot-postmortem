"""The comparison: $2,000 held in SPY (total return), BTC, SOL and staked SOL over the scored window.

Usage: python -I bench.py <bench-folder>
Reads results.json for the window (first and last scored match dates); writes bench.json.
"""
import glob
import io
import json
import os
import sys
import zipfile

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
STAKING_YIELD = 0.05  # about 5% a year for staked SOL, the owner's working figure
PINNACLE_END = "2026-01-14"  # the last date with Pinnacle odds in the files (top divisions; coverage check)


def spy(folder):
    """stockanalysis.com history; "a" is the dividend-adjusted close (total return). The daily file covers only the
    last 5 years, so monthly closes (dated at each month's last day) fill in before it."""
    rows = json.load(open(os.path.join(folder, "spy.json")))["data"]
    d = pd.Series([r["a"] for r in rows], index=pd.to_datetime([r["t"] for r in rows])).dropna().sort_index()
    rows = json.load(open(os.path.join(folder, "spy_m.json")))["data"]
    m = pd.Series([r["a"] for r in rows],
                  index=pd.to_datetime([r["t"] for r in rows]) + pd.offsets.MonthEnd(0)).dropna().sort_index()
    return pd.concat([m[m.index < d.index[0]], d])


def binance(folder, sym):
    rows = []
    for z in sorted(glob.glob(os.path.join(folder, f"{sym}-1d-*.zip"))):
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                df = pd.read_csv(io.BytesIO(zf.read(n)), header=None)
                df = df[pd.to_numeric(df[0], errors="coerce").notna()]
                rows.append(df[[0, 4]].astype(float))
    d = pd.concat(rows)
    t = d[0].where(d[0] < 1e14, d[0] / 1000)  # Binance switched to microseconds in 2025
    return pd.Series(d[4].to_numpy(), index=pd.to_datetime(t, unit="ms")).sort_index()


def grow(s, a, b, start=2000.0):
    s0 = s[s.index <= a]
    s1 = s[s.index <= b]
    if s0.empty:  # the series starts after the window's first day: take its first value
        s0 = s.iloc[:1]
    v0, v1 = float(s0.iloc[-1]), float(s1.iloc[-1])
    years = (b - a).days / 365.25
    end = start * v1 / v0
    peak = s[(s.index >= s0.index[-1]) & (s.index <= b)]
    dd = float((peak / peak.cummax() - 1).min())
    return {"from": str(s0.index[-1].date()), "to": str(s1.index[-1].date()), "end": end,
            "a_year": (end / start) ** (1 / years) - 1, "worst_fall": dd, "years": years}


def main(folder):
    w = json.load(open(os.path.join(HERE, "results.json")))["window"]
    a, b = pd.Timestamp(w["first"]), pd.Timestamp(w["last"]) + pd.Timedelta(days=1)
    series = {"SPY": spy(folder), "BTC": binance(folder, "BTCUSDT"), "SOL": binance(folder, "SOLUSDT")}
    out = {"window": w, "pinnacle_window_end": PINNACLE_END}
    for tag, end in (("", b), ("_to_pinnacle_end", pd.Timestamp(PINNACLE_END) + pd.Timedelta(days=1))):
        for k, s in series.items():
            out[k + tag] = grow(s, a, end)
        sol = dict(out["SOL" + tag])
        sol["end"] = sol["end"] * (1 + STAKING_YIELD) ** sol["years"]
        sol["a_year"] = (sol["end"] / 2000) ** (1 / sol["years"]) - 1
        out["SOL_staked" + tag] = sol
    with open(os.path.join(HERE, "bench.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
