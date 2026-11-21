"""exits (the quant round, Ideas #404): an exit simulator for today's BOOST buys.

The entries stay fixed: the rule's `eligible` buys at `entry_ts` / `entry_px` from qlab.coins(). Only the sale
changes. Every sale fills LATENCY_S after its decision, on the curve through qlab.fill_curve and in the pool through
qlab.pool_px_at, at the audited costs through qlab.net. A decision at t uses only trades with ts <= t.

A position can be split in tranches (`legs`): each tranche follows its own rules; the net is the stake-weighted mean
of the tranches' nets, less extra_sell_pct for every sale after the first (two tranches that sell at the same moment
are one sale).

Rules (one tranche's params, `P`; None switches a rule off):
  curve phase, from the entry to the graduation
    time_stop_s         sell on the curve this long after the entry if not graduated (today: 7200)
    stop_pct, stop_hold_s   sell once a curve trade is stop_pct% under the entry (and the curve stays under the line
                        for stop_hold_s); filled 2 s after the decision
    trail_pct, trail_arm    sell once a trade is trail_pct% under the curve's high since the entry (armed once that
                        high is trail_arm% over the entry)
    prog_s, prog_x      "no progress": at entry + prog_s, sell if the curve is under prog_x x the entry
    ctp_x               a curve take-profit at ctp_x x the graduation price
  pool phase, from graduation g to g+900 s (the data's end)
    sell_above_x        the reverse call: sell at the judge if the pool is at sell_above_x x the reference or more
    judge_s, hold_x, hold_ref, judge_late_s   the hybrid's call: at g+judge_s (the first pool price from then, up to
                        judge_late_s later; none: hold), sell unless the pool is at hold_x x the graduation price
                        (hold_ref 'G') or x the entry ('entry'); judge_s None: no call
    sale_s              the held coins' sale, seconds after g (today: 300; at most 898: the data ends at g+900)
    sale_agent, agent_from_s   instead: sell on the agent's first buy from g+agent_from_s, by g+sale_s at the latest
    agent_spent         sell on the agent buy that takes its spend (SOL, all its buys so far) to this much
    ptp_x, ptp_from_s   a pool take-profit at ptp_x x the entry
    ptrail_pct, ptrail_from_s   a pool trailing stop off the pool's high since g+ptrail_from_s
    pstop_x, pstop_from_s       a pool stop under pstop_x x the entry
    pdrop_pct, pdrop_s  sell when the pool falls pdrop_pct% within pdrop_s seconds (a dump starting)
  any pool fill
    max_stale_s         a pool fill whose last swap is older than this is unpriced (a decision inside a data hole;
                        None: off). With no swap yet, a fill waits FIRST_SWAP_WAIT_S at most for the first one.
"""

from __future__ import annotations

import math
import pickle
import random
import statistics
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
CACHE = HERE / "cache"
CACHE_V = 5

LAT = 2.0
FIRST_SWAP_WAIT_S = 5.0     # a pool fill with no swap yet takes the first one only if it comes this soon (C1)
CURVE_AFTER_T85_S = 245 * 60.0     # qlab.curve: trades to 245 min after the first 85%
POOL_END = 900.0

DEFAULT = dict(
    time_stop_s=7200.0, stop_pct=None, stop_hold_s=0.0, stop_from_s=0.0, dump_sol=None, dump_x=None,
    trail_pct=None, trail_arm=0.0, prog_s=None, prog_x=None,
    ctp_x=None,
    judge_s=30.0, hold_x=1.1, hold_ref="G", judge_late_s=30.0, sell_above_x=None,
    sale_s=300.0, sale_agent=False, agent_from_s=294.0, agent_spent=None,
    ptp_x=None, ptp_from_s=0.0, ptrail_pct=None, ptrail_from_s=30.0, ptrail_arm_x=None, pstop_x=None,
    pstop_from_s=30.0, pdrop_pct=None, pdrop_s=10.0, pdrop_from_s=30.0, max_stale_s=None,
)


def P(**kw) -> dict:
    bad = set(kw) - set(DEFAULT)
    if bad:
        raise KeyError(bad)
    return {**DEFAULT, **kw}


def isnan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


# ------------------------------------------------------------------ data


