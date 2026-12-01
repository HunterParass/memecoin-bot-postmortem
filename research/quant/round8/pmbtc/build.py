"""Build the observation table: options-implied probability and trade-confirmed prices at each decision time.

    python -I build.py poly --data <scratch> --out <scratch>/obs/obs.csv [--backward]
    python -I build.py kalshi-jobs --data <scratch> --out <scratch>/kalshi/jobs.json
    python -I build.py kalshi --data <scratch> --out <scratch>/obs/obs_kalshi.csv [--backward]

No outcome is read here (PLAN.md section 9). poly: one row per (market, decision time): daily (T - 23 h), daily+1h,
daily+4h (persistence), weekly (T - 6 days, "above" only). Each side's price is the size-weighted median of real taker
buys of that side in [t0 - 15 min, t0 + 15 min] (--backward: [t0 - 30 min, t0], and Deribit trades before t0 only).
kalshi-jobs: picks 5 thresholds a day from the options side only (implied probability nearest 0.20 ... 0.80).
"""
import argparse
import csv
import glob
import io
import json
import os
import sys
import zipfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from options import Deribit  # noqa: E402

SPLIT = 1782864000  # 2026-07-01 00:00 UTC (PLAN.md section 5)
TARGETS = [0.20, 0.35, 0.50, 0.65, 0.80]


class Backward(Deribit):
    """Deribit trades before t only: a 'half' window becomes [t - 2 x half, t]."""

    def window(self, t, half):
        i0, i1 = np.searchsorted(self.t, [t - 2 * half, t])
        return slice(i0, i1)


def load_binance(folder):
    ts_, cl = [], []
    for p in sorted(glob.glob(os.path.join(folder, "BTCUSDT-1m-*.zip"))):
        with zipfile.ZipFile(p) as z:
            for n in z.namelist():
                rows = [ln.split(",") for ln in io.TextIOWrapper(z.open(n)).read().splitlines() if ln[:1].isdigit()]
                o = np.array([float(r[0]) for r in rows])
                o = np.where(o > 1e14, o / 1e6, o / 1e3)   # Binance switched to microseconds in 2025
                ts_.append(o)
                cl.append(np.array([float(r[4]) for r in rows]))
    t = np.concatenate(ts_)
    c = np.concatenate(cl)
    order = np.argsort(t)
    return t[order], c[order]


def binance_close(bt, bc, open_time):
    i = np.searchsorted(bt, open_time)
    if i < len(bt) and abs(bt[i] - open_time) < 1:
        return float(bc[i])
    return None


def side_prices(tr, t0, lo, hi):
    """Trade-confirmed price of YES and NO from taker trades in [t0 + lo, t0 + hi]: (price, n, dollars at or below)."""
    if len(tr) == 0:
        return (None, 0, 0.0), (None, 0, 0.0)
    i0, i1 = np.searchsorted(tr[:, 0], [t0 + lo, t0 + hi + 1e-9])
    w = tr[i0:i1]
    out = []
    for side in (1, 0):
        direct = (w[:, 1] == side) & (w[:, 2] == 1)
        mirror = (w[:, 1] == 1 - side) & (w[:, 2] == 0)
        p = np.concatenate([w[direct, 3], 1.0 - w[mirror, 3]])
        s = np.concatenate([w[direct, 4], w[mirror, 4]])
        ok = (p > 0.0005) & (p < 0.9995) & (s > 0)
        p, s = p[ok], s[ok]
        if len(p) == 0:
            out.append((None, 0, 0.0))
            continue
        o = np.argsort(p)
        p, s = p[o], s[o]
        cum = np.cumsum(s)
        med = float(p[np.searchsorted(cum, cum[-1] / 2.0)])
        cap = float(np.sum(p[p <= med] * s[p <= med]))
        out.append((med, len(p), cap))
    return out[0], out[1]


