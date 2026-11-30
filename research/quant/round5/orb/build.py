"""Turn the raw downloads into one minute matrix per instrument (9:30-15:59 New York time, 390 bars a day) plus the
day features the plan needs (PLAN.md sections 2-3). No returns are computed here.

  python -I build.py --finnhub DL1 --dukascopy DL2 --binance DL3 --vix VIX_History.csv --out WORK

Writes WORK/<INST>.npz (dates, O, H, L, C, V as [days x 390], source per day, funding events for crypto) and
WORK/calendar.json (kept days, half days, counts).
"""
from __future__ import annotations

import argparse
import io
import json
import lzma
import struct
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

NY = "America/New_York"
NBAR = 390
TAIL_FROM = pd.Timestamp("2026-04-01")      # Dukascopy fills SPY/QQQ from here (PLAN.md section 2)


def minute_index(ts_ny: pd.Series) -> np.ndarray:
    return (ts_ny.dt.hour * 60 + ts_ny.dt.minute - 570).to_numpy()


def to_matrix(df: pd.DataFrame, days: list[str]) -> dict:
    """df has columns date (str), idx (0..389), open, high, low, close, volume."""
    pos = {d: i for i, d in enumerate(days)}
    n = len(days)
    out = {k: np.full((n, NBAR), np.nan) for k in ("O", "H", "L", "C", "V")}
    df = df[df["date"].isin(pos) & (df["idx"] >= 0) & (df["idx"] < NBAR)]
    r = df["date"].map(pos).to_numpy()
    c = df["idx"].to_numpy()
    for k, col in (("O", "open"), ("H", "high"), ("L", "low"), ("C", "close"), ("V", "volume")):
        out[k][r, c] = df[col].to_numpy(dtype=float)
    return out


# ---------------------------------------------------------------- sources

def load_finnhub(d: Path, tickers: list[str]) -> pd.DataFrame:
    parts = []
    for t in tickers:
        for p in sorted(d.glob(f"{t}_*.parquet")):
            parts.append(pd.read_parquet(p))
    df = pd.concat(parts, ignore_index=True)
    ts = df["timestamp"].dt.tz_convert(NY)
    df["date"] = ts.dt.strftime("%Y-%m-%d")
    df["idx"] = minute_index(ts)
    return df.drop_duplicates(["date", "idx"]).sort_values(["date", "idx"])


def load_dukascopy(d: Path, sym: str) -> pd.DataFrame:
    rows = []
    for p in sorted((d / sym).glob("*_BID.bi5")):
        day = p.name[:10]
        raw = p.read_bytes()
        if not raw:
            continue
        raw = lzma.decompress(raw)
        n = len(raw) // 24
        a = np.array([struct.unpack(">5if", raw[i * 24:(i + 1) * 24]) for i in range(n)], dtype=float)
        if not len(a):
            continue
        t = pd.to_datetime(day).tz_localize("UTC") + pd.to_timedelta(a[:, 0], unit="s")
        rows.append(pd.DataFrame({"timestamp": t, "open": a[:, 1] / 1e3, "close": a[:, 2] / 1e3,
                                  "low": a[:, 3] / 1e3, "high": a[:, 4] / 1e3, "volume": a[:, 5]}))
    df = pd.concat(rows, ignore_index=True)
    df = df[df["volume"] > 0]                      # flat filler bars outside trading carry no volume
    ts = df["timestamp"].dt.tz_convert(NY)
    df["date"] = ts.dt.strftime("%Y-%m-%d")
    df["idx"] = minute_index(ts)
    return df.drop_duplicates(["date", "idx"]).sort_values(["date", "idx"])


def read_binance_zip(p: Path, names: list[str]) -> pd.DataFrame:
    with zipfile.ZipFile(p) as z:
        raw = z.read(z.namelist()[0])
    first = raw.split(b"\n", 1)[0]
    header = 0 if first[:1].isalpha() else None
    df = pd.read_csv(io.BytesIO(raw), header=header)
    df = df.iloc[:, :len(names)]
    df.columns = names
    return df


KL = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "count", "tb", "tbq",
      "ignore"]


