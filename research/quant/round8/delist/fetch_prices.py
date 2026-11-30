"""Fetch each event's prices into a compact per-event store (scratch), as fixed in PLAN.md.

Per event (one .npz in --store):
  H     home spot series, 1h bars, US$: Binance spot over [T - 200 d, T + 32 d] (USDT, else BUSD, else BTC/ETH pair x
        BTCUSDT/ETHUSDT); after Binance stops trading the coin, Gate spot (COIN_USDT trades -> 1h bars), chain-linked
        at the last hour both traded, only if Gate's price at T - 24 h is within x0.8 - x1.25 of Binance's.
  M     Binance spot 1m bars over [T - 60 min, T + 48 h] (pair currency; daily files, else the monthly file).
  bn_*  Binance USD-M perpetual: 1m bars [T - 10 min, T + 50 h], 1h bars [T - 8 d, T + 32 d], funding rates.
  bb_*  Bybit USDT perpetual (trades): the same bars; fetched only if the Binance perpetual is missing or not trading
        at T + 60 min; no funding archive.
  gt_*  Gate USDT perpetual (trades, contracts x multiplier when known): the same bars and Gate's funding; fetched only
        if neither of the above trades at T + 60 min.
Each raw file is downloaded into its own new folder under --work, read, and deleted at once. Events of period "after"
are never fetched (blinding / outside the holdout).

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
from universe import BV, BYBIT_PERP, GATE_FUND, GATE_PERP, GATE_SPOT, head  # noqa: E402

DAY, HOUR = 86400, 3600
GATE_API = "https://api.gateio.ws/api/v4/futures/usdt"
_cache = {}
_last = [0.0]
MIN_GAP = 0.8  # seconds between request starts: about one request a second


def fetch(url, work, sleep=None):
    """Download into a new empty folder; return the bytes (None if missing). The folder is removed."""
    wait = MIN_GAP - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    folder = os.path.join(work, "dl_" + re.sub(r"\W", "_", url[-70:]))
    os.makedirs(folder, exist_ok=True)
    try:
        return get(url, os.path.join(folder, "f"))
    except Exception as e:
        if getattr(e, "code", None) in (400, 403, 404):
            return None
        raise
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def days(s0, s1):
    d = dt.datetime.fromtimestamp(s0, dt.timezone.utc).date()
    end = dt.datetime.fromtimestamp(s1, dt.timezone.utc).date()
    while d <= end:
        yield d
        d += dt.timedelta(days=1)


def months(s0, s1):
    return sorted({(d.year, d.month) for d in days(s0, s1)})


def read_zip_csv(b, usecols):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        raw = z.read(z.namelist()[0])
    df = pd.read_csv(io.BytesIO(raw), header=None, usecols=usecols, low_memory=False)
    df = df[pd.to_numeric(df[usecols[0]], errors="coerce").notna()].astype(float)
    return df


def kl_frame(b):
    """Binance kline zip -> DataFrame t (s), o, h, l, c, qv, n."""
    df = read_zip_csv(b, [0, 1, 2, 3, 4, 7, 8])
    t = df[0].to_numpy(np.int64)
    t = np.where(t > 10 ** 14, t // 1000, t) // 1000  # microseconds since 2025 in spot files
    return pd.DataFrame(dict(t=t, o=df[1].to_numpy(), h=df[2].to_numpy(), l=df[3].to_numpy(), c=df[4].to_numpy(),
                             v=df[7].to_numpy(), n=df[8].to_numpy(np.int64)))


def binance_klines(market, sym, interval, s0, s1, work):
    """Binance klines over [s0, s1]: monthly files, else daily files for the month (the newest month has no monthly
    file). market: 'spot' or 'um'."""
    base = f"{BV}data/spot" if market == "spot" else f"{BV}data/futures/um"
    parts = []
    for y, m in months(s0, s1):
        key = (market, sym, interval, y, m)
        if key not in _cache:
            b = fetch(f"{base}/monthly/klines/{sym}/{interval}/{sym}-{interval}-{y}-{m:02d}.zip", work)
            if b is not None:
                _cache[key] = kl_frame(b)
            elif (y, m) < (2026, 11):  # a missing monthly file before the current month: the coin wasn't trading
                _cache[key] = None
            else:
                ds = []
                for d in days(max(s0, int(dt.datetime(y, m, 1, tzinfo=dt.timezone.utc).timestamp())), s1):
                    if (d.year, d.month) != (y, m):
                        break
                    bd = fetch(f"{base}/daily/klines/{sym}/{interval}/{sym}-{interval}-{d.isoformat()}.zip", work)
                    if bd is not None:
                        ds.append(kl_frame(bd))
                _cache[key] = pd.concat(ds) if ds else None
        if _cache[key] is not None:
            parts.append(_cache[key])
    if len(_cache) > 400:  # keep memory small: only the conversion pairs stay cached
        for k in [k for k in _cache if k[1] not in ("BTCUSDT", "ETHUSDT")]:
            del _cache[k]
    if not parts:
        return None
    df = pd.concat(parts).drop_duplicates("t").sort_values("t")
    return df[(df.t >= s0) & (df.t <= s1)].reset_index(drop=True)


def binance_1m_spot(sym, s0, s1, work):
    """Spot 1m klines: daily files where they exist, else the monthly file."""
    ds = []
    for d in days(s0, s1):
        b = fetch(f"{BV}data/spot/daily/klines/{sym}/1m/{sym}-1m-{d.isoformat()}.zip", work)
        if b is None:
            mb = binance_klines("spot", sym, "1m", int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc)
                                                        .timestamp()), s1, work)
            if mb is not None:
                ds.append(mb)
            break
        ds.append(kl_frame(b))
    if not ds:
        return None
    df = pd.concat(ds).drop_duplicates("t").sort_values("t")
    return df[(df.t >= s0) & (df.t <= s1)].reset_index(drop=True)


def binance_funding(sym, s0, s1, work):
    out = []
    for y, m in months(s0, s1):
        b = fetch(f"{BV}data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{y}-{m:02d}.zip", work)
        if b is None:
            continue
        df = read_zip_csv(b, [0, 2])
        out.append(np.c_[df[0].to_numpy() // 1000, df[2].to_numpy()])
    if not out:
        return np.zeros((0, 2))
    a = np.concatenate(out)
    return a[(a[:, 0] > s0) & (a[:, 0] <= s1)]


def bars(ts, p, usd, width, s0, s1):
    """Trades (s, float) -> bars of `width` seconds that have a trade: t, o, h, l, c, v (US$), n."""
    m = (ts >= s0) & (ts < s1 + width)
    ts, p, usd = ts[m], p[m], usd[m]
    if not len(ts):
        return None
    o = np.argsort(ts, kind="stable")
    ts, p, usd = ts[o], p[o], usd[o]
    b = (ts // width).astype(np.int64) * width
    df = pd.DataFrame(dict(b=b, p=p, u=usd))
    g = df.groupby("b", sort=True)
    return pd.DataFrame(dict(t=g.size().index.to_numpy(), o=g.p.first().to_numpy(), h=g.p.max().to_numpy(),
                             l=g.p.min().to_numpy(), c=g.p.last().to_numpy(), v=g.u.sum().to_numpy(),
                             n=g.size().to_numpy()))


def gate_monthly(kind, pair, s0, s1, work, mult=1.0):
    """Gate monthly trade files (spot deals or USDT-perp trades) -> (ts, price, usd) inside [s0, s1]; read in chunks."""
    ts_l, p_l, u_l = [], [], []
    for y, m in months(s0, s1):
        url = (GATE_SPOT if kind == "spot" else GATE_PERP).format(ym=f"{y}{m:02d}", pair=pair)
        b = fetch(url, work, sleep=0.5)
        if b is None:
            continue
        cols = [0, 2, 3]
        for df in pd.read_csv(io.BytesIO(b), compression="gzip", header=None, usecols=cols, chunksize=2_000_000):
            t = df[0].to_numpy(float)
            keep = (t >= s0) & (t <= s1 + HOUR)
            p = df[2].to_numpy(float)[keep]
            q = np.abs(df[3].to_numpy(float)[keep]) * mult
            ts_l.append(t[keep])
            p_l.append(p)
            u_l.append(p * q)
        del b
    if not ts_l:
        return None
    return np.concatenate(ts_l), np.concatenate(p_l), np.concatenate(u_l)


def bybit_daily(sym, s0, s1, work, T):
    """Bybit daily trade files over [s0, s1]; first a probe: the days of T - 1 d and T must both exist (a symbol in
    today's list may be a later token with the same ticker, or not yet listed then)."""
    for d in (dt.datetime.fromtimestamp(T - DAY, dt.timezone.utc).date(),
              dt.datetime.fromtimestamp(T, dt.timezone.utc).date()):
        if not head_ok(BYBIT_PERP.format(sym=sym, day=d.isoformat())):
            return None
    ts_l, p_l, u_l = [], [], []
    for d in days(s0, s1):
        b = fetch(BYBIT_PERP.format(sym=sym, day=d.isoformat()), work, sleep=0.4)
        if b is None:
            continue
        df = pd.read_csv(io.BytesIO(b), compression="gzip", usecols=["timestamp", "price", "foreignNotional"])
        t = df["timestamp"].to_numpy(float)
        t = np.where(t > 1e11, t / 1000, t)
        ts_l.append(t)
        p_l.append(df["price"].to_numpy(float))
        u_l.append(df["foreignNotional"].to_numpy(float))
    if not ts_l:
        return None
    return np.concatenate(ts_l), np.concatenate(p_l), np.concatenate(u_l)


def head_ok(url):
    wait = MIN_GAP - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    return head(url)


def gate_multiplier(pair):
    try:
        d = json.loads(get(f"{GATE_API}/contracts/{pair}"))
        return float(d.get("quanto_multiplier") or 0) or None
    except Exception:
        return None


def gate_funding(pair, s0, s1, work):
    """Gate settled funding: the public API if it answers for the contract, else the funding_updates archive (the
    rate in force in the minute before each 8-hour settlement)."""
    try:
        d = json.loads(get(f"{GATE_API}/funding_rate?contract={pair}&from={int(s0)}&to={int(s1)}&limit=1000"))
        if isinstance(d, list) and d:
            a = np.array([[float(x["t"]), float(x["r"])] for x in d])
            return a[np.argsort(a[:, 0])], "api"
    except Exception:
        pass
    out = []
    for y, m in months(s0, s1):
        b = fetch(GATE_FUND.format(ym=f"{y}{m:02d}", pair=pair), work, sleep=0.5)
        if b is None:
            continue
        df = pd.read_csv(io.BytesIO(b), compression="gzip", header=None, usecols=[0, 1])
        t, r = df[0].to_numpy(float), df[1].to_numpy(float)
        settle = np.arange((int(s0) // (8 * HOUR) + 1) * 8 * HOUR, int(s1) + 1, 8 * HOUR)
        idx = np.searchsorted(t, settle) - 1
        ok = (idx >= 0) & (settle - t[np.clip(idx, 0, None)] <= 600)
        out.append(np.c_[settle[ok], r[idx[ok]]])
    if not out:
        return np.zeros((0, 2)), "none"
    a = np.concatenate(out)
    return a[(a[:, 0] > s0) & (a[:, 0] <= s1)], "archive"


def to_arrays(prefix, df, store):
    if df is None or not len(df):
        return
    for k in ("t", "o", "h", "l", "c", "v", "n"):
        if k in df:
            store[f"{prefix}_{k}"] = df[k].to_numpy(np.int64 if k in ("t", "n") else np.float64)


def has_trade(df, t, within=600):
    if df is None or not len(df):
        return False
    m = (df.t >= t - 60) & (df.t <= t + within) & (df.n > 0)
    return bool(m.any())


def spot_1h(sym, q, s0, s1, work):
    h = binance_klines("spot", sym, "1h", s0, s1, work) if sym else None
    if h is not None and q in ("BTC", "ETH", "BNB"):
        conv = binance_klines("spot", q + "USDT", "1h", s0, s1, work)
        h = h.merge(conv[["t", "o", "h", "l", "c"]], on="t", suffixes=("", "_q"))
        for k in ("o", "h", "l", "c"):
            h[k] = h[k] * h[k + "_q"]
        h["v"] = h["v"] * h["c_q"]
        h = h[["t", "o", "h", "l", "c", "v", "n"]]
    if h is not None:
        h = h[h.n > 0].reset_index(drop=True)
    return h


def home_series(e, u, T, work, store, notes):
    """Returns the Binance spot symbol used (or None)."""
    s0, s1 = T - 200 * DAY, T + 32 * DAY
    # the universe's pair first; if it has no trade in the day before T, the coin's other pairs (USDT, BUSD, BTC, ETH,
    # BNB) in that order (a symbol folder can exist for months the pair did not trade)
    cands = [(u["spot_symbol"], u["spot_quote"])] if u["spot_symbol"] else []
    cands += [(e["coin"] + q, q) for q in ("USDT", "BUSD", "BTC", "ETH", "BNB") if e["coin"] + q != u["spot_symbol"]]
    h = None
    for sym, q in cands:
        h = spot_1h(sym, q, s0, s1, work)
        if h is not None and len(h) and ((h.t >= T - DAY) & (h.t < T)).any():
            break
        h = None
    if h is None:
        notes.append("no_binance_spot")
        return None
    store["spot_quote"] = np.array(q)
    if sym != u["spot_symbol"]:
        notes.append(f"spot_pair={sym}")
    last = int(h.t.max())
    src = np.zeros(len(h), np.int8)
    if last < s1 - 2 * HOUR:  # Binance stopped trading the coin inside the window: Gate spot after it
        g0 = min(T - 2 * DAY, last - 2 * DAY)
        tr = gate_monthly("spot", e["coin"] + "_USDT", g0, s1, work)
        gb = None if tr is None else bars(*tr, HOUR, g0, s1)
        if gb is None:
            notes.append("gate_spot_missing")
        else:
            # the same token? Gate vs Binance close at T - 24 h (nearest hours at or before it)
            def close_at(df, t):
                x = df[df.t <= t]
                return float(x.c.iloc[-1]) if len(x) else np.nan
            ratio = close_at(gb, T - DAY) / close_at(h, T - DAY)
            store["gate_ratio"] = ratio
            both = sorted(set(gb.t) & set(h.t))
            if not (0.8 <= ratio <= 1.25) or not both:
                notes.append(f"gate_spot_not_linked(ratio={ratio:.3f})")
            else:
                link = both[-1]
                k = float(h.loc[h.t == link, "c"].iloc[0]) / float(gb.loc[gb.t == link, "c"].iloc[0])
                after = gb[gb.t > link].copy()
                for c in ("o", "h", "l", "c"):
                    after[c] = after[c] * k
                h = pd.concat([h, after[["t", "o", "h", "l", "c", "v", "n"]]]).reset_index(drop=True)
                src = np.r_[src, np.ones(len(after), np.int8)]
                notes.append(f"gate_linked_at={link}")
    to_arrays("H", h, store)
    store["H_src"] = src
    store["binance_spot_last"] = last
    return sym


def perp_series(e, u, T, work, store, notes):
    s1m0, s1m1 = T - 600, T + 50 * HOUR
    s0, s1 = T - 8 * DAY, T + 32 * DAY
    ok = False
    if u["perp_symbol"]:
        sym = u["perp_symbol"]
        m1 = binance_klines("um", sym, "1m", s1m0, s1m1, work)
        h1 = binance_klines("um", sym, "1h", s0, s1, work)
        if h1 is not None:
            h1 = h1[h1.n > 0]
        to_arrays("bn1m", m1, store)
        to_arrays("bn1h", h1, store)
        f = binance_funding(sym, s0, s1, work)
        store["bn_fund"] = f
        ok = has_trade(m1, T + HOUR) and h1 is not None and len(h1) and h1.t.min() <= T + HOUR - DAY
        notes.append(f"bn_perp={'ok' if ok else 'not_at_T+1h'}")
    if not ok and u["bybit_symbol"]:
        tr = bybit_daily(u["bybit_symbol"], s0, s1, work, T)
        if tr is not None:
            m1, h1 = bars(*tr, 60, s1m0, s1m1), bars(*tr, HOUR, s0, s1)
            to_arrays("bb1m", m1, store)
            to_arrays("bb1h", h1, store)
            ok = has_trade(m1, T + HOUR) and h1 is not None and h1.t.min() <= T + HOUR - DAY
        notes.append(f"bybit_perp={'ok' if ok else 'not_at_T+1h'}")
    if not ok and int(u["gate_perp"] or 0):
        pair = e["coin"] + "_USDT"
        mult = gate_multiplier(pair)
        tr = gate_monthly("perp", pair, s0, s1, work, mult=mult or 1.0)
        if tr is not None:
            m1, h1 = bars(*tr, 60, s1m0, s1m1), bars(*tr, HOUR, s0, s1)
            if not mult and h1 is not None:
                h1["v"] = np.nan  # US$ volume unknown without the contract size: the slippage tier is the widest
            to_arrays("gt1m", m1, store)
            to_arrays("gt1h", h1, store)
            f, how = gate_funding(pair, s0, s1, work)
            store["gt_fund"] = f
            ok = has_trade(m1, T + HOUR) and h1 is not None and h1.t.min() <= T + HOUR - DAY
            notes.append(f"gate_perp={'ok' if ok else 'not_at_T+1h'} mult={mult} funding={how}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="events.csv")
    ap.add_argument("--universe", default="universe.csv")
    ap.add_argument("--work", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--log", default="fetch_log.csv")
    ap.add_argument("--only", default="", help="comma-separated event types (default: all)")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)
    os.makedirs(a.store, exist_ok=True)
    uni = {r["event_id"]: r for r in csv.DictReader(open(a.universe, encoding="utf-8"))}
    ev = [e for e in csv.DictReader(open(a.events, encoding="utf-8")) if e["period"] != "after"]
    if a.only:
        ev = [e for e in ev if e["type"] in a.only.split(",")]
    done = set()
    if os.path.exists(a.log):
        done = {r["event_id"] for r in csv.DictReader(open(a.log, encoding="utf-8"))}
    new_log = not os.path.exists(a.log)
    log = open(a.log, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(log, fieldnames=["event_id", "status", "notes"])
    if new_log:
        w.writeheader()
    t0, n = time.time(), 0
    for e in ev:
        if e["event_id"] in done:
            continue
        u = uni[e["event_id"]]
        T = int(e["t_ms"]) // 1000
        store, notes = {}, []
        try:
            spot_sym = home_series(e, u, T, a.work, store, notes)
            if spot_sym:
                m = binance_1m_spot(spot_sym, T - HOUR, T + 48 * HOUR, a.work)
                to_arrays("M", m, store)
            if e["type"] in ("D", "M+"):
                perp_series(e, u, T, a.work, store, notes)
            np.savez_compressed(os.path.join(a.store, e["event_id"] + ".npz"), **store)
            status = "ok" if "H_t" in store else "no_home_series"
        except Exception as ex:  # a broken file: log it and go on
            status, notes = "error", notes + [repr(ex)[:200]]
        w.writerow(dict(event_id=e["event_id"], status=status, notes=" ".join(notes)))
        log.flush()
        n += 1
        if n % 10 == 0:
            print(n, len(ev) - len(done), e["event_id"], status, " ".join(notes)[:120], f"{time.time() - t0:.0f}s",
                  flush=True)
        if a.limit and n >= a.limit:
            break
    log.close()


if __name__ == "__main__":
    main()