def agent_flags(ts, wal, buy, sol, g):
    """The buyback agent's buys as a bot could know them (boost._agent_buys_causal's rule, with the median gap: one
    skipped beat no longer hides the rest): a buy counts once its wallet's trades up to and including it (3+, the
    first within 20 s of g) are all buys of 0.1-1.5 SOL with a median gap of 8-16 s. Returns (flag a swap, the
    wallet's cumulative SOL at each flagged swap, the wallet with the most flagged buys: for analysis only)."""
    n = len(ts)
    flag = np.zeros(n, bool)
    spent = np.zeros(n)
    by: dict = {}
    ok: dict = {}
    count: dict = {}
    for i in range(n):
        w = wal[i]
        v = by.setdefault(w, [])
        v.append(i)
        ok[w] = ok.get(w, True) and bool(buy[i]) and 0.1 <= sol[i] <= 1.5
        if len(v) < 3 or ts[v[0]] - g > 20 or not ok[w]:
            continue
        gaps = np.diff(ts[v])
        if 8 <= float(np.median(gaps)) <= 16:
            flag[i] = True
            spent[i] = float(sol[v].sum())
            count[w] = count.get(w, 0) + 1
    agent = max(count, key=count.get) if count else None
    return flag, spent, agent


def _cache_file(lab, day: str, clock: str) -> Path:
    return CACHE / f"day_{day}_v{CACHE_V}_{Path(str(lab.DATA)).name}{'' if clock == 'recv' else '_' + clock}.pkl"


def load_day(lab, day: str, cdf=None, c=None, refresh: bool = False, save: bool = True,
             clock: str = "recv") -> list[dict]:
    """The day's eligible buys with their curve trades (from 60 s before the entry) and pool swaps, cached. clock:
    the pool swaps' clock (qlab.pools): 'recv', the old data's receive stamps (the default, as every study so far), or
    'chain', each swap at its block's time (round 3's pool-holes: the stamps run up to minutes late)."""
    CACHE.mkdir(exist_ok=True)
    f = _cache_file(lab, day, clock)
    if f.exists() and not refresh:
        return pickle.loads(f.read_bytes())
    if cdf is None:
        cdf = lab.day_coins(day)
    e = cdf[(cdf["day"] == day) & cdf["eligible"]]
    out = []
    if len(e):
        cv = lab.curve(day, list(e["mint"]), c)
        gm = [m for m, g in zip(e["mint"], e["g"]) if not isnan(g)]
        pl = (lab.pools(gm, c) if clock == "recv" else lab.pools(gm, c, clock=clock)) if gm else None
        if pl is not None and len(pl):
            # qlab.pools reads overlapping source files: every swap can come twice (found Nov 15 on discovery)
            pl = pl.drop_duplicates(["mint", "slot", "tx_index", "wallet", "is_buy", "sol", "tok"])
        cvg = dict(tuple(cv.groupby("mint"))) if len(cv) else {}
        plg = dict(tuple(pl.groupby("mint"))) if pl is not None and len(pl) else {}
        for r in e.itertuples(index=False):
            cc = cvg.get(r.mint)
            g = None if isnan(r.g) else float(r.g)
            coin = {"mint": r.mint, "day": day, "entry_ts": float(r.entry_ts), "entry_px": float(r.entry_px),
                    "g": g, "t85": None if isnan(r.t85) else float(r.t85), "seen_ts": float(r.seen_ts),
                    "ret": float(r.ret) if not isnan(r.ret) else None, "reason": r.reason,
                    "base_exit_ts": float(r.exit_ts) if not isnan(r.exit_ts) else None,
                    "grad_flag": bool(r.grad) if r.grad is not None and not isnan(r.grad) else None}
            if cc is not None:
                cc = cc[cc["ts"] >= r.entry_ts - 60]
                coin["cts"] = cc["ts"].to_numpy(float)
                coin["cpx"] = cc["px"].to_numpy(float)
                coin["csol"] = cc["sol"].to_numpy(float)
                coin["cbuy"] = cc["is_buy"].to_numpy(bool)
            else:
                coin["cts"] = coin["cpx"] = coin["csol"] = np.zeros(0)
                coin["cbuy"] = np.zeros(0, bool)
            coin["curve_end"] = (coin["t85"] + CURVE_AFTER_T85_S) if coin["t85"] else None
            pp = plg.get(r.mint)
            if g is not None and pp is not None and len(pp):
                pp = pp[(pp["ts"] >= g) & (pp["ts"] <= g + POOL_END)]
                ts = pp["ts"].to_numpy(float)
                wal = pp["wallet"].astype(str).to_numpy()
                buy = pp["is_buy"].fillna(False).to_numpy(bool)
                sol = pp["sol"].to_numpy(float)
                coin["pts"], coin["ppx"], coin["pbuy"], coin["psol"] = ts, pp["px"].to_numpy(float), buy, sol
                fl, sp, ag = agent_flags(ts, wal, buy, sol, g)
                coin["pagent"], coin["pspent"] = fl, sp
                coin["pisagent"] = (wal == ag) if ag is not None else np.zeros(len(ts), bool)
            else:
                coin["pts"] = coin["ppx"] = coin["psol"] = coin["pspent"] = np.zeros(0)
                coin["pbuy"] = coin["pagent"] = coin["pisagent"] = np.zeros(0, bool)
            out.append(coin)
    if save:
        f.write_bytes(pickle.dumps(out))
    return out