def load_binance(d: Path, sym: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    parts = [read_binance_zip(p, KL) for p in sorted((d / sym / "klines").glob("*.zip"))]
    parts += [read_binance_zip(p, KL) for p in sorted((d / sym / "klines_daily").glob("*.zip"))]
    df = pd.concat(parts, ignore_index=True)
    ot = df["open_time"].astype("int64")
    ot = np.where(ot > 10**14, ot // 1000, ot)       # microseconds in some newer files
    df["timestamp"] = pd.to_datetime(ot, unit="ms", utc=True)
    df = df.drop_duplicates("timestamp").sort_values("timestamp")
    df["volume"] = df["quote_volume"].astype(float)  # USDT volume
    fparts = [read_binance_zip(p, ["calc_time", "interval_h", "rate"])
              for p in sorted((d / sym / "funding").glob("*.zip"))]
    fund = pd.concat(fparts, ignore_index=True)
    fund["timestamp"] = pd.to_datetime(fund["calc_time"].astype("int64"), unit="ms", utc=True).dt.round("min")
    fund = fund.drop_duplicates("timestamp").sort_values("timestamp")
    return df, fund


# ---------------------------------------------------------------- cleaning and features

def clip_spikes(m: dict) -> int:
    """PLAN.md section 3: a bar whose high (low) is > 2% above (below) both the previous close and the next open."""
    H, L, O, C = m["H"], m["L"], m["O"], m["C"]
    pc = np.roll(C, 1, axis=1)
    no = np.roll(O, -1, axis=1)
    pc[:, 0] = np.nan
    no[:, -1] = np.nan
    ref_hi = np.fmax(pc, no)
    ref_lo = np.fmin(pc, no)
    bad_h = (H > 1.02 * ref_hi) & np.isfinite(pc) & np.isfinite(no)
    bad_l = (L < 0.98 * ref_lo) & np.isfinite(pc) & np.isfinite(no)
    H[bad_h] = np.fmax(np.fmax(O, C), pc)[bad_h]
    L[bad_l] = np.fmin(np.fmin(O, C), pc)[bad_l]
    return int(bad_h.sum() + bad_l.sum())


def keep_mask(m: dict) -> np.ndarray:
    have = np.isfinite(m["C"])
    first5 = have[:, :5].sum(axis=1)
    return have[:, 0] & have[:, 5] & (first5 >= 4) & (have.sum(axis=1) >= 370)


def day_features(m: dict, dates: list[str], vix: pd.Series, daily_tr: pd.Series | None = None) -> pd.DataFrame:
    """Features known at 9:35 (plus outcome-free descriptors). ETFs: ATR from regular-session bars of kept days;
    crypto: daily_tr (UTC days) is passed in."""
    O, H, L, C, V = m["O"], m["H"], m["L"], m["C"], m["V"]
    f = pd.DataFrame({"date": dates})
    f["o"] = O[:, 0]
    f["h5"] = np.nanmax(H[:, :5], axis=1)
    f["l5"] = np.nanmin(L[:, :5], axis=1)
    c5 = C[:, 4]
    c5 = np.where(np.isfinite(c5), c5, C[:, 3])
    f["c5"] = c5
    f["v5"] = np.nansum(V[:, :5], axis=1)
    f["entry"] = O[:, 5]
    dh = np.nanmax(H, axis=1)
    dl = np.nanmin(L, axis=1)
    last = np.array([row[np.isfinite(row)][-1] if np.isfinite(row).any() else np.nan for row in C])
    f["close"] = last
    prev_close = np.r_[np.nan, last[:-1]]
    f["gap"] = f["o"] / prev_close - 1
    if daily_tr is None:
        tr = np.fmax(dh, prev_close) - np.fmin(dl, prev_close)
        tr[0] = dh[0] - dl[0]
        f["atr14"] = pd.Series(tr).rolling(14).mean().shift(1).to_numpy()
    else:
        f["atr14"] = f["date"].map(daily_tr).to_numpy()
    f["relvol"] = f["v5"] / pd.Series(f["v5"].to_numpy()).rolling(14).mean().shift(1).to_numpy()
    d = pd.to_datetime(f["date"])
    f["weekday"] = d.dt.dayofweek
    vx = vix.sort_index()
    pos = np.searchsorted(vx.index.to_numpy(), d.to_numpy(), side="left") - 1
    f["vix_prev"] = np.where(pos >= 0, vx.to_numpy()[np.clip(pos, 0, None)], np.nan)
    return f


def crypto_daily_tr(kl: pd.DataFrame) -> pd.Series:
    """ATR14 for US date d = mean true range of the 14 completed UTC days d-14..d-1."""
    k = kl.set_index("timestamp")
    day = k.resample("1D").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    pc = day["close"].shift(1)
    tr = np.fmax(day["high"], pc) - np.fmin(day["low"], pc)
    atr = tr.rolling(14).mean().shift(1)
    atr.index = atr.index.strftime("%Y-%m-%d")
    return atr


def early_close(d: str) -> bool:
    """NYSE closes at 1 pm on July 3, the day after Thanksgiving and Dec 24 whenever those are sessions
    (amendment, Nov 30: the volume rule alone missed most of them; after-hours volume on those afternoons is high)."""
    t = pd.Timestamp(d)
    if (t.month, t.day) in ((7, 3), (12, 24)):
        return True
    # Thanksgiving is the 4th Thursday (Nov 22-28), so the day after is the Friday on Nov 23-29
    return t.month == 11 and t.weekday() == 4 and 23 <= t.day <= 29


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--finnhub", required=True)
    ap.add_argument("--dukascopy", required=True)
    ap.add_argument("--binance", required=True)
    ap.add_argument("--vix", required=True)
    ap.add_argument("--maxim", default="", help="optional: the Maxim37 QQQ file, built as QQQM (a source check)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    vix = pd.read_csv(a.vix)
    vix["DATE"] = pd.to_datetime(vix["DATE"], format="%m/%d/%Y")
    vix = vix.set_index("DATE")["CLOSE"].astype(float)

    # ---- SPY/QQQ: Finnhub to Mar 31 2026, Dukascopy (bid) from Apr 1 2026
    fh = {"SPY": load_finnhub(Path(a.finnhub), ["SPY"]), "QQQ": load_finnhub(Path(a.finnhub), ["QQQQ", "QQQ"])}
    dk = {"SPY": load_dukascopy(Path(a.dukascopy), "SPYUSUSD"), "QQQ": load_dukascopy(Path(a.dukascopy), "QQQUSUSD")}
    for k in fh:
        fh[k] = fh[k][pd.to_datetime(fh[k]["date"]) < TAIL_FROM]
        dk[k]["src"] = "dukascopy"
        fh[k]["src"] = "finnhub"
    spy = pd.concat([fh["SPY"], dk["SPY"][pd.to_datetime(dk["SPY"]["date"]) >= TAIL_FROM]])
    reg = spy[(spy["idx"] >= 0) & (spy["idx"] < NBAR)]
    g = reg.groupby("date")
    nbar = g.size()
    vol_am = reg[reg["idx"] < 210].groupby("date")["volume"].sum()
    vol_pm = reg[reg["idx"] >= 210].groupby("date")["volume"].sum().reindex(vol_am.index).fillna(0)
    sessions = sorted(d for d, n in nbar.items() if n >= 200 and pd.Timestamp(d).weekday() < 5)
    half = sorted(d for d in sessions if vol_pm.get(d, 0) < 0.15 * vol_am.get(d, 1) or early_close(d))
    days = [d for d in sessions if d not in set(half)]
    cal = {"sessions": len(sessions), "half_days": half, "days": len(days), "first": days[0], "last": days[-1]}

    info = {}
    for inst in ("SPY", "QQQ"):
        df = pd.concat([fh[inst], dk[inst][pd.to_datetime(dk[inst]["date"]) >= TAIL_FROM]])
        src = df.groupby("date")["src"].first()
        m = to_matrix(df, days)
        spikes = clip_spikes(m)
        keep = keep_mask(m)
        mk = {k: v[keep] for k, v in m.items()}
        kd = list(np.array(days)[keep])
        f = day_features(mk, kd, vix)          # previous kept day, ATR and relative volume over kept days
        f["src"] = f["date"].map(src)
        # relative volume within one source: the tail's look-back uses Dukascopy's own earlier days (Feb 15 on)
        dall = sorted(dk[inst]["date"].unique())
        dset = set(days)
        dall = [x for x in dall if x in dset]
        md = to_matrix(dk[inst], dall)
        kdm = keep_mask(md)
        v5 = pd.Series(np.nansum(md["V"][kdm][:, :5], axis=1), index=np.array(dall)[kdm])
        rv = v5 / v5.rolling(14).mean().shift(1)
        tail = pd.to_datetime(f["date"]) >= TAIL_FROM
        f.loc[tail, "relvol"] = f.loc[tail, "date"].map(rv).to_numpy()
        np.savez_compressed(out / f"{inst}.npz", dates=np.array(kd), **mk)
        f.to_parquet(out / f"{inst}_days.parquet")
        info[inst] = {"days": int(keep.sum()), "dropped": int((~keep).sum()), "spike_fixes": spikes,
                      "by_source": f["src"].value_counts().to_dict(), "first": kd[0], "last": kd[-1]}

    # ---- the second QQQ source (descriptive check only): New York local time, dividend-adjusted
    if a.maxim:
        mx = pd.read_parquet(a.maxim)
        ts = pd.to_datetime(mx["Timestamp"])
        mx = pd.DataFrame({"date": ts.dt.strftime("%Y-%m-%d"), "idx": (ts.dt.hour * 60 + ts.dt.minute - 570).to_numpy(),
                           "open": mx["Open"], "high": mx["High"], "low": mx["Low"], "close": mx["Close"],
                           "volume": mx["Volume"].astype(float)})
        mset = set(mx["date"])
        mdays = [d for d in days if d in mset]
        m = to_matrix(mx, mdays)
        clip_spikes(m)
        keep = keep_mask(m)
        mk = {k: v[keep] for k, v in m.items()}
        kd = list(np.array(mdays)[keep])
        f = day_features(mk, kd, vix)
        f["src"] = "maxim37"
        np.savez_compressed(out / "QQQM.npz", dates=np.array(kd), **mk)
        f.to_parquet(out / "QQQM_days.parquet")
        info["QQQM"] = {"days": int(keep.sum()), "first": kd[0], "last": kd[-1]}

    # ---- crypto
    for inst, sym in (("BTC", "BTCUSDT"), ("SOL", "SOLUSDT")):
        kl, fund = load_binance(Path(a.binance), sym)
        ts = kl["timestamp"].dt.tz_convert(NY)
        kl["date"] = ts.dt.strftime("%Y-%m-%d")
        kl["idx"] = minute_index(ts)
        first_day = kl["date"].min()
        cdays = [d for d in days if d > first_day]
        for col in ("open", "high", "low", "close"):
            kl[col] = kl[col].astype(float)
        m = to_matrix(kl[["date", "idx", "open", "high", "low", "close", "volume"]], cdays)
        spikes = clip_spikes(m)
        keep = keep_mask(m)
        mk = {k: v[keep] for k, v in m.items()}
        kd = list(np.array(cdays)[keep])
        f = day_features(mk, kd, vix, daily_tr=crypto_daily_tr(kl))
        f["src"] = "binance"
        # funding events inside the session: minute index and rate (up to 3 a day)
        fts = fund["timestamp"].dt.tz_convert(NY)
        fd = pd.DataFrame({"date": fts.dt.strftime("%Y-%m-%d"), "idx": minute_index(fts),
                           "rate": fund["rate"].astype(float).to_numpy()})
        fd = fd[(fd["idx"] > 0) & (fd["idx"] < NBAR)]
        fidx = np.full((len(kd), 3), -1, dtype=int)
        frate = np.zeros((len(kd), 3))
        pos = {d: i for i, d in enumerate(kd)}
        cnt = {}
        for d, i, r in fd.itertuples(index=False):
            if d in pos:
                j = cnt.get(d, 0)
                if j < 3:
                    fidx[pos[d], j] = i
                    frate[pos[d], j] = r
                    cnt[d] = j + 1
        np.savez_compressed(out / f"{inst}.npz", dates=np.array(kd), fidx=fidx, frate=frate, **mk)
        f.to_parquet(out / f"{inst}_days.parquet")
        info[inst] = {"days": int(keep.sum()), "dropped": int((~keep).sum()), "spike_fixes": spikes,
                      "funding_days": int((fidx[:, 0] >= 0).sum()), "first": kd[0], "last": kd[-1]}
    cal["instruments"] = info
    (out / "calendar.json").write_text(json.dumps(cal, indent=1))
    print(json.dumps({k: v for k, v in cal.items() if k != "half_days"}, indent=1))
    print("half days", len(half))


if __name__ == "__main__":
    main()
