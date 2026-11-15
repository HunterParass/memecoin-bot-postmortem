"""strat-curve's entries (each a function of one Coin returning its positions) and the exits that go with them.

Every entry here is decided on the 5-s clock from trades already over (sim.feats, sim.flows), after the coin's first
85% (`armed`: curve() only holds coins that got there, so an entry before it would know the future), no later than
t60 + 2 h, under 97%, outside 00-06 UTC.
"""

from __future__ import annotations

import math

import numpy as np

import scurve_sim as sim
from scurve_sim import G, Exit, entry_ok, feats, first, flows, rolling_range

RULE_EXIT = Exit()


def _one(c, mask, F, ex, tag):
    k = first(mask & entry_ok(c, F.P, F.px))
    if k is None:
        return []
    return [(float(F.P[k]), ex, tag, 1.0)]


def _F(c):
    return feats(c, c.seen, min(c.t60 + sim.WAIT_S, c.g if c.grad else math.inf, c.end))


# ---------------------------------------------------------------- the rule itself (validation and the base)


def rule_bot(c, ex=RULE_EXIT):
    """The bot's own look (coins()['look'] == 'bought' at look_ts): today's entry, priced by this engine."""
    if c.bot_look == "bought" and c.bot_look_ts is not None and c.bot_look_ts == c.bot_look_ts:
        return [(float(c.bot_look_ts), ex, "rule", 1.0)]
    return []


def rule_mine(c, ex=RULE_EXIT, buy=0.85, check_s=15.0):
    d = sim.bot_look(c, buy=buy, check_s=check_s)
    if d is None or sim.hour(d) in sim.NIGHT:
        return []
    return [(d, ex, "rule", 1.0)]


# ---------------------------------------------------------------- 1. dip buying


def dip(c, d=0.10, floor=0.70, win=1800.0, ex=RULE_EXIT, ref="high"):
    """After the first 85%, buy the first look `d` under the high since the trigger (not under `floor`), within
    `win` s of the first 85%."""
    F = _F(c)
    if F is None:
        return []
    m = F.armed & (F.px <= F.hi * (1 - d)) & (F.px >= floor * G) & (F.P - F.t_arm <= win)
    return _one(c, m, F, ex, f"dip{d:g}")


# ---------------------------------------------------------------- 2. momentum ignition


def ignite(c, n=3, big=1.0, win=10.0, lo=0.85, hi=0.95, net=0.0, ex=RULE_EXIT):
    """At lo..hi of the graduation price after the first 85%, `n`+ buys of `big`+ SOL in the last `win` s (and net
    buying over `net` SOL in that window)."""
    F = _F(c)
    if F is None:
        return []
    b, s, nb = flows(c, F.P, win, big)
    m = F.armed & (F.px >= lo * G) & (F.px <= hi * G) & (nb >= n) & (b - s > net)
    return _one(c, m, F, ex, "ignite")


# ---------------------------------------------------------------- 3. breakout after consolidation


def breakout(c, span=60.0, band=0.03, lo=0.85, hi=0.95, ex=RULE_EXIT):
    """After the first 85%: the trades of the `span` s before the previous look stayed within `band` (max/min - 1),
    and the price now is above that range's top, at lo..hi."""
    F = _F(c)
    if F is None:
        return []
    mx, mn = rolling_range(c, F.P - sim.POLL_S, span)
    m = F.armed & (mx / mn - 1 <= band) & (F.px > mx) & (F.px >= lo * G) & (F.px <= hi * G)
    m &= np.nan_to_num(mx) > 0
    return _one(c, m, F, ex, "breakout")


# ---------------------------------------------------------------- 4. the second wave (re-entry of a fallen coin)


def second_wave(c, low=0.75, back=0.85, check_s=15.0, ex=RULE_EXIT):
    """A coin that reached 85%, fell under `low`, and comes back: the bot's look again from the first look under
    `low` (back at `back`+, confirmed `check_s` later)."""
    F = _F(c)
    if F is None:
        return []
    k = first(F.armed & (F.px < low * G))
    if k is None:
        return []
    d = sim.bot_look(c, buy=back, check_s=check_s, start=float(F.P[k]))
    if d is None or d > c.t60 + sim.WAIT_S or sim.hour(d) in sim.NIGHT:
        return []
    return [(d, ex, "wave", 1.0)]


# ---------------------------------------------------------------- 5. scaled entries (a ladder)


def ladder(c, steps=(0.10, 0.20), win=1800.0, ex=RULE_EXIT, base_ex=None, legs="all"):
    """Today's buy, then one more stake at each step under that entry's price (within `win` s of it).
    legs: 'all' (every leg a trade), 'extra' (only the added legs)."""
    base = rule_bot(c, base_ex or ex)
    if not base:
        return []
    d0 = base[0][0]
    e0 = sim.qlab.fill_curve(c.ts, c.px, d0, c.g if c.grad else None)
    if e0 is None:
        return base if legs == "all" else []
    F = feats(c, d0 + sim.POLL_S, min(d0 + win, c.t60 + sim.WAIT_S, c.g if c.grad else math.inf, c.end))
    out = list(base) if legs == "all" else []
    if F is None:
        return out
    ok = entry_ok(c, F.P, F.px, top=0.97)
    for s in steps:
        k = first(ok & (F.px <= e0 * (1 - s)))
        if k is not None:
            out.append((float(F.P[k]), ex, f"leg{s:g}", 1.0))
    return out