def load(lab, days: list[str], verbose: bool = False, clock: str = "recv") -> list[dict]:
    cdf = None
    c = lab.con()
    out = []
    for d in days:
        f = _cache_file(lab, d, clock)
        if not f.exists() and cdf is None:
            cdf = lab.coins(lab.split_of(d))
        out += load_day(lab, d, cdf, c, clock=clock)
        if verbose:
            print(d, len(out), flush=True)
    return out


# ------------------------------------------------------------------ prices


def px_at(ts, px, t):
    i = int(np.searchsorted(ts, t, side="right")) - 1
    return None if i < 0 else float(px[i])


def curve_fill(lab, coin, d, max_stale_s=None):
    """(price, venue, fill time) of a sale decided at d while on the curve: the curve's price 2 s later, or, if the
    curve completed first, the pool's (pool_fill_px: its first swap if none is known by then and it comes soon)."""
    # lab.fill_curve adds its own LATENCY_S; a stress test with a slower LAT adds the rest
    p = lab.fill_curve(coin["cts"], coin["cpx"], d + (LAT - lab.LATENCY_S), coin["g"])
    if p is not None:
        return p, "curve", d + LAT
    g = coin["g"]
    t = d + LAT
    if g is None or t < g:   # no curve trade known by then (no data): can't be priced
        return None, "curve", t
    p = pool_fill_px(lab, coin, t, max_stale_s)
    return p, "amm", max(t, g)


def pool_fill_px(lab, coin, t, max_stale_s=None):
    """The pool price a fill at t gets: the last swap at or before t. With none yet, the first swap's price if it
    comes within FIRST_SWAP_WAIT_S (the pool's reserves don't move without a trade); later than that the fill is
    unpriced (None): Nov 21 (round 3, pool-holes; x-audit's C1), it used to take the first swap however late, up to
    minutes after the decision, inside a data hole. max_stale_s: also unpriced when the last swap is older than
    that (a decision inside a hole; off by default)."""
    g = coin["g"]
    pts, ppx = coin["pts"], coin["ppx"]
    if not len(pts):
        return None
    t = min(t, g + POOL_END)
    p = lab.pool_px_at(pts, ppx, g, t)
    if p is None:   # nothing traded in the pool by then: the first swap's price, if it comes soon
        return float(ppx[0]) if pts[0] - t <= FIRST_SWAP_WAIT_S else None
    if max_stale_s is not None:
        i = int(np.searchsorted(pts, t, side="right")) - 1
        if t - pts[i] > max_stale_s:
            return None
    return p


# ------------------------------------------------------------------ one tranche


