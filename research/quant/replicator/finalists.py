"""replicator's one finalist: an independent build of strat-pool's late-curve rule (quant round), frozen; nothing is
fitted. RESULTS.md has the blind build (section 1), the trade-by-trade comparison with strat-pool's code and the
verdict on each ambiguous point (sections 2-3). The frozen finalist takes the reading judged right on each point
(FINAL); the other readings stay here as options so the comparison can be rerun (run.py --reading ...).

THE RULE (FINAL):
- Watch every coin the scanner sees (`seen_ts` set) on a standard curve, at most 12 h old at seen_ts (the bot's
  trigger skip), judged once (a mint with a trigger row on any earlier day is skipped), from seen_ts to seen_ts+2 h.
- BUY on the first curve trade in that window at 99%+ of the graduation price G (the curve's price after the
  trade): a decision at that trade's time, filled 2 s later at the curve's price then (qlab.fill_curve); no buy if
  the curve completed within those 2 s. No buy when the trigger trade is in 00:00-05:59 UTC.
- ON THE CURVE, until the 2 h curve time stop: sell at the first trade after the fill at or under 0.8x the fill
  price, filled 2 s later at the curve's price. If the curve completed within those 2 s, the curve sale can't land
  (the curve is closed): the position goes on to the pool exit. A coin still on the curve 2 h after the decision is
  sold there (the bot's curve time stop).
- IN THE POOL: sell at the first swap at or over 1.7x the fill, filled 2 s later at the pool's price (the last swap
  at or before then); otherwise at the buyback agent's first buy in [g+294 s, g+306 s], else at g+306 s (the bot's
  deadline, memebot/portfolio/exits.py), filled 2 s later. The agent: a wallet that only buys in the coin's pool, at
  least 10 buys, 12-25 SOL in all (its budget is 17.58), a median 5-20 s between buys, trading no other coin loaded
  that day; closest to 17.58 SOL if several.
- A sale with no price in the data (a graduated coin whose pool swaps start after the sale) is left out, whatever
  the pool did later.
- Costs: qlab.net (venue 'curve' for a curve sale, 'amm' for a pool sale). One stake a trade, no position cap.
"""

from __future__ import annotations

import math

import numpy as np

WAIT_S = 7200.0
TRIG_X = 0.99
STOP_X = 0.80
TP_X = 1.70
AGENT_FROM_S = 294.0
AGENT_DEADLINE_S = 306.0
CURVE_TIME_STOP_S = 7200.0
SKIP_HOURS = (0, 1, 2, 3, 4, 5)
AGENT_SOL = 17.584505
TP_UNTIL_S = 880.0          # strat-pool's take-profit window (only reached by its late_tp reading)

# the readings (section 2 of RESULTS.md). BLIND: what I built before reading strat-pool's code. FINAL: the frozen
# finalist. STRATPOOL: strat-pool's code's readings, rebuilt here (it reproduces its 1727 trades).
BLIND = {"age12": False, "judged_once": True, "window_from": "seen", "deadline": False, "stop_completed": "pool",
         "agent_id": "mine", "late_tp": False, "night_by": "trigger", "stop_past_time_stop": True}
FINAL = {"age12": True, "judged_once": True, "window_from": "seen", "deadline": True, "stop_completed": "continue",
         "agent_id": "mine", "late_tp": False, "night_by": "trigger", "stop_past_time_stop": False}
STRATPOOL = {"age12": True, "judged_once": False, "window_from": "t60", "deadline": True,
             "stop_completed": "continue", "agent_id": "rhythm", "late_tp": True, "night_by": "fill",
             "stop_past_time_stop": False}


def _nan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def find_agent(pm, wal_mints: dict) -> str | None:
    """The buyback agent's wallet among one coin's pool swaps (a DataFrame), or None. wal_mints: wallet -> the
    loaded coins it trades (the agent is a fresh wallet: this coin only)."""
    best, best_d = None, None
    for w, d in pm.groupby("wallet"):
        if len(d) < 10 or not d["is_buy"].all() or len(wal_mints.get(w, ())) > 1:
            continue
        sol = float(d["sol"].sum())
        if not 12.0 <= sol <= 25.0:
            continue
        gap = float(np.median(np.diff(np.sort(d["ts"].to_numpy(float)))))
        if not 5.0 <= gap <= 20.0:
            continue
        dd = abs(sol - AGENT_SOL)
        if best_d is None or dd < best_d:
            best, best_d = w, dd
    return best