def cmd_poly(a):
    frame = list(csv.DictReader(open(os.path.join(a.data, "frame", "frame.csv"))))
    trades = {}
    for x in open(os.path.join(a.data, "poly_trades", "trades.jsonl")):
        r = json.loads(x)
        trades[r["id"]] = (np.array(r["trades"], dtype=float).reshape(-1, 5), r["complete"])
    D = (Backward if a.backward else Deribit)(os.path.join(a.data, "deribit"), legacy=a.legacy)
    bt, bc = load_binance(os.path.join(a.data, "binance"))
    lo, hi = (-1800, 0) if a.backward else (-900, 900)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    cols = ["id", "kind", "horizon", "t0", "T", "period", "K", "K_idx", "S", "B", "p_opt", "vol", "n_exp2",
            "extrap", "c_yes", "n_yes", "cap_yes", "c_no", "n_no", "cap_no", "fees", "fee_rate", "fee_exp",
            "closed_time", "complete"]
    n_rows = 0
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for m in frame:
            if m["id"] not in trades:
                continue
            tr, complete = trades[m["id"]]
            T = int(m["T"])
            hz = [("daily", int(m["t_daily"])), ("daily+1h", int(m["t_daily"]) + 3600),
                  ("daily+4h", int(m["t_daily"]) + 4 * 3600)]
            if m["t_weekly"]:
                hz.append(("weekly", int(m["t_weekly"])))
            for name, t0 in hz:
                S, _ = D.smiles(t0)
                B = binance_close(bt, bc, t0 - 60)
                if m["kind"] == "above":
                    K = float(m["K"])
                else:
                    K = binance_close(bt, bc, int(m["start"]))
                p = vol = n2 = ex = K_idx = None
                if S and B and K:
                    K_idx = K * S / B
                    p, diag = D.prob(t0, T, K_idx)
                    vol, n2, ex = diag.get("vol"), diag.get("n2"), diag.get("extrap")
                (cy, ny, capy), (cn, nn, capn) = side_prices(tr, t0, lo, hi)
                w.writerow([m["id"], m["kind"], name, t0, T, "fit" if T < SPLIT else "test", K, K_idx, S, B, p,
                            vol, n2, ex, cy, ny, round(capy, 2), cn, nn, round(capn, 2), m["fees"], m["fee_rate"],
                            m["fee_exp"], m["closed_time"], int(complete)])
                n_rows += 1
    print("rows", n_rows)


def kalshi_markets(data):
    rows = [json.loads(x) for x in open(os.path.join(data, "kalshi", "markets.jsonl"))]
    return [r for r in rows if r.get("ticker") and r.get("strike_type") == "greater" and r.get("floor_strike")]


def cmd_kalshi_jobs(a):
    # the study's Kalshi sample was picked with the first build's forward (--legacy; PLAN.md amendment Dec 1 ~04:35)
    D = Deribit(os.path.join(a.data, "deribit"), legacy=a.legacy)
    jobs = {}
    by_ev = {}
    for r in kalshi_markets(a.data):
        by_ev.setdefault(r["event_ticker"], []).append(r)
    for ev, ms in sorted(by_ev.items()):
        T = ms[0]["T"]
        t0 = T - 23 * 3600
        probs = []
        for r in ms:
            p, _ = D.prob(t0, T, float(r["floor_strike"]))
            if p is not None:
                probs.append((p, r["ticker"]))
        pick = []
        for tg in TARGETS:
            cands = sorted((abs(p - tg), t) for p, t in probs if t not in pick)
            if cands:
                pick.append(cands[0][1])
        if pick:
            jobs[ev] = [t0, pick]
    json.dump(jobs, open(a.out, "w"))
    print("events", len(jobs), "markets", sum(len(v[1]) for v in jobs.values()))


def candle_at(cs, end_ts):
    for c in cs:
        if int(c.get("end_period_ts", 0)) == int(end_ts):
            return c
    return None


def num(d, k):
    try:
        v = (d or {}).get(k)
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def cmd_kalshi(a):
    D = (Backward if a.backward else Deribit)(os.path.join(a.data, "deribit"), legacy=a.legacy)
    mk = {r["ticker"]: r for r in kalshi_markets(a.data)}
    cols = ["ticker", "horizon", "t0", "T", "period", "K_idx", "p_opt", "vol", "c_yes", "c_no", "vol_now",
            "vol_next", "closed_time"]
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for x in open(os.path.join(a.data, "kalshi", "candles.jsonl")):
            r = json.loads(x)
            m = mk.get(r["ticker"])
            if not m:
                continue
            t0, T = int(r["t0"]), int(m["T"])
            p, diag = D.prob(t0, T, float(m["floor_strike"]))
            now, nxt = candle_at(r["candles"], t0), candle_at(r["candles"], t0 + 3600)
            ask = num((now or {}).get("yes_ask"), "close_dollars")
            bid = num((now or {}).get("yes_bid"), "close_dollars")
            vols = [num(c, "volume_fp") or 0.0 for c in (now, nxt) if c]
            lows = [num(c.get("price"), "low_dollars") for c in (now, nxt) if c]
            highs = [num(c.get("price"), "high_dollars") for c in (now, nxt) if c]
            lows = [v for v in lows if v is not None]
            highs = [v for v in highs if v is not None]
            traded = sum(vols) > 0
            c_yes = ask if (ask and 0 < ask < 1 and traded and lows and min(lows) <= ask + 1e-9) else None
            c_no = (1 - bid) if (bid and 0 < bid < 1 and traded and highs and max(highs) >= bid - 1e-9) else None
            w.writerow([r["ticker"], "daily", t0, T, "fit" if T < SPLIT else "test", m["floor_strike"], p,
                        diag.get("vol"), c_yes, c_no, vols[0] if vols else 0, vols[1] if len(vols) > 1 else 0, ""])
    print("done")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["poly", "kalshi-jobs", "kalshi"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--backward", action="store_true")
    ap.add_argument("--legacy", action="store_true", help="the first build's forward (shown, not judged)")
    a = ap.parse_args()
    {"poly": cmd_poly, "kalshi-jobs": cmd_kalshi_jobs, "kalshi": cmd_kalshi}[a.cmd](a)
