"""strat-curve's engine (quant round, Ideas #404): new ways to enter on the bonding curve after the trigger, and the
exits that belong to them. Everything goes through qlab (research/quant/qlab.py); BRIEF.md is the protocol.

How a decision is made (the honest clock):
- The bot looks every POLL_S (5 s, on the scanner's grid). A look at time p sees the trades whose second is over
  (ts + LOOK_LAG_S <= p), never later ones. Every feature below is built from those trades only.
- An order decided at p fills LATENCY_S (2 s) later at qlab's price (fill_curve: the last curve trade by then; in the
  pool the last swap by then).
- No entry before the scanner first sees the coin (seen_ts; qlab.check_entry), none at 97%+ of the graduation price,
  none in the night skip (00-06 UTC, as the rule), none after t60 + 2 h (the curve data holds a coin only when it
  reached 85% within that wait: an entry later would pick coins that we know got there).

Which coins: the scanner's triggers (seen, standard curve, creator fee <= 1%, at most 97% and within 15% of its high at
the first look, at most 12 h old), each coin once. curve() holds only the ones that reached 85% within 2 h of t60, so
an entry decided BEFORE a coin's first 85% would only see survivors: the entries here all need the coin to have been
at 85%+ already (`armed`), unless the day's wallets() trades are there for every trigger (`need_all`).

Exits: on the curve (take-profit at a share of the graduation price, a stop under the entry, a floor, a time stop);
a coin that graduates while held is sold by the bot's hybrid (g+30: under 1.1x the graduation price sells, else the
sale at g+300), priced on qlab.pools() to g+900 s only.
"""

from __future__ import annotations

import math
import os
import pickle
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import qlab  # noqa: E402

G = qlab.G
POLL_S = 5.0
LOOK_LAG_S = 1.0
LAT = qlab.LATENCY_S
WAIT_S = 7200.0
CURVE_TAIL_S = 245 * 60.0            # curve() holds a coin's trades to t85 + 245 min
WALLET_TAIL_S = 3600.0               # wallets() to t60 + 1 h
NIGHT = set(range(0, 6))
HYBRID_AT, HYBRID_X, SALE_AT = 30.0, 1.1, 300.0
HYBRID_LATE = 30.0
RACE_S = 10.0
from memebot.constants import PUMP_CURVE_K  # noqa: E402

VSOL_G = math.sqrt(PUMP_CURVE_K * G)  # the curve's virtual SOL at graduation (~115)
CACHE = HERE / "cache"


def vsol(px):
    return np.sqrt(PUMP_CURVE_K * np.asarray(px, dtype=float))