def find_agent_rhythm(pm, g: float) -> str | None:
    """strat-pool's rule (poolsim._agent_full), rebuilt for the comparison: a buy-only wallet with 3+ buys, a median
    buy of 0.40-0.90 SOL, its first buy by g+120 s, a median 10-14 s between buys; the most buys (then SOL) wins."""
    best, best_key = None, None
    for w, d in pm.groupby("wallet", sort=False):
        if len(d) < 3 or not d["is_buy"].all():
            continue
        sol = d["sol"].to_numpy(float)
        if not 0.40 <= float(np.median(sol)) <= 0.90:
            continue
        ts = d["ts"].to_numpy(float)
        if ts[0] > g + 120:
            continue
        if not 10.0 <= float(np.median(np.diff(ts))) <= 14.0:
            continue
        k = (len(d), float(sol.sum()))
        if best_key is None or k > best_key:
            best, best_key = w, k
    return best


_MINTS_OF: dict = {}


def earlier_mints(lab, day) -> set:
    """Every mint with a trigger row on a day before `day` (judged once). Cached by day for the process."""
    out = set()
    for d in lab.all_days():
        if d >= day:
            break
        if d not in _MINTS_OF:
            try:
                c = lab.day_coins(d)
                _MINTS_OF[d] = set(c["mint"]) if len(c) else set()
            except lab.HoldoutLocked:
                continue
        out |= _MINTS_OF[d]
    return out


def entry_of(lab, r, ts, px, rd):
    """(trigger time, trigger x, entry price) for one watched coin's curve trades, or None."""
    x = px / lab.G
    start = float(r.seen_ts) if rd["window_from"] == "seen" else min(float(r.t60), float(r.seen_ts))
    win = (ts >= r.seen_ts) & (ts <= start + WAIT_S) & (x >= TRIG_X)
    if not win.any():
        return None
    i = int(np.argmax(win))
    g = None if _nan(r.g) else float(r.g)
    fill = lab.fill_curve(ts, px, float(ts[i]), g)
    return float(ts[i]), float(x[i]), fill


def pool_exit(lab, g, fill, pm, agent, rd):
    """(sale decision, why) in the pool, or None if it can't be priced."""
    pts, ppx = pm["ts"].to_numpy(float), pm["px"].to_numpy(float)
    ats = pm.loc[(pm["wallet"] == agent) & pm["is_buy"], "ts"].to_numpy(float) if agent is not None else np.empty(0)
    ats = ats[ats >= g + AGENT_FROM_S]
    if rd["deadline"]:
        ats = ats[ats <= g + AGENT_DEADLINE_S]
    if len(ats):
        sale_t, why = float(ats[0]), "agent"
    else:
        sale_t, why = g + AGENT_DEADLINE_S, "deadline"
    tp = (pts >= g) & (pts < sale_t) & (ppx >= TP_X * fill)
    if tp.any():
        sale_t, why = float(pts[int(np.argmax(tp))]), "take-profit"
    elif rd["late_tp"] and lab.price_at(pts, ppx, sale_t + lab.LATENCY_S) is None:
        # strat-pool's poolsim: when the agent/deadline sale has no price, a take-profit up to g+880 s still counts
        late = (pts >= g) & (pts <= g + TP_UNTIL_S) & (ppx >= TP_X * fill)
        if late.any():
            sale_t, why = float(pts[int(np.argmax(late))]), "late take-profit"
    t = sale_t + lab.LATENCY_S
    ex = lab.pool_px_at(pts, ppx, g, t)
    return None if ex is None else (t, ex, why)


