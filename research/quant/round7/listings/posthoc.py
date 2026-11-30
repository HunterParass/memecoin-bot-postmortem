"""Checks added AFTER the holdout was scored (PLAN.md, Amendments): reported, never tested against the bar.

1. How fast must a bot be? Binance events: the move second by second after Binance's release time (T + 0 .. 10 s),
   and when the public news feed had the article (its arrival time; median 2-4 s after release).
2. A bot as fast as that public feed: Binance events re-timed to the feed's arrival (T' = feed time), follower at
   T' + 0, 1, 5 s, sell 5 / 60 min later; same cost model (multipliers counted from the release time).
3. The passing cells by year, and without 2024.

Usage: python -I posthoc.py --events events.csv --scored events_scored.csv --store <scratch>/store > posthoc.json
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from score import FEE, Series, mult, slip_rate, summary, weeks_of  # noqa: E402


def follow(sr, T0, t_buy, hold, vol, kind="spot"):
    """Net of a buy at t_buy and a sale `hold` s later; slippage multipliers counted from T0 (the release)."""
    s, fee = slip_rate(vol), FEE[kind]
    pb, _ = sr.fill(t_buy)
    ps, _ = sr.fill(t_buy + hold)
    if not (np.isfinite(pb) and np.isfinite(ps)):
        return np.nan
    cb, cs = fee + s * mult(t_buy - T0), fee + s * mult(t_buy + hold - T0)
    return ps * (1 - cs) / (pb * (1 + cb)) - 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="events.csv")
    ap.add_argument("--scored", default="events_scored.csv")
    ap.add_argument("--store", required=True)
    a = ap.parse_args()
    ev = {e["event_id"]: e for e in csv.DictReader(open(a.events, encoding="utf-8"))}
    sc = [r for r in csv.DictReader(open(a.scored, encoding="utf-8"))]
    out = {}
    # 1 + 2: Binance events, second by second, and re-timed to the feed
    rows = []
    for r in sc:
        if r["exchange"] != "binance" or r["period"] == "pre":
            continue
        e = ev[r["event_id"]]
        T = int(e["t_ms"]) / 1000
        sr = Series(os.path.join(a.store, r["event_id"] + ".spot.npz"))
        vol = float(r["vol24h"])
        p0, _ = sr.before(T - 10)
        path = {u: sr.fill(T + u)[0] / p0 - 1 for u in range(0, 11)}
        path[300] = sr.fill(T + 300)[0] / p0 - 1
        feed = (int(e["feed_ms"]) / 1000) if e["feed_ms"] else np.nan
        x = dict(eid=r["event_id"], year=int(e["t_utc"][:4]), period=r["period"], t_ms=e["t_ms"],
                 lag=feed - T if np.isfinite(feed) else np.nan, path=path,
                 rel={d: {h: follow(sr, T, T + d, h, vol) for h in (300, 3600)} for d in (0, 1, 2, 3, 5)})
        x["feed"] = {d: {h: follow(sr, T, feed + d, h, vol) for h in (300, 3600)} for d in (0, 1, 5)} \
            if np.isfinite(feed) else None
        rows.append(x)

    def grp(sel):
        wk = weeks_of(sel)
        g = dict(n=len(sel), lag_median=float(np.nanmedian([x["lag"] for x in sel])) if sel else None)
        r5 = np.array([x["path"][300] for x in sel])
        g["move"] = {u: float(np.nanmean([x["path"][u] for x in sel])) for u in list(range(0, 11)) + [300]}
        g["share"] = {u: g["move"][u] / float(np.nanmean(r5)) for u in range(0, 11)}
        g["release"] = {f"{d}s->{h // 60}m": summary([x["rel"][d][h] for x in sel], wk) for d in (0, 1, 2, 3, 5)
                        for h in (300, 3600)}
        fs = [x for x in sel if x["feed"] is not None]
        g["feed"] = {f"{d}s->{h // 60}m": summary([x["feed"][d][h] for x in fs], weeks_of(fs)) for d in (0, 1, 5)
                     for h in (300, 3600)}
        return g

    out["binance"] = {"disc": grp([x for x in rows if x["period"] == "disc"]),
                      "hold": grp([x for x in rows if x["period"] == "hold"])}
    for y in range(2021, 2027):
        sel = [x for x in rows if x["year"] == y]
        if sel:
            out["binance"][str(y)] = grp(sel)
    out["binance"]["hold_without_2024"] = grp([x for x in rows if x["period"] == "hold" and x["year"] != 2024])
    # 3: the passing cells by year (from events_scored.csv)
    cells = ["net_1s_5m", "net_1s_15m", "net_1s_60m", "net_5s_5m", "net_5s_60m", "net_30s_5m", "perp_1s_15m"]
    by = {}
    for ex in ("binance", "upbit", "coinbase", "all"):
        for y in range(2020, 2027):
            sel = [r for r in sc if (ex == "all" or r["exchange"] == ex) and r["t_utc"][:4] == str(y)]
            if not sel:
                continue
            wk = weeks_of([dict(t_ms=ev[r["event_id"]]["t_ms"]) for r in sel])
            by[f"{ex}|{y}"] = {c: summary([float(r[c]) if r[c] else np.nan for r in sel], wk) for c in cells}
        sel = [r for r in sc if (ex == "all" or r["exchange"] == ex) and r["period"] == "hold" and
               r["t_utc"][:4] != "2024"]
        wk = weeks_of([dict(t_ms=ev[r["event_id"]]["t_ms"]) for r in sel])
        by[f"{ex}|hold_without_2024"] = {c: summary([float(r[c]) if r[c] else np.nan for r in sel], wk)
                                         for c in cells}
    out["by_year"] = by
    json.dump(out, sys.stdout, indent=1, default=str)


if __name__ == "__main__":
    main()