# ---------------------------------------------------------------- 6. flow-confirmed entry at 85% (instead of the 15 s look)


def flow85(c, win=20.0, net=2.0, lo=0.85, hi=0.95, ex=RULE_EXIT):
    """At lo..hi after the first 85%, the first look whose last `win` s had `net`+ SOL of net buying."""
    F = _F(c)
    if F is None:
        return []
    b, s, _ = flows(c, F.P, win)
    m = F.armed & (F.px >= lo * G) & (F.px <= hi * G) & (b - s >= net)
    return _one(c, m, F, ex, "flow")


# ---------------------------------------------------------------- 7. time to graduation at the recent pace


def eta(c, win=30.0, secs=60.0, lo=0.80, hi=0.95, ex=RULE_EXIT):
    """The SOL the curve still needs to complete over the net buying of the last `win` s: buy when that pace would
    complete it within `secs` (at lo..hi, after the first 85%)."""
    F = _F(c)
    if F is None:
        return []
    b, s, _ = flows(c, F.P, win)
    rate = (b - s) / win
    need = sim.VSOL_G - sim.vsol(np.nan_to_num(F.px, nan=G))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(rate > 0, need / rate, np.inf)
    m = F.armed & (F.px >= lo * G) & (F.px <= hi * G) & (t <= secs)
    return _one(c, m, F, ex, "eta")


# ---------------------------------------------------------------- 8. buy the shock (a big sell after 85%)


def shock(c, big=2.0, drop=0.05, lo=0.70, ex=RULE_EXIT, win=5.0):
    """After the first 85%: a sell of `big`+ SOL in the last look's seconds took the price `drop`+ under the
    previous look's, and it is still over `lo`: buy the overshoot."""
    F = _F(c)
    if F is None:
        return []
    cs = np.concatenate([[0.0], np.cumsum(((~c.buy) & (c.sol >= big)).astype(float))])
    hi_i = np.searchsorted(c.ts, F.P - sim.LOOK_LAG_S, side="right")
    lo_i = np.searchsorted(c.ts, F.P - sim.LOOK_LAG_S - win, side="right")
    nbig = cs[hi_i] - cs[lo_i]
    prev = np.concatenate([[np.nan], F.px[:-1]])
    m = F.armed & (nbig >= 1) & (F.px <= prev * (1 - drop)) & (F.px >= lo * G)
    return _one(c, m, F, ex, "shock")


# ---------------------------------------------------------------- 9. re-entry after a curve stop


def stop_reentry(c, stop=30.0, again=1, ex=RULE_EXIT):
    """Today's buy with a curve stop `stop`% under the entry; stopped out, the bot's look again from the stop (back at
    85%, 15 s check), up to `again` more times, each leg with the same stop. Returns trade dicts (sequential)."""
    pos = rule_bot(c)
    if not pos:
        return []
    d = pos[0][0]
    if sim.hour(d) in sim.NIGHT or sim.race(c, d):
        return []
    out = []
    for k in range(again + 1):
        t = sim.trade(c, d, Exit(stop=stop, tp=ex.tp, floor=ex.floor, tstop=ex.tstop), f"reentry{k}")
        if t is None or "skip" in t:
            if k == 0:
                out.append(t)
            break
        out.append(t)
        if t["why"] != "stop":
            break
        d = sim.bot_look(c, start=t["exit_ts"])
        if d is None or d > c.t60 + sim.WAIT_S or sim.hour(d) in sim.NIGHT or sim.race(c, d):
            break
    return out


# ---------------------------------------------------------------- 13. the late buy (a coin still at the top long after its first 85%)


def late(c, after=900.0, lo=0.85, hi=0.97, check_s=0.0, ex=RULE_EXIT):
    """Wait `after` s from the coin's first 85%; then buy at the first look at lo..hi (a coin that is still, or
    again, near the top and hasn't graduated). With check_s > 0, the bot's look: confirmed `check_s` later at
    lo..hi, else again every 60 s."""
    F = _F(c)
    if F is None:
        return []
    if check_s <= 0:
        m = F.armed & (F.P - F.t_arm >= after) & (F.px >= lo * G) & (F.px <= hi * G)
        return _one(c, m, F, ex, "late")
    if not math.isfinite(F.t_arm[0]):
        return []
    d = sim.bot_look(c, buy=lo, top=hi, check_s=check_s, start=F.t_arm[0] + after)
    if d is None or d > c.t60 + sim.WAIT_S or sim.hour(d) in sim.NIGHT:
        return []
    return [(d, ex, "late", 1.0)]


# ---------------------------------------------------------------- 14. the organic first sight


