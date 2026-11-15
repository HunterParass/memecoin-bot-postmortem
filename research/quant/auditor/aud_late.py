"""auditor's frozen late-curve rule on the scanner's 5-s clock (AUDIT.md round 5): the engine finalists.py calls.

Nothing here is fitted; every number is a constant below. A day is read through `lab` only (lab.day_coins(day), and
lab.curve / lab.pools of that day's coins), and a decision reads only what its time allows.

THE RULE
- Watch: every trigger row of the day the scanner saw (seen_ts) on a standard curve, creator fee <= 1%, at most
  12 h old at its first look, that reached 85% within the 2 h wait (lab.curve holds only those; a 0.99 G touch
  implies it). From seen_ts to min(t60, seen_ts) + 2 h.
- Buy: at the first 5-s look (a multiple of 5 s, from the look after the first trade at 0.99-1.01 G) whose last
  visible trade (ts <= look - 1 s) is at 0.99-1.01 G, on a curve not yet complete (no visible completion by look
  - 1 s). Filled at the curve 2 s after the look (lab.fill_curve); no buy if the curve completed first. No buy
  filled 00:00-05:59 UTC (fill = look + 2 s).
- On the curve: sold 2 s after the first trade after the fill at or under 0.8x the fill, before graduation and
  within 2 h of the look (if the curve completes in those 2 s, the pool exit instead). Not graduated by look + 2 h:
  sold on the curve 2 s after look + 2 h.
- In the pool: sold 2 s after the first swap from g to g+880 s at or over 1.7x the fill, if that swap is before
  g+300 s; otherwise at g+302 s (a fixed time: the agent's buys are not identified). A graduate with no pool price
  then is unpriced.
- Costs: lab.net ('curve' or 'amm'), one stake a trade, no position cap (the most open at once is small).
"""

from __future__ import annotations

import math

import numpy as np

X_LO, X_HI = 0.99, 1.01
POLL_S, LAG_S = 5.0, 1.0
WAIT_S = 7200.0
DROP = 0.80
TP = 1.70
TP_BEFORE_S, TP_UNTIL_S, SALE_S = 300.0, 880.0, 302.0
SKIP_HOURS = range(0, 6)
MAX_AGE_S = 12 * 3600.0
FAILED_TX_PCT = 0.15          # one transaction that lands and fails: 0.000105 SOL of a 0.07 SOL stake


def _nan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def universe(df):
    created = df["created"].fillna(df["t60"])
    ok = (df["seen_ts"].notna() & df["standard"].astype(bool) & (df["cfee60"].fillna(0) <= 100)
          & ((df["seen_ts"] - created) <= MAX_AGE_S) & df["t85"].notna())
    return df[ok]


def entry(lab, r, ts, px):
    """(look, fill or None) of one watched coin, or None if no look ever sees it at 0.99-1.01 G."""
    G = lab.G
    t0, t1 = float(r.seen_ts), min(float(r.t60), float(r.seen_ts)) + WAIT_S
    g = None if _nan(r.g) else float(r.g)
    m = (ts >= t0) & (ts <= t1) & (px >= X_LO * G) & (px <= X_HI * G)
    if not m.any():
        return None
    look = math.ceil((ts[np.flatnonzero(m)[0]] + LAG_S) / POLL_S) * POLL_S
    while look <= t1 + 1e-9:
        if g is not None and look - LAG_S >= g:          # the look sees a completed curve
            return None
        x = lab.price_at(ts, px, look - LAG_S)
        if x is not None and X_LO * G <= x <= X_HI * G:
            lab.check_entry({"mint": r.mint, "seen_ts": r.seen_ts}, look)
            return look, lab.fill_curve(ts, px, look, g)
        look += POLL_S
    return None


