"""late-curve's simulator (quant round, research/quant/BRIEF.md): the strat-pool agent's candidate (buy the end of
the curve, sell into the pool's spike) with every knob a stress or an improvement needs.

It loads through strat-pool's poolsim (qlab.day_coins, qlab.curve, qlab.pools; the scanner's universe; the causal
buyback agent) and re-implements the trade itself so that these can be turned:
- the latency of the buy and of each sale (qlab's convention is 2 s; curve times are whole seconds, so 3 s is the
  honest "at least 2 s");
- how a pool sale fills: 'last' (the lab's convention: the last swap at or before decision + latency), 'next' (the
  first swap after the one that triggered the sale), 'worst' (the lowest swap price from the trigger to
  max(latency, 2 s) after it);
- the size: the curve's and the pool's own constant-product impact on top of the audited costs at 0.07 SOL;
- the entry level, the curve stops (a drop under the fill, a time on the curve), take-profit ladders, the time of
  the sale into the agent, entry filters from the tape up to the decision's own trade.

Honesty: a feature reads curve trades up to and including the trade that triggers the buy (index i), never later;
g is used only once it has happened (a fill is refused if the curve completed by then); every pool decision reads
swaps up to its own time.

With the defaults, sim() is strat-pool's finalist 1 (checked in run.py: the same trades and returns).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for p in (HERE.parent, HERE.parent / "strat-pool"):      # appended: strat-pool's own finalists.py must not shadow ours
    if str(p) not in sys.path:
        sys.path.append(str(p))

import poolsim as ps  # noqa: E402
import qlab  # noqa: E402

G = qlab.G
POOL_END = qlab.POOL_AFTER_S
WAIT_S = 7200.0
V_GRAD = 115.0            # the curve's virtual SOL at graduation (30 virtual + 85 real)
R_POOL = 85.0             # the pool's SOL at its opening price (the graduation price)
BASE_SIZE = qlab.SIZE_SOL
NIGHT = set(range(0, 6))

BASE = {
    "x": 0.99, "max_x": 1.01,          # buy at the first curve trade at x..max_x of the graduation price
    "poll": None,                      # None: decide at the triggering trade's own second (a trade stream).
                                       # (period, phase, lag): decide at the scanner's looks, every `period` s
                                       # (at phase mod period); a look at P sees trades with ts <= P - lag, and
                                       # buys at the first look whose last visible price is at x..max_x
    "lat": 2.0,                        # s from a decision to its fill (buy and sales)
    "lat_sell": None,                  # sales' own latency (None: lat)
    "night": False,                    # False: no buy filled 00-05 UTC
    "filt": None,                      # fn(features dict) -> bool, at the decision
    "curve_drop": 0.20,                # on the curve: sell at a trade this far under the fill (None: off)
    "curve_time": None,                # on the curve: sell this many s after the fill if not graduated (None: off)
    "curve_stop_s": WAIT_S,            # the 2 h curve stop
    "tps": ((1.7, 1.0),),              # the ladder: (x the fill, share of the stake); the rest goes to `final`
    "agent_from": 294.0,               # the last sale: on the agent's first buy from g+this, at the latest +12 s
    "pool_stop": None,                 # in the pool: sell all at a swap at or under this x the fill (None: off)
    "buy_fill": "last",                # the buy: 'last' | 'worst' (the highest curve price from the decision to the fill)
    "fill": "last",                    # pool sales: 'last' | 'next' | 'worst'
    "min_trig_sol": 0.0,               # a take-profit is triggered only by a swap of at least this many SOL
    "size": BASE_SIZE,                 # SOL a trade
}


def params(**kw) -> dict:
    p = dict(BASE)
    bad = set(kw) - set(p)
    if bad:
        raise KeyError(bad)
    p.update(kw)
    return p


# ------------------------------------------------------------------ loading

def use_cache(path: Path | None = None) -> None:
    ps.CACHE = path or (HERE / "cache")


def load_day(day: str, lab=qlab, min_x: float = 0.97) -> list[dict]:
    """The day's universe coins that trade at min_x+ of the graduation price from the scanner's first look on, with
    the agent's swaps found (poolsim's rhythm rule) and what the sim doesn't need dropped."""
    out = []
    for c in ps.load_day(day, lab):
        r = c["row"]
        i0 = int(np.searchsorted(c["cts"], float(r["seen_ts"]), side="left"))
        if i0 >= len(c["cts"]) or c["cpx"][i0:].max() < min_x * G:
            continue
        if c.get("pts") is not None:
            idx = ps.agent_index(c)
            c["ats"] = c["pts"][idx] if len(idx) else np.empty(0)
            c.pop("pwal", None)
        c.pop("_agent_full", None)
        out.append(c)
    return out


