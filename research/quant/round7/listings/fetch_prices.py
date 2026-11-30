"""Fetch each event's prices and keep a compact 1-second series per event and venue (scratch store).

For each event: the window [T - 25 h, T + 66 min] as dense 1-second bars: open (first trade in the second), close
(last trade), US$ volume, trade count; a second without trades has count 0 and open = close = the last close.
  - Upbit / Coinbase events: Binance spot 1-second klines (daily files) -> <store>/<event_id>.spot.npz
                             Binance USD-M perpetual aggTrades (daily files), if any -> <store>/<event_id>.perp.npz
  - Binance events:          Gate spot trades (monthly files), else Bybit spot trades (monthly) -> .spot.npz
Each raw file is downloaded into its own new folder under <work>, read, and deleted at once.

BLINDING: an event on or after 2026-10-17 is fetched only if its coin's price venue has data before 2024-01-01
(pump.fun opened in January 2024). Otherwise its prices are never downloaded; it is listed as excluded.

Usage: python -I fetch_prices.py --events events.csv --universe universe.csv --work <scratch>/work \
         --store <scratch>/store
"""
import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import shutil
import sys
import time
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from get import get  # noqa: E402
from universe import BV, BYBIT, GATE, S3, head  # noqa: E402

BLIND_FROM = dt.datetime(2026, 10, 17, tzinfo=dt.timezone.utc)
PRE_PUMPFUN = "2024-01"
BEFORE_S, AFTER_S = 25 * 3600, 66 * 60


def day_list(s0, s1):
    d = dt.datetime.fromtimestamp(s0, dt.timezone.utc).date()
    end = dt.datetime.fromtimestamp(s1, dt.timezone.utc).date()
    out = []
    while d <= end:
        out.append(d)
        d += dt.timedelta(days=1)
    return out


def month_list(s0, s1):
    return sorted({(d.year, d.month) for d in day_list(s0, s1)})