def curve_exit(lab, r, ts, px, look, fill):
    """('drop' | 'stop', exit ts, exit px) on the curve, or None (held into the graduation)."""
    g = None if _nan(r.g) else float(r.g)
    end = min(look + WAIT_S, g) if g is not None else look + WAIT_S
    k = np.flatnonzero((ts > look + lab.LATENCY_S) & (ts < end) & (px <= DROP * fill))
    if len(k):
        p2 = lab.fill_curve(ts, px, float(ts[k[0]]), g)
        if p2 is not None:
            return "drop", float(ts[k[0]]) + lab.LATENCY_S, p2
    if g is None or g > look + WAIT_S + lab.LATENCY_S:
        t = look + WAIT_S + lab.LATENCY_S
        return "stop", t, lab.price_at(ts, px, t)
    return None


def pool_exit(lab, g, fill, pts, ppx):
    """('tp' | 'sale302', exit ts, exit px or None)."""
    lo, hi = np.searchsorted(pts, g, "left"), np.searchsorted(pts, g + TP_UNTIL_S, "right")
    hit = np.flatnonzero(ppx[lo:hi] >= TP * fill)
    if len(hit):
        d = float(pts[lo + int(hit[0])])
        if d < g + TP_BEFORE_S:
            t = min(d + lab.LATENCY_S, g + lab.POOL_AFTER_S)
            return "tp", t, lab.price_at(pts, ppx, t)
    t = g + SALE_S
    return "sale302", t, lab.price_at(pts, ppx, t)


def day_trades(lab, day: str, conservative: bool = False) -> list[dict]:
    """The day's trades. conservative: an unpriced graduate counts -100%, and every unfilled buy (the curve
    completed in the 2 s) costs one failed transaction, spread over the day's trades."""
    co = lab.day_coins(day)
    if co is None or not len(co):
        return []
    u = universe(co[co["day"] == day])
    if not len(u):
        return []
    c = lab.con()
    cv = lab.curve(day, list(u["mint"]), c=c)
    by = {m: g for m, g in cv.groupby("mint", sort=False)} if len(cv) else {}
    held, rows, failed = [], [], 0
    for r in u.itertuples():
        t = by.get(r.mint)
        if t is None:
            continue
        ts, px = t["ts"].to_numpy(float), t["px"].to_numpy(float)
        e = entry(lab, r, ts, px)
        if e is None:
            continue
        look, fill = e
        if int(((look + lab.LATENCY_S) % 86400) // 3600) in SKIP_HOURS:
            continue
        if fill is None:
            failed += 1
            continue
        base = {"mint": r.mint, "day": day, "entry_ts": look + lab.LATENCY_S, "size": 1.0}
        cx = curve_exit(lab, r, ts, px, look, fill)
        if cx is not None:
            rows.append({**base, "exit_ts": cx[1], "ret": lab.net(fill, cx[2], "curve"), "why": cx[0]})
        else:
            held.append((r, base, fill))
    if held:
        pl = lab.pools([h[0].mint for h in held], c=c)
        pg = {m: g.sort_values(["ts", "slot", "tx_index"]) for m, g in pl.groupby("mint", sort=False)} \
            if len(pl) else {}
        for r, base, fill in held:
            g = float(r.g)
            p = pg.get(r.mint)
            out = None if p is None else pool_exit(lab, g, fill, p["ts"].to_numpy(float), p["px"].to_numpy(float))
            if out is None or out[2] is None:
                if conservative:
                    rows.append({**base, "exit_ts": g + SALE_S, "ret": -100.0, "why": "unpriced"})
                continue
            rows.append({**base, "exit_ts": out[1], "ret": lab.net(fill, out[2], "amm"), "why": out[0]})
    if conservative and failed and rows:
        cost = failed * FAILED_TX_PCT / len(rows)
        rows = [{**x, "ret": x["ret"] - cost} for x in rows]
    elif conservative and failed:             # a day of failed buys and no trade: one row carries their cost
        t0 = float(u["seen_ts"].min())
        rows = [{"mint": f"(failed buys {day})", "day": day, "entry_ts": t0, "exit_ts": t0, "size": 1.0,
                 "ret": -failed * FAILED_TX_PCT, "why": "failed buys"}]
    return rows