# ------------------------------------------------------------------ the entry and its features

def entry(c: dict, x: float, max_x: float, lat: float, worst=False, poll=None):
    """(index of the triggering trade, decision ts, fill ts, fill px) or None: the first curve trade at x..max_x of
    the graduation price from the scanner's first look on, within 2 h of the trigger; filled `lat` later at the
    curve's last price, and not at all if the curve completed by then."""
    r = c["row"]
    cts, cpx = c["cts"], c["cpx"]
    t0 = float(r["seen_ts"])
    t1 = min(float(r["t60"]), t0) + WAIT_S
    i0 = int(np.searchsorted(cts, t0, side="left"))
    i1 = int(np.searchsorted(cts, t1, side="right"))
    if i0 >= i1:
        return None
    seg = cpx[i0:i1]
    hit = np.nonzero((seg >= x * G) & (seg <= max_x * G))[0]
    if not len(hit):
        return None
    i = i0 + int(hit[0])
    dec = float(cts[i])
    g = c["g"]
    if poll is not None:
        period, phase, lag = poll
        P = math.ceil((dec + lag - phase) / period) * period + phase
        dec = None
        while P <= t1 + 1e-9:
            if g is not None and P - lag >= g:   # the look sees a completed curve: nothing to buy
                return None
            k = int(np.searchsorted(cts, P - lag, side="right")) - 1
            if x * G <= cpx[k] <= max_x * G:
                i, dec = k, float(P)
                break
            P += period
        if dec is None:
            return None
    qlab.check_entry(r, dec)
    t = dec + lat
    if g is not None and t >= g:
        return None
    j = int(np.searchsorted(cts, t, side="right")) - 1
    px = float(cpx[j])
    if worst == "mean":                          # the average of the curve's prices from the trigger to the fill
        px = float(cpx[i:j + 1].mean())
    elif worst == "mid":                         # halfway between the trigger's price and the fill's, if dearer
        px = max(px, (float(cpx[i]) + px) / 2)
    elif worst:
        px = float(cpx[i:j + 1].max())
    return i, dec, t, px