def fetch(url, work):
    """Download into a new empty folder; return the bytes (the folder is removed)."""
    folder = os.path.join(work, "dl_" + re.sub(r"\W", "_", url[-60:]))
    os.makedirs(folder, exist_ok=True)
    try:
        return get(url, os.path.join(folder, "f"))
    except Exception as e:
        if getattr(e, "code", None) in (403, 404):
            return None
        raise
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def bars_from_ticks(ts_ms, price, usd, s0, s1):
    """Dense 1-second bars over [s0, s1] from trades (ms times, sorted)."""
    n = s1 - s0 + 1
    o = np.full(n, np.nan)
    c = np.full(n, np.nan)
    v = np.zeros(n, np.float64)
    k = np.zeros(n, np.int32)
    sec = (ts_ms // 1000).astype(np.int64)
    m = (sec >= s0) & (sec <= s1)
    sec, price, usd = sec[m], price[m], usd[m]
    if len(sec):
        idx = sec - s0
        first = np.r_[True, idx[1:] != idx[:-1]]
        last = np.r_[idx[1:] != idx[:-1], True]
        o[idx[first]] = price[first]
        c[idx[last]] = price[last]
        np.add.at(v, idx, usd)
        np.add.at(k, idx, 1)
    return o, c, v, k


def fill_empty(o, c, k, prev_close=np.nan):
    """Seconds without trades: open = close = the last close."""
    c = pd.Series(c).ffill().to_numpy()
    if np.isnan(c[0]) and not np.isnan(prev_close):
        c = pd.Series(np.r_[prev_close, c]).ffill().to_numpy()[1:]
    o = np.where(k > 0, o, c)
    return o, c


def binance_klines(sym, s0, s1, work):
    """Binance spot 1-second klines -> dense bars; also the first second with a row in the earliest file."""
    parts, first_row = [], None
    for d in day_list(s0, s1):
        url = f"{BV}data/spot/daily/klines/{sym}/1s/{sym}-1s-{d.isoformat()}.zip"
        b = fetch(url, work)
        time.sleep(0.3)
        if b is None:
            continue
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            raw = z.read(z.namelist()[0])
        df = pd.read_csv(io.BytesIO(raw), header=None, usecols=[0, 1, 4, 7, 8])
        if not np.issubdtype(df[0].dtype, np.number):  # a header row
            df = df[pd.to_numeric(df[0], errors="coerce").notna()].astype(float)
        t = df[0].to_numpy(np.int64)
        t = np.where(t > 10 ** 14, t // 1000, t)  # microseconds since 2025
        if first_row is None:
            first_row = int(t.min() // 1000)
        parts.append((t // 1000, df[1].to_numpy(float), df[4].to_numpy(float), df[7].to_numpy(float),
                      df[8].to_numpy(np.int64)))
    n = s1 - s0 + 1
    o = np.full(n, np.nan)
    c = np.full(n, np.nan)
    v = np.zeros(n)
    k = np.zeros(n, np.int32)
    for sec, op, cl, qv, cnt in parts:
        m = (sec >= s0) & (sec <= s1)
        idx = sec[m] - s0
        has = cnt[m] > 0
        o[idx[has]] = op[m][has]
        c[idx[has]] = cl[m][has]
        v[idx] = qv[m]
        k[idx] = cnt[m]
    return o, c, v, k, first_row


def binance_aggtrades(sym, s0, s1, work):
    ts_l, p_l, u_l = [], [], []
    for d in day_list(s0, s1):
        url = f"{BV}data/futures/um/daily/aggTrades/{sym}/{sym}-aggTrades-{d.isoformat()}.zip"
        b = fetch(url, work)
        time.sleep(0.3)
        if b is None:
            continue
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            raw = z.read(z.namelist()[0])
        df = pd.read_csv(io.BytesIO(raw), header=None, usecols=[1, 2, 5], low_memory=False)
        df = df[pd.to_numeric(df[5], errors="coerce").notna()].astype(float)
        ts_l.append(df[5].to_numpy(np.int64))
        p_l.append(df[1].to_numpy(float))
        u_l.append(df[1].to_numpy(float) * df[2].to_numpy(float))
    if not ts_l:
        return None
    ts, p, u = np.concatenate(ts_l), np.concatenate(p_l), np.concatenate(u_l)
    order = np.argsort(ts, kind="stable")
    return bars_from_ticks(ts[order], p[order], u[order], s0, s1)


def monthly_ticks(venue, sym, s0, s1, work):
    """Gate or Bybit monthly trade files -> trades in [s0, s1]; also the first trade time in the files read."""
    ts_l, p_l, u_l, first = [], [], [], None
    for y, m in month_list(s0, s1):
        if venue == "gate":
            url = GATE.format(ym=f"{y}{m:02d}", pair=sym)
        else:
            url = BYBIT.format(sym=sym, y=y, m=m)
        b = fetch(url, work)
        time.sleep(0.5)
        if b is None:
            continue
        if venue == "gate":
            chunks = pd.read_csv(io.BytesIO(b), compression="gzip", header=None, usecols=[0, 2, 3],
                                 chunksize=2_000_000)
        else:
            # id,timestamp,price,volume,side (newer files add a sixth field the header lacks: read by position)
            chunks = pd.read_csv(io.BytesIO(b), compression="gzip", header=None, skiprows=1, usecols=[1, 2, 3],
                                 names=["id", "timestamp", "price", "volume", "side", "x"], chunksize=2_000_000)
        del b
        for df in chunks:  # big months are read in pieces and only the window is kept (memory)
            if venue == "gate":
                t = (df[0].to_numpy(float) * 1000).astype(np.int64)
                p, q = df[2].to_numpy(float), df[3].to_numpy(float)
            else:
                t = df["timestamp"].to_numpy(np.int64)
                t = np.where(t < 10 ** 11, t * 1000, t)
                p, q = df["price"].to_numpy(float), df["volume"].to_numpy(float)
            if len(t):
                first = int(t.min() // 1000) if first is None else min(first, int(t.min() // 1000))
            keep = (t >= s0 * 1000) & (t < (s1 + 1) * 1000)
            ts_l.append(t[keep])
            p_l.append(p[keep])
            u_l.append(p[keep] * q[keep])
    if not ts_l:
        return None, None
    ts, p, u = np.concatenate(ts_l), np.concatenate(p_l), np.concatenate(u_l)
    order = np.argsort(ts, kind="stable")
    return bars_from_ticks(ts[order], p[order], u[order], s0, s1), first


def predates_pumpfun(venue, sym):
    """True if the coin's price venue has data before 2024-01-01 (pump.fun opened in January 2024)."""
    if venue in ("binance_spot", "binance_perp"):
        base = "data/spot/monthly/klines" if venue == "binance_spot" else "data/futures/um/monthly/klines"
        x = get(f"{S3}?prefix={base}/{sym}/1d/&max-keys=5").decode()
        months = re.findall(r"-1d-(\d{4}-\d{2})\.zip<", x)
        return bool(months) and min(months) < PRE_PUMPFUN
    if venue == "gate":
        return head(GATE.format(ym="202312", pair=sym))
    if venue == "bybit_spot":
        return head(BYBIT.format(sym=sym, y=2023, m=12))
    return False


def save(path, s0, o, c, v, k, meta):
    np.savez_compressed(path, s0=np.int64(s0), o=o.astype(np.float64), c=c.astype(np.float64),
                        v=v.astype(np.float32), k=k.astype(np.int32), meta=json.dumps(meta))


def older_than_day(first, T, prev_url):
    """Did the venue trade 24 h before T? `first` = the first second seen in the files read."""
    if first is not None and first <= T - 86400:
        return True
    return head(prev_url)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="events.csv")
    ap.add_argument("--universe", default="universe.csv")
    ap.add_argument("--work", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--log", default="fetch_log.csv")
    ap.add_argument("--only", default="", help="comma-separated exchanges to fetch (default: all)")
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)
    os.makedirs(a.store, exist_ok=True)
    uni = {r["event_id"]: r for r in csv.DictReader(open(a.universe, encoding="utf-8"))}
    ev = list(csv.DictReader(open(a.events, encoding="utf-8")))
    if a.only:
        ev = [e for e in ev if e["exchange"] in a.only.split(",")]
    done = {}
    if os.path.exists(a.log):
        done = {r["event_id"]: r for r in csv.DictReader(open(a.log, encoding="utf-8"))}
    log = open(a.log, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(log, fieldnames=["event_id", "status", "spot", "perp", "note"])
    if not done:
        w.writeheader()
    t0 = time.time()
    for i, e in enumerate(ev):
        if e["event_id"] in done:
            continue
        u = uni[e["event_id"]]
        T = int(e["t_ms"]) / 1000
        s0, s1 = int(np.floor(T)) - BEFORE_S, int(np.ceil(T)) + AFTER_S
        d_prev = (dt.datetime.fromtimestamp(s0, dt.timezone.utc).date() - dt.timedelta(days=1)).isoformat()
        row = dict(event_id=e["event_id"], status="", spot="", perp="", note="")
        blind = dt.datetime.fromtimestamp(T, dt.timezone.utc) >= BLIND_FROM
        try:
            if e["exchange"] in ("upbit", "coinbase"):
                cands = []
                if u["symbol"]:
                    cands.append(("binance_spot", u["symbol"]))
                if u["perp_symbol"]:
                    cands.append(("binance_perp", u["perp_symbol"]))
                if not cands:
                    row["status"] = "no_venue"
                elif blind and not any(predates_pumpfun(v, s) for v, s in cands):
                    row["status"] = "blinded_excluded"
                else:
                    notes = []
                    for venue, sym in cands:
                        if blind and not predates_pumpfun(venue, sym):
                            notes.append(f"{venue}:blinded")
                            continue
                        if venue == "binance_spot":
                            o, c, v, k, first = binance_klines(sym, s0, s1, a.work)
                            prev = f"{BV}data/spot/daily/klines/{sym}/1s/{sym}-1s-{d_prev}.zip"
                        else:
                            res = binance_aggtrades(sym, s0, s1, a.work)
                            o = None if res is None else res[0]
                            if res is not None:
                                o, c, v, k = res
                                nz = np.nonzero(k)[0]
                                first = int(s0 + nz[0]) if len(nz) else None
                            prev = f"{BV}data/futures/um/daily/aggTrades/{sym}/{sym}-aggTrades-{d_prev}.zip"
                        if o is None or not np.any(k > 0):
                            notes.append(f"{venue}:no_trades")
                            continue
                        if not older_than_day(first, T, prev):
                            notes.append(f"{venue}:newer_than_24h")
                            continue
                        o, c = fill_empty(o, c, k)
                        tag = "spot" if venue == "binance_spot" else "perp"
                        save(os.path.join(a.store, f"{e['event_id']}.{tag}.npz"), s0, o, c, v, k,
                             dict(venue=venue, symbol=sym, first=first))
                        row[tag] = venue
                    row["status"] = "ok" if (row["spot"] or row["perp"]) else "no_usable_venue"
                    row["note"] = " ".join(notes)
            else:
                pair, sym = e["coin"] + "_USDT", e["coin"] + "USDT"
                got = None
                venues = (("gate", pair), ("bybit_spot", sym))
                if blind:  # decided before any price file is downloaded
                    venues = tuple((v_, s_) for v_, s_ in venues if predates_pumpfun(v_, s_))
                for venue, s in venues:
                    res, first = monthly_ticks(venue, s, s0, s1, a.work)
                    if res is not None and np.any(res[3] > 0):
                        got = (venue, s, res, first)
                        break
                if got is None:
                    row["status"] = "blinded_excluded" if blind and not venues else "no_venue"
                else:
                    venue, s, (o, c, v, k), first = got
                    d = dt.datetime.fromtimestamp(s0, dt.timezone.utc)
                    py, pm = (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)
                    prev = GATE.format(ym=f"{py}{pm:02d}", pair=s) if venue == "gate" else \
                        BYBIT.format(sym=s, y=py, m=pm)
                    if not older_than_day(first, T, prev):
                        row["status"] = "no_usable_venue"
                        row["note"] = f"{venue}:newer_than_24h"
                    else:
                        o, c = fill_empty(o, c, k)
                        save(os.path.join(a.store, f"{e['event_id']}.spot.npz"), s0, o, c, v, k,
                             dict(venue=venue, symbol=s, first=first))
                        row["spot"], row["status"] = venue, "ok"
        except Exception as ex:  # a broken file: log it and go on
            row["status"] = "error"
            row["note"] = repr(ex)[:200]
        w.writerow(row)
        log.flush()
        if i % 10 == 0:
            print(i, len(ev), e["event_id"], row["status"], row["spot"], row["perp"], f"{time.time() - t0:.0f}s",
                  flush=True)
    log.close()


if __name__ == "__main__":
    main()