def curve_exit(coin, p):
    """The first curve-phase decision (time, reason), or None if the coin graduates first (or its rules never
    fire before the time stop... which is itself a decision)."""
    e0, ent, g = coin["entry_ts"], coin["entry_px"], coin["g"]
    T = p["time_stop_s"]
    end = e0 + T if T is not None else math.inf
    if g is not None:
        end = min(end, g)
    cts, cpx = coin["cts"], coin["cpx"]
    lo = int(np.searchsorted(cts, e0, side="right"))
    hi = int(np.searchsorted(cts, end, side="left"))   # trades before the end (g's own trade completes the curve)
    ts, px = cts[lo:hi], cpx[lo:hi]
    best = (math.inf, None)
    G = coin.get("_G")
    if len(ts):
        if p["dump_sol"] is not None:
            # a big sale on the curve (a holder dumping), decided on that trade: optionally only once the curve is
            # under dump_x x the entry after it
            cs, cb = coin["csol"][lo:hi], coin["cbuy"][lo:hi]
            hit = (~cb) & (cs >= p["dump_sol"])
            if p["dump_x"] is not None:
                hit &= px <= p["dump_x"] * ent
            if hit.any():
                i = int(np.argmax(hit))
                best = min(best, (float(ts[i]), "curve dump"))
        if p["stop_pct"] is not None:
            line = ent * (1 - p["stop_pct"] / 100)
            below = (px <= line) & (ts >= e0 + (p["stop_from_s"] or 0.0))
            if below.any():
                h = p["stop_hold_s"] or 0.0
                if h <= 0:
                    i = int(np.argmax(below))
                    best = min(best, (float(ts[i]), "curve stop"))
                else:
                    # run starts: below now, above (or none) just before
                    prev = np.concatenate([[False], below[:-1]])
                    starts = np.where(below & ~prev)[0]
                    above_idx = np.where(~below)[0]
                    for s in starts:
                        j = np.searchsorted(above_idx, s)
                        nxt = float(ts[above_idx[j]]) if j < len(above_idx) else math.inf
                        if nxt - ts[s] >= h and ts[s] + h < end:
                            best = min(best, (float(ts[s] + h), "curve stop (held)"))
                            break
        if p["trail_pct"] is not None:
            hiw = np.maximum.accumulate(np.maximum(px, ent))
            hit = (px <= hiw * (1 - p["trail_pct"] / 100)) & (hiw >= ent * (1 + p["trail_arm"] / 100))
            if hit.any():
                i = int(np.argmax(hit))
                best = min(best, (float(ts[i]), "curve trail"))
        if p["ctp_x"] is not None:
            hit = px >= p["ctp_x"] * G
            if hit.any():
                i = int(np.argmax(hit))
                best = min(best, (float(ts[i]), "curve take-profit"))
    if p["prog_s"] is not None and e0 + p["prog_s"] < end:
        x = px_at(cts, cpx, e0 + p["prog_s"])
        if x is not None and x < p["prog_x"] * ent:
            best = min(best, (e0 + p["prog_s"], "no progress"))
    if T is not None and (g is None or g > e0 + T) and e0 + T < best[0]:
        best = (e0 + T, "time stop")
    return None if best[1] is None else best


def pool_exit(coin, p):
    """The pool-phase decision (time, reason) of a coin that graduated while held."""
    g, ent = coin["g"], coin["entry_px"]
    pts, ppx = coin["pts"], coin["ppx"]
    G = coin["_G"]
    last = g + min(p["sale_s"], POOL_END - LAT)
    best = (last, f"sale g+{p['sale_s']:g}")
    if p["sale_agent"]:
        fl = coin["pagent"]
        idx = np.where(fl & (pts >= g + p["agent_from_s"]) & (pts <= last))[0]
        if len(idx):
            best = (float(pts[idx[0]]), "agent buy")
    if p["agent_spent"] is not None:
        idx = np.where(coin["pagent"] & (coin["pspent"] >= p["agent_spent"]) & (pts <= last))[0]
        if len(idx) and pts[idx[0]] < best[0]:
            best = (float(pts[idx[0]]), "agent spent")
    if p["judge_s"] is not None:
        j = g + p["judge_s"]
        seen = px_at(pts, ppx, j)
        at = j
        if seen is None:
            k = int(np.searchsorted(pts, j, side="right"))
            if k < len(pts) and pts[k] <= j + p["judge_late_s"]:
                seen, at = float(ppx[k]), float(pts[k])
        if seen is not None and at < best[0]:
            ref = G if p["hold_ref"] == "G" else ent
            if p["hold_x"] is not None and seen < p["hold_x"] * ref:
                best = (at, "hybrid sell")
            elif p["sell_above_x"] is not None and seen >= p["sell_above_x"] * ref:
                best = (at, "popped: sold")
    if p["ptp_x"] is not None:
        m = (pts >= g + p["ptp_from_s"]) & (ppx >= p["ptp_x"] * ent) & (pts < best[0])
        if m.any():
            best = (float(pts[int(np.argmax(m))]), "pool take-profit")
    if p["pstop_x"] is not None:
        m = (pts >= g + p["pstop_from_s"]) & (ppx <= p["pstop_x"] * ent) & (pts < best[0])
        if m.any():
            best = (float(pts[int(np.argmax(m))]), "pool stop")
    if p["ptrail_pct"] is not None:
        a = g + p["ptrail_from_s"]
        k0 = int(np.searchsorted(pts, a, side="right"))
        start = px_at(pts, ppx, a)
        ts, px = pts[k0:], ppx[k0:]
        if len(ts):
            hiw = np.maximum.accumulate(np.maximum(px, start if start is not None else px[0]))
            m = (px <= hiw * (1 - p["ptrail_pct"] / 100)) & (ts < best[0])
            if p["ptrail_arm_x"] is not None:
                m &= hiw >= p["ptrail_arm_x"] * ent
            if m.any():
                best = (float(ts[int(np.argmax(m))]), "pool trail")
    if p["pdrop_pct"] is not None:
        a = g + p["pdrop_from_s"]
        k0 = int(np.searchsorted(pts, a, side="left"))
        ts, px = pts[k0:], ppx[k0:]
        if len(ts):
            # the price pdrop_s ago (the last swap at or before then)
            back = np.searchsorted(pts, ts - p["pdrop_s"], side="right") - 1
            ref = np.where(back >= 0, ppx[np.maximum(back, 0)], np.nan)
            m = (px <= ref * (1 - p["pdrop_pct"] / 100)) & (ts < best[0])
            if m.any():
                best = (float(ts[int(np.argmax(m))]), "pool drop")
    return best