def organic(c, nb=(8, 20), mx=(1.0, 3.0), win=30.0, fallback=False, ex=RULE_EXIT):
    """Buy at the first look that sees the coin at 85%+ (no 15 s wait) when the last `win` s of the climb look organic:
    nb[0]..nb[1]-1 buys, the biggest nb... mx[0]..mx[1] SOL (some activity, no single giant buy: not a bundle's spike).
    Otherwise no buy, or with `fallback` today's look."""
    F = _F(c)
    if F is None:
        return []
    k = first(F.armed)
    if k is not None:
        p = F.P[k]
        w = (c.ts <= p - sim.LOOK_LAG_S) & (c.ts > p - sim.LOOK_LAG_S - win) & c.buy
        n, big = int(w.sum()), (float(c.sol[w].max()) if w.any() else 0.0)
        if (nb[0] <= n < nb[1] and mx[0] <= big < mx[1]
                and entry_ok(c, F.P[k:k + 1], F.px[k:k + 1])[0]):
            return [(float(p), ex, "organic", 1.0)]
    return rule_bot(c, ex) if fallback else []


def union(*fns):
    """Several entries on one coin, each its own position (e.g. today's buy plus an add-on)."""
    def fn(c):
        out = []
        for f in fns:
            out += f(c)
        return out
    return fn


# ---------------------------------------------------------------- 10. before 85% (needs every trigger's trades: wallets())


def _F_all(c, ex):
    """Looks from the trigger for every trigger coin (curve() or wallets() trades), only when the day's wallets are
    loaded for the coins that never reached 85% (else survivors only: refused). The same last decision for every coin,
    t60 + 1 h less the hold and a margin: the wallets end 1 h after t60, so a later entry could be priced only on the
    coins that reached 85% (an asymmetric skip)."""
    if not getattr(c, "all_loaded", False):
        raise RuntimeError("an entry before 85% needs every trigger's trades (load_day(..., wallets=True))")
    last = c.t60 + sim.WALLET_TAIL_S - ex.tstop - 10.0
    return feats(c, c.seen, min(last, c.g if c.grad else math.inf, c.end))


EARLY_EXIT = Exit(tp=0.95, floor=0.50, tstop=1800.0)


def early_trigger(c, lo=0.60, hi=0.84, ex=EARLY_EXIT):
    """Buy at the trigger itself (the first look at lo..hi from seen_ts on), before the rule's 85%."""
    F = _F_all(c, ex)
    if F is None:
        return []
    m = (F.px >= lo * G) & (F.px <= hi * G)
    return _one(c, m, F, ex, "etrig")


def early_dip(c, d=0.10, lo=0.60, hi=0.84, ex=EARLY_EXIT):
    """Any trigger: the first look `d` under the high since t60, at lo..hi; out at the TP, the floor, the graduation
    (hybrid) or after the hold."""
    F = _F_all(c, ex)
    if F is None:
        return []
    m = (F.px <= F.hi * (1 - d)) & (F.px >= lo * G) & (F.px <= hi * G)
    return _one(c, m, F, ex, "edip")


def early_flow(c, win=30.0, net=3.0, lo=0.60, hi=0.84, ex=EARLY_EXIT):
    """Any trigger under 85%: the first look with `net`+ SOL of net buying in the last `win` s."""
    F = _F_all(c, ex)
    if F is None:
        return []
    b, s, _ = flows(c, F.P, win)
    m = (F.px >= lo * G) & (F.px <= hi * G) & (b - s >= net)
    return _one(c, m, F, ex, "eflow")


# ---------------------------------------------------------------- 11. the reclaim (a dip that comes back)


def reclaim(c, d=0.10, back=0.03, lo=0.85, hi=0.95, win=1800.0, ex=RULE_EXIT):
    """After the first 85%: the coin dipped `d`+ under its high, then a look finds it back within `back` of that
    high (and at lo..hi): buy the coin that held its dip."""
    F = _F(c)
    if F is None:
        return []
    dipped = np.maximum.accumulate(F.armed & (F.px <= F.hi * (1 - d)))
    m = dipped & (F.px >= F.hi * (1 - back)) & (F.px >= lo * G) & (F.px <= hi * G) & (F.P - F.t_arm <= win)
    return _one(c, m, F, ex, "reclaim")


# ---------------------------------------------------------------- 12. the calm at the top


def calm(c, span=60.0, band=0.02, lo=0.85, hi=0.95, minn=3, ex=RULE_EXIT):
    """After the first 85%: the trades of the last `span` s (at least `minn`) stayed within `band`, at lo..hi."""
    F = _F(c)
    if F is None:
        return []
    mx, mn = rolling_range(c, F.P, span)
    hi_i = np.searchsorted(c.ts, F.P - sim.LOOK_LAG_S, side="right")
    lo_i = np.searchsorted(c.ts, F.P - sim.LOOK_LAG_S - span, side="right")
    m = (F.armed & (hi_i - lo_i >= minn) & (mx / mn - 1 <= band) & (F.px >= lo * G) & (F.px <= hi * G)
         & (F.P - F.t_arm >= span))
    return _one(c, m, F, ex, "calm")