def hour(ts: float) -> int:
    return int(ts // 3600) % 24


# ------------------------------------------------------------------ data


@dataclass
class Coin:
    mint: str
    day: str
    t60: float
    seen: float
    created: float
    g: float                     # NaN: never graduated (the exit engine only; no decision reads it)
    end: float                   # the last moment the trades here are complete
    ts: np.ndarray
    px: np.ndarray
    sol: np.ndarray
    buy: np.ndarray
    pts: np.ndarray = field(default_factory=lambda: np.zeros(0))
    ppx: np.ndarray = field(default_factory=lambda: np.zeros(0))
    full: bool = True            # from curve() (complete to t85+245 min) or only wallets() (to t60+1 h)
    all_loaded: bool = False     # the day was loaded with every trigger's trades (wallets() for the rest)
    bot_look: str | None = None  # the bot's own look and time (validation only)
    bot_look_ts: float | None = None
    row: dict = field(default_factory=dict)

    @property
    def grad(self) -> bool:
        return not math.isnan(self.g)


_COINS: dict = {}


def coins_df(lab, split: str):
    if split not in _COINS:
        _COINS[split] = lab.coins(split)
    return _COINS[split]


def prev_day(day: str) -> str:
    from datetime import datetime, timedelta

    return (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")


def triggers(lab, day: str):
    """The scanner's triggers of the day (lab.day_coins: the same call on discovery and exam days), each coin once:
    its first row of the day, and none the scanner already judged the day before (seen there on a standard curve,
    as history_backtest.Replay's `judged`)."""
    d = lab.day_coins(day)
    if d.empty:
        return d
    d = d.sort_values("t60").drop_duplicates("mint", keep="first")
    try:
        p = lab.day_coins(prev_day(day))
    except Exception:          # no file for that day (or before the data)
        p = None
    if p is not None and not p.empty:
        judged = set(p.loc[p["seen_ts"].notna() & p["standard"], "mint"])
        d = d[~d["mint"].isin(judged)]
    ok = (d["seen_ts"].notna() & d["standard"] & (d["cfee60"].fillna(0) <= 100)
          & (d["seen_px"] <= 0.97 * G) & ((1 - d["seen_px"] / d["seen_high"]) * 100 <= 15.0)
          & ((d["seen_ts"] - d["created"].fillna(d["t60"])) <= 12 * 3600))
    return d[ok]


def pools_complete() -> bool:
    """The lead's "pools complete" (Nov 15): until then qlab.pools() misses some graduates, so no pool swap is
    cached and nothing sold in the pool is reported (cache/POOLS_COMPLETE marks the message)."""
    return (CACHE / "POOLS_COMPLETE").exists() or os.environ.get("STRAT_POOLS_OK") == "1"


def load_day(lab, day: str, use_cache: bool = True, wallets: bool = False) -> list[Coin]:
    """The day's trigger coins with their curve trades (and pool swaps for graduates). The curve part and the pool
    part are cached apart: the pool part only once the pool files are complete."""
    tag = f"{Path(str(lab.DATA)).name}_{day}{'_w' if wallets else ''}"
    p, pp = CACHE / f"{tag}_curve.pkl", CACHE / f"{tag}_pools.pkl"
    if use_cache and p.exists():
        out = pickle.loads(p.read_bytes())
    else:
        out = _load_curve(lab, day, wallets)
        if use_cache:
            CACHE.mkdir(exist_ok=True)
            p.write_bytes(pickle.dumps(out, protocol=pickle.HIGHEST_PROTOCOL))
    if use_cache and pp.exists():
        pby = pickle.loads(pp.read_bytes())
    else:
        grads = [x.mint for x in out if x.grad]
        c = lab.con()
        pl = lab.pools(grads, c=c) if grads else None
        c.close()
        pby = {m: (g["ts"].to_numpy(float), g["px"].to_numpy(float))
               for m, g in pl.groupby("mint", sort=False)} if pl is not None and len(pl) else {}
        if use_cache and pools_complete():
            pp.write_bytes(pickle.dumps(pby, protocol=pickle.HIGHEST_PROTOCOL))
    for x in out:
        if x.mint in pby:
            x.pts, x.ppx = pby[x.mint]
    return out


def _load_curve(lab, day: str, wallets: bool) -> list[Coin]:
    trig = triggers(lab, day)
    if trig.empty:
        return []
    c = lab.con()
    cv = lab.curve(day, list(trig["mint"]), c=c)
    by = {m: g for m, g in cv.groupby("mint", sort=False)} if len(cv) else {}
    wl = {}
    if wallets and lab.has_wallets():
        w = lab.wallets(day, list(trig["mint"]), c=c)
        wl = {m: g for m, g in w.groupby("mint", sort=False)} if len(w) else {}
    c.close()
    out = []
    for r in trig.itertuples(index=False):
        rd = r._asdict()
        if r.mint in by:
            t = by[r.mint]
            full = True
            end = r.t85 + CURVE_TAIL_S
        elif r.mint in wl:
            t = wl[r.mint]
            full = False
            end = r.t60 + WALLET_TAIL_S
        else:
            continue
        t = t.sort_values("ord")
        out.append(Coin(
            mint=r.mint, day=day, t60=float(r.t60), seen=float(r.seen_ts),
            created=float(r.created) if r.created == r.created else float(r.t60),
            g=float(r.g) if r.g == r.g else math.nan, end=float(end),
            ts=t["ts"].to_numpy(float), px=t["px"].to_numpy(float), sol=t["sol"].to_numpy(float),
            buy=t["is_buy"].fillna(False).to_numpy(bool),
            full=full, bot_look=rd.get("look"), bot_look_ts=rd.get("look_ts"), all_loaded=bool(wallets and wl),
            row={k: rd.get(k) for k in ("bought", "eligible", "ret", "entry_ts", "entry_px", "exit_ts", "reason",
                                        "t85")}))
    return out


# ------------------------------------------------------------------ the clock and the features


def grid(start: float, end: float) -> np.ndarray:
    """The scanner's looks (multiples of POLL_S) from `start` to `end` inclusive."""
    a = math.ceil(start / POLL_S) * POLL_S
    if end < a:
        return np.zeros(0)
    return np.arange(a, end + 1e-9, POLL_S)


def known(c: Coin, P: np.ndarray) -> np.ndarray:
    """Index of the last trade a look at each P sees (ts + LOOK_LAG_S <= p); -1 before the first."""
    return np.searchsorted(c.ts, P - LOOK_LAG_S, side="right") - 1


@dataclass
class Feats:
    P: np.ndarray       # looks
    i: np.ndarray       # last known trade index
    px: np.ndarray      # known price
    hi: np.ndarray      # high since the trigger (every trade's price, known ones)
    armed: np.ndarray   # the coin has been at 85%+ since t60 (known)
    t_arm: np.ndarray   # time of the first known 85%+ trade (inf before)


def feats(c: Coin, start: float, end: float, arm: float = 0.85) -> Feats | None:
    P = grid(start, end)
    if not len(P):
        return None
    i = known(c, P)
    ok = i >= 0
    px = np.where(ok, c.px[np.maximum(i, 0)], np.nan)
    # running high and the first 85% from the trigger's 60% trade on (t60 is a fact at the trigger: its first trade at
    # 60%+, before seen_ts)
    since = c.ts >= c.t60 - 1e-9
    pxs = np.where(since, c.px, 0.0)
    cmax = np.maximum.accumulate(pxs) if len(pxs) else pxs
    hi = np.where(ok, cmax[np.maximum(i, 0)], np.nan)
    first85 = np.flatnonzero(since & (c.px >= arm * G))
    t_arm_v = c.ts[first85[0]] if len(first85) else math.inf
    armed = P - LOOK_LAG_S >= t_arm_v
    return Feats(P, i, px, hi, armed, np.full(len(P), t_arm_v))


def flows(c: Coin, P: np.ndarray, win: float, big: float = 0.0):
    """(buy SOL, sell SOL, buys >= big SOL) in the window (p - LOOK_LAG_S - win, p - LOOK_LAG_S] of each look."""
    cb = np.concatenate([[0.0], np.cumsum(np.where(c.buy, c.sol, 0.0))])
    cs = np.concatenate([[0.0], np.cumsum(np.where(~c.buy, c.sol, 0.0))])
    cn = np.concatenate([[0.0], np.cumsum((c.buy & (c.sol >= big)).astype(float))])
    hi = np.searchsorted(c.ts, P - LOOK_LAG_S, side="right")
    lo = np.searchsorted(c.ts, P - LOOK_LAG_S - win, side="right")
    return cb[hi] - cb[lo], cs[hi] - cs[lo], cn[hi] - cn[lo]


def rolling_range(c: Coin, P: np.ndarray, win: float):
    """(max, min) of trade prices in (p - LOOK_LAG_S - win, p - LOOK_LAG_S] for each look (NaN where none)."""
    hi = np.searchsorted(c.ts, P - LOOK_LAG_S, side="right")
    lo = np.searchsorted(c.ts, P - LOOK_LAG_S - win, side="right")
    mx = np.full(len(P), np.nan)
    mn = np.full(len(P), np.nan)
    ok = hi > lo
    if not ok.any():
        return mx, mn
    tmax, tmin = _sparse(c)
    a, b = lo[ok], hi[ok]                       # [a, b)
    k = np.floor(np.log2(b - a)).astype(int)
    span = 1 << k
    mx[ok] = np.maximum(tmax[k, a], tmax[k, b - span])
    mn[ok] = np.minimum(tmin[k, a], tmin[k, b - span])
    return mx, mn


def _sparse(c: Coin):
    """Sparse tables of the trade prices (range max / min in O(1)), cached on the coin."""
    if getattr(c, "_sp", None) is None:
        n = len(c.px)
        levels = max(1, int(math.floor(math.log2(max(n, 1)))) + 1)
        tmax = np.empty((levels, n))
        tmin = np.empty((levels, n))
        tmax[0], tmin[0] = c.px, c.px
        for j in range(1, levels):
            w = 1 << (j - 1)
            tmax[j, :n - w] = np.maximum(tmax[j - 1, :n - w], tmax[j - 1, w:])
            tmin[j, :n - w] = np.minimum(tmin[j - 1, :n - w], tmin[j - 1, w:])
            tmax[j, n - w:] = tmax[j - 1, n - w:]
            tmin[j, n - w:] = tmin[j - 1, n - w:]
        c._sp = (tmax, tmin)
    return c._sp


# ------------------------------------------------------------------ exits


@dataclass
class Exit:
    tp: float | None = None        # sell on the curve once a look sees this share of the graduation price
    stop: float | None = None      # ...or this % under the entry
    floor: float | None = None     # ...or under this share of the graduation price
    tstop: float = 7200.0          # ...or this long after the entry (the rule: 2 h)
    hybrid: bool = True            # a coin that graduates while held: the bot's hybrid (else the g+300 sale only)
    sale_at: float = SALE_AT


def price_at(ts, px, t):
    return qlab.price_at(ts, px, t)


def hybrid_exit(c: Coin, ex: Exit):
    """(exit px, exit ts, reason) of a coin held into its graduation, or None without pool data."""
    g = c.g
    if not len(c.pts):
        return None
    if ex.hybrid:
        # pool swaps carry sub-second times: one is known once its second is over (the bot reads 1-s candles)
        known_at = np.floor(c.pts) + LOOK_LAG_S
        x = g + HYBRID_AT
        j = np.searchsorted(known_at, x, side="right") - 1
        seen = c.ppx[j] if j >= 0 and c.pts[j] >= g - 1 else None
        if seen is None:   # nothing in the pool yet: the first swap within HYBRID_LATE, else hold
            k = np.searchsorted(known_at, x, side="right")
            if k < len(c.pts) and known_at[k] <= x + HYBRID_LATE:
                x, seen = known_at[k], c.ppx[k]
        if seen is not None and seen < HYBRID_X * G:
            p = qlab.pool_px_at(c.pts, c.ppx, g, x + LAT)
            if p is not None:
                return p, x + LAT, "hybrid"
    t = g + ex.sale_at + LAT
    p = qlab.pool_px_at(c.pts, c.ppx, g, t)
    if p is None:
        return None
    return p, t, "sale"


def trade(c: Coin, dec: float, ex: Exit, tag: str = "", size: float = 1.0) -> dict | None:
    """One position: decided at `dec` on the curve, filled LAT later; None if it can't be bought or priced. The dict
    has what finalists return plus 'why' (the exit) and 'skip' reasons in a separate path (see run_coin)."""
    g = c.g if c.grad else None
    entry = qlab.fill_curve(c.ts, c.px, dec, g)
    if entry is None:
        return {"skip": "graduated before the fill"}
    t_end = dec + ex.tstop
    if t_end + LAT > c.end:
        return {"skip": "past the data"}
    stop_px = entry * (1 - ex.stop / 100) if ex.stop is not None else -1.0
    floor_px = ex.floor * G if ex.floor is not None else -1.0
    tp_px = ex.tp * G if ex.tp is not None else math.inf
    hold_to = min(t_end, g) if g is not None else t_end
    venue, why, xpx, xts = None, None, None, None
    if ex.tp is not None or ex.stop is not None or ex.floor is not None:
        P = grid(dec + POLL_S, hold_to + LOOK_LAG_S)
        if len(P):
            i = known(c, P)
            kp = np.where(i >= 0, c.px[np.maximum(i, 0)], np.nan)
            hit = (kp >= tp_px) | (kp <= stop_px) | (kp <= floor_px)
            # a look after the graduation sees the completing buy's price, not a curve it can sell on
            if g is not None:
                hit &= P - LOOK_LAG_S < g
            k = np.flatnonzero(hit)
            if len(k):
                d2 = P[k[0]]
                p2 = qlab.fill_curve(c.ts, c.px, d2, g)
                if p2 is not None:
                    xpx, xts, venue = p2, d2 + LAT, "curve"
                    why = "tp" if kp[k[0]] >= tp_px else ("stop" if kp[k[0]] <= stop_px else "floor")
    if venue is None:
        if g is not None and g <= t_end + LAT:
            h = hybrid_exit(c, ex)
            if h is None:
                return {"skip": "no pool data"}
            xpx, xts, why = h
            venue = "amm"
        else:
            xpx = qlab.price_at(c.ts, c.px, t_end + LAT)
            xts, venue, why = t_end + LAT, "curve", "time stop"
    ret = qlab.net(entry, xpx, venue)
    return {"mint": c.mint, "day": c.day, "entry_ts": dec + LAT, "exit_ts": xts, "ret": ret, "size": size,
            "entry_px": entry, "exit_px": xpx, "why": why, "tag": tag, "dec": dec}


# ------------------------------------------------------------------ entries


def entry_ok(c: Coin, P: np.ndarray, px: np.ndarray, top: float = 0.97) -> np.ndarray:
    """The looks where any entry may be decided: seen, by t60 + 2 h, under `top`, not at night, before the data end."""
    hours = (P // 3600).astype(np.int64) % 24
    return ((P >= c.seen) & (P <= c.t60 + WAIT_S) & (px <= top * G) & ~np.isin(hours, list(NIGHT))
            & np.isfinite(px))


def race(c: Coin, dec: float) -> bool:
    """history_backtest's RACE cut: a buy the live feed mostly can't make (graduated seconds into its minute)."""
    return c.grad and c.g - (dec + LAT) // 60 * 60 < RACE_S


def first(mask: np.ndarray) -> int | None:
    k = np.flatnonzero(mask)
    return int(k[0]) if len(k) else None


def bot_look(c: Coin, buy: float = 0.85, top: float = 0.97, check_s: float = 15.0, start: float | None = None,
             wait_s: float = WAIT_S, armed_low: float | None = None) -> float | None:
    """Today's look on the 5-s clock: the first look at `buy`+ starts the clock, the look `check_s` later buys if at
    buy..top, else again every 60 s, within the wait. `start`: when the watching starts (default the trigger).
    Returns the decision time or None. (A re-implementation; the bot's own look is in coins()['look'].)"""
    s = c.seen if start is None else start
    P = grid(s, min(c.seen + wait_s, c.g if c.grad else math.inf, c.end))
    if not len(P):
        return None
    i = known(c, P)
    x = np.where(i >= 0, c.px[np.maximum(i, 0)], 0.0) / G
    if c.grad:
        ok = P - LOOK_LAG_S < c.g
        P, x = P[ok], x[ok]
    k0 = first(x >= buy)
    if k0 is None:
        return None
    due = P[k0] + check_s
    for k in range(k0, len(P)):
        if P[k] >= due - 1e-9:
            if buy <= x[k] <= top:
                return float(P[k])
            while due <= P[k] + 1e-9:
                due += 60.0
    return None