def tranche(lab, coin, p):
    """(fill time, price, venue, reason) of one tranche's sale, or None if it can't be priced here."""
    ce = curve_exit(coin, p)
    if ce is not None:
        d, why = ce
        if coin["curve_end"] is not None and d + LAT > coin["curve_end"]:
            return None
        px, venue, t = curve_fill(lab, coin, d, p.get("max_stale_s"))
        if px is None:
            return None
        return t, px, venue, why
    if coin["g"] is None or not len(coin["pts"]):
        return None
    d, why = pool_exit(coin, p)
    px = pool_fill_px(lab, coin, d + LAT, p.get("max_stale_s"))
    if px is None:
        return None
    return d + LAT, px, "amm", why


def simulate(lab, coin, legs, cost=None):
    """legs: a params dict (one tranche) or [(share, params), ...]. Returns a trade row or None."""
    if isinstance(legs, dict):
        legs = [(1.0, legs)]
    coin["_G"] = lab.G
    outs = []
    for w, p in legs:
        r = tranche(lab, coin, p)
        if r is None:
            return None
        outs.append((w, r))
    ent = coin["entry_px"]
    sales = {(round(r[0], 3), r[2]) for _, r in outs}
    ret = sum(w * lab.net(ent, r[1], r[2], 0, cost) for w, r in outs) / sum(w for w, _ in outs)
    c = cost or lab.costs()
    ret -= (len(sales) - 1) * c["extra_sell_pct"]
    return {"mint": coin["mint"], "day": coin["day"], "entry_ts": coin["entry_ts"],
            "exit_ts": max(r[0] for _, r in outs), "ret": ret, "size": 1.0,
            "why": "+".join(sorted({r[3] for _, r in outs})), "venue": outs[0][1][2]}


def run(lab, coins, legs, cost=None) -> list[dict]:
    cost = cost or lab.costs()
    rows = []
    for c in coins:
        r = simulate(lab, c, legs, cost)
        if r is not None:
            rows.append(r)
    return rows


# ------------------------------------------------------------------ paired statistics


def paired(rows_a, rows_b, boot: int = 2000, seed: int = 11) -> dict:
    """a minus b on the same buys: the mean difference a trade and a 90% interval by resampling whole days."""
    b = {r["mint"]: r["ret"] for r in rows_b}
    by: dict = {}
    for r in rows_a:
        if r["mint"] in b:
            by.setdefault(r["day"], []).append(r["ret"] - b[r["mint"]])
    keys = sorted(by)
    flat = [x for k in keys for x in by[k]]
    if not flat:
        return {"n": 0}
    rng = random.Random(seed)
    means = []
    for _ in range(boot):
        pick = [by[keys[rng.randrange(len(keys))]] for _ in keys]
        f = [x for d in pick for x in d]
        means.append(sum(f) / len(f))
    means.sort()
    return {"n": len(flat), "d": statistics.mean(flat), "lo": means[int(0.05 * boot)],
            "hi": means[int(0.95 * boot)], "p_le0": sum(m <= 0 for m in means) / boot,
            "share_changed": sum(abs(x) > 1e-9 for x in flat) / len(flat)}


def max_open(rows) -> int:
    ev = sorted([(r["entry_ts"], 1) for r in rows] + [(r["exit_ts"], -1) for r in rows], key=lambda x: (x[0], x[1]))
    n = m = 0
    for _, k in ev:
        n += k
        m = max(m, n)
    return m


def mean(rows) -> float:
    return statistics.mean(r["ret"] for r in rows) if rows else float("nan")