def features(c: dict, i: int, now: float | None = None) -> dict:
    """What the tape says at the decision: curve trades up to and including trade i only (the triggering trade,
    or the last one a look sees; `now`: the time the look sees up to)."""
    cts, cpx, csol, cbuy = c["cts"], c["cpx"], c["csol"], c["cbuy"]
    r = c["row"]
    dec = float(cts[i]) if now is None else now
    k = i + 1
    f = {}
    j5 = int(np.searchsorted(cts[:k], dec - 5, side="left"))
    j15 = int(np.searchsorted(cts[:k], dec - 15, side="left"))
    j60 = int(np.searchsorted(cts[:k], dec - 60, side="left"))
    f["sells5"] = int((~cbuy[j5:k]).sum())
    f["sells15"] = int((~cbuy[j15:k]).sum())
    f["n5"] = k - j5
    f["n60"] = k - j60
    b60 = cbuy[j60:k]
    f["buyshare60"] = float(b60.mean())
    s60 = csol[j60:k]
    f["buysol60"] = float(s60[b60].sum())
    f["net60"] = float(s60[b60].sum() - s60[~b60].sum())
    below = np.nonzero(cpx[:k] < 0.85 * G)[0]
    f["climb85_s"] = float(dec - cts[below[-1] + 1]) if len(below) and below[-1] + 1 <= i else float(dec - cts[0])
    f["trig_sol"] = float(csol[i])
    f["trig_buy"] = bool(cbuy[i])
    f["trig_x"] = float(cpx[i] / G)
    f["prev_x"] = float(cpx[i - 1] / G) if i > 0 else float("nan")
    f["since_seen"] = dec - float(r["seen_ts"])
    cr = r.get("created")
    f["age_s"] = dec - float(cr) if cr is not None and cr == cr else float("nan")
    f["hour"] = int((dec % 86400) // 3600)
    f["past97"] = bool(r["past97"])
    f["under15"] = bool(r["under15"])
    return f


# ------------------------------------------------------------------ fills

def _pool_fill(c: dict, dec: float, lat: float, mode: str, trig: int | None = None):
    """(fill ts, px) of a pool sale decided at dec (trig: the index of the swap that triggered it, if one did)."""
    pts, ppx = c["pts"], c["ppx"]
    end = c["g"] + POOL_END
    t = min(dec + lat, end)
    j = int(np.searchsorted(pts, t, side="right")) - 1
    if j < 0:
        return None
    if mode == "last":
        return t, float(ppx[j])
    if mode == "next":
        k = (trig + 1) if trig is not None else int(np.searchsorted(pts, dec, side="right"))
        if k >= len(pts):
            return t, float(ppx[j])
        return max(float(pts[k]), dec), float(ppx[k])
    if mode == "next_lat":                       # the first swap after decision + latency
        k = int(np.searchsorted(pts, t, side="right"))
        if k >= len(pts):
            return t, float(ppx[j])
        return float(pts[k]), float(ppx[k])
    if mode in ("mean", "sellmin"):              # over the swaps from the trigger to max(latency, 2 s) after it
        w = min(dec + max(lat, 2.0), end)
        a = int(np.searchsorted(pts, dec, side="left")) if trig is None else trig
        b = int(np.searchsorted(pts, w, side="right"))
        seg = ppx[a:b]
        if mode == "sellmin":                    # the lowest price a sale of under 1 SOL got
            m = (~c["pbuy"][a:b]) & (c["psol"][a:b] < 1.0)
            seg = seg[m]
            return (w, min(float(seg.min()), float(ppx[j]))) if len(seg) else (w, float(ppx[j]))
        return w, (float(seg.mean()) if len(seg) else float(ppx[j]))
    if mode == "worst":
        w = min(dec + max(lat, 2.0), end)
        a = int(np.searchsorted(pts, dec, side="left")) if trig is None else trig
        b = int(np.searchsorted(pts, w, side="right"))
        seg = ppx[a:b]
        lo = float(seg.min()) if len(seg) else float(ppx[j])
        return w, min(lo, float(ppx[max(j, 0)]))
    raise ValueError(mode)


def _curve_px_at(c: dict, t: float, worst_from: float | None = None) -> float:
    cts, cpx = c["cts"], c["cpx"]
    j = int(np.searchsorted(cts, t, side="right")) - 1
    px = float(cpx[max(j, 0)])
    if worst_from is not None:
        a = int(np.searchsorted(cts, worst_from, side="left"))
        if j + 1 > a:
            px = min(px, float(cpx[a:j + 1].min()))
    return px


# ------------------------------------------------------------------ the trade

def sim(c: dict, p: dict, feats: bool = False) -> dict | None:
    lat = p["lat"]
    ls = p["lat_sell"] if p["lat_sell"] is not None else lat
    e = entry(c, p["x"], p["max_x"], lat, {"last": False, "worst": True}.get(p["buy_fill"], p["buy_fill"]), p["poll"])
    if e is None:
        return None
    i, dec, ets, epx = e
    if not p["night"] and int((ets % 86400) // 3600) in NIGHT:
        return None
    f = None
    if p["filt"] is not None or feats:
        f = features(c, i, None if p["poll"] is None else dec - p["poll"][2])
        if p["filt"] is not None and not p["filt"](f):
            return None
    g = c["g"]
    cts, cpx = c["cts"], c["cpx"]
    mode = p["fill"]
    legs = None                                  # [(share, px, venue, ts)]
    kind = None
    # ---- on the curve: the drop stop and the time stops
    stop_dec = dec + p["curve_stop_s"]
    cands = []
    if p["curve_drop"] is not None:
        end = min(stop_dec, g) if g is not None else stop_dec
        a = int(np.searchsorted(cts, ets, side="right"))
        b = int(np.searchsorted(cts, end, side="left"))
        hit = np.nonzero(cpx[a:b] <= (1 - p["curve_drop"]) * epx)[0]
        if len(hit):
            cands.append((float(cts[a + hit[0]]), "drop"))
    if p["curve_time"] is not None:
        cands.append((ets + p["curve_time"], "ctime"))
    cands.append((stop_dec, "2h"))
    for d, why in sorted(cands):
        t = d + ls
        if g is not None and t >= g:
            continue                             # completed first: the pool exit
        px = _curve_px_at(c, t, worst_from=d if mode == "worst" else None)
        legs, kind = [(1.0, px, "curve", t)], why
        break
    if legs is None:
        if g is None or c.get("pts") is None or not len(c["pts"]):
            return None                          # graduated without pool data (or past the curve's data): unpriced
        legs, kind = _pool_legs(c, p, max(ets, g), epx, ls)
        if legs is None:
            return None
    # ---- the return: audited costs at 0.07 SOL, plus this size's own impact
    size = p["size"]
    cost = qlab.costs()
    v_in = V_GRAD * math.sqrt(epx / G)
    buy_imp = (v_in + size) / (v_in + BASE_SIZE)
    gross = 0.0
    for share, px, venue, _ in legs:
        q, q0 = size * share * px / epx, BASE_SIZE * share * px / epx
        depth = (V_GRAD if venue == "curve" else R_POOL) * math.sqrt(px / G)
        imp = (1 + q0 / depth) / (1 + q / depth)
        sell = cost["sell_curve_pct"] if venue == "curve" else cost["sell_amm_pct"]
        gross += share * px / epx * imp * (1 - sell / 100)
    scale = BASE_SIZE / size
    ret = (gross / buy_imp * (1 - cost["buy_pct"] / 100) - cost["fixed_pct"] / 100 * scale
           - (len(legs) - 1) * cost["extra_sell_pct"] / 100 * scale - 1) * 100
    out = {"mint": c["mint"], "day": c["day"], "entry_ts": ets, "exit_ts": max(l[3] for l in legs), "ret": ret,
           "size": 1.0, "kind": kind, "grad": g is not None, "x_in": epx / G, "dec": dec,
           "wait_g": (g - ets) if g is not None else float("nan")}
    if feats:
        out["f"] = f
    return out


def _pool_legs(c: dict, p: dict, t_in: float, epx: float, ls: float):
    """The pool's sales: the ladder's take-profits in order, a stop, and the sale into the agent for what is left."""
    g = c["g"]
    pts, ppx, psol = c["pts"], c["ppx"], c["psol"]
    mode = p["fill"]
    # the last sale: the agent's first buy from g+agent_from (at the latest 12 s later)
    lo, hi = max(g + p["agent_from"], t_in), g + p["agent_from"] + 12.0
    fdec, ftrig = hi, None
    ats = c.get("ats")
    if ats is not None and len(ats):
        j = int(np.searchsorted(ats, lo, side="left"))
        if j < len(ats) and ats[j] <= hi:
            fdec = float(ats[j])
            ftrig = int(np.searchsorted(pts, fdec, side="left"))
    fdec = min(max(fdec, t_in), g + POOL_END - ls)
    legs, left, kind = [], 1.0, "agent"
    a = int(np.searchsorted(pts, t_in, side="left"))
    b = int(np.searchsorted(pts, fdec, side="left"))        # swaps before the last sale's decision
    seg, sol = ppx[a:b], psol[a:b]
    stop_i = None
    if p["pool_stop"] is not None:
        h = np.nonzero(seg <= p["pool_stop"] * epx)[0]
        stop_i = int(h[0]) if len(h) else None
    for x, share in p["tps"]:
        if left <= 1e-9:
            break
        ok = seg >= x * epx
        if p["min_trig_sol"]:
            ok &= sol >= p["min_trig_sol"]
        h = np.nonzero(ok)[0]
        if not len(h) or (stop_i is not None and stop_i < h[0]):
            continue
        k = a + int(h[0])
        fl = _pool_fill(c, float(pts[k]), ls, mode, trig=k)
        if fl is None:
            continue
        s = min(share, left)
        legs.append((s, fl[1], "amm", fl[0]))
        left -= s
        kind = "tp"
    if left > 1e-9 and stop_i is not None:
        k = a + stop_i
        fl = _pool_fill(c, float(pts[k]), ls, mode, trig=k)
        if fl is not None:
            legs.append((left, fl[1], "amm", fl[0]))
            kind = "pstop" if left == 1.0 else kind
            left = 0.0
    if left > 1e-9:
        fl = _pool_fill(c, fdec, ls, mode, trig=ftrig)
        if fl is None:
            return None, None
        legs.append((left, fl[1], "amm", fl[0]))
        if left < 1.0:
            kind = "tp+agent"
    # legs filled at the same moment are one sale
    return legs, kind


def run(coins: list[dict], p: dict, feats: bool = False) -> list[dict]:
    out = []
    for c in coins:
        t = sim(c, p, feats)
        if t is not None:
            out.append(t)
    return out


# ------------------------------------------------------------------ the score helpers

def concurrency(trades: list[dict]) -> int:
    return ps.concurrency(trades)


def cap_positions(trades: list[dict], cap: int) -> list[dict]:
    return ps.cap_positions(trades, cap)


def mean(rows) -> float:
    return float(np.mean([r["ret"] for r in rows])) if rows else float("nan")


def wo_top(rows) -> float:
    s = sorted(r["ret"] for r in rows)
    if not s:
        return float("nan")
    return float(np.mean(s[:max(1, len(s) - len(s) // 100)]))