def trade_of(lab, r, ts, px, trig, fill, pm, agent, cost, rd) -> dict | None:
    """One bought coin's exit. pm: its pool swaps (sorted) or None; agent: the agent's wallet or None."""
    entry_ts = trig + lab.LATENCY_S
    g = None if _nan(r.g) else float(r.g)
    out = {"mint": r.mint, "day": r.day, "entry_ts": entry_ts, "entry_px": fill, "trig_ts": trig, "g": g,
           "agent": agent}
    stop_dec = trig + CURVE_TIME_STOP_S
    # on the curve: the stop
    after = ts > entry_ts
    if g is not None:
        after &= ts < g
    if not rd["stop_past_time_stop"]:
        after &= ts < stop_dec
    elif g is None:                              # the blind build: the stop ran past the time stop on a graduate
        after &= ts <= entry_ts + CURVE_TIME_STOP_S
    hit = after & (px <= STOP_X * fill)
    if hit.any():
        t = float(ts[int(np.argmax(hit))])
        ex = lab.fill_curve(ts, px, t, g)
        if ex is not None:
            return {**out, "exit_ts": t + lab.LATENCY_S, "exit_px": ex, "venue": "curve", "why": "stop",
                    "ret": lab.net(fill, ex, "curve", cost=cost)}
        if rd["stop_completed"] == "pool":
            if pm is None or not len(pm):
                return None
            sale = max(t + lab.LATENCY_S, float(pm["ts"].iloc[0]))       # the pool's first price, if none yet
            ex = lab.pool_px_at(pm["ts"].to_numpy(float), pm["px"].to_numpy(float), g, sale)
            return {**out, "exit_ts": sale, "exit_px": ex, "venue": "amm", "why": "stop->pool",
                    "ret": lab.net(fill, ex, "amm", cost=cost)}
        # else: the curve sale can't land after the completion; the pool exit below
    elif g is None or g > stop_dec + lab.LATENCY_S:
        ex = lab.fill_curve(ts, px, stop_dec, g)
        if ex is not None:
            return {**out, "exit_ts": stop_dec + lab.LATENCY_S, "exit_px": ex, "venue": "curve", "why": "time stop",
                    "ret": lab.net(fill, ex, "curve", cost=cost)}
        if g is None:
            return None
    if pm is None or not len(pm):
        return None
    pe = pool_exit(lab, g, fill, pm, agent, rd)
    if pe is None:
        return None
    t, ex, why = pe
    return {**out, "exit_ts": t, "exit_px": ex, "venue": "amm", "why": why,
            "ret": lab.net(fill, ex, "amm", cost=cost)}


def late_curve_trades(lab, day, coins=None, curve=None, pools=None, prev_mints=None, diag=False, reading=None):
    """The day's trades. coins/curve/pools/prev_mints may be passed in (research cache); else loaded via qlab."""
    import pandas as pd

    rd = dict(FINAL if reading is None else reading)
    co = lab.day_coins(day) if coins is None else coins
    w = co[co["standard"] & co["seen_ts"].notna()].sort_values("seen_ts")
    if rd["age12"]:
        created = w["created"].fillna(w["t60"])
        w = w[(w["seen_ts"] - created) <= 12 * 3600]
    if rd["judged_once"]:
        if prev_mints is None:
            prev_mints = earlier_mints(lab, day)
        w = w[~w["mint"].isin(prev_mints)].drop_duplicates("mint", keep="first")
    c = lab.con() if (curve is None or pools is None) else None
    tr = lab.curve(day, list(w["mint"]), c=c) if curve is None else curve
    by = {m: d for m, d in tr.groupby("mint")}
    cost = lab.costs()
    bought = []
    for r in w.itertuples():
        t = by.get(r.mint)
        if t is None:
            continue
        ts, px = t["ts"].to_numpy(float), t["px"].to_numpy(float)
        e = entry_of(lab, r, ts, px, rd)
        if e is None or e[2] is None:
            continue
        trig, _, fill = e
        lab.check_entry({"mint": r.mint, "seen_ts": r.seen_ts}, trig + lab.LATENCY_S)
        at = trig if rd["night_by"] == "trigger" else trig + lab.LATENCY_S
        if int(pd.Timestamp(at, unit="s").hour) in SKIP_HOURS:
            continue
        bought.append((r, ts, px, trig, fill))
    grads = [b[0].mint for b in bought if not _nan(b[0].g)]
    if pools is None:
        pools = lab.pools(grads, c=c) if grads else None
    pb = {m: d.sort_values(["ts", "slot", "tx_index"]) for m, d in pools[pools["mint"].isin(set(grads))].groupby(
        "mint")} if pools is not None and len(pools) and grads else {}
    wal_mints: dict = {}
    for m in grads:
        if m in pb:
            for wl in pb[m]["wallet"].unique():
                wal_mints.setdefault(wl, set()).add(m)
    rows = []
    for r, ts, px, trig, fill in bought:
        pm = pb.get(r.mint)
        agent = None
        if pm is not None:
            agent = find_agent(pm, wal_mints) if rd["agent_id"] == "mine" else find_agent_rhythm(pm, float(r.g))
        tr_ = trade_of(lab, r, ts, px, trig, fill, pm, agent, cost, rd)
        if tr_ is None:
            if diag:
                rows.append({"mint": r.mint, "day": r.day, "entry_ts": trig + lab.LATENCY_S, "why": "unpriced",
                             "ret": None})
            continue
        if not diag:
            tr_ = {k: tr_[k] for k in ("mint", "day", "entry_ts", "exit_ts", "ret")} | {"size": 1.0}
        rows.append(tr_)
    return rows


def late_curve(lab, day):
    return late_curve_trades(lab, day)


FINALISTS = {"late_curve_replica": late_curve}
